import unittest

from atomic_vending_guard import AtomicDispenseCoordinator, issue_qr_token, verify_qr_token


class AtomicVendingGuardTests(unittest.TestCase):
    def setUp(self):
        self.secret = b"test-hmac-secret-uk-vending"
        self.coord = AtomicDispenseCoordinator(secret=self.secret)

    def test_30s_qr_expiry_and_tamper_rejected(self):
        t0 = 1764720000
        tok = issue_qr_token(self.secret, "ord_100", "oat_latte", now=t0, ttl_sec=30)
        ok, reason, parsed = verify_qr_token(self.secret, tok, now=t0 + 29)
        self.assertTrue(ok)
        self.assertEqual(reason, "ok")
        self.assertEqual(parsed[1:], ("ord_100", "oat_latte"))

        ok_exp, reason_exp, _ = verify_qr_token(self.secret, tok, now=t0 + 31)
        self.assertFalse(ok_exp)
        self.assertEqual(reason_exp, "expired_token")

        tampered = tok[:-1] + ("0" if tok[-1] != "0" else "1")
        ok_bad, reason_bad, _ = verify_qr_token(self.secret, tampered, now=t0 + 5)
        self.assertFalse(ok_bad)
        self.assertEqual(reason_bad, "bad_signature")

    def test_stripe_idempotency_and_single_use_qr_prevent_double_vend(self):
        t0 = 1764720000
        r1 = self.coord.handle_stripe_webhook("evt_123", "ord_1", "espresso", now=t0)
        self.assertTrue(r1["ok"])
        self.assertFalse(r1["duplicate"])

        r2 = self.coord.handle_stripe_webhook("evt_123", "ord_1", "espresso", now=t0 + 1)
        self.assertTrue(r2["ok"])
        self.assertTrue(r2["duplicate"])

        tok = issue_qr_token(self.secret, "ord_1", "espresso", now=t0, ttl_sec=30)
        calls = []

        def hw_dispense(oid, sku):
            calls.append((oid, sku))
            return True, "OK"

        c1 = self.coord.redeem_qr_and_commit(tok, hw_dispense, now=t0 + 4)
        self.assertTrue(c1["ok"])
        self.assertEqual(c1["state"], "COMMITTED")

        c2 = self.coord.redeem_qr_and_commit(tok, hw_dispense, now=t0 + 5)
        self.assertFalse(c2["ok"])
        self.assertEqual(c2["reason"], "qr_already_redeemed")
        self.assertEqual(len(calls), 1)

    def test_fail_closed_offline_and_release_on_hw_error(self):
        t0 = 1764720000
        off = self.coord.reserve("ord_off", "americano", "k_off", hardware_online=False, now=t0)
        self.assertFalse(off["ok"])
        self.assertEqual(off["reason"], "fail_closed_hardware_offline")

        on = self.coord.reserve("ord_fail", "americano", "k_fail", hardware_online=True, now=t0)
        self.assertTrue(on["ok"])
        tok = issue_qr_token(self.secret, "ord_fail", "americano", now=t0, ttl_sec=30)
        rel = self.coord.redeem_qr_and_commit(tok, lambda _o, _s: (False, "CUP_SENSOR_TIMEOUT"), now=t0 + 3)
        self.assertFalse(rel["ok"])
        self.assertEqual(rel["state"], "RELEASED")


if __name__ == "__main__":
    unittest.main()
