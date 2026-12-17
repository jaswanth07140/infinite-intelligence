import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ii_storage


class PrivateStorageTests(unittest.TestCase):
    def test_private_file_migrates_legacy_copy_once(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            legacy = root / "legacy.json"
            legacy.write_text('{"old": true}')
            with patch.dict(os.environ, {"II_STATE_DIR": str(root / "private")}):
                target = ii_storage.private_file("state.json", legacy=legacy)
                self.assertEqual(target.read_text(), '{"old": true}')
                target.write_text('{"new": true}')
                legacy.write_text('{"changed": true}')
                self.assertEqual(
                    ii_storage.private_file("state.json", legacy=legacy).read_text(),
                    '{"new": true}',
                )

    def test_private_file_does_not_follow_legacy_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            secret = root / "secret.txt"
            secret.write_text("do not copy")
            link = root / "legacy.txt"
            try:
                link.symlink_to(secret)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are not available")
            with patch.dict(os.environ, {"II_STATE_DIR": str(root / "private")}):
                target = ii_storage.private_file("copy.txt", legacy=link)
                self.assertFalse(target.exists())

    def test_private_paths_reject_parent_traversal(self):
        with tempfile.TemporaryDirectory() as td, patch.dict(
            os.environ, {"II_STATE_DIR": td}
        ):
            with self.assertRaises(ValueError):
                ii_storage.private_file("../escape.txt")

    def test_atomic_write_sets_private_permissions(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "nested" / "state.json"
            ii_storage.atomic_write_text(path, "private")
            self.assertEqual(path.read_text(), "private")
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_private_directory_copies_regular_files_and_skips_links(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            legacy = root / "legacy"
            legacy.mkdir()
            (legacy / "saved.txt").write_text("saved")
            (legacy / "sub").mkdir()
            (legacy / "sub" / "data.txt").write_text("nested")
            try:
                (legacy / "link.txt").symlink_to(root / "missing")
            except (OSError, NotImplementedError):
                pass
            with patch.dict(os.environ, {"II_DATA_DIR": str(root / "private")}):
                target = ii_storage.private_directory("workspace", area="data", legacy=legacy)
                self.assertEqual((target / "saved.txt").read_text(), "saved")
                self.assertEqual((target / "sub" / "data.txt").read_text(), "nested")
                self.assertFalse((target / "link.txt").exists())


if __name__ == "__main__":
    unittest.main()
