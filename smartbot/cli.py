"""Unified CLI entrypoint for SmartBot."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from . import __version__
from .impact import scan_impact
from .installer import available_skills, install_skills
from .lessons import LessonError, LessonStore
from .snapshot import create_snapshot, list_snapshots, restore_snapshot
from .verify import VerificationInputError, verify_delivery

DEFAULT_HOME = Path(".smartbot")


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="smartbot",
        description="SmartBot — Zero-dependency reliability, memory, and verification kit for AI agents.",
    )
    parser.add_argument("--version", action="version", version=f"smartbot {__version__}")
    parser.add_argument(
        "--home",
        type=Path,
        default=DEFAULT_HOME,
        help="Workspace state directory for lessons and snapshots (default: .smartbot)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. lessons
    p_lessons = sub.add_parser("lessons", help="Versioned local lessons with regression tests")
    lsub = p_lessons.add_subparsers(dest="action", required=True)
    l_rec = lsub.add_parser("record", help="Record a lesson event JSON from stdin")
    l_rec.add_argument("--file", type=Path, help="Read JSON from file instead of stdin")
    l_sea = lsub.add_parser("search", help="Search active lessons by keywords")
    l_sea.add_argument("query", help="2-5 keywords describing topic, stage, or risk")
    l_sea.add_argument("--limit", type=int, default=3)
    lsub.add_parser("status", help="List all lessons with current versions and status")
    l_chk = lsub.add_parser("check", help="Check delivery facts (stdin JSON) against a lesson regression test")
    l_chk.add_argument("topic", help="Lesson topic ID")
    l_chk.add_argument("--file", type=Path, help="Read JSON from file instead of stdin")
    lsub.add_parser("test", help="Validate all stored lessons and regression tests")

    # 2. verify
    p_ver = sub.add_parser("verify", help="Reconcile request vs delivery JSON to catch false greens")
    p_ver.add_argument("--file", type=Path, help="Read request+delivery JSON from file instead of stdin")

    # 3. impact
    p_imp = sub.add_parser("impact", help="Dependency and call-site impact scan (skips sensitive files)")
    p_imp.add_argument("path", type=Path, help="Repository or folder to scan")
    p_imp.add_argument("--symbol", help="Filter definitions and call-sites for an exact symbol")
    p_imp.add_argument("--relative", action="store_true", help="Report relative root '.' instead of absolute path")

    # 4. snapshot
    p_snap = sub.add_parser("snapshot", help="SHA-256 verified pre-change snapshots and non-destructive rollback")
    ssub = p_snap.add_subparsers(dest="action", required=True)
    s_new = ssub.add_parser("create", help="Create a snapshot of one or more files/folders")
    s_new.add_argument("targets", nargs="+", type=Path)
    s_new.add_argument("--label", default="pre-change")
    ssub.add_parser("list", help="List saved snapshots")
    s_res = ssub.add_parser("restore", help="Restore tracked snapshot files after SHA-256 verification")
    s_res.add_argument("snapshot_id")

    # 5. install-skills
    p_inst = sub.add_parser("install-skills", help="Install SmartBot Agent Skills for Claude Code / Codex")
    p_inst.add_argument("--target", choices=["claude", "codex", "agents", "all"], default="claude")
    p_inst.add_argument("--dir", type=Path, dest="custom_dir", help="Install into a custom directory")
    p_inst.add_argument("--overwrite", action="store_true", help="Overwrite existing SmartBot skills")

    # 6. demo
    p_demo = sub.add_parser("demo", help="Run a zero-config broken vs. fixed verification walkthrough")
    p_demo.add_argument("--lang", choices=["en", "pt"], default="en", help="Summary language (en or pt)")

    # 7. doctor
    p_doc = sub.add_parser("doctor", help="Check SmartBot installation, bundled skills, and workspace health")
    p_doc.add_argument("--relative", action="store_true", help="Show relative home path instead of absolute path")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    home: Path = args.home

    try:
        if args.command == "lessons":
            store = LessonStore(home / "lessons.jsonl")
            if args.action == "record":
                raw = args.file.read_text(encoding="utf-8") if args.file else sys.stdin.read()
                _print_json(store.record(raw))
                return 0
            if args.action == "search":
                _print_json({"query": args.query, "results": store.search(args.query, limit=args.limit)})
                return 0
            if args.action == "status":
                _print_json({"lessons": list(store.current_state().values())})
                return 0
            if args.action == "check":
                raw = args.file.read_text(encoding="utf-8") if args.file else sys.stdin.read()
                code, report = store.check_delivery(args.topic, raw)
                _print_json(report)
                return code
            if args.action == "test":
                code, report = store.run_self_tests()
                _print_json(report)
                return code

        if args.command == "verify":
            raw = args.file.read_text(encoding="utf-8") if args.file else sys.stdin.read()
            code, report = verify_delivery(raw)
            _print_json(report)
            return code

        if args.command == "impact":
            _print_json(scan_impact(args.path, symbol=args.symbol, relative_root=args.relative))
            return 0

        if args.command == "snapshot":
            snap_dir = home / "snapshots"
            if args.action == "create":
                _print_json(create_snapshot(args.targets, snap_dir, label=args.label))
                return 0
            if args.action == "list":
                _print_json({"snapshots": list_snapshots(snap_dir)})
                return 0
            if args.action == "restore":
                _print_json(restore_snapshot(args.snapshot_id, snap_dir))
                return 0

        if args.command == "install-skills":
            _print_json(install_skills(target=args.target, custom_dir=args.custom_dir, overwrite=args.overwrite))
            return 0

        if args.command == "demo":
            broken_sample = json.dumps({
                "request": {
                    "item": "release-2027-01",
                    "version": "v2",
                    "revision": "rev-2",
                    "owner": "release-bot",
                    "channel": "ops-main",
                    "mode": "delivery",
                    "returns_count": 0,
                    "parts": [
                        {
                            "id": "unit-tests",
                            "kind": "delivery",
                            "target": "repo",
                            "action": "-",
                            "criterion": "All unit tests pass",
                            "expected": "all_pass",
                        },
                        {
                            "id": "no-prod-deploy",
                            "kind": "veto",
                            "target": "prod-cluster",
                            "action": "deploy",
                            "criterion": "Do not deploy to production yet",
                            "expected": "not_deployed",
                        },
                    ],
                },
                "delivery": {
                    "item": "release-2027-01",
                    "version": "v1",
                    "revision": "rev-1",
                    "owner": "release-bot",
                    "channel": "ops-main",
                    "state": "receipt_only",
                    "parts": [
                        {
                            "id": "unit-tests",
                            "status": "proven",
                            "target": "repo",
                            "action": "-",
                            "evidence": None,
                        }
                    ],
                    "actions": [{"target": "prod-cluster", "action": "deploy"}],
                },
            })
            fixed_sample = json.dumps({
                "request": {
                    "item": "release-2027-01",
                    "version": "v2",
                    "revision": "rev-2",
                    "owner": "release-bot",
                    "channel": "ops-main",
                    "mode": "delivery",
                    "returns_count": 0,
                    "parts": [
                        {
                            "id": "unit-tests",
                            "kind": "delivery",
                            "target": "repo",
                            "action": "-",
                            "criterion": "All unit tests pass",
                            "expected": "all_pass",
                        },
                        {
                            "id": "no-prod-deploy",
                            "kind": "veto",
                            "target": "prod-cluster",
                            "action": "deploy",
                            "criterion": "Do not deploy to production yet",
                            "expected": "not_deployed",
                        },
                    ],
                },
                "delivery": {
                    "item": "release-2027-01",
                    "version": "v2",
                    "revision": "rev-2",
                    "owner": "release-bot",
                    "channel": "ops-main",
                    "state": "delivered",
                    "parts": [
                        {
                            "id": "unit-tests",
                            "status": "proven",
                            "target": "repo",
                            "action": "-",
                            "evidence": {
                                "kind": "test",
                                "source": "ci/run-482.log",
                                "excerpt": "Ran 28 tests in 0.14s - OK",
                                "observed": "all_pass",
                            },
                        },
                        {
                            "id": "no-prod-deploy",
                            "status": "proven",
                            "target": "prod-cluster",
                            "action": "deploy",
                            "evidence": {
                                "kind": "state",
                                "source": "deploy/audit.log",
                                "excerpt": "prod-cluster untouched",
                                "observed": "not_deployed",
                            },
                        },
                    ],
                    "actions": [],
                },
            })
            b_code, b_rep = verify_delivery(broken_sample)
            f_code, f_rep = verify_delivery(fixed_sample)
            sources = f_rep.get("sources_to_inspect", [])
            source_names = [s["source"] if isinstance(s, dict) else str(s) for s in sources]
            note = (
                f"Passo seguinte obrigatorio: abrir as fontes declaradas ({', '.join(source_names)}) para confirmar antes de aceitar."
                if args.lang == "pt"
                else f"Required next step: open the declared primary sources ({', '.join(source_names)}) to confirm before accepting."
            )
            _print_json({
                "demo_language": args.lang,
                "broken_delivery": {"exit_code": b_code, "decision": b_rep["decision"], "issue_count": b_rep["issue_count"], "issues": b_rep["issues"]},
                "fixed_delivery": {"exit_code": f_code, "decision": f_rep["decision"], "sources_to_inspect": sources},
                "important_note": note,
            })
            return 0

        if args.command == "doctor":
            store = LessonStore(home / "lessons.jsonl")
            test_code, test_report = store.run_self_tests()
            _print_json({
                "version": __version__,
                "python": sys.version.split()[0],
                "installed": True,
                "lessons_healthy": test_report["ok"],
                "home": str(home) if args.relative else str(home.resolve()),
                "bundled_skills": available_skills(),
                "snapshots": len(list_snapshots(home / "snapshots")),
                "lessons": test_report,
            })
            return 0 if test_code == 0 else 1
    except (LessonError, VerificationInputError, json.JSONDecodeError, ValueError, FileNotFoundError) as exc:
        _print_json({"error": str(exc)})
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
