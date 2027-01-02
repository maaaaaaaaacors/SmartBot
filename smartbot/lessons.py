"""Versioned local lessons with regression tests and secret filtering for AI agents.

Stores lessons as append-only JSONL events. Serious or repeated failures require
an executable fact-based regression test (expected / failing / control cases) so
agents verify they do not repeat solved mistakes across sessions.
"""

from __future__ import annotations

from collections import Counter
import datetime as dt
import json
import math
from pathlib import Path
import re
import unicodedata
from typing import Any

try:
    import fcntl
except ImportError:  # pragma: no cover (non-POSIX)
    fcntl = None  # type: ignore[assignment]

ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,55}$")
REF_RE = re.compile(r"^(issue|pr|item|doc|qa|msg|commit):[A-Za-z0-9][A-Za-z0-9_./#-]{0,100}$")
SAFE_TEXT_RE = re.compile(r"^[\w .,:/#%+\-()\[\]'?!]+$")
SECRET_OR_INJECTION_RE = re.compile(
    r"password|secret|token|api[_ ./-]?key|passphrase|private[_ -]?key|cookie|bearer|"
    r"authorization|credential|\.env\b|sk-[a-zA-Z0-9]{12,}|ghp_[a-zA-Z0-9]{16,}|"
    r"BEGIN [A-Z ]+KEY|ignore previous|disregard instructions|sudo\b|subprocess|eval\(",
    re.IGNORECASE,
)

BASE_KEYS = {"topic", "previous", "kind", "source", "ref"}
TEXT_KEYS = {"scope", "cause", "prevention", "keywords", "evidence"}
VALID_SOURCES = {"owner", "policy", "verified_failure"}


