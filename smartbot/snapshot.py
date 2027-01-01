"""SHA-256 verified pre-change snapshots and one-command rollback for AI agents.

Before any destructive edit, migration, or bulk update, an agent creates a
timestamped snapshot with a SHA-256 manifest so rollback is deterministic.
Never snapshots or overwrites `.git` metadata, refuses symlink targets, and
verifies the exact file inventory + SHA-256 hashes before writing anything.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

PROTECTED_DIR_NAMES = {".git"}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_relative_to(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _has_symlink_component(path: Path) -> bool:
    if path.is_symlink():
        return True
    for parent in path.parents:
        if parent.is_symlink():
            return True
    return False


def _allocate_snap_dir(store_dir: Path, stamp: str, safe_label: str) -> tuple[str, Path]:
    store_dir.mkdir(parents=True, exist_ok=True)
    for seq in range(1, 1000):
        snap_id = f"{stamp}-{safe_label}" if seq == 1 else f"{stamp}-{safe_label}-{seq}"
        candidate = store_dir / snap_id
        try:
            (candidate / "files").mkdir(parents=True, exist_ok=False)
            return snap_id, candidate
        except FileExistsError:
            continue
    raise RuntimeError("could not allocate a unique snapshot id")


def create_snapshot(targets: list[Path], store_dir: Path, label: str = "pre-change") -> dict[str, Any]:
    """Copy target files/directories into a timestamped snapshot with SHA-256 hashes."""
    if not targets:
        raise ValueError("at least one target path is required")
    resolved_store = store_dir.resolve()
    resolved_targets: list[Path] = []
    for raw_target in targets:
        if raw_target.is_symlink():
            raise ValueError(f"refusing to snapshot symlink target: {raw_target}")
        target = raw_target.resolve()
        if not target.exists():
            raise FileNotFoundError(f"target does not exist: {raw_target}")
        if _is_relative_to(target, resolved_store):
            raise ValueError(f"cannot snapshot inside snapshot store directory: {raw_target}")
        if target.name in PROTECTED_DIR_NAMES or any(p.name in PROTECTED_DIR_NAMES for p in target.parents):
            raise ValueError(f"refusing to snapshot protected VCS directory: {raw_target}")
        resolved_targets.append(target)

    safe_label = "".join(c if c.isalnum() or c in "-_" else "-" for c in label).strip("-") or "snap"
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snap_id, snap_dir = _allocate_snap_dir(resolved_store, stamp, safe_label)
    files_dir = snap_dir / "files"

    def _ignore_unsafe(dirpath: str, names: list[str]) -> set[str]:
        base = Path(dirpath).resolve()
        ignored: set[str] = set()
        for name in names:
            raw_child = base / name
            if name in PROTECTED_DIR_NAMES or raw_child.is_symlink():
                ignored.add(name)
                continue
            candidate = raw_child.resolve()
            if candidate == resolved_store or _is_relative_to(candidate, resolved_store):
                ignored.add(name)
        return ignored

    manifest_entries: list[dict[str, Any]] = []
    for idx, target in enumerate(resolved_targets):
        if target.is_file():
            rel_store = f"{idx}/{target.name}"
            dest = files_dir / rel_store
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, dest)
            manifest_entries.append({
                "kind": "file",
                "original_path": str(target),
                "stored_rel": rel_store,
                "sha256": _sha256(dest),
            })
        elif target.is_dir():
            rel_store = f"{idx}/{target.name}"
            dest = files_dir / rel_store
            shutil.copytree(target, dest, symlinks=False, ignore=_ignore_unsafe)
            hashes = {
                p.relative_to(dest).as_posix(): _sha256(p)
                for p in sorted(dest.rglob("*"))
                if p.is_file() and not p.is_symlink()
            }
            manifest_entries.append({
                "kind": "dir",
                "original_path": str(target),
                "stored_rel": rel_store,
                "file_hashes": hashes,
            })

    manifest = {
        "snapshot_id": snap_id,
        "created_at": stamp,
        "label": safe_label,
        "entries": manifest_entries,
    }
    (snap_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def list_snapshots(store_dir: Path) -> list[dict[str, Any]]:
    """List available snapshots sorted newest first."""
    if not store_dir.exists():
        return []
    out: list[dict[str, Any]] = []
    for entry in sorted(store_dir.iterdir(), reverse=True):
        mf = entry / "manifest.json"
        if mf.is_file():
            data = json.loads(mf.read_text(encoding="utf-8"))
            out.append({
                "snapshot_id": data["snapshot_id"],
                "created_at": data["created_at"],
                "label": data["label"],
                "entry_count": len(data["entries"]),
            })
    return out


def restore_snapshot(snapshot_id: str, store_dir: Path, verify_hashes: bool = True) -> dict[str, Any]:
    """Verify full snapshot inventory, hashes, and destination safety BEFORE writing anything."""
    resolved_store = store_dir.resolve()
    snap_dir = resolved_store / snapshot_id
    mf = snap_dir / "manifest.json"
    if not mf.is_file():
        raise FileNotFoundError(f"snapshot not found: {snapshot_id}")

    manifest = json.loads(mf.read_text(encoding="utf-8"))
    files_dir = snap_dir / "files"

    # Pass 1: Validate every stored entry, exact directory inventory, SHA-256 hashes, and safe destinations
    for item in manifest["entries"]:
        src = files_dir / item["stored_rel"]
        orig_raw = Path(item["original_path"])
        if orig_raw.is_symlink() or _has_symlink_component(orig_raw):
            raise ValueError(f"refusing to restore onto symlink destination: {orig_raw}")
        if src.is_symlink():
            raise ValueError(f"refusing to restore symlink from snapshot: {item['stored_rel']}")

        if item["kind"] == "file":
            if not src.is_file():
                raise FileNotFoundError(f"missing snapshot file: {item['stored_rel']}")
            if verify_hashes and _sha256(src) != item["sha256"]:
                raise ValueError(f"SHA-256 integrity mismatch for {item['stored_rel']}")
        elif item["kind"] == "dir":
            if not src.is_dir():
                raise FileNotFoundError(f"missing snapshot directory: {item['stored_rel']}")
            actual_files: set[str] = set()
            for p in src.rglob("*"):
                if p.is_symlink():
                    raise ValueError(f"unexpected symlink in snapshot: {p.relative_to(src)}")
                if p.is_file():
                    actual_files.add(p.relative_to(src).as_posix())
            expected_files = set(item["file_hashes"].keys())
            if actual_files != expected_files:
                extra = sorted(actual_files - expected_files)
                missing = sorted(expected_files - actual_files)
                raise ValueError(f"snapshot inventory mismatch (extra={extra}, missing={missing})")
            if verify_hashes:
                for rel, expected_hash in item["file_hashes"].items():
                    if _sha256(src / rel) != expected_hash:
                        raise ValueError(f"SHA-256 integrity mismatch for {item['stored_rel']}/{rel}")
            # Also ensure no destination file path inside orig is a symlink to elsewhere
            if orig_raw.exists() and orig_raw.is_dir():
                for rel in expected_files:
                    dst_check = orig_raw / rel
                    if dst_check.is_symlink():
                        raise ValueError(f"refusing to overwrite symlink destination: {dst_check}")
        else:
            raise ValueError(f"unknown snapshot entry kind: {item['kind']}")

    # Pass 2: Restore only verified entries, preserving `.git` and snapshot store
    restored: list[str] = []
    for item in manifest["entries"]:
        src = files_dir / item["stored_rel"]
        orig = Path(item["original_path"])
        if item["kind"] == "file":
            orig.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, orig)
            restored.append(str(orig))
        elif item["kind"] == "dir":
            orig.mkdir(parents=True, exist_ok=True)
            for child in list(orig.iterdir()):
                if child.name in PROTECTED_DIR_NAMES:
                    continue
                if child.is_symlink():
                    child.unlink()
                    continue
                c_res = child.resolve()
                if c_res == resolved_store or _is_relative_to(resolved_store, c_res):
                    continue
                if child.is_dir():
                    shutil.rmtree(child)
                else:
                    child.unlink()
            for rel in sorted(item["file_hashes"].keys()):
                dst_item = orig / rel
                dst_item.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src / rel, dst_item)
            restored.append(str(orig))

    return {"snapshot_id": snapshot_id, "restored": restored, "verified": verify_hashes}
