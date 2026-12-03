#!/usr/bin/env python3
"""Atomic Hardware Dispense Guard & 30s PII-Free Hashed QR Token Verifier.

Reference implementation by Spacebit (https://spacebit.cn):
  - Keeps PII (email, phone, user ID) strictly out of QR codes using compact 30s HMAC tokens
  - Enforces RESERVED -> COMMITTED / RELEASED Fail-Closed state transitions (zero double-vend)
  - Deduplicates Stripe webhook event.id and client Idempotency-Keys cleanly
"""
import argparse
from dataclasses import dataclass, field
import hashlib
import hmac
import secrets
import time
from typing import Dict, Optional, Set, Tuple


@dataclass
class DispenseRecord:
    order_id: str
    sku: str
    idempotency_key: str
    state: str  # RESERVED | COMMITTED | RELEASED
    created_at: float
    updated_at: float
    hardware_receipt: str = ""


def issue_qr_token(
    secret: bytes,
    order_id: str,
    sku: str,
    now: Optional[int] = None,
    ttl_sec: int = 30,
) -> str:
    """Issue a compact short-lived (default 30s) PII-free HMAC token for kiosk QR scanning."""
    if not order_id or ":" in order_id or "|" in order_id:
        raise ValueError("order_id must be non-empty without ':' or '|'")
    if not sku or ":" in sku or "|" in sku:
        raise ValueError("sku must be non-empty without ':' or '|'")
    ts = int(time.time()) if now is None else int(now)
    exp = ts + max(1, int(ttl_sec))
    nonce = secrets.token_hex(4)
    msg = f"{exp}:{nonce}:{order_id}:{sku}".encode("utf-8")
    sig = hmac.new(secret, msg, hashlib.sha256).hexdigest()[:16]
    return f"{exp}|{nonce}|{order_id}|{sku}|{sig}"


def verify_qr_token(
    secret: bytes,
    token: str,
    now: Optional[int] = None,
) -> Tuple[bool, str, Optional[Tuple[str, str, str]]]:
    """Verify HMAC signature and expiry window; returns (ok, reason, (nonce, order_id, sku))."""
    parts = token.strip().split("|")
    if len(parts) != 5:
        return False, "malformed_token", None
    exp_s, nonce, order_id, sku, sig = parts
    try:
        exp = int(exp_s)
    except ValueError:
        return False, "invalid_expiry", None

    msg = f"{exp}:{nonce}:{order_id}:{sku}".encode("utf-8")
    expected = hmac.new(secret, msg, hashlib.sha256).hexdigest()[:16]
    if not hmac.compare_digest(sig, expected):
        return False, "bad_signature", None

    cur = int(time.time()) if now is None else int(now)
    if cur > exp:
        return False, "expired_token", None
    return True, "ok", (nonce, order_id, sku)


@dataclass
class AtomicDispenseCoordinator:
    secret: bytes
    records: Dict[str, DispenseRecord] = field(default_factory=dict)
    idem_index: Dict[str, str] = field(default_factory=dict)
    processed_stripe_events: Set[str] = field(default_factory=set)
    consumed_qr_nonces: Set[str] = field(default_factory=set)

    def handle_stripe_webhook(self, event_id: str, order_id: str, sku: str, now: Optional[float] = None) -> dict:
        """Deduplicate Stripe webhook retries strictly on event.id."""
        if not event_id:
            return {"ok": False, "reason": "missing_event_id"}
        if event_id in self.processed_stripe_events:
            return {"ok": True, "duplicate": True, "order_id": order_id}
        self.processed_stripe_events.add(event_id)
        return self.reserve(order_id=order_id, sku=sku, idempotency_key=f"stripe:{event_id}", hardware_online=True, now=now)

    def reserve(
        self,
        order_id: str,
        sku: str,
        idempotency_key: str,
        hardware_online: bool,
        now: Optional[float] = None,
    ) -> dict:
        """Fail-closed reservation: refuses if device is offline or already reserved."""
        if idempotency_key in self.idem_index:
            existing = self.records[self.idem_index[idempotency_key]]
            return {"ok": True, "idempotent_replay": True, "state": existing.state, "order_id": existing.order_id}
        if not hardware_online:
            return {"ok": False, "reason": "fail_closed_hardware_offline"}
        if order_id in self.records:
            return {"ok": False, "reason": "order_already_exists", "state": self.records[order_id].state}
        ts = time.time() if now is None else float(now)
        rec = DispenseRecord(
            order_id=order_id,
            sku=sku,
            idempotency_key=idempotency_key,
            state="RESERVED",
            created_at=ts,
            updated_at=ts,
        )
        self.records[order_id] = rec
        self.idem_index[idempotency_key] = order_id
        return {"ok": True, "duplicate": False, "state": "RESERVED", "order_id": order_id}

    def redeem_qr_and_commit(
        self,
        token: str,
        hardware_dispense_fn,
        now: Optional[int] = None,
    ) -> dict:
        """Consume 30s one-time QR and drive RESERVED -> COMMITTED (or RELEASED on failure)."""
        ok, reason, parsed = verify_qr_token(self.secret, token, now=now)
        if not ok or parsed is None:
            return {"ok": False, "reason": reason}
        nonce, order_id, sku = parsed
        if nonce in self.consumed_qr_nonces:
            return {"ok": False, "reason": "qr_already_redeemed"}

        rec = self.records.get(order_id)
        if not rec:
            return {"ok": False, "reason": "unknown_order"}
        if rec.sku != sku:
            return {"ok": False, "reason": "sku_mismatch"}
        if rec.state != "RESERVED":
            return {"ok": False, "reason": f"invalid_state_{rec.state}"}

        self.consumed_qr_nonces.add(nonce)
        hw_ok, receipt = hardware_dispense_fn(order_id, sku)
        cur = float(time.time() if now is None else now)
        rec.updated_at = cur
        rec.hardware_receipt = receipt
        if hw_ok:
            rec.state = "COMMITTED"
            return {"ok": True, "state": "COMMITTED", "order_id": order_id, "receipt": receipt}
        rec.state = "RELEASED"
        return {"ok": False, "state": "RELEASED", "reason": "hardware_dispense_failed", "receipt": receipt}


def run_demo() -> None:
    secret = b"spacebit-demo-kiosk-hmac-key"
    coord = AtomicDispenseCoordinator(secret=secret)
    t0 = 1764720000
    print("1) Stripe webhook #1:", coord.handle_stripe_webhook("evt_uk_001", "ord_901", "latte_oat", now=t0))
    print("2) Stripe webhook replay:", coord.handle_stripe_webhook("evt_uk_001", "ord_901", "latte_oat", now=t0 + 2))
    qr = issue_qr_token(secret, "ord_901", "latte_oat", now=t0, ttl_sec=30)
    print("3) Issued 30s PII-free QR token:", qr)
    print("4) First scan commit:", coord.redeem_qr_and_commit(qr, lambda oid, sku: (True, "CUP_DROPPED_OK"), now=t0 + 5))
    print("5) Screenshot replay attempt:", coord.redeem_qr_and_commit(qr, lambda oid, sku: (True, "DUP"), now=t0 + 6))
    print("6) Offline machine reserve:", coord.reserve("ord_902", "matcha", "idem_902", hardware_online=False, now=t0 + 10))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Atomic vending dispense + 30s QR token demo")
    parser.add_argument("--demo", action="store_true", help="Run interactive reference scenario")
    args = parser.parse_args()
    if args.demo:
        run_demo()
    else:
        parser.print_help()
