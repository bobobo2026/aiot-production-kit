#!/usr/bin/env python3
"""60GHz mmWave Radar vs PIR / Edge Camera Privacy Sensing & Mass-Production BOM CLI Selector.

Zero-dependency stdlib-only Python 3.8+ selector calibrated against shipped
60GHz privacy sensing & global AIoT hardware platforms by Spacebit (https://space-bit.com).

Interactive Browser Version (Zero Login):
  https://space-bit.com/tools/mmwave-vs-vision-selector/
  https://spacebit.cn/tools/mmwave-vs-vision-selector/
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import math
from typing import Dict, Tuple
from urllib.parse import urlencode


C_LIGHT = 3.0e8
F0_60GHZ = 60.0e9

BOM_TIERS: Dict[str, Dict[str, Tuple[int, int, float, float]]] = {
    "1k": {"r60": (38, 88, 5.5, 12.5), "r24": (17, 32, 2.4, 4.5), "cam": (98, 185, 14.0, 26.0)},
    "10k": {"r60": (22, 55, 3.2, 7.8), "r24": (11, 21, 1.6, 3.0), "cam": (65, 130, 9.5, 18.5)},
    "100k": {"r60": (14, 36, 1.9, 5.2), "r24": (8, 15, 1.1, 2.1), "cam": (48, 95, 7.0, 13.5)},
}

SCENARIO_GATES: Dict[str, Dict[str, str]] = {
    "study_lamp": {
        "evt": "PC/ABS top-bezel radome 1.2-2.0mm (er~2.8), >=3mm air gap, zero metallic trim in +/-45 deg FOV.",
        "dvt": "Tune 6-state hysteresis (focus/slouch/stretch/leave), UART CRC16 framing & <=48B short-signed Range OTA.",
        "pvt": "EOL corner-reflector SNR check + SRRC / FCC 15.255 / CE RED EN 305 550 (zero-camera GDPR notice).",
    },
    "eldercare_fall": {
        "evt": "Wall-mount 1.4-2.2m tilt bracket; keep DC-DC/LDO ripple <15mVpp so PSU harmonics avoid 0.2-2Hz bin.",
        "dvt": "Multi-person fall Z-drop threshold + 30s confirmation debounce + 90s MQTTs heartbeat eviction.",
        "pvt": "Bedroom zero-camera GDPR/HIPAA privacy compliance + FCC 15.255 / CE RED + local acoustic fail-safe.",
    },
    "hotel_hvac": {
        "evt": "Ceiling flush-mount matte white ABS radome (no carbon-black pigment), isolated from AC metal ducts.",
        "dvt": "Filter curtain & HVAC louver clutter; sync static occupancy -> RS485/Zigbee HVAC controller.",
        "pvt": "Guestroom zero-camera compliance + SRRC / CE RED + remote DSP parameter OTA without room entry.",
    },
    "smart_bath": {
        "evt": "IPX5/IP67 conformal seal without trapping standing water film over antenna; 1.5mm hydrophobic PC radome.",
        "dvt": "Shower droplet & steam clutter rejection filter; Fail-Safe thermal latch on heater/exhaust relays.",
        "pvt": "Mandatory zero-camera bathroom compliance + thermal-shock DVT/PVT + CE RED / SRRC RF test.",
    },
    "office_space": {
        "evt": "Desk/ceiling 60GHz array with +/-60 deg azimuth coverage; verify glass/drywall bleed attenuation.",
        "dvt": "30s hold-off debounce + MQTTs per-device TLS ACLs + read-only SQL room-booking sync.",
        "pvt": "Workplace GDPR anonymous occupancy telemetry + CE RED / FCC 15.255 + PoE/Type-C factory burn-in.",
    },
}


@dataclass(frozen=True)
class RadarSelectionResult:
    scene: str
    privacy: str
    volume: str
    depth: str
    recommended_arch: str
    recommended_bom_usd: str
    recommended_bom_cny: str
    bom_60ghz_usd: str
    bom_24ghz_pir_usd: str
    bom_edge_cam_usd: str
    cloud_opex: str
    cert_path: str
    rationale: str
    radome_er: float
    radome_half_wave_m1_mm: float
    radome_half_wave_m2_mm: float
    range_resolution_cm: float
    evt_gate: str
    dvt_gate: str
    pvt_gate: str
    interactive_url_en: str
    interactive_url_cn: str


def _fmt_usd(rng: Tuple[int, int, float, float]) -> str:
    return f"${rng[2]:.2f}-${rng[3]:.2f}"


def _fmt_cny(rng: Tuple[int, int, float, float]) -> str:
    return f"RMB {rng[0]}-{rng[1]}"


def select_mmwave_architecture(
    scene: str = "study_lamp",
    privacy: str = "zero_optical",
    volume: str = "10k",
    depth: str = "posture_zone",
    radome_er: float = 2.8,
    sweep_ghz: float = 5.0,
) -> RadarSelectionResult:
    """Arbitrate sensor architecture, unit BOM brackets, radome physics & EVT-PVT gates."""
    if scene not in SCENARIO_GATES:
        raise ValueError(f"Unsupported scene: {scene}")
    if privacy not in ("zero_optical", "edge_no_upload", "standard"):
        raise ValueError(f"Unsupported privacy tier: {privacy}")
    if volume not in BOM_TIERS:
        raise ValueError(f"Unsupported volume tier: {volume}")
    if depth not in ("presence_motion", "posture_zone", "vital_signs"):
        raise ValueError(f"Unsupported depth tier: {depth}")

    b = BOM_TIERS[volume]
    sc = SCENARIO_GATES[scene]
    need60 = (depth in ("vital_signs", "posture_zone")) or (scene in ("study_lamp", "eldercare_fall", "smart_bath"))
    camera_allowed = (privacy == "standard") and (scene == "office_space") and (depth in ("presence_motion", "posture_zone"))

    if privacy != "zero_optical" and camera_allowed:
        arch = "60GHz Privacy Radar OR Local Edge AI NPU Camera"
        bom_usd = f"{_fmt_usd(b['r60'])} (Radar) / {_fmt_usd(b['cam'])} (Edge Cam)"
        bom_cny = f"{_fmt_cny(b['r60'])} (Radar) / {_fmt_cny(b['cam'])} (Edge Cam)"
        opex = "$0 (Radar) vs $0.30-$1.80/dev/mo (Edge Cam TURN/clips)"
        cert = "FCC 15.255 / CE RED (Radar) or Local-Only Privacy Notice + IEC/UL (Cam)"
        rationale = "In open commercial spaces, choose Edge Cam only if optical OCR/object classification is mandatory."
    elif privacy == "zero_optical" or need60:
        if depth == "vital_signs":
            arch = "60GHz 2T4R / High-SNR FMCW Radar + MCU"
            rationale = "60GHz 4-7 GHz sweep tracks 0.2mm chest micro-motion with zero optical pixels; PIR misses static sleepers."
        elif depth == "posture_zone":
            arch = "60GHz 1T3R/2T4R Radar + Deterministic 6-State MCU"
            rationale = "60GHz resolves 2.1-3.7cm range bins behind PC/ABS shells with zero GDPR/parent camera rejection."
        else:
            arch = "60GHz 1T1R Low-Power Presence Radar (or 24GHz+PIR cost-down)"
            rationale = "Static presence in hotels, desks, or steamy baths breaks PIR; 60GHz catches micro-breathing at $0 video OpEx."
        bom_usd = _fmt_usd(b["r60"])
        bom_cny = _fmt_cny(b["r60"])
        opex = "$0 / dev / mo (MQTTs <64B state frames)"
        cert = "SRRC (59-64GHz) | FCC Part 15.255 | CE RED EN 305 550 | GDPR Zero-PII"
    else:
        arch = "60GHz 1T1R Presence Radar + MCU State Engine"
        bom_usd = _fmt_usd(b["r60"])
        bom_cny = _fmt_cny(b["r60"])
        opex = "$0 / dev / mo (MQTTs <64B state frames)"
        cert = "SRRC | FCC Part 15.255 | CE RED EN 305 550"
        rationale = "60GHz eliminates airflow/sunlight/steam false triggers at far lower unit BOM than Edge AI cameras."

    er = max(1.0, float(radome_er))
    bw_hz = max(0.25, float(sweep_ghz)) * 1.0e9
    d_m1_mm = round((1 * C_LIGHT / (2 * F0_60GHZ * math.sqrt(er))) * 1000.0, 2)
    d_m2_mm = round(d_m1_mm * 2.0, 2)
    range_res_cm = round((C_LIGHT / (2 * bw_hz)) * 100.0, 2)

    qs = urlencode({
        "scene": scene,
        "privacy": privacy,
        "volume": volume,
        "depth": depth,
        "utm_source": "github_cli",
        "utm_medium": "oss",
    })
    return RadarSelectionResult(
        scene=scene,
        privacy=privacy,
        volume=volume,
        depth=depth,
        recommended_arch=arch,
        recommended_bom_usd=bom_usd,
        recommended_bom_cny=bom_cny,
        bom_60ghz_usd=_fmt_usd(b["r60"]),
        bom_24ghz_pir_usd=_fmt_usd(b["r24"]),
        bom_edge_cam_usd=_fmt_usd(b["cam"]),
        cloud_opex=opex,
        cert_path=cert,
        rationale=rationale,
        radome_er=er,
        radome_half_wave_m1_mm=d_m1_mm,
        radome_half_wave_m2_mm=d_m2_mm,
        range_resolution_cm=range_res_cm,
        evt_gate=sc["evt"],
        dvt_gate=sc["dvt"],
        pvt_gate=sc["pvt"],
        interactive_url_en=f"https://space-bit.com/tools/mmwave-vs-vision-selector/?{qs}",
        interactive_url_cn=f"https://spacebit.cn/tools/mmwave-vs-vision-selector/?{qs}",
    )


def format_report(res: RadarSelectionResult) -> str:
    lines = [
        "=== Spacebit 60GHz mmWave Radar vs PIR / Camera BOM Selector ===",
        f"Profile    : scene={res.scene} | privacy={res.privacy} | volume={res.volume} | depth={res.depth}",
        f"Recommended: {res.recommended_arch}",
        f"Unit BOM   : {res.recommended_bom_usd} ({res.recommended_bom_cny}) @ {res.volume} tier",
        f"3-Way BOM  : 60GHz+MCU {res.bom_60ghz_usd} | 24GHz+PIR {res.bom_24ghz_pir_usd} | Edge AI Cam {res.bom_edge_cam_usd}",
        f"Cloud OpEx : {res.cloud_opex}",
        f"RF & GDPR  : {res.cert_path}",
        f"Radome Math: er={res.radome_er:.2f} -> half-wave m=1: {res.radome_half_wave_m1_mm} mm (m=2: {res.radome_half_wave_m2_mm} mm) | dR={res.range_resolution_cm} cm",
        f"Rationale  : {res.rationale}",
        "EVT/DVT/PVT:",
        f"  EVT : {res.evt_gate}",
        f"  DVT : {res.dvt_gate}",
        f"  PVT : {res.pvt_gate}",
        "",
        "Interactive Browser Selector (Pre-filled with your exact parameters):",
        f"  EN : {res.interactive_url_en}",
        f"  CN : {res.interactive_url_cn}",
        "  60GHz ODM BOM, MOQ & Cert Cost Guide: https://space-bit.com/guides/60ghz-mmwave-radar-odm-evt-pvt-bom-moq-certification-cost/",
        "Free 48h Hardware-to-Cloud Architecture Diagnostic (2-3 Wk Lean POC, 100% Source IP):",
        "  Email: zhangze1029@gmail.com | WeChat: zzx_ing | Online Brief: https://space-bit.com/tools/mmwave-vs-vision-selector/#sb-contact",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare 60GHz mmWave radar vs 24GHz/PIR vs Edge Camera BOM & EVT/DVT/PVT gates (zero dependencies)."
    )
    parser.add_argument("--scene", choices=tuple(SCENARIO_GATES.keys()), default="study_lamp", help="Target product scenario")
    parser.add_argument("--privacy", choices=("zero_optical", "edge_no_upload", "standard"), default="zero_optical", help="Privacy & GDPR tier")
    parser.add_argument("--volume", choices=("1k", "10k", "100k"), default="10k", help="Annual shipment volume")
    parser.add_argument("--depth", choices=("presence_motion", "posture_zone", "vital_signs"), default="posture_zone", help="Sensing precision")
    parser.add_argument("--radome-er", type=float, default=2.8, help="Radome dielectric constant er (PC/ABS ~2.8)")
    parser.add_argument("--sweep-ghz", type=float, default=5.0, help="FMCW sweep bandwidth in GHz (default: 5.0)")
    parser.add_argument("--demo", action="store_true", help="Print sample selections across 1K/10K/100K+ scenarios")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args()

    if args.demo:
        presets = [
            ("Smart Study Lamp (10K MP, Posture)", dict(scene="study_lamp", privacy="zero_optical", volume="10k", depth="posture_zone")),
            ("Eldercare Vitals (1K Pilot, Breathing)", dict(scene="eldercare_fall", privacy="zero_optical", volume="1k", depth="vital_signs")),
            ("Hotel Room HVAC (100K+ MP, Presence)", dict(scene="hotel_hvac", privacy="zero_optical", volume="100k", depth="presence_motion")),
        ]
        if args.json:
            print(json.dumps([asdict(select_mmwave_architecture(**kw)) for _, kw in presets], indent=2))
            return 0
        for label, kw in presets:
            print(f"\n--- {label} ---")
            print(format_report(select_mmwave_architecture(**kw)))
        return 0

    res = select_mmwave_architecture(
        scene=args.scene,
        privacy=args.privacy,
        volume=args.volume,
        depth=args.depth,
        radome_er=args.radome_er,
        sweep_ghz=args.sweep_ghz,
    )
    if args.json:
        print(json.dumps(asdict(res), indent=2))
    else:
        print(format_report(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
