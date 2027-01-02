"""SHA-256 verified pre-change snapshots and non-destructive tracked-file rollback.

Before risky edits, creates a timestamped snapshot with a SHA-256 manifest.
- Never snapshots or overwrites `.git` (root or nested), symlinks, or sensitive secret files (`.env`, keys).
- Pass 1 verifies path confinement, ancestor symlinks, exact snapshot inventory, and SHA-256 hashes before any write.
- Pass 2 restores ONLY tracked manifest files atomically with automatic rollback if a partial write fails,
  preserving nested `.git` folders, symlinks, empty directories, and untracked files untouched.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
from typing import Any

PROTECTED_DIR_NAMES = {".git"}
SENSITIVE_FILE_RE = re.compile(
    r"(?:^|/)(?:\.env(?:\.[^/]+)?|id_rsa(?:\.pub)?|id_ed25519(?:\.pub)?|.*\.(?:pem|key|p12|pfx)|"
    r".*(?:secret|credential|password|token).*)$",
    re.IGNORECASE,
)
SAFE_SNAP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,120}$")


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
    """Return True if path itself or any non-system parent component is a symlink."""
    if path.is_symlink():
        return True
    abs_path = Path(os.path.abspath(str(path)))
    for parent in abs_path.parents:
        if str(parent) in {"/", "/var", "/tmp", "/etc"}:
            break
        if parent.is_symlink():
            return True
    return False


def _contains_protected_part(path: Path) -> bool:
    return any(part in PROTECTED_DIR_NAMES for part in path.parts)


def _is_sensitive_name(name: str) -> bool:
    return bool(SENSITIVE_FILE_RE.search(name))


def _validate_safe_rel(rel: str) -> PurePosixPath:
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel:
        raise ValueError(f"unsafe relative path in manifest: {rel!r}")
    p = PurePosixPath(rel)
    if any(part in {"", ".", ".."} or part in PROTECTED_DIR_NAMES for part in p.parts):
        raise ValueError(f"unsafe path segment in manifest: {rel!r}")
    return p


def _check_descendant_no_symlinks(root: Path, rel: PurePosixPath) -> None:
    cur = root
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"refusing to traverse or overwrite symlink destination: {cur}")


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


def create_snapshot(
    targets: list[Path],
    store_dir: Path,
    label: str = "pre-change",
    include_sensitive: bool = False,
) -> dict[str, Any]:
    """Copy target files/directories into a timestamped snapshot with SHA-256 hashes."""
    if not targets:
        raise ValueError("at least one target path is required")
    if _has_symlink_component(store_dir):
        raise ValueError(f"refusing symlink snapshot store directory: {store_dir}")
    resolved_store = store_dir.resolve()

    resolved_targets: list[Path] = []
    for raw_target in targets:
        if _has_symlink_component(raw_target):
            raise ValueError(f"refusing to snapshot symlink target: {raw_target}")
        target = raw_target.resolve()
        if not target.exists():
            raise FileNotFoundError(f"target does not exist: {raw_target}")
        if _is_relative_to(target, resolved_store):
            raise ValueError(f"cannot snapshot inside snapshot store directory: {raw_target}")
        if _contains_protected_part(target):
            raise ValueError(f"refusing to snapshot protected VCS directory: {raw_target}")
        if target.is_file() and not include_sensitive and _is_sensitive_name(target.name):
            raise ValueError(f"refusing to snapshot sensitive secret file by default: {target.name}")
        resolved_targets.append(target)

    safe_label = "".join(c if c.isalnum() or c in "-_" else "-" for c in label).strip("-") or "snap"
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snap_id, snap_dir = _allocate_snap_dir(resolved_store, stamp, safe_label)
    files_dir = snap_dir / "files"

    skipped_sensitive: list[str] = []
    skipped_protected: list[str] = []

    def _ignore_unsafe(dirpath: str, names: list[str]) -> set[str]:
        base = Path(dirpath).resolve()
        ignored: set[str] = set()
        for name in names:
            raw_child = base / name
            if name in PROTECTED_DIR_NAMES or raw_child.is_symlink():
                ignored.add(name)
                skipped_protected.append(name)
                continue
            if not include_sensitive and raw_child.is_file() and _is_sensitive_name(name):
                ignored.add(name)
                skipped_sensitive.append(name)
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
        "skipped_sensitive": sorted(set(skipped_sensitive)),
        "skipped_protected_count": len(skipped_protected),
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


def restore_snapshot(
    snapshot_id: str,
    store_dir: Path,
    verify_hashes: bool = True,
    allowed_root: Path | None = None,
) -> dict[str, Any]:
    """Verify full snapshot inventory, confinement, symlinks & hashes BEFORE writing anything.

    Pass 2 restores ONLY tracked manifest files atomically (with automatic rollback on partial write error),
    leaving root/nested `.git`, symlinks, empty directories, and untracked files untouched.
    """
    if not isinstance(snapshot_id, str) or not SAFE_SNAP_ID_RE.fullmatch(snapshot_id):
        raise ValueError(f"invalid snapshot id: {snapshot_id!r}")
    if _has_symlink_component(store_dir):
        raise ValueError(f"refusing symlink snapshot store directory: {store_dir}")

    resolved_store = store_dir.resolve()
    snap_dir = resolved_store / snapshot_id
    if snap_dir.is_symlink() or not _is_relative_to(snap_dir.resolve(), resolved_store):
        raise ValueError(f"snapshot path escapes store directory: {snapshot_id}")
    mf = snap_dir / "manifest.json"
    if not mf.is_file() or mf.is_symlink():
        raise FileNotFoundError(f"snapshot not found: {snapshot_id}")

    manifest = json.loads(mf.read_text(encoding="utf-8"))
    if type(manifest) is not dict or type(manifest.get("entries")) is not list:
        raise ValueError("malformed snapshot manifest")
    files_dir = (snap_dir / "files").resolve()
    confine_root = allowed_root.resolve() if allowed_root is not None else None

    # Pass 1: Build exact verified copy plan (src_file, dst_file) before touching disk
    copy_plan: list[tuple[Path, Path]] = []
    restored_targets: list[str] = []

    for item in manifest["entries"]:
        if type(item) is not dict or "stored_rel" not in item or "original_path" not in item or "kind" not in item:
            raise ValueError("malformed snapshot manifest entry")

        stored_rel = _validate_safe_rel(item["stored_rel"])
        src = files_dir.joinpath(*stored_rel.parts)
        if _has_symlink_component(src) or not _is_relative_to(src.resolve(), files_dir):
            raise ValueError(f"snapshot source escapes files directory or is symlink: {item['stored_rel']}")

        orig_raw = Path(item["original_path"])
        if not orig_raw.is_absolute():
            raise ValueError(f"manifest original_path must be absolute: {orig_raw}")
        if _contains_protected_part(orig_raw) or _has_symlink_component(orig_raw):
            raise ValueError(f"refusing unsafe or symlink destination: {orig_raw}")
        if confine_root is not None and not _is_relative_to(Path(os.path.abspath(str(orig_raw))), confine_root):
            raise ValueError(f"destination escapes allowed_root ({confine_root}): {orig_raw}")

        if item["kind"] == "file":
            if not src.is_file():
                raise FileNotFoundError(f"missing snapshot file: {item['stored_rel']}")
            if verify_hashes and _sha256(src) != item.get("sha256"):
                raise ValueError(f"SHA-256 integrity mismatch for {item['stored_rel']}")
            if orig_raw.exists() and orig_raw.is_dir():
                raise ValueError(f"destination is a directory where file expected: {orig_raw}")
            copy_plan.append((src, orig_raw))
            restored_targets.append(str(orig_raw))
        elif item["kind"] == "dir":
            if not src.is_dir():
                raise FileNotFoundError(f"missing snapshot directory: {item['stored_rel']}")
            file_hashes = item.get("file_hashes")
            if type(file_hashes) is not dict:
                raise ValueError("malformed file_hashes in manifest")
            actual_files: set[str] = set()
            for p in src.rglob("*"):
                if p.is_symlink():
                    raise ValueError(f"unexpected symlink in snapshot: {p.relative_to(src)}")
                if p.is_file():
                    actual_files.add(p.relative_to(src).as_posix())
            expected_files = set(file_hashes.keys())
            if actual_files != expected_files:
                extra = sorted(actual_files - expected_files)
                missing = sorted(expected_files - actual_files)
                raise ValueError(f"snapshot inventory mismatch (extra={extra}, missing={missing})")

            for rel in sorted(expected_files):
                rel_p = _validate_safe_rel(rel)
                src_file = src.joinpath(*rel_p.parts)
                if not src_file.is_file() or _has_symlink_component(src_file):
                    raise ValueError(f"invalid snapshot source file: {rel}")
                if verify_hashes and _sha256(src_file) != file_hashes[rel]:
                    raise ValueError(f"SHA-256 integrity mismatch for {item['stored_rel']}/{rel}")
                _check_descendant_no_symlinks(orig_raw, rel_p)
                dst_file = orig_raw.joinpath(*rel_p.parts)
                if dst_file.exists() and dst_file.is_dir():
                    raise ValueError(f"destination path is a directory where file expected: {dst_file}")
                copy_plan.append((src_file, dst_file))
            restored_targets.append(str(orig_raw))
        else:
            raise ValueError(f"unknown snapshot entry kind: {item['kind']}")

    # Pass 2: Atomic per-file replacement with rollback on partial failure; NEVER deletes untracked items!
    applied_backups: list[tuple[Path, Path | None]] = []
    with tempfile.TemporaryDirectory(prefix="smartbot-restore-") as staging:
        stage_dir = Path(staging)
        try:
            for idx, (src_file, dst_file) in enumerate(copy_plan):
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                backup_copy: Path | None = None
                if dst_file.exists():
                    backup_copy = stage_dir / f"orig_{idx}"
                    shutil.copy2(dst_file, backup_copy)
                tmp_target = dst_file.parent / f".smartbot-tmp-{os.getpid()}-{idx}"
                try:
                    shutil.copy2(src_file, tmp_target)
                    os.replace(tmp_target, dst_file)
                finally:
                    if tmp_target.exists():
                        tmp_target.unlink()
                applied_backups.append((dst_file, backup_copy))
        except Exception:
            # Roll back already-modified files cleanly
            for dst_file, backup_copy in reversed(applied_backups):
                try:
                    if backup_copy is not None and backup_copy.is_file():
                        shutil.copy2(backup_copy, dst_file)
                    elif dst_file.exists():
                        dst_file.unlink()
                except OSError:
                    pass
            raise

    return {
        "snapshot_id": snapshot_id,
        "restored": restored_targets,
        "restored_files_count": len(copy_plan),
        "preserved_untracked": True,
        "verified": verify_hashes,
    }
