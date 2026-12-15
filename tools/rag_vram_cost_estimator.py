#!/usr/bin/env python3
"""Private Enterprise Agent & RAG GPU, VRAM, Vector RAM & TCO CLI Estimator.

Zero-dependency stdlib-only Python 3.8+ calculator calibrated against shipped
Private Enterprise RAG & ERP Tool-Use deployments by Spacebit (https://space-bit.com).

Interactive Browser Version (Zero Login):
  https://space-bit.com/tools/rag-cost-estimator/
  https://spacebit.cn/tools/rag-cost-estimator/
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import math
from typing import Dict, List, Tuple
from urllib.parse import urlencode


WEIGHTS_GB: Dict[str, float] = {
    "7b": 16.0,
    "14b": 13.0,
    "32b": 21.0,
    "70b": 44.0,
    "api": 0.0,
}

MODEL_LABELS: Dict[str, str] = {
    "7b": "7B/8B FP16",
    "14b": "14B AWQ-INT4",
    "32b": "32B AWQ-INT4",
    "70b": "70B/72B INT4/FP8",
    "api": "Zero-Retention Enterprise API",
}

KV_PER_4K_GB: Dict[str, float] = {
    "7b": 0.55,
    "14b": 0.75,
    "32b": 1.15,
    "70b": 1.85,
    "api": 0.0,
}

CONTEXT_ALIASES: Dict[str, int] = {
    "4k": 4096,
    "4096": 4096,
    "8k": 8192,
    "8192": 8192,
    "16k": 16384,
    "16384": 16384,
    "32k": 32768,
    "32768": 32768,
}


@dataclass(frozen=True)
class RagSizingResult:
    corpus_gb: float
    qps: float
    ctx: int
    deploy: str
    model: str
    vlm_ocr: bool
    weights_gb: float
    kv_cache_gb: float
    retrieval_gb: float
    vlm_worker_gb: float
    total_vram_gb: int
    chunks_millions: float
    vector_ram_gb: int
    vector_nvme_gb: int
    recommended_gpu: str
    monthly_usd: Tuple[int, int]
    monthly_cny: Tuple[int, int]
    capex_usd: Tuple[int, int]
    capex_cny: Tuple[int, int]
    p95_ttft: str
    alerts: List[str]
    interactive_url_en: str
    interactive_url_cn: str


def _parse_context(raw: str) -> int:
    key = str(raw).strip().lower()
    if key in CONTEXT_ALIASES:
        return CONTEXT_ALIASES[key]
    raise argparse.ArgumentTypeError("context must be one of 4k/4096, 8k/8192, 16k/16384, 32k/32768")


def estimate_rag_sizing(
    corpus_gb: float = 20.0,
    qps: float = 3.0,
    ctx: int = 16384,
    deploy: str = "on_prem",
    model: str = "32b",
    vlm_ocr: bool = False,
) -> RagSizingResult:
    """Compute production GPU VRAM, HNSW memory, monthly TCO, CapEx & guardrails."""
    c_gb = max(1.0, min(2000.0, float(corpus_gb)))
    qps_val = max(0.5, min(100.0, float(qps)))
    eff_model = model.lower()
    if eff_model not in WEIGHTS_GB:
        raise ValueError(f"Unsupported model tier: {model}")
    if deploy not in ("on_prem", "vpc_cloud", "hybrid"):
        raise ValueError(f"Unsupported deploy topology: {deploy}")

    w_gb = WEIGHTS_GB[eff_model]
    inflight = qps_val * 1.4
    kv_gb = 0.0 if eff_model == "api" else round(inflight * (ctx / 4096.0) * KV_PER_4K_GB[eff_model], 1)
    ret_gb = 4.5
    vlm_gb = 12.0 if vlm_ocr else 0.0
    total_vram = math.ceil((w_gb + kv_gb + ret_gb + vlm_gb) * 1.2)

    if eff_model == "api":
        gpu_spec = (
            "1x L4/L20 24-48GB (Local BGE-M3 + VLM) + API"
            if vlm_ocr
            else "1x L4/T4 16-24GB (Local BGE-M3/Rerank) + API"
        )
        tok_mo_cny = round(qps_val * (ctx / 4096.0) * 650) + (2800 if vlm_ocr else 1800)
        cloud_lo = round(tok_mo_cny * 0.85)
        cloud_hi = round(tok_mo_cny * 1.45)
        cap_lo = 35000 if vlm_ocr else 18000
        cap_hi = 65000 if vlm_ocr else 32000
        ttft = "1.1-1.8s" if ctx >= 32768 else "0.7-1.2s"
    elif total_vram <= 24:
        gpu_spec = "1x RTX 4090D 24GB or 1x L20 48GB (ECC)"
        cloud_lo, cloud_hi, cap_lo, cap_hi, ttft = 5200, 8500, 45000, 68000, "0.6-0.9s"
    elif total_vram <= 48:
        gpu_spec = "1x NVIDIA L20 48GB (ECC)"
        cloud_lo, cloud_hi, cap_lo, cap_hi, ttft = 8500, 14000, 78000, 115000, "0.7-1.1s"
    elif total_vram <= 96:
        gpu_spec = "1x H20 96GB or 2x L20 48GB (96GB ECC)"
        cloud_lo, cloud_hi, cap_lo, cap_hi, ttft = 17000, 28000, 155000, 230000, "0.8-1.2s"
    elif total_vram <= 192:
        gpu_spec = "2x H20 96GB or 4x L20 48GB (192GB ECC)"
        cloud_lo, cloud_hi, cap_lo, cap_hi, ttft = 32000, 48000, 290000, 410000, "0.9-1.4s"
    elif total_vram <= 384:
        gpu_spec = "4x H20 96GB / A100 80GB Tensor-Parallel"
        cloud_lo, cloud_hi, cap_lo, cap_hi, ttft = 56000, 84000, 520000, 740000, "1.0-1.5s"
    else:
        gpu_spec = "8x H20 96GB HA Cluster (2x4 Replicas)"
        cloud_lo, cloud_hi, cap_lo, cap_hi, ttft = 115000, 185000, 1080000, 1580000, "1.1-1.6s"

    if deploy == "on_prem" and eff_model != "api":
        cloud_lo = round(cap_lo * 0.018) + 1500
        cloud_hi = round(cap_hi * 0.022) + 2800

    chunks_m = round(c_gb * 0.35, 2)
    vec_ram = max(8, math.ceil(c_gb * 0.35 * 1.45 + 4))
    vec_ssd = max(20, math.ceil(c_gb * 2.6 + 10))

    usd_mo = (max(450, round(cloud_lo / 7.1)), max(750, round(cloud_hi / 7.1)))
    usd_cap = (max(2500, round(cap_lo / 7.1)), max(4500, round(cap_hi / 7.1))) if deploy == "on_prem" else (0, 0)
    cny_cap = (cap_lo, cap_hi) if deploy == "on_prem" else (0, 0)

    alerts: List[str] = []
    if deploy == "on_prem" and eff_model == "api":
        alerts.append("Conflict Alert: On-Premises air-gap mode cannot call external LLM APIs. Pick 14B/32B weights or Hybrid.")
    if ctx >= 32768 and qps_val >= 10:
        alerts.append("KV-Cache Alert: 32K context at >=10 QPS consumes massive KV-cache; enable prefix caching & SQL routing.")
    if vlm_ocr:
        alerts.append("VLM Table Guardrail: Budget +12GB worker VRAM & enforce deterministic math checksums (sum == subtotal).")
    if not alerts:
        alerts.append("Healthy Sizing: Enforce pre-retrieval RBAC ACL bitmasks, read-only SQL Tool-Use & 100-item Golden CI evals.")

    # Map nearest supported interactive web presets cleanly
    nearest_qps = min((1, 3, 10, 25), key=lambda x: abs(x - qps_val))
    nearest_ctx = 4096 if ctx <= 8192 else (32768 if ctx >= 32768 else 16384)
    qs = urlencode({
        "corpus": int(round(c_gb)),
        "qps": nearest_qps,
        "ctx": nearest_ctx,
        "deploy": deploy,
        "model": eff_model,
        "ocr": "vlm_ocr" if vlm_ocr else "standard",
        "utm_source": "github_cli",
        "utm_medium": "oss",
    })
    return RagSizingResult(
        corpus_gb=c_gb,
        qps=qps_val,
        ctx=ctx,
        deploy=deploy,
        model=eff_model,
        vlm_ocr=vlm_ocr,
        weights_gb=w_gb,
        kv_cache_gb=kv_gb,
        retrieval_gb=ret_gb,
        vlm_worker_gb=vlm_gb,
        total_vram_gb=total_vram,
        chunks_millions=chunks_m,
        vector_ram_gb=vec_ram,
        vector_nvme_gb=vec_ssd,
        recommended_gpu=gpu_spec,
        monthly_usd=usd_mo,
        monthly_cny=(cloud_lo, cloud_hi),
        capex_usd=usd_cap,
        capex_cny=cny_cap,
        p95_ttft=ttft,
        alerts=alerts,
        interactive_url_en=f"https://space-bit.com/tools/rag-cost-estimator/?{qs}",
        interactive_url_cn=f"https://spacebit.cn/tools/rag-cost-estimator/?{qs}",
    )


def format_report(res: RagSizingResult) -> str:
    capex_line = (
        f"${res.capex_usd[0]:,} - ${res.capex_usd[1]:,} (RMB {res.capex_cny[0]:,} - {res.capex_cny[1]:,}) | 4-8 wk MVP"
        if res.deploy == "on_prem"
        else "$0 CapEx (Cloud VPC / Hybrid) | 2-3 wk POC / 4-8 wk MVP"
    )
    mo_label = "Power+Ops" if (res.deploy == "on_prem" and res.model != "api") else "Compute/API"
    lines = [
        "=== Spacebit Private Enterprise Agent & RAG Sizing Estimator ===",
        f"Workload   : {res.corpus_gb:.0f} GB (~{res.chunks_millions:.2f}M chunks) | {res.qps:g} QPS | {res.ctx // 1024}K ctx | {res.deploy} | {MODEL_LABELS[res.model]} | VLM OCR={res.vlm_ocr}",
        f"GPU Target : {res.recommended_gpu}",
        f"VRAM Budget: {res.total_vram_gb} GB  [Weights {res.weights_gb:g} GB + KV-Cache {res.kv_cache_gb:g} GB + Emb/Rerank {res.retrieval_gb:g} GB + VLM {res.vlm_worker_gb:g} GB] x 1.20",
        f"Vector DB  : {res.vector_ram_gb} GB HNSW RAM | {res.vector_nvme_gb} GB NVMe SSD",
        f"Monthly TCO: ${res.monthly_usd[0]:,} - ${res.monthly_usd[1]:,}/mo (RMB {res.monthly_cny[0]:,} - {res.monthly_cny[1]:,}/mo · {mo_label})",
        f"CapEx / SLA: {capex_line} | Est. P95 TTFT: {res.p95_ttft}",
        "Guardrails :",
        *[f"  - {a}" for a in res.alerts],
        "",
        "Interactive Browser Calculator (Pre-filled with your exact parameters):",
        f"  EN : {res.interactive_url_en}",
        f"  CN : {res.interactive_url_cn}",
        "  2026 Pricing & GPU Breakdown Guide: https://space-bit.com/guides/private-rag-agent-gpu-sizing-cost-delivery-timeline/",
        "Free 48h Architecture Diagnostic (2-3 Wk Live-Doc POC, 100% Source IP):",
        "  Email: zhangze1029@gmail.com | WeChat: zzx_ing | Online Brief: https://space-bit.com/tools/rag-cost-estimator/#sb-contact",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Estimate private Enterprise RAG GPU VRAM, vector RAM & monthly TCO (zero dependencies)."
    )
    parser.add_argument("--corpus-gb", type=float, default=20.0, help="Enterprise document corpus in GB (default: 20)")
    parser.add_argument("--qps", type=float, default=3.0, help="Peak concurrent QPS (default: 3)")
    parser.add_argument("--context", type=_parse_context, default=16384, help="Context window: 4k/8k/16k/32k (default: 16k)")
    parser.add_argument("--deploy", choices=("on_prem", "vpc_cloud", "hybrid"), default="on_prem", help="Deployment topology")
    parser.add_argument("--model", choices=("7b", "14b", "32b", "70b", "api"), default="32b", help="Model parameter tier")
    parser.add_argument("--vlm-ocr", action="store_true", help="Include +12GB VLM table/stamp OCR ingestion worker")
    parser.add_argument("--demo", action="store_true", help="Print a multi-tier production sizing comparison")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args()

    if args.demo:
        presets = [
            ("Dept Pilot (5GB / 1 QPS / 14B)", dict(corpus_gb=5, qps=1, ctx=8192, deploy="on_prem", model="14b", vlm_ocr=False)),
            ("Mid-Size + VLM OCR (50GB / 3 QPS / 32B)", dict(corpus_gb=50, qps=3, ctx=16384, deploy="on_prem", model="32b", vlm_ocr=True)),
            ("Group 5k+ Staff (100GB / 10 QPS / 32K)", dict(corpus_gb=100, qps=10, ctx=32768, deploy="vpc_cloud", model="32b", vlm_ocr=True)),
        ]
        if args.json:
            print(json.dumps([asdict(estimate_rag_sizing(**kw)) for _, kw in presets], indent=2))
            return 0
        for label, kw in presets:
            print(f"\n--- {label} ---")
            print(format_report(estimate_rag_sizing(**kw)))
        return 0

    res = estimate_rag_sizing(
        corpus_gb=args.corpus_gb,
        qps=args.qps,
        ctx=args.context,
        deploy=args.deploy,
        model=args.model,
        vlm_ocr=args.vlm_ocr,
    )
    if args.json:
        print(json.dumps(asdict(res), indent=2))
    else:
        print(format_report(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
