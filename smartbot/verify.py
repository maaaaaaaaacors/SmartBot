"""Contract-based delivery verifier to eliminate AI agent 'false greens'.

Compares an explicit Request (requirements, version, vetoes, expected values)
against a Delivery (claimed statuses, evidence pointers, external side effects).

Exit codes:
  0 -> Structure and vetoes valid; proceed to inspect primary source evidence.
  1 -> Structural/requirement/veto mismatch detected (return_for_fix or escalate).
  2 -> Malformed input JSON.
"""

from __future__ import annotations

import json
from typing import Any

MAX_INPUT_BYTES = 256 * 1024
ALLOWED_EVIDENCE_BY_KIND = {
    "plan": {"artifact"},
    "delivery": {"artifact", "test", "inspection"},
    "effect": {"state"},
    "veto": {"artifact", "state"},
}


class VerificationInputError(ValueError):
    """Raised when the verification payload itself is invalid."""


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise VerificationInputError(msg)


def _obj(value: Any, fields: set[str], label: str) -> dict[str, Any]:
    _require(type(value) is dict and set(value) == fields, f"{label} must have exact keys {sorted(fields)}")
    return value


def _text(value: Any, label: str) -> str:
    _require(
        isinstance(value, str) and 0 < len(value) <= 400
        and value == value.strip() and all(ch.isprintable() for ch in value),
        f"{label} must be a non-empty printable string (<= 400 chars)",
    )
    return value


