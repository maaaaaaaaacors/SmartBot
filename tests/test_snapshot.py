from pathlib import Path
import tempfile
import unittest

from smartbot.snapshot import create_snapshot, list_snapshots, restore_snapshot


class TestSnapshot(unittest.TestCase):
    def test_create_list_and_restore_with_sha256_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / "snaps"
            cfg = root / "app.json"
            folder = root / "mod"
            folder.mkdir()
            cfg.write_text('{"mode": "safe"}\n', encoding="utf-8")
            (folder / "a.txt").write_text("original", encoding="utf-8")

            mf = create_snapshot([cfg, folder], store, label="pre-upgrade")
            snap_id = mf["snapshot_id"]
            self.assertEqual(len(list_snapshots(store)), 1)

            # Mutate files destructively
            cfg.write_text('{"mode": "broken"}\n', encoding="utf-8")
            (folder / "a.txt").write_text("corrupted", encoding="utf-8")

            restored = restore_snapshot(snap_id, store)
            self.assertTrue(restored["verified"])
            self.assertEqual(cfg.read_text(encoding="utf-8"), '{"mode": "safe"}\n')
            self.assertEqual((folder / "a.txt").read_text(encoding="utf-8"), "original")

    def test_corrupted_snapshot_fails_integrity_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / "snaps"
            cfg1 = root / "first.json"
            cfg2 = root / "second.json"
            cfg1.write_text("v1", encoding="utf-8")
            cfg2.write_text("v1", encoding="utf-8")
            mf = create_snapshot([cfg1, cfg2], store, label="test")
            snap_id = mf["snapshot_id"]
            cfg1.write_text("modified-1", encoding="utf-8")
            cfg2.write_text("modified-2", encoding="utf-8")
            # Tamper with second stored file; first must NOT be overwritten before full verification
            stored_second = store / snap_id / "files" / "1" / "second.json"
            stored_second.write_text("tampered", encoding="utf-8")
            with self.assertRaises(ValueError):
                restore_snapshot(snap_id, store, verify_hashes=True)
            self.assertEqual(cfg1.read_text(encoding="utf-8"), "modified-1")

    def test_snapshot_parent_of_store_and_same_second_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / ".smartbot" / "snapshots"
            app = root / "app.txt"
            app.write_text("v1", encoding="utf-8")

            mf1 = create_snapshot([root], store, label="same")
            mf2 = create_snapshot([root], store, label="same")
            self.assertNotEqual(mf1["snapshot_id"], mf2["snapshot_id"])

            app.write_text("broken", encoding="utf-8")
            restore_snapshot(mf1["snapshot_id"], store)
            self.assertEqual(app.read_text(encoding="utf-8"), "v1")
            # Snapshot store itself must remain intact after restoring parent dir
            self.assertEqual(len(list_snapshots(store)), 2)

    def test_snapshot_preserves_git_and_rejects_symlinks_and_extra_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / ".smartbot" / "snapshots"
            git_dir = root / ".git"
            git_dir.mkdir()
            (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            (root / "app.txt").write_text("v1", encoding="utf-8")

            mf = create_snapshot([root], store, label="git-safe")
            snap_id = mf["snapshot_id"]

            # Simulate a newer commit inside .git after snapshot
            (git_dir / "newer_commit_obj").write_text("keep-me", encoding="utf-8")
            (root / "app.txt").write_text("v2", encoding="utf-8")

            restore_snapshot(snap_id, store)
            self.assertEqual((root / "app.txt").read_text(encoding="utf-8"), "v1")
            self.assertTrue((git_dir / "newer_commit_obj").is_file())

            # Inject unverified extra file inside snapshot dir -> must reject
            extra = store / snap_id / "files" / "0" / root.name / "injected.txt"
            extra.write_text("evil", encoding="utf-8")
            with self.assertRaises(ValueError):
                restore_snapshot(snap_id, store)
            extra.unlink()

            # Replace destination file with a symlink -> must refuse to overwrite symlink target
            outside = root / ".git" / "outside_target.txt"
            outside.write_text("untouched", encoding="utf-8")
            (root / "app.txt").unlink()
            (root / "app.txt").symlink_to(outside)
            with self.assertRaises(ValueError):
                restore_snapshot(snap_id, store)
            self.assertEqual(outside.read_text(encoding="utf-8"), "untouched")


if __name__ == "__main__":
    unittest.main()
