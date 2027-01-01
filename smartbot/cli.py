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


def _markdown_text(value: str) -> str:
    """Render report values as literal text, not Markdown syntax."""
    # Character references are decoded after Markdown parsing, including
    # GFM table delimiters and autolink syntax. Keep malformed input errors
    # on one line rather than allowing control characters into the report.
    literal = "".join(ch if ch.isprintable() else ascii(ch)[1:-1] for ch in value)
    return "".join(
        f"&#{ord(ch)};" if ch in "\\|&<>`*_~[]!@#:." else ch
        for ch in literal
    )


def _print_verification_markdown(report: dict) -> None:
    print("# Verification report\n")
    if "error" in report:
        print(f"**Error:** {_markdown_text(report['error'])}")
        return
    print(f"**Decision:** `{report['decision']}`")
    print(f"\n**Issues:** {report['issue_count']}")
    if report["passed_structure"]:
        print("\n## Sources to inspect\n")
        print("| Part ID | Evidence kind | Source | Excerpt | Criterion |")
        print("| --- | --- | --- | --- | --- |")
        rows = report["sources_to_inspect"]
        columns = ("part_id", "evidence_kind", "source", "excerpt", "criterion")
    else:
        print("\n## Issues\n")
        print("| Location | Code | Detail |")
        print("| --- | --- | --- |")
        rows = report["issues"]
        columns = ("location", "code", "detail")
    for row in rows:
        print("| " + " | ".join(_markdown_text(row[col]) for col in columns) + " |")
    print(f"\n**Next step:** {report['next_step']}")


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
    p_ver.add_argument("--format", choices=["json", "md"], default="json",
                       help="Output report as JSON (default) or Markdown")

    # 3. impact
    p_imp = sub.add_parser("impact", help="Secret-safe dependency and call-site impact scan")
    p_imp.add_argument("path", type=Path, help="Repository or folder to scan")
    p_imp.add_argument("--symbol", help="Filter definitions and call-sites for an exact symbol")

    # 4. snapshot
    p_snap = sub.add_parser("snapshot", help="SHA-256 verified pre-change snapshots and rollback")
    ssub = p_snap.add_subparsers(dest="action", required=True)
    s_new = ssub.add_parser("create", help="Create a snapshot of one or more files/folders")
    s_new.add_argument("targets", nargs="+", type=Path)
    s_new.add_argument("--label", default="pre-change")
    ssub.add_parser("list", help="List saved snapshots")
    s_res = ssub.add_parser("restore", help="Restore a snapshot after SHA-256 verification")
    s_res.add_argument("snapshot_id")

    # 5. install-skills
    p_inst = sub.add_parser("install-skills", help="Install SmartBot Agent Skills for Claude Code / Codex")
    p_inst.add_argument("--target", choices=["claude", "codex", "agents", "all"], default="claude")
    p_inst.add_argument("--dir", type=Path, dest="custom_dir", help="Install into a custom directory")
    p_inst.add_argument("--overwrite", action="store_true", help="Overwrite existing SmartBot skills")

    # 6. doctor
    sub.add_parser("doctor", help="Check SmartBot installation, bundled skills, and workspace state")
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
            if args.format == "md":
                _print_verification_markdown(report)
            else:
                _print_json(report)
            return code

        if args.command == "impact":
            _print_json(scan_impact(args.path, symbol=args.symbol))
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

        if args.command == "doctor":
            store = LessonStore(home / "lessons.jsonl")
            _, test_report = store.run_self_tests()
            _print_json({
                "version": __version__,
                "python": sys.version.split()[0],
                "home": str(home.resolve()),
                "bundled_skills": available_skills(),
                "snapshots": len(list_snapshots(home / "snapshots")),
                "lessons": test_report,
            })
            return 0
    except (LessonError, VerificationInputError, json.JSONDecodeError, ValueError, FileNotFoundError) as exc:
        if args.command == "verify" and args.format == "md":
            _print_verification_markdown({"error": str(exc)})
        else:
            _print_json({"error": str(exc)})
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
