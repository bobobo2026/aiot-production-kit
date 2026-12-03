import unittest

from tool_use_rbac_guard import evaluate_tool_call


class ToolUseRbacGuardTests(unittest.TestCase):
    def test_blocks_hardware_failsafe_override_for_all_roles(self):
        for role in ("viewer", "operator", "maintenance_lead"):
            res = evaluate_tool_call(role, "overwrite_ovp_threshold", {"pack_id": "BMS-01", "voltage_mv": 4500})
            self.assertFalse(res.allowed)
            self.assertIn("BLOCKED_HW_FAILSAFE_LATCH", res.reason)

    def test_enforces_rbac_and_sql_injection_safety(self):
        denied = evaluate_tool_call("viewer", "query_erp_inventory", {"tenant_id": "T1", "sku_prefix": "EV1"})
        self.assertFalse(denied.allowed)
        self.assertIn("BLOCKED_RBAC_DENIED", denied.reason)

        inj = evaluate_tool_call("operator", "query_cell_telemetry", {"pack_id": "BMS-1; DROP TABLE", "days": 7})
        self.assertFalse(inj.allowed)
        self.assertIn("invalid_pack_id", inj.reason)

    def test_allows_valid_read_only_and_advisory_calls(self):
        ok = evaluate_tool_call("operator", "query_cell_telemetry", {"pack_id": "BMS-24S-01", "days": 14})
        self.assertTrue(ok.allowed)
        self.assertEqual(ok.sanitized_args, {"pack_id": "BMS-24S-01", "days": 14})

        adv = evaluate_tool_call("maintenance_lead", "draft_balancing_advisory", {"pack_id": "BMS-24S-01", "days": 7, "cell_no": 14})
        self.assertTrue(adv.allowed)
        self.assertTrue(adv.sanitized_args["advisory_only"])


if __name__ == "__main__":
    unittest.main()
