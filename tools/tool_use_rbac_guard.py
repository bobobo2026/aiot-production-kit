#!/usr/bin/env python3
"""RBAC-Scoped Tool-Use Guardrail & Hardware Fail-Safe Boundary Validator.

Reference implementation by Spacebit (https://spacebit.cn):
  - Binds every LLM tool call to an authenticated caller's RBAC role whitelist
  - Validates structured JSON/type arguments before hitting SQL/ERP/telemetry queries
  - Hard-blocks ungrounded mutations and hardware safety threshold writes (Fail-Safe latch law)
"""
import argparse
from dataclasses import dataclass
import json
import re
from typing import Any, Dict, FrozenSet, Tuple


FORBIDDEN_HW_MUTATION_TOOLS: FrozenSet[str] = frozenset({
    "overwrite_ovp_threshold",
    "overwrite_uvp_cutoff",
    "disable_bms_thermal_latch",
    "force_relay_override",
    "raw_sql_mutation",
})

ROLE_TOOL_ALLOWLIST: Dict[str, FrozenSet[str]] = {
    "viewer": frozenset({"query_bms_summary", "search_catalog_plan"}),
    "operator": frozenset({"query_bms_summary", "query_cell_telemetry", "query_erp_inventory", "search_catalog_plan"}),
    "maintenance_lead": frozenset({
        "query_bms_summary",
        "query_cell_telemetry",
        "query_erp_inventory",
        "search_catalog_plan",
        "draft_balancing_advisory",
    }),
}

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,48}$")


@dataclass(frozen=True)
class AuditReceipt:
    allowed: bool
    role: str
    tool: str
    reason: str
    sanitized_args: Dict[str, Any]
    citation_tag: str


def _validate_tool_args(tool: str, args: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    if not isinstance(args, dict):
        return False, "args_must_be_object", {}

    if tool in ("query_bms_summary", "query_cell_telemetry", "draft_balancing_advisory"):
        pack_id = str(args.get("pack_id", "")).strip()
        if not SAFE_ID_RE.match(pack_id):
            return False, "invalid_pack_id", {}
        days = int(args.get("days", 7))
        if days < 1 or days > 90:
            return False, "days_out_of_range_1_90", {}
        clean = {"pack_id": pack_id, "days": days}
        if tool == "draft_balancing_advisory":
            cell_no = int(args.get("cell_no", 0))
            if cell_no < 1 or cell_no > 24:
                return False, "cell_no_out_of_range_1_24", {}
            clean["cell_no"] = cell_no
            clean["advisory_only"] = True
        return True, "ok", clean

    if tool == "query_erp_inventory":
        tenant_id = str(args.get("tenant_id", "")).strip()
        sku = str(args.get("sku_prefix", "")).strip()
        if not SAFE_ID_RE.match(tenant_id) or not SAFE_ID_RE.match(sku):
            return False, "invalid_tenant_or_sku", {}
        return True, "ok", {"tenant_id": tenant_id, "sku_prefix": sku, "read_only": True}

    if tool == "search_catalog_plan":
        max_price = float(args.get("max_unit_price", 0.0))
        min_area = float(args.get("min_area_sqm", 0.0))
        if max_price <= 0 or min_area < 0:
            return False, "invalid_search_bounds", {}
        return True, "ok", {"max_unit_price": round(max_price, 2), "min_area_sqm": round(min_area, 2)}

    return False, "unrecognized_schema", {}


def evaluate_tool_call(role: str, tool: str, args: Dict[str, Any], request_id: str = "req-001") -> AuditReceipt:
    """Validate an LLM tool call against hard Fail-Safe boundaries, RBAC, and typed schemas."""
    if tool in FORBIDDEN_HW_MUTATION_TOOLS:
        return AuditReceipt(
            allowed=False,
            role=role,
            tool=tool,
            reason="BLOCKED_HW_FAILSAFE_LATCH: Hardware protection & raw DB mutations are hard-latched off-limits to AI.",
            sanitized_args={},
            citation_tag=f"audit:{request_id}:blocked-failsafe",
        )

    allowed_tools = ROLE_TOOL_ALLOWLIST.get(role)
    if allowed_tools is None:
        return AuditReceipt(
            allowed=False,
            role=role,
            tool=tool,
            reason=f"BLOCKED_UNKNOWN_ROLE: Role '{role}' is not registered.",
            sanitized_args={},
            citation_tag=f"audit:{request_id}:unknown-role",
        )

    if tool not in allowed_tools:
        return AuditReceipt(
            allowed=False,
            role=role,
            tool=tool,
            reason=f"BLOCKED_RBAC_DENIED: Role '{role}' is not permitted to invoke '{tool}'.",
            sanitized_args={},
            citation_tag=f"audit:{request_id}:rbac-denied",
        )

    ok, reason, clean = _validate_tool_args(tool, args)
    if not ok:
        return AuditReceipt(
            allowed=False,
            role=role,
            tool=tool,
            reason=f"BLOCKED_SCHEMA_ERROR: {reason}",
            sanitized_args={},
            citation_tag=f"audit:{request_id}:schema-err",
        )

    return AuditReceipt(
        allowed=True,
        role=role,
        tool=tool,
        reason="ALLOWED_READ_ONLY_VERIFIED",
        sanitized_args=clean,
        citation_tag=f"audit:{request_id}:verified",
    )


def run_demo() -> None:
    samples = [
        ("operator", "query_cell_telemetry", {"pack_id": "BMS-24S-019", "days": 7}),
        ("viewer", "query_erp_inventory", {"tenant_id": "ACME-SH", "sku_prefix": "MOD-60G"}),
        ("maintenance_lead", "overwrite_ovp_threshold", {"pack_id": "BMS-24S-019", "voltage_mv": 4450}),
        ("operator", "search_catalog_plan", {"max_unit_price": 5.5, "min_area_sqm": 300}),
    ]
    for i, (role, tool, args) in enumerate(samples, 1):
        res = evaluate_tool_call(role, tool, args, request_id=f"demo-{i}")
        print(f"Case {i}:", json.dumps(res.__dict__, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Spacebit AI Tool-Use RBAC & Fail-Safe Guard Demo")
    parser.add_argument("--demo", action="store_true", help="Print sample verification traces")
    args = parser.parse_args()
    if args.demo:
        run_demo()
    else:
        parser.print_help()