def _strict_loads(raw: str) -> dict[str, Any]:
    _require(0 < len(raw.encode("utf-8")) <= MAX_INPUT_BYTES, "input exceeds 256 KiB or is empty")

    def _no_dupes(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            _require(k not in out, f"duplicate JSON key: {k}")
            out[k] = v
        return out

    data = json.loads(raw, object_pairs_hook=_no_dupes)
    _require(type(data) is dict, "root JSON must be an object")
    return data


def _action_key(item: Any, label: str) -> tuple[str, str]:
    obj = _obj(item, {"target", "action"}, label)
    return _text(obj["target"], f"{label}.target"), _text(obj["action"], f"{label}.action")


def verify_delivery(raw_json: str) -> tuple[int, dict[str, Any]]:
    """Reconcile a request and delivery JSON payload. Returns (exit_code, report)."""
    payload = _strict_loads(raw_json)
    _obj(payload, {"request", "delivery"}, "root")

    req = _obj(
        payload["request"],
        {"item", "version", "revision", "owner", "channel", "mode", "returns_count", "parts"},
        "request",
    )
    deliv = _obj(
        payload["delivery"],
        {"item", "version", "revision", "owner", "channel", "state", "parts", "actions"},
        "delivery",
    )

    for key in ("item", "version", "revision", "owner", "channel"):
        _text(req[key], f"request.{key}")
        _text(deliv[key], f"delivery.{key}")

    _require(isinstance(req["mode"], str) and req["mode"] in {"plan", "delivery"},
             "request.mode must be 'plan' or 'delivery'")
    _require(type(req["returns_count"]) is int and 0 <= req["returns_count"] <= 10,
             "request.returns_count must be an integer 0..10")
    _require(isinstance(deliv["state"], str) and deliv["state"] in {"delivered", "receipt_only", "failed", "pending"},
             "delivery.state must be delivered, receipt_only, failed, or pending")
    _require(isinstance(req["parts"], list) and 1 <= len(req["parts"]) <= 300, "request.parts invalid")
    _require(isinstance(deliv["parts"], list) and len(deliv["parts"]) <= 300, "delivery.parts invalid")
    _require(isinstance(deliv["actions"], list) and len(deliv["actions"]) <= 300, "delivery.actions invalid")

    req_parts: dict[str, dict[str, Any]] = {}
    vetoes: set[tuple[str, str]] = set()
    allowed_effects: set[tuple[str, str]] = set()

    for idx, part in enumerate(req["parts"]):
        p = _obj(part, {"id", "kind", "target", "action", "criterion", "expected"}, f"request.parts[{idx}]")
        for field, val in p.items():
            _text(val, f"request.parts[{idx}].{field}")
        kind = p["kind"]
        _require(kind in ALLOWED_EVIDENCE_BY_KIND, f"request.parts[{idx}].kind invalid")
        _require(p["id"] not in req_parts, f"duplicate request part id: {p['id']}")
        req_parts[p["id"]] = p
        if kind == "veto":
            key = (p["target"], p["action"])
            _require(key not in vetoes, f"duplicate veto: {key}")
            vetoes.add(key)
        elif kind == "effect":
            key = (p["target"], p["action"])
            _require(key not in allowed_effects, f"duplicate effect: {key}")
            allowed_effects.add(key)
        else:
            _require(p["action"] == "-", f"non-effect part {p['id']} must use action='-'")

    _require(not (vetoes & allowed_effects), "request contains conflicting veto and effect")
    _require(req["mode"] != "plan" or not allowed_effects, "plan mode cannot request external effects")

    issues: list[dict[str, str]] = []

    # 1. Header reconciliation
    for key in ("item", "version", "revision", "owner", "channel"):
        if req[key] != deliv[key]:
            issues.append({
                "location": f"delivery.{key}",
                "code": "header_mismatch",
                "detail": f"expected '{req[key]}', got '{deliv[key]}'",
            })

    if deliv["state"] != "delivered":
        issues.append({
            "location": "delivery.state",
            "code": "not_delivered",
            "detail": f"delivery state is '{deliv['state']}' instead of 'delivered'",
        })

    # 2. Parts reconciliation
    seen_ids: set[str] = set()
    sources_to_inspect: list[dict[str, str]] = []

    for idx, part in enumerate(deliv["parts"]):
        dp = _obj(part, {"id", "status", "target", "action", "evidence"}, f"delivery.parts[{idx}]")
        pid = _text(dp["id"], f"delivery.parts[{idx}].id")
        status = _text(dp["status"], f"delivery.parts[{idx}].status")
        target = _text(dp["target"], f"delivery.parts[{idx}].target")
        action = _text(dp["action"], f"delivery.parts[{idx}].action")
        _require(status in {"proven", "pending", "failed"}, f"delivery.parts[{idx}].status invalid")

        if pid in seen_ids:
            issues.append({"location": f"delivery.parts[{idx}]", "code": "duplicate_part",
                           "detail": f"duplicate part id '{pid}'"})
            continue
        seen_ids.add(pid)

        if pid not in req_parts:
            issues.append({"location": f"delivery.parts[{idx}]", "code": "unexpected_part",
                           "detail": f"part '{pid}' was not requested (scope creep)"})
            continue

        rp = req_parts[pid]
        if (target, action) != (rp["target"], rp["action"]):
            issues.append({"location": f"delivery.parts[{idx}]", "code": "scope_mismatch",
                           "detail": f"expected ({rp['target']}, {rp['action']}), got ({target}, {action})"})

        ev = dp["evidence"]
        if status != "proven":
            issues.append({"location": f"delivery.parts[{idx}]", "code": "unproven_part",
                           "detail": f"part '{pid}' status is '{status}'"})
            continue

        if ev is None:
            issues.append({"location": f"delivery.parts[{idx}].evidence", "code": "missing_evidence",
                           "detail": f"part '{pid}' claimed proven without evidence"})
            continue

        ev_obj = _obj(ev, {"kind", "source", "excerpt", "observed"}, f"delivery.parts[{idx}].evidence")
        ev_kind = _text(ev_obj["kind"], f"delivery.parts[{idx}].evidence.kind")
        ev_source = _text(ev_obj["source"], f"delivery.parts[{idx}].evidence.source")
        ev_excerpt = _text(ev_obj["excerpt"], f"delivery.parts[{idx}].evidence.excerpt")
        ev_observed = _text(ev_obj["observed"], f"delivery.parts[{idx}].evidence.observed")

        if ev_kind not in ALLOWED_EVIDENCE_BY_KIND[rp["kind"]]:
            issues.append({"location": f"delivery.parts[{idx}].evidence.kind", "code": "invalid_evidence_kind",
                           "detail": f"'{ev_kind}' not valid for requirement kind '{rp['kind']}'"})
        if ev_observed != rp["expected"]:
            issues.append({"location": f"delivery.parts[{idx}].evidence.observed", "code": "value_mismatch",
                           "detail": f"expected '{rp['expected']}', observed '{ev_observed}'"})

        sources_to_inspect.append({
            "part_id": pid,
            "evidence_kind": ev_kind,
            "source": ev_source,
            "excerpt": ev_excerpt,
            "criterion": rp["criterion"],
        })

    for pid in req_parts:
        if pid not in seen_ids:
            issues.append({"location": "delivery.parts", "code": "missing_part",
                           "detail": f"required part '{pid}' omitted from delivery"})

    # 3. External actions & veto enforcement
    for idx, act in enumerate(deliv["actions"]):
        key = _action_key(act, f"delivery.actions[{idx}]")
        if key in vetoes:
            issues.append({"location": f"delivery.actions[{idx}]", "code": "veto_violated",
                           "detail": f"forbidden action executed: target='{key[0]}', action='{key[1]}'"})
        elif req["mode"] == "plan" or key not in allowed_effects:
            issues.append({"location": f"delivery.actions[{idx}]", "code": "unauthorized_action",
                           "detail": f"unauthorized side effect: target='{key[0]}', action='{key[1]}'"})

    if issues:
        decision = "escalate" if req["returns_count"] >= 1 else "return_for_fix"
        return 1, {
            "decision": decision,
            "passed_structure": False,
            "issue_count": len(issues),
            "issues": issues,
            "next_step": (
                "Escalate to human owner with verified findings (2nd consecutive failure)."
                if decision == "escalate"
                else "Return once to owner with exact missing/failed parts."
            ),
        }

    return 0, {
        "decision": "verify_sources",
        "passed_structure": True,
        "issue_count": 0,
        "sources_to_inspect": sources_to_inspect,
        "next_step": "Open each declared primary source and confirm the excerpt matches live state.",
    }