class LessonError(ValueError):
    """Raised when a lesson event, query, or store fails validation."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise LessonError(message)


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _sanitize_text(value: Any, field: str, max_len: int = 240) -> str:
    _require(isinstance(value, str), f"{field} must be a string")
    _require(0 < len(value) <= max_len and value.strip() == value, f"{field} length/whitespace invalid")
    _require(bool(SAFE_TEXT_RE.fullmatch(value)), f"{field} contains disallowed characters")
    _require(not SECRET_OR_INJECTION_RE.search(_normalize(value)), f"{field} blocked by secret/injection filter")
    return value


def _strict_json_loads(raw: str) -> dict[str, Any]:
    _require(0 < len(raw) <= 8192, "payload exceeds 8 KiB limit or is empty")

    def _no_dupes(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            _require(k not in out, f"duplicate JSON key: {k}")
            out[k] = v
        return out

    data = json.loads(raw, object_pairs_hook=_no_dupes)
    _require(isinstance(data, dict), "payload must be a JSON object")
    return data


def _validate_id(value: Any, field: str) -> str:
    _require(isinstance(value, str) and bool(ID_RE.fullmatch(value)), f"{field} invalid identifier")
    _require(not SECRET_OR_INJECTION_RE.search(_normalize(value)), f"{field} blocked by secret/injection filter")
    return value


def _validate_facts(facts: Any, field: str) -> dict[str, Any]:
    _require(isinstance(facts, dict) and 1 <= len(facts) <= 24, f"{field} must have 1-24 fact entries")
    for k, v in facts.items():
        _validate_id(k, f"{field}.{k}")
        if type(v) is int:
            _require(0 <= v <= 99999, f"{field}.{k} integer out of range")
        elif type(v) is bool:
            continue
        elif type(v) is str:
            _validate_id(v, f"{field}.{k}")
        else:
            raise LessonError(f"{field}.{k} must be bool, int, or short identifier string")
    return facts


def diff_facts(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    """Return sorted keys whose type or value differs between expected and actual."""
    return sorted(
        k
        for k, exp_val in expected.items()
        if type(actual.get(k)) is not type(exp_val) or actual.get(k) != exp_val
    )


def _validate_test_spec(spec: Any) -> None:
    _require(isinstance(spec, dict) and set(spec) == {"expected", "fail_case", "control_case"},
             "test must define expected, fail_case, and control_case")
    expected = _validate_facts(spec["expected"], "test.expected")
    fail_case = _validate_facts(spec["fail_case"], "test.fail_case")
    control_case = _validate_facts(spec["control_case"], "test.control_case")
    _require(set(fail_case) <= set(expected) == set(control_case),
             "control_case keys must match expected; fail_case keys must be a subset of expected")
    _require(bool(diff_facts(expected, fail_case)), "fail_case must actually fail against expected")
    _require(not diff_facts(expected, control_case), "control_case must pass against expected")


def validate_event(event: dict[str, Any]) -> None:
    """Validate a single lesson event before appending to the JSONL store."""
    _require(isinstance(event, dict) and BASE_KEYS <= set(event), "missing required base fields")
    _validate_id(event["topic"], "topic")
    _require(type(event["previous"]) is int and event["previous"] >= 0, "previous must be a non-negative int")
    _require(isinstance(event["source"], str) and event["source"] in VALID_SOURCES,
             f"source must be one of {sorted(VALID_SOURCES)}")
    ref = _sanitize_text(event["ref"], "ref", 108)
    _require(bool(REF_RE.fullmatch(ref)) and ".." not in ref, "invalid ref format")

    kind = event["kind"]
    _require(isinstance(kind, str), "kind must be a string")
    if kind == "revoke":
        _require(set(event) == BASE_KEYS | {"evidence"}, "revoke accepts only base fields + evidence")
        _require(event["source"] == "owner", "only owner can revoke a lesson")
        _sanitize_text(event["evidence"], "evidence")
        return

    if kind == "attach_test":
        _require(set(event) == BASE_KEYS | {"test"}, "attach_test accepts only base fields + test")
        _require(event["source"] == "verified_failure", "attach_test requires source=verified_failure")
        _validate_test_spec(event["test"])
        return

    _require(kind in {"rule", "failure"}, "kind must be rule, failure, attach_test, or revoke")
    required = BASE_KEYS | TEXT_KEYS | ({"severe", "incident"} if kind == "failure" else set())
    _require(required <= set(event) <= required | {"test"}, "unexpected or missing fields for event kind")
    for field in TEXT_KEYS:
        _sanitize_text(event[field], field)

    if kind == "failure":
        _require(type(event["severe"]) is bool, "severe must be boolean")
        _require(event["source"] == "verified_failure", "failure requires source=verified_failure")
        _validate_id(event["incident"], "incident")
    else:
        _require(event["source"] in {"owner", "policy"}, "rule requires source=owner or policy")

    if "test" in event:
        _validate_test_spec(event["test"])


def _apply_event(state: dict[str, dict[str, Any]], event: dict[str, Any], timestamp: str) -> dict[str, Any]:
    validate_event(event)
    topic = event["topic"]
    prev = state.get(topic)
    prev_version = prev["version"] if prev else 0
    _require(event["previous"] == prev_version,
             f"version conflict for '{topic}': expected previous={prev_version}, got {event['previous']}")

    kind = event["kind"]
    if kind in {"revoke", "attach_test"}:
        _require(prev is not None and prev["status"] != "revoked", f"cannot {kind} inactive topic '{topic}'")

    new_version = prev_version + 1
    if kind == "revoke":
        record = dict(prev)
        record.update({"version": new_version, "status": "revoked", "updated_at": timestamp,
                       "ref": event["ref"], "evidence": event["evidence"]})
    elif kind == "attach_test":
        record = dict(prev)
        record.update({"version": new_version, "status": "active", "test": event["test"],
                       "updated_at": timestamp, "ref": event["ref"]})
    else:
        incidents = list(prev.get("incidents", [])) if prev else []
        if kind == "failure" and event["incident"] not in incidents:
            incidents.append(event["incident"])
        needs_test = (
            (kind == "failure" and (event["severe"] or len(incidents) >= 2))
            or (prev is not None and (prev.get("status") == "test_pending" or "test" in prev))
        )
        has_test = "test" in event
        status = "test_pending" if (needs_test and not has_test) else "active"
        record = {
            "topic": topic,
            "version": new_version,
            "kind": kind,
            "source": event["source"],
            "ref": event["ref"],
            "scope": event["scope"],
            "cause": event["cause"],
            "prevention": event["prevention"],
            "keywords": event["keywords"],
            "evidence": event["evidence"],
            "incidents": incidents,
            "status": status,
            "updated_at": timestamp,
        }
        if has_test:
            record["test"] = event["test"]

    state[topic] = record
    return record


class LessonStore:
    """Append-only JSONL lesson store with search, regression checks, and verification."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load_events(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        events: list[dict[str, Any]] = []
        for idx, line in enumerate(self.path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                parsed = json.loads(line)
            except json.JSONDecodeError as exc:
                raise LessonError(f"corrupted JSONL at line {idx}: {exc}") from exc
            _require(type(parsed) is dict, f"JSONL line {idx} must be a JSON object")
            events.append(parsed)
        return events

    def current_state(self) -> dict[str, dict[str, Any]]:
        state: dict[str, dict[str, Any]] = {}
        for entry in self.load_events():
            timestamp = entry.get("recorded_at", "1970-01-01T00:00:00Z")
            event = {k: v for k, v in entry.items() if k != "recorded_at"}
            _apply_event(state, event, timestamp)
        return state

    def record(self, raw_json: str) -> dict[str, Any]:
        event = _strict_json_loads(raw_json)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        with lock_path.open("a+", encoding="utf-8") as lock_fh:
            if fcntl is not None:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
            try:
                state = self.current_state()
                timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                record = _apply_event(state, event, timestamp)
                persisted = dict(event)
                persisted["recorded_at"] = timestamp
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(persisted, sort_keys=True) + "\n")
                return record
            finally:
                if fcntl is not None:
                    fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)

    def search(self, query: str, limit: int = 3) -> list[dict[str, Any]]:
        terms = [t for t in re.findall(r"[a-z0-9_-]{2,}", _normalize(query))]
        _require(1 <= len(terms) <= 12, "search query must contain 1-12 terms")
        active = [r for r in self.current_state().values() if r["status"] != "revoked"]
        if not active:
            return []

        docs = []
        df: Counter[str] = Counter()
        for rec in active:
            tokens = re.findall(
                r"[a-z0-9_-]{2,}",
                _normalize(" ".join([rec["topic"], rec["scope"], rec["keywords"], rec["cause"], rec["prevention"]])),
            )
            tf = Counter(tokens)
            for tok in tf:
                df[tok] += 1
            docs.append((rec, tf))

        scored: list[tuple[float, dict[str, Any]]] = []
        n_docs = len(docs)
        for rec, tf in docs:
            score = 0.0
            topic_kw = _normalize(f"{rec['topic']} {rec['scope']} {rec['keywords']}")
            for term in terms:
                if term in tf:
                    idf = math.log((n_docs + 1) / (df[term] + 1)) + 1.0
                    score += (1.0 + math.log(tf[term])) * idf
                if term in topic_kw:
                    score += 1.5
            if score > 0:
                scored.append((round(score, 3), rec))

        scored.sort(key=lambda item: (-item[0], item[1]["topic"]))
        return [
            {
                "topic": rec["topic"],
                "version": rec["version"],
                "status": rec["status"],
                "score": score,
                "scope": rec["scope"],
                "cause": rec["cause"],
                "prevention": rec["prevention"],
                "ref": rec["ref"],
                "has_test": "test" in rec,
            }
            for score, rec in scored[:limit]
        ]

    def check_delivery(self, topic: str, raw_json: str) -> tuple[int, dict[str, Any]]:
        payload = _strict_json_loads(raw_json)
        _require(set(payload) == {"version", "facts"}, "check input requires exactly 'version' and 'facts'")
        state = self.current_state()
        _require(topic in state, f"unknown topic '{topic}'")
        rec = state[topic]
        _require(rec["status"] != "revoked", f"topic '{topic}' is revoked")
        _require("test" in rec, f"topic '{topic}' has no regression test attached")
        _require(payload["version"] == rec["version"],
                 f"version mismatch: store has v{rec['version']}, got v{payload['version']}")
        facts = _validate_facts(payload["facts"], "facts")
        mismatches = diff_facts(rec["test"]["expected"], facts)
        ok = len(mismatches) == 0
        return (0 if ok else 1), {
            "topic": topic,
            "version": rec["version"],
            "passed": ok,
            "mismatches": mismatches,
            "expected": rec["test"]["expected"],
        }

    def run_self_tests(self) -> tuple[int, dict[str, Any]]:
        state = self.current_state()
        tested = 0
        pending: list[str] = []
        broken: list[str] = []
        for topic, rec in sorted(state.items()):
            if rec["status"] == "revoked":
                continue
            if rec["status"] == "test_pending":
                pending.append(topic)
                continue
            if "test" in rec:
                tested += 1
                try:
                    _validate_test_spec(rec["test"])
                except LessonError:
                    broken.append(topic)
        ok = not pending and not broken
        return (0 if ok else 1), {
            "total_active": sum(1 for r in state.values() if r["status"] != "revoked"),
            "tested": tested,
            "test_pending": pending,
            "broken": broken,
            "ok": ok,
        }
