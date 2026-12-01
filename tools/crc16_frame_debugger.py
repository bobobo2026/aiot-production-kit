#!/usr/bin/env python3
"""CRC16-Modbus Multi-Generation ASCII Hex Frame Debugger for Industrial IoT / BMS Fleets.

Handles sticky/fragmented streams where multiple firmware generations coexist
(e.g., 142-byte, 154-byte, and 164-byte ASCII Hex frames with trailing 2-byte CRC16).

Usage:
  python3 tools/crc16_frame_debugger.py --demo
  python3 tools/crc16_frame_debugger.py --hex "<raw_ascii_hex_stream>"
"""
import argparse
import json
import sys
from typing import Dict, List, Sequence, Tuple

DEFAULT_FRAME_LENGTHS = (142, 154, 164)
DEFAULT_HEADER = b"\xAA\x55"


def crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def build_frame(payload: bytes, header: bytes = DEFAULT_HEADER) -> bytes:
    """Wrap raw payload with header and little-endian CRC16-Modbus trailer."""
    body = header + payload
    crc = crc16_modbus(body)
    return body + crc.to_bytes(2, "little")


def parse_sticky_stream(
    raw_bytes: bytes,
    allowed_lengths: Sequence[int] = DEFAULT_FRAME_LENGTHS,
    header: bytes = DEFAULT_HEADER,
) -> Dict[str, object]:
    """Extract valid multi-gen frames from a noisy/sticky byte stream without losing alignment."""
    valid_frames: List[Dict[str, object]] = []
    dropped_bytes = 0
    bad_crc_count = 0
    i = 0
    n = len(raw_bytes)
    sorted_lens = sorted(set(allowed_lengths))

    while i < n:
        if raw_bytes[i : i + len(header)] != header:
            dropped_bytes += 1
            i += 1
            continue

        matched = False
        for flen in sorted_lens:
            if i + flen > n:
                continue
            candidate = raw_bytes[i : i + flen]
            body, trailer = candidate[:-2], candidate[-2:]
            expected = crc16_modbus(body)
            actual = int.from_bytes(trailer, "little")
            if expected == actual:
                valid_frames.append(
                    {
                        "offset": i,
                        "length": flen,
                        "crc16_hex": f"{actual:04x}",
                        "payload_preview_hex": body[len(header) : len(header) + 8].hex(),
                    }
                )
                i += flen
                matched = True
                break

        if not matched:
            # Either truncated tail or corrupted CRC inside candidate
            if all(i + flen > n for flen in sorted_lens):
                break
            bad_crc_count += 1
            dropped_bytes += 1
            i += 1

    leftover = n - i
    return {
        "total_bytes": n,
        "valid_count": len(valid_frames),
        "bad_crc_skips": bad_crc_count,
        "dropped_noise_bytes": dropped_bytes,
        "trailing_incomplete_bytes": leftover,
        "frames": valid_frames,
    }


def make_demo_stream() -> Tuple[bytes, str]:
    f142 = build_frame(bytes([0x11] * (142 - 4)))
    f154 = build_frame(bytes([0x22] * (154 - 4)))
    f164 = build_frame(bytes([0x33] * (164 - 4)))
    noise = b"\x00\xFF\xDE"
    corrupted = bytearray(build_frame(bytes([0x44] * (142 - 4))))
    corrupted[10] ^= 0xFF  # Flip one byte to simulate RF interference
    stream = noise + f142 + bytes(corrupted) + f154 + f164 + b"\xAA\x55\x01\x02"
    return stream, stream.hex()


def main():
    parser = argparse.ArgumentParser(description="Debug multi-gen ASCII Hex + CRC16-Modbus telemetry streams.")
    parser.add_argument("--hex", dest="hex_input", help="ASCII hex string of raw telemetry bytes")
    parser.add_argument("--lengths", default="142,154,164", help="Comma-separated valid frame byte lengths")
    parser.add_argument("--demo", action="store_true", help="Run built-in sticky + corrupted multi-gen stream demo")
    args = parser.parse_args()

    lengths = [int(x.strip()) for x in args.lengths.split(",") if x.strip()]
    if args.demo:
        raw, _ = make_demo_stream()
    elif args.hex_input:
        cleaned = "".join(args.hex_input.split())
        raw = bytes.fromhex(cleaned)
    else:
        data = sys.stdin.read().strip()
        if not data:
            parser.error("Provide --demo, --hex <hex>, or pipe ASCII hex on stdin.")
        raw = bytes.fromhex("".join(data.split()))

    report = parse_sticky_stream(raw, allowed_lengths=lengths)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
