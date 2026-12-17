import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import spark


class GenesisReadPrivacyTests(unittest.TestCase):
    def test_sensitive_file_is_not_read_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            secret = Path(td) / ".env"
            secret.write_text("API_TOKEN=never-share-this")
            with patch.dict(os.environ, {}, clear=True):
                result = spark.read_any(secret)
            self.assertEqual(result["error"], "PermissionError")
            self.assertNotIn("never-share-this", str(result))

    def test_sensitive_file_requires_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as td:
            secret = Path(td) / "credentials.json"
            secret.write_text('{"token":"owner-secret"}')
            with patch.dict(os.environ, {"II_ALLOW_SENSITIVE_READS": "1"}):
                self.assertIn("owner-secret", spark.read_any(secret))

    def test_existing_files_skips_symlinks_and_credential_names(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            regular = root / "summary.py"
            regular.write_text("answer = 42\n")
            secret = root / "api-key.py"
            secret.write_text("SECRET_VALUE = 'private'\n")
            linked = root / "linked.py"
            try:
                linked.symlink_to(regular)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are unavailable")
            with patch.object(spark, "SELF", root), \
                 patch.dict(os.environ, {}, clear=True):
                files = spark.existing_files()
            self.assertIn("summary.py", files)
            self.assertNotIn("api-key.py", files)
            self.assertNotIn("linked.py", files)
            self.assertNotIn("private", str(files))

    def test_large_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "large.txt"
            path.write_text("x" * 1_000_001)
            with patch.dict(os.environ, {}, clear=True):
                result = spark.read_any(path)
            self.assertEqual(result["error"], "ValueError")
            self.assertIn("1 MB", result["detail"])


if __name__ == "__main__":
    unittest.main()
