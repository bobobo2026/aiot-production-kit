# AIoT Production Kit — Constrained OTA, CRC16 Framing & 18-Point Hardware-Cloud Checklist

[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/Docs-GitHub_Pages-10B981.svg)](https://bobobo2026.github.io/aiot-production-kit/)
[![Go](https://img.shields.io/badge/Go-1.21+-00ADD8.svg)](cmd/constrained-ota-server/main.go)
[![Python](https://img.shields.io/badge/Python-3.8+-3776AB.svg)](tools/crc16_frame_debugger.py)

> Open-source engineering reference tools, [live GitHub Pages documentation](https://bobobo2026.github.io/aiot-production-kit/), and the **18-Point Production Hardware, Constrained OTA & Fail-Safe AI Checklist** maintained by **Spacebit ([spacebit.cn](https://spacebit.cn/?utm_source=github&utm_medium=oss))** — an Enterprise AI & AIoT hardware-to-cloud engineering studio in Shanghai, China (independent of UK lunar robotics company `spacebit.com`).
>
> **中文说明**：本仓库由 **上海空格位科技（Spacebit，[spacebit.cn](https://spacebit.cn/?utm_source=github&utm_medium=oss)）** 开源维护，沉淀自 6 个真实量产 AIoT 项目（60GHz 雷达台灯、欧美出海 OCPP 充电桩、工业锂电 AI-BMS、轨交边缘视觉、英国无人饮品机 SaaS、24h 无人自助空间）的底层工程实践。

---

## What's Inside (`v1.1.0`)

1. **`cmd/constrained-ota-server`** *(Zero-dependency Go single-binary OTA server)* — [`Docs ↗`](https://bobobo2026.github.io/aiot-production-kit/constrained-ota/)
   - Fixes the real-world bug where standard 500-byte cloud presigned URLs overflow tiny embedded MCU buffers and fail mid-OTA.
   - Issues fixed-length short-signed paths (`<= 48 bytes`: `/f/<id>?e=<unix>&s=<12hex>`), serves `HTTP Range` (`206 Partial Content`) with `X-Chunk-CRC32` + `X-Firmware-SHA256`, and enforces `1% -> 10% -> 50% -> 100%` canary halts.
2. **`tools/crc16_frame_debugger.py`** *(Zero-dependency Python CLI & parser)* — [`Docs ↗`](https://bobobo2026.github.io/aiot-production-kit/crc16-bms-parser/)
   - Parses noisy, sticky, or fragmented serial/cellular telemetry streams mixing multiple firmware frame lengths (`142 / 154 / 164 bytes` ASCII Hex + CRC16-Modbus) without losing framing alignment.
3. **`tools/atomic_vending_guard.py`** *(Zero-dependency Python 30s QR + Fail-Closed Dispense Guard)* — [`Docs ↗`](https://bobobo2026.github.io/aiot-production-kit/atomic-vending-qr/)
   - Enforces PII-free 30-second single-use HMAC QR tokens, Stripe `event.id` idempotency, and `RESERVED -> COMMITTED / RELEASED` Fail-Closed locks to eliminate double-vending and screenshot fraud.
4. **`tools/tool_use_rbac_guard.py`** *(Zero-dependency Python RBAC Tool-Use & Fail-Safe Guard)* — [`Docs ↗`](https://bobobo2026.github.io/aiot-production-kit/grounded-tool-use-rbac/)
   - Binds LLM Tool-Use calls to caller RBAC whitelists and strict argument schemas while permanently blocking hardware Fail-Safe threshold overrides (`overwrite_ovp_threshold`, `raw_sql_mutation`, etc.).
5. **`tools/rag_vram_cost_estimator.py`** *(Zero-dependency Private RAG GPU/VRAM/TCO CLI)* — [`Web Version ↗`](https://space-bit.com/tools/rag-cost-estimator/?utm_source=github&utm_medium=oss)
   - Sizes production private RAG GPU SKUs (`4090D / L20 48GB / H20 96GB`), concurrent `4K-32K` KV-cache, HNSW RAM, `+12 GB` VLM table OCR overhead, and monthly TCO vs. CapEx while printing pre-filled browser calculator URLs.
6. **`tools/mmwave_vs_vision_bom_selector.py`** *(Zero-dependency 60GHz mmWave Radar vs PIR/Camera BOM CLI)* — [`Web Version ↗`](https://space-bit.com/tools/mmwave-vs-vision-selector/?utm_source=github&utm_medium=oss)
   - Compares `60GHz FMCW` vs `24GHz+PIR` vs `Edge AI Camera` unit BOMs across `1K / 10K / 100K+` volumes, computes radome half-wavelength wall thickness (`d = m*c/(2*f0*sqrt(er))`), and outputs scenario EVT/DVT/PVT + SRRC/FCC 15.255/CE RED gates.
7. **The 18-Point Production AIoT Checklist (EN + CN)** *(below, plus interactive online self-audit)*

---

## Quick Start

### 1. Run & Test the Constrained OTA Server (Go)
```bash
go test ./...
mkdir -p ./firmware
head -c 65536 /dev/urandom > ./firmware/ev204.bin
go run ./cmd/constrained-ota-server -dir ./firmware -secret "replace-me" -canary 100
```
Fetch a short-signed manifest and download a 4KB `Range` chunk:
```bash
curl -s "http://127.0.0.1:8090/manifest?id=ev204&device=charger-001"
```

### 2. Debug Framing, Atomic Vending & RBAC Tool-Use Safety (Python)
```bash
python3 -m unittest discover -s tools -p "test_*.py" -v
python3 tools/crc16_frame_debugger.py --demo
python3 tools/atomic_vending_guard.py --demo
python3 tools/tool_use_rbac_guard.py --demo
```

### 3. Size Private RAG VRAM/TCO & 60GHz Radar BOMs in the Terminal (Zero Dependencies)
```bash
# Private Enterprise Agent & RAG GPU / VRAM / TCO Estimator
python3 tools/rag_vram_cost_estimator.py --demo
python3 tools/rag_vram_cost_estimator.py --corpus-gb 50 --qps 3 --context 16k --model 32b --vlm-ocr

# 60GHz mmWave Radar vs PIR / Edge Camera BOM & Radome Physics Selector
python3 tools/mmwave_vs_vision_bom_selector.py --demo
python3 tools/mmwave_vs_vision_bom_selector.py --scene study_lamp --privacy zero_optical --volume 10k --depth posture_zone
```
Each CLI prints your exact sizing/BOM numbers, a pre-parameterized link to the interactive browser calculators ([RAG Cost Estimator](https://space-bit.com/tools/rag-cost-estimator/?utm_source=github&utm_medium=oss) · [60GHz BOM Selector](https://space-bit.com/tools/mmwave-vs-vision-selector/?utm_source=github&utm_medium=oss)), and direct 48h architecture diagnostic contacts.

---

## 18-Point Production Hardware, Constrained OTA & Fail-Safe AI Checklist

Interactive self-scoring edition:
- **English**: [space-bit.com/guides/hardware-ota-protocol-checklist/](https://space-bit.com/guides/hardware-ota-protocol-checklist/?utm_source=github&utm_medium=oss)
- **中文在线自检**: [spacebit.cn/guides/hardware-ota-protocol-checklist/](https://spacebit.cn/guides/hardware-ota-protocol-checklist/?utm_source=github&utm_medium=oss)

| Category | Checks Before Factory Sign-Off |
| :--- | :--- |
| **1. Connectivity & Security** | 1. MQTTs (8883) per-device TLS credentials + topic ACLs (`device/{id}/*`)<br>2. Strict 90s server keepalive eviction to eliminate half-open "ghost online" units<br>3. Exponential backoff + random jitter on device reconnects to prevent broker OOM storms |
| **2. Protocols & Framing** | 4. Ring-buffer streaming parser + CRC16 validation for sticky/fragmented cellular packets<br>5. Multi-generation firmware length table (`142 / 154 / 164B`) backward compatibility<br>6. Mandatory `cmd_id` execution receipts within 2s for deterministic user control |
| **3. Constrained OTA** | 7. Short-signed fixed-length OTA URLs matched to embedded buffer limits<br>8. Resumable `HTTP Range` chunk downloads + per-chunk CRC verification<br>9. Dual-slot A/B boot with watchdog rollback + staged canary rollout (`1% -> 10% -> 50% -> 100%`) |
| **4. Dual Control & Compliance** | 10. Monotonic `config_ver` reconciliation between offline local BLE and cloud OCPP/MQTT schedules<br>11. Alert window debouncing (e.g., 30-min filter for transient motor-inrush voltage sag)<br>12. Overseas store & privacy readiness (`Sign in with Apple`, UK/EU GDPR data minimization) |
| **5. Commercial Atomicity** | 13. Short-lived (30s) one-time hashed QR tokens with zero PII inside QR payloads<br>14. Atomic dispense state machine (`RESERVED -> COMMITTED / RELEASED`) + `Idempotency-Key` + Fail-Closed offline guard<br>15. Read-before-write `mcuid` orchestration + full command audit trail for unattended venues |
| **6. Edge & Grounded AI** | 16. Hardware `FrameBurst` sensor sync + decoupled capture/YOLOv8 inference pipelines<br>17. Read-only, schema-constrained Tool-Use against live telemetry DBs (no hallucinated root causes)<br>18. **Strict Fail-Safe Boundary**: AI advises only; hardware over-voltage/over-temp cutoffs remain hard-latched in firmware |

---

## Free Interactive Engineering Calculators (Zero-Login Web Tools)

Zero-login, client-side engineering calculators calibrated against our shipped AIoT & Enterprise AI production platforms (full static formula breakdowns & Markdown mirrors included):

- **Private Agent & RAG GPU / VRAM / TCO Estimator** (Corpus GB, peak QPS, 4K–32K KV-cache, On-Prem vs VPC vs Hybrid API, VLM OCR overhead): [EN](https://space-bit.com/tools/rag-cost-estimator/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/tools/rag-cost-estimator/?utm_source=github&utm_medium=oss)
- **60GHz mmWave Radar vs PIR / Camera Privacy & Mass-Production BOM Selector** (1K / 10K / 100K+ BOM, radome `λ/2` thickness, EVT/DVT/PVT & SRRC/FCC/CE gates): [EN](https://space-bit.com/tools/mmwave-vs-vision-selector/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/tools/mmwave-vs-vision-selector/?utm_source=github&utm_medium=oss)
- **All Free Engineering Tools Hub**: [EN](https://space-bit.com/tools/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/tools/?utm_source=github&utm_medium=oss)

---

## Engineering Knowledge Base — Batch-1 Architecture & Troubleshooting Index (10/10)

Production-grounded bilingual engineering breakdowns (with static HTML benchmark tables, deterministic formulas, and synced `index.md` mirrors):

| Track | Topic & Key Engineering Takeaways | English Guide | 中文指南 |
| :--- | :--- | :--- | :--- |
| **RAG / Agent** | **Private RAG Cost, GPU Sizing & Delivery Boundaries** (`4090D / L20 48GB / H20 96GB`, 36m TCO, POC→MVP) | [EN ↗](https://space-bit.com/guides/private-rag-agent-gpu-sizing-cost-delivery-timeline/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/private-rag-agent-gpu-sizing-cost-delivery-timeline/?utm_source=github&utm_medium=oss) |
| **RAG / Agent** | **Pre-Retrieval RBAC & Vector ACL Filtering** (Fixing 41% post-filter empty recalls via Postgres RLS + Qdrant Bitmasks) | [EN ↗](https://space-bit.com/guides/rag-pre-retrieval-rbac-acl-filtering/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/rag-pre-retrieval-rbac-acl-filtering/?utm_source=github&utm_medium=oss) |
| **RAG / Agent** | **vLLM PagedAttention 32K KV-Cache OOM Tuning** (`gpu_memory_utilization=0.90`, FP8 KV, L20 vs H20 concurrency) | [EN ↗](https://space-bit.com/guides/vllm-pagedattention-kv-cache-oom-tuning/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/vllm-pagedattention-kv-cache-oom-tuning/?utm_source=github&utm_medium=oss) |
| **RAG / Agent** | **ERP Read-Only SQL Sandbox & AST Whitelist** (`sqlglot` AST checks, write-CTE defense, `LIMIT 200` + HITL) | [EN ↗](https://space-bit.com/guides/erp-agent-readonly-sql-sandbox-guard/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/erp-agent-readonly-sql-sandbox-guard/?utm_source=github&utm_medium=oss) |
| **60GHz AIoT** | **60GHz Radar ODM Cost: EVT to MP BOM, MOQ & RF Certs** (`1K–100K+` BOM, SRRC/FCC 15.255/CE RED) | [EN ↗](https://space-bit.com/guides/60ghz-mmwave-radar-odm-evt-pvt-bom-moq-certification-cost/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/60ghz-mmwave-radar-odm-evt-pvt-bom-moq-certification-cost/?utm_source=github&utm_medium=oss) |
| **60GHz AIoT** | **60GHz Radome Material, `λ/2` Wall Thickness & Paint Loss** (`d = m·c/(2·f0·√εr)`, avoiding 8–15 dB carbon-black loss) | [EN ↗](https://space-bit.com/guides/60ghz-radome-pc-abs-thickness-paint-loss/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/60ghz-radome-pc-abs-thickness-paint-loss/?utm_source=github&utm_medium=oss) |
| **60GHz AIoT** | **60GHz Radar Fan, Curtain & Steam False-Trigger Filtering** (MTI Static Clutter Map + 6-state hysteresis `<0.5%` false alarms) | [EN ↗](https://space-bit.com/guides/60ghz-radar-fan-curtain-steam-clutter-filter/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/60ghz-radar-fan-curtain-steam-clutter-filter/?utm_source=github&utm_medium=oss) |
| **SEO / GEO** | **B2B Bilingual AI SEO & GEO 18-Deliverable Checklist & ROI** (Zero-retainer compiler, CF AI Search & 7d telemetry) | [EN ↗](https://space-bit.com/guides/b2b-bilingual-ai-seo-geo-deliverables-checklist-roi-benchmark/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/b2b-bilingual-ai-seo-geo-deliverables-checklist-roi-benchmark/?utm_source=github&utm_medium=oss) |
| **SEO / GEO** | **Dual-Domain SEO Split (`.cn` vs `.com`), Hreflang & 1-Hop 301s** (`email_off`, root-absolute URLs, cookieless beacons) | [EN ↗](https://space-bit.com/guides/dual-domain-cn-global-hreflang-301-split/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/dual-domain-cn-global-hreflang-301-split/?utm_source=github&utm_medium=oss) |
| **SEO / GEO** | **`llms.txt`, 1:1 `index.md` Mirrors & Edge Markdown Telemetry** (65%–78% token savings + `PIT-045` `no-store` header guard) | [EN ↗](https://space-bit.com/guides/llms-txt-index-md-ai-crawler-telemetry/?utm_source=github&utm_medium=oss) | [中文 ↗](https://spacebit.cn/guides/llms-txt-index-md-ai-crawler-telemetry/?utm_source=github&utm_medium=oss) |

---

## Reference Production Architectures (Spacebit)

Deep-dive case architectures and bilingual specs (also available as clean Markdown mirrors & [`llms.txt`](https://spacebit.cn/llms.txt)):

- **60GHz mmWave Radar Smart Study Lamp** (Camera-free 6-state focus engine + MQTTs): [EN](https://space-bit.com/solutions/radar-smart-lamp/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/solutions/radar-smart-lamp/?utm_source=github&utm_medium=oss)
- **Global EV Charger Stack** (OCPP 1.6 + BLE dual control + Constrained OTA + Single-binary Go): [EN](https://space-bit.com/solutions/ocpp-ev-charger/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/solutions/ocpp-ev-charger/?utm_source=github&utm_medium=oss)
- **Industrial 8–24S Lithium AI-BMS Cloud** (Hex/CRC16 + Live-DB AI Diagnostics + Hardware Fail-Safe): [EN](https://space-bit.com/solutions/industrial-ai-bms/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/solutions/industrial-ai-bms/?utm_source=github&utm_medium=oss)
- **Rail & Industrial Edge AI Vision** (Jetson Orin NX + YOLOv8 + 10fps Line-Scan + RS485 + 400Hz IMU): [EN](https://space-bit.com/solutions/edge-ai-vision-inspection/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/solutions/edge-ai-vision-inspection/?utm_source=github&utm_medium=oss)
- **UK Smart Drink Vending SaaS** (30s Hashed QR + Stripe + Atomic Zero-Double-Vend): [EN](https://space-bit.com/solutions/smart-vending-saas/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/solutions/smart-vending-saas/?utm_source=github&utm_medium=oss)
- **24/7 Unmanned Venue IoT Orchestration** (Locks, 4-Ch Breakers, HVAC & TTS Voice): [EN](https://space-bit.com/solutions/unmanned-space-iot/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/solutions/unmanned-space-iot/?utm_source=github&utm_medium=oss)
- **Grounded Enterprise AI Engineering Guide**: [EN](https://space-bit.com/guides/grounded-enterprise-ai/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/guides/grounded-enterprise-ai/?utm_source=github&utm_medium=oss)
- **Vertical AI Search Agent Architecture (Go Matcher + Vector + SQL Truth + Shadow Eval)**: [EN](https://space-bit.com/guides/vertical-ai-search-agent-architecture/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/guides/vertical-ai-search-agent-architecture/?utm_source=github&utm_medium=oss)
- **Multimodal VLM Table OCR & Distributable Agent Skills**: [EN](https://space-bit.com/guides/multimodal-vlm-table-ocr-workflow/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/guides/multimodal-vlm-table-ocr-workflow/?utm_source=github&utm_medium=oss)
- **2026 POC vs MVP Scope & 100% Source IP Ownership Guide**: [EN](https://space-bit.com/guides/aiot-ai-poc-mvp-cost-timeline-guide/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/guides/aiot-ai-poc-mvp-cost-timeline-guide/?utm_source=github&utm_medium=oss)
- **2026 Private Enterprise Agent & RAG Cost, GPU Sizing & Delivery Boundaries**: [EN](https://space-bit.com/guides/private-rag-agent-gpu-sizing-cost-delivery-timeline/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/guides/private-rag-agent-gpu-sizing-cost-delivery-timeline/?utm_source=github&utm_medium=oss)
- **60GHz mmWave Radar ODM Cost: EVT to MP BOM, MOQ & RF Certification**: [EN](https://space-bit.com/guides/60ghz-mmwave-radar-odm-evt-pvt-bom-moq-certification-cost/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/guides/60ghz-mmwave-radar-odm-evt-pvt-bom-moq-certification-cost/?utm_source=github&utm_medium=oss)
- **B2B Bilingual AI SEO & GEO Deliverables Checklist & ROI Benchmark**: [EN](https://space-bit.com/guides/b2b-bilingual-ai-seo-geo-deliverables-checklist-roi-benchmark/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/guides/b2b-bilingual-ai-seo-geo-deliverables-checklist-roi-benchmark/?utm_source=github&utm_medium=oss)
- **UK / EU / US / AU Global Hardware & SaaS Compliance Launch Guide**: [EN](https://space-bit.com/guides/global-hardware-saas-compliance-launch/?utm_source=github&utm_medium=oss) · [中文](https://spacebit.cn/guides/global-hardware-saas-compliance-launch/?utm_source=github&utm_medium=oss)

### Companion Public Gist Blueprints
- [OCPP 1.6J + Garage BLE & Short-Signed HTTP Range OTA Blueprint](https://gist.github.com/bobobo2026/1181ee5ea27c43b636dbc7c84e245922)
- [GigE Vision (MTU 9000) + RS485 + 400Hz IMU + Jetson YOLOv8 Sync Spec](https://gist.github.com/bobobo2026/4bbba82cd03f8235b496948890175f99)
- [Zero-Hallucination Go+Vector+SQL AI Search, RBAC Tool-Use & VLM OCR](https://gist.github.com/bobobo2026/e05263482eea2131f653cc8be77ec2cd)
- [Sizing Private Enterprise RAG GPUs Beyond Weights: KV-Cache Math, Pre-Retrieval RBAC & 36-Month TCO](https://gist.github.com/bobobo2026/1762c5b10ced98a2d538110ece9b6cb1)
- [60GHz mmWave Radar vs. PIR & Edge Vision: Half-Wave Radome Physics, 1K-100K BOM & EVT-to-PVT Gates](https://gist.github.com/bobobo2026/18d15839640d2e7c9402c73f8b0b5690)

---

## About Spacebit

[Spacebit (上海空格位科技有限公司)](https://space-bit.com/?utm_source=github&utm_medium=oss) helps hardware and enterprise teams ship embedded-to-cloud AIoT platforms and auditable, grounded AI systems — starting with a **2–3 week Lean Hardware POC** and scaling to full commercial MVPs with **100% source code & cloud account handover**.
