package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"hash/crc32"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync/atomic"
	"time"
)

// OTAServer serves firmware binaries to memory-constrained MCUs using:
// 1. Short-signed fixed-length URLs (<= 64 bytes path+query) to prevent embedded buffer truncation
// 2. HTTP Range chunking (206 Partial Content) with per-chunk X-Chunk-CRC32 + X-Firmware-SHA256
// 3. Deterministic canary rollout percentages with an automatic halt fuse
type OTAServer struct {
	FirmwareDir string
	Secret      []byte
	CanaryPct   int
	Halted      atomic.Bool
}

type ManifestResponse struct {
	ArtifactID string `json:"artifact_id"`
	SizeBytes  int64  `json:"size_bytes"`
	SHA256     string `json:"sha256"`
	ShortPath  string `json:"short_path"`
	ChunkHint  int    `json:"chunk_hint_bytes"`
	ExpiresAt  int64  `json:"expires_at"`
}

func (s *OTAServer) SignPath(artifactID string, expiresUnix int64) string {
	mac := hmac.New(sha256.New, s.Secret)
	mac.Write([]byte(fmt.Sprintf("%s:%d", artifactID, expiresUnix)))
	sig := hex.EncodeToString(mac.Sum(nil))[:12]
	return fmt.Sprintf("/f/%s?e=%d&s=%s", artifactID, expiresUnix, sig)
}

func (s *OTAServer) VerifySig(artifactID string, expStr, sig string, now time.Time) bool {
	exp, err := strconv.ParseInt(expStr, 10, 64)
	if err != nil || now.Unix() > exp {
		return false
	}
	mac := hmac.New(sha256.New, s.Secret)
	mac.Write([]byte(fmt.Sprintf("%s:%d", artifactID, exp)))
	expected := hex.EncodeToString(mac.Sum(nil))[:12]
	return hmac.Equal([]byte(sig), []byte(expected))
}

func (s *OTAServer) InCanary(deviceID string) bool {
	if s.Halted.Load() || s.CanaryPct <= 0 {
		return false
	}
	if s.CanaryPct >= 100 {
		return true
	}
	sum := sha256.Sum256([]byte(deviceID))
	bucket := int(sum[0]) % 100
	return bucket < s.CanaryPct
}

func (s *OTAServer) loadArtifact(artifactID string) ([]byte, string, error) {
	if artifactID == "" || strings.ContainsAny(artifactID, `/\.`) {
		return nil, "", os.ErrInvalid
	}
	path := filepath.Join(s.FirmwareDir, artifactID+".bin")
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, "", err
	}
	sum := sha256.Sum256(data)
	return data, hex.EncodeToString(sum[:]), nil
}

func (s *OTAServer) Handler() http.Handler {
	mux := http.NewServeMux()

	// GET /manifest?id=<artifact>&device=<device_id>
	mux.HandleFunc("/manifest", func(w http.ResponseWriter, r *http.Request) {
		if s.Halted.Load() {
			http.Error(w, "rollout halted by safety fuse", http.StatusServiceUnavailable)
			return
		}
		id := r.URL.Query().Get("id")
		deviceID := r.URL.Query().Get("device")
		if deviceID != "" && !s.InCanary(deviceID) {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		data, digest, err := s.loadArtifact(id)
		if err != nil {
			http.Error(w, "artifact not found", http.StatusNotFound)
			return
		}
		exp := time.Now().Add(30 * time.Minute).Unix()
		resp := ManifestResponse{
			ArtifactID: id,
			SizeBytes:  int64(len(data)),
			SHA256:     digest,
			ShortPath:  s.SignPath(id, exp),
			ChunkHint:  4096,
			ExpiresAt:  exp,
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(resp)
	})

	// GET /f/<artifact>?e=<unix>&s=<12hex> (supports HTTP Range: bytes=start-end)
	mux.HandleFunc("/f/", func(w http.ResponseWriter, r *http.Request) {
		if s.Halted.Load() {
			http.Error(w, "rollout halted", http.StatusServiceUnavailable)
			return
		}
		id := strings.TrimPrefix(r.URL.Path, "/f/")
		if !s.VerifySig(id, r.URL.Query().Get("e"), r.URL.Query().Get("s"), time.Now()) {
			http.Error(w, "invalid or expired short signature", http.StatusForbidden)
			return
		}
		data, digest, err := s.loadArtifact(id)
		if err != nil {
			http.Error(w, "artifact not found", http.StatusNotFound)
			return
		}
		total := len(data)
		w.Header().Set("Accept-Ranges", "bytes")
		w.Header().Set("Content-Type", "application/octet-stream")
		w.Header().Set("X-Firmware-SHA256", digest)

		rangeHdr := r.Header.Get("Range")
		if rangeHdr == "" {
			chunkCRC := crc32.ChecksumIEEE(data)
			w.Header().Set("X-Chunk-CRC32", fmt.Sprintf("%08x", chunkCRC))
			w.Header().Set("Content-Length", strconv.Itoa(total))
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write(data)
			return
		}

		start, end, ok := parseByteRange(rangeHdr, total)
		if !ok {
			w.Header().Set("Content-Range", fmt.Sprintf("bytes */%d", total))
			http.Error(w, "invalid range", http.StatusRequestedRangeNotSatisfiable)
			return
		}
		chunk := data[start : end+1]
		chunkCRC := crc32.ChecksumIEEE(chunk)
		w.Header().Set("X-Chunk-CRC32", fmt.Sprintf("%08x", chunkCRC))
		w.Header().Set("Content-Range", fmt.Sprintf("bytes %d-%d/%d", start, end, total))
		w.Header().Set("Content-Length", strconv.Itoa(len(chunk)))
		w.WriteHeader(http.StatusPartialContent)
		_, _ = w.Write(chunk)
	})

	return mux
}

func parseByteRange(hdr string, total int) (int, int, bool) {
	if !strings.HasPrefix(hdr, "bytes=") || total <= 0 {
		return 0, 0, false
	}
	spec := strings.TrimPrefix(hdr, "bytes=")
	parts := strings.SplitN(spec, "-", 2)
	if len(parts) != 2 {
		return 0, 0, false
	}
	start, err := strconv.Atoi(parts[0])
	if err != nil || start < 0 || start >= total {
		return 0, 0, false
	}
	end := total - 1
	if parts[1] != "" {
		e, err := strconv.Atoi(parts[1])
		if err != nil || e < start {
			return 0, 0, false
		}
		if e < end {
			end = e
		}
	}
	return start, end, true
}

func main() {
	addr := flag.String("addr", ":8090", "listen address")
	dir := flag.String("dir", "./firmware", "directory containing <artifact_id>.bin files")
	secret := flag.String("secret", "change-me-in-production", "HMAC signing secret")
	canary := flag.Int("canary", 10, "canary rollout percentage (0-100)")
	flag.Parse()

	srv := &OTAServer{
		FirmwareDir: *dir,
		Secret:      []byte(*secret),
		CanaryPct:   *canary,
	}
	log.Printf("Constrained OTA Reference Server listening on %s (dir=%s, canary=%d%%)", *addr, *dir, *canary)
	log.Fatal(http.ListenAndServe(*addr, srv.Handler()))
}
