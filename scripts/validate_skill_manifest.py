#!/usr/bin/env python3
"""
SHMLANG Enterprise AI Agent Skill Manifest Validator (v1.0.0)
Zero-dependency Python 3.8+ CI gate for auditing AI Agent Skill governance contracts.

Usage:
    python3 scripts/validate_skill_manifest.py templates/agent-skill-manifest.json
    python3 scripts/validate_skill_manifest.py templates/agent-skill-manifest.json --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
SKILL_ID_RE = re.compile(r"^[a-z0-9]+(?:\.[a-z0-9_]+){1,4}$")
ALLOWED_STATUS_ENUM = {"success", "partial", "failed", "escalated"}
ALLOWED_ACCESS = {"read_only", "write_scoped", "approval_required"}
VAGUE_PHRASES = ("优化", "提升", "改善", "optimize", "improve", "better")


class CheckResult:
    def __init__(self, name: str, status: str, weight: int, detail: str) -> None:
        self.name = name
        self.status = status
        self.weight = weight
        self.detail = detail

    def score(self) -> float:
        if self.status == "PASS":
            return float(self.weight)
        if self.status == "WARN":
            return self.weight * 0.5
        return 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "check": self.name,
            "status": self.status,
            "weight": self.weight,
            "earned": self.score(),
            "detail": self.detail,
        }


def check_identity_and_version(data: Dict[str, Any]) -> CheckResult:
    skill_id = str(data.get("skill_id", ""))
    version = str(data.get("version", ""))
    if not SKILL_ID_RE.match(skill_id):
        return CheckResult("Identity & SemVer", "FAIL", 10, f"Invalid skill_id '{skill_id}' (expected domain.module.action).")
    if not SEMVER_RE.match(version):
        return CheckResult("Identity & SemVer", "FAIL", 10, f"Invalid SemVer version '{version}'.")
    return CheckResult("Identity & SemVer", "PASS", 10, f"{skill_id}@{version}")


def check_intake_gate(data: Dict[str, Any]) -> CheckResult:
    gate = data.get("intake_gate") or {}
    status = gate.get("status")
    overlap = gate.get("overlap_ratio_checked")
    threshold = gate.get("overlap_threshold", 0.30)
    statement = str(gate.get("problem_statement", "")).strip()

    if status != "approved":
        return CheckResult("Intake Gate", "FAIL", 15, f"intake_gate.status is '{status}' (must be 'approved').")
    if not isinstance(overlap, (int, float)) or overlap > threshold:
        return CheckResult(
            "Intake Gate",
            "FAIL",
            15,
            f"Function overlap {overlap} exceeds threshold {threshold}; merge or re-scope before release.",
        )
    if len(statement) < 25:
        return CheckResult("Intake Gate", "FAIL", 15, "problem_statement is too short to be observable and testable.")
    lowered = statement.lower()
    if any(p in lowered for p in VAGUE_PHRASES) and not re.search(r"\d+", statement):
        return CheckResult("Intake Gate", "WARN", 15, "problem_statement contains vague wording without measurable criteria.")
    return CheckResult("Intake Gate", "PASS", 15, f"Approved (overlap={overlap:.0%}, threshold={threshold:.0%})")


def check_atomic_boundary(data: Dict[str, Any]) -> CheckResult:
    boundary = data.get("atomic_boundary") or {}
    resp = str(boundary.get("single_responsibility", "")).strip()
    non_goals = boundary.get("explicit_non_goals") or []
    if not resp:
        return CheckResult("Atomic Boundary", "FAIL", 15, "Missing atomic_boundary.single_responsibility.")
    if not isinstance(non_goals, list) or len(non_goals) < 2:
        return CheckResult("Atomic Boundary", "WARN", 15, "Define at least 2 explicit_non_goals to prevent scope creep.")
    return CheckResult("Atomic Boundary", "PASS", 15, f"Single responsibility declared + {len(non_goals)} non-goals")


def check_io_contract(data: Dict[str, Any]) -> CheckResult:
    io = data.get("io_contract") or {}
    inp = io.get("input_schema") or {}
    out = io.get("output_schema") or {}
    if not inp.get("required") or not out.get("required"):
        return CheckResult("I/O Schema Contract", "FAIL", 15, "Both input_schema.required and output_schema.required must be non-empty.")
    out_props = out.get("properties") or {}
    exec_enum = set((out_props.get("execution_status") or {}).get("enum") or [])
    if not ALLOWED_STATUS_ENUM.issubset(exec_enum):
        return CheckResult(
            "I/O Schema Contract",
            "FAIL",
            15,
            f"output_schema.properties.execution_status.enum must include {sorted(ALLOWED_STATUS_ENUM)}.",
        )
    if "degraded_mode" not in out_props or "audit_trace_id" not in out_props:
        return CheckResult("I/O Schema Contract", "WARN", 15, "output_schema should declare degraded_mode and audit_trace_id.")
    return CheckResult("I/O Schema Contract", "PASS", 15, "Strict input/output schemas + standard execution_status enum")


def check_permissions(data: Dict[str, Any]) -> CheckResult:
    perms = data.get("permissions") or {}
    tools = perms.get("tools") or []
    forbidden = perms.get("forbidden_tools") or []
    if perms.get("principle") != "least_privilege":
        return CheckResult("Least-Privilege Permissions", "FAIL", 15, "permissions.principle must be 'least_privilege'.")
    if not isinstance(tools, list) or not tools:
        return CheckResult("Least-Privilege Permissions", "FAIL", 15, "Declare explicit allowed tools list.")
    tool_names = set()
    for t in tools:
        name = t.get("tool_name")
        access = t.get("access")
        if not name or access not in ALLOWED_ACCESS:
            return CheckResult("Least-Privilege Permissions", "FAIL", 15, f"Invalid tool permission entry: {t}")
        if not isinstance(t.get("rate_limit_per_min"), int) or t["rate_limit_per_min"] <= 0:
            return CheckResult("Least-Privilege Permissions", "WARN", 15, f"Tool '{name}' missing positive rate_limit_per_min.")
        tool_names.add(name)
    conflict = tool_names.intersection(set(forbidden))
    if conflict:
        return CheckResult("Least-Privilege Permissions", "FAIL", 15, f"Tools appear in both allow and forbidden lists: {sorted(conflict)}")
    return CheckResult("Least-Privilege Permissions", "PASS", 15, f"{len(tools)} scoped tools, {len(forbidden)} explicitly forbidden")


def check_resilience_and_audit(data: Dict[str, Any]) -> CheckResult:
    res = data.get("resilience_and_fallback") or {}
    audit = data.get("audit_and_observability") or {}
    if not res.get("timeout_ms") or not res.get("max_retries") or not res.get("dead_letter_queue"):
        return CheckResult("Resilience & Audit", "FAIL", 15, "Missing timeout_ms, max_retries, or dead_letter_queue.")
    required_logs = {"audit_trace_id", "execution_status", "latency_ms", "error_code", "retry_count", "degraded_mode"}
    present_logs = set(audit.get("log_fields") or [])
    missing_logs = required_logs - present_logs
    if missing_logs:
        return CheckResult("Resilience & Audit", "FAIL", 15, f"Missing mandatory audit log fields: {sorted(missing_logs)}")
    return CheckResult(
        "Resilience & Audit",
        "PASS",
        15,
        f"timeout={res['timeout_ms']}ms, retries={res['max_retries']}, DLQ={res['dead_letter_queue']}, {len(present_logs)} audit fields",
    )


def check_maintenance_slo(data: Dict[str, Any]) -> CheckResult:
    slo = data.get("maintenance_slo") or {}
    owner = data.get("owner") or {}
    impact = owner.get("business_impact_score")
    if not slo.get("rollback_version") or not SEMVER_RE.match(str(slo.get("rollback_version"))):
        return CheckResult("Maintenance SLO & Rollback", "FAIL", 15, "Missing valid SemVer maintenance_slo.rollback_version.")
    if slo.get("min_success_rate", 0) < 0.80 or slo.get("max_downstream_block_rate", 1) > 0.15:
        return CheckResult("Maintenance SLO & Rollback", "WARN", 15, "SLO thresholds are unusually loose (recommended >=0.85 success, <=0.10 block).")
    if not isinstance(impact, int) or not (1 <= impact <= 5):
        return CheckResult("Maintenance SLO & Rollback", "WARN", 15, "owner.business_impact_score should be an integer between 1 and 5.")
    return CheckResult(
        "Maintenance SLO & Rollback",
        "PASS",
        15,
        f"rollback={slo['rollback_version']}, min_success={slo['min_success_rate']:.0%}, impact={impact}/5",
    )


def evaluate(manifest_path: Path) -> Tuple[List[CheckResult], float, int]:
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail = CheckResult("Manifest JSON Syntax", "FAIL", 100, f"Cannot parse JSON: {exc}")
        return [fail], 0.0, 2

    checks = [
        check_identity_and_version(raw),
        check_intake_gate(raw),
        check_atomic_boundary(raw),
        check_io_contract(raw),
        check_permissions(raw),
        check_resilience_and_audit(raw),
        check_maintenance_slo(raw),
    ]
    total_score = sum(c.score() for c in checks)
    has_fail = any(c.status == "FAIL" for c in checks)
    if has_fail or total_score < 70:
        exit_code = 2
    elif total_score < 90:
        exit_code = 1
    else:
        exit_code = 0
    return checks, total_score, exit_code


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an enterprise AI Agent Skill governance manifest.")
    parser.add_argument("manifest", help="Path to the skill manifest JSON file")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output machine-readable JSON")
    args = parser.parse_args()

    path = Path(args.manifest)
    checks, score, exit_code = evaluate(path)

    if args.as_json:
        payload = {
            "manifest": str(path),
            "score": round(score, 1),
            "exit_code": exit_code,
            "verdict": "PASS" if exit_code == 0 else ("WARN" if exit_code == 1 else "FAIL"),
            "checks": [c.to_dict() for c in checks],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return exit_code

    print("SHMLANG Agent Skill Governance Validator v1.0.0")
    print(f"target: {path}\n")
    for c in checks:
        print(f"  [{c.status:<4}] {c.name:<28} {c.detail}")
    verdict = "READY FOR RELEASE" if exit_code == 0 else ("NEEDS REVIEW" if exit_code == 1 else "BLOCKED")
    print(f"\n  SCORE: {score:.0f}/100  |  VERDICT: {verdict}  |  EXIT CODE: {exit_code}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
