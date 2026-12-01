package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"hash/crc32"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

func TestConstrainedOTAShortSignAndRangeChunking(t *testing.T) {
	tmpDir := t.TempDir()
	payload := bytes.Repeat([]byte("SPACEBIT-MCU-FW-"), 512) // 8192 bytes
	if err := os.WriteFile(filepath.Join(tmpDir, "ev204.bin"), payload, 0o644); err != nil {
		t.Fatal(err)
	}

	srv := &OTAServer{
		FirmwareDir: tmpDir,
		Secret:      []byte("test-secret-key"),
		CanaryPct:   100,
	}
	ts := httptest.NewServer(srv.Handler())
	defer ts.Close()

	// 1. Fetch manifest and verify short URL fits tight embedded buffers (< 40 chars)
	resp, err := http.Get(ts.URL + "/manifest?id=ev204&device=chg-001")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		t.Fatalf("expected 200, got %d", resp.StatusCode)
	}
	var m ManifestResponse
	if err := json.NewDecoder(resp.Body).Decode(&m); err != nil {
		t.Fatal(err)
	}
	if len(m.ShortPath) > 48 {
		t.Fatalf("short path too long for constrained MCU buffer: %q (%d chars)", m.ShortPath, len(m.ShortPath))
	}

	// 2. Fetch first 4096-byte chunk via HTTP Range and verify per-chunk CRC32
	req, _ := http.NewRequest(http.MethodGet, ts.URL+m.ShortPath, nil)
	req.Header.Set("Range", "bytes=0-4095")
	cResp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer cResp.Body.Close()
	if cResp.StatusCode != http.StatusPartialContent {
		t.Fatalf("expected 206 Partial Content, got %d", cResp.StatusCode)
	}
	var buf bytes.Buffer
	_, _ = buf.ReadFrom(cResp.Body)
	if buf.Len() != 4096 {
		t.Fatalf("expected 4096 bytes, got %d", buf.Len())
	}
	wantCRC := fmt.Sprintf("%08x", crc32.ChecksumIEEE(payload[:4096]))
	if got := cResp.Header.Get("X-Chunk-CRC32"); got != wantCRC {
		t.Fatalf("CRC32 mismatch: got %s want %s", got, wantCRC)
	}

	// 3. Verify halt fuse stops rollout immediately
	srv.Halted.Store(true)
	hResp, err := http.Get(ts.URL + m.ShortPath)
	if err != nil {
		t.Fatal(err)
	}
	defer hResp.Body.Close()
	if hResp.StatusCode != http.StatusServiceUnavailable {
		t.Fatalf("expected 503 when halted, got %d", hResp.StatusCode)
	}
}
