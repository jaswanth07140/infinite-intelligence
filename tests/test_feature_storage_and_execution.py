import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import code_expert
import experience
import ii_storage
import jobs
import luna_teacher
import mastery
import nova_teacher


class PrivateFeatureStorageTests(unittest.TestCase):
    def test_new_learning_modules_write_outside_the_checkout(self):
        private_state = ii_storage.state_dir()
        private_data = ii_storage.data_dir()
        state_paths = (
            code_expert.STATE, code_expert.LOG, mastery.STATE, mastery.LOG,
            experience.STATE, experience.LOG, jobs.INBOX, jobs.LOG,
            luna_teacher.LOG, luna_teacher.SERVER_LOG, nova_teacher.SERVER_LOG,
        )
        data_paths = (
            code_expert.OUT, code_expert.REPORT, experience.WORK,
            experience.REPORT, jobs.WORK, jobs.REPORT,
        )
        for path in state_paths:
            with self.subTest(path=path):
                Path(path).relative_to(private_state)
        for path in data_paths:
            with self.subTest(path=path):
                Path(path).relative_to(private_data)

    def test_legacy_private_file_migration_copies_without_deleting_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = root / "legacy.json"
            legacy.write_text('{"preserve": true}')
            with patch.dict(os.environ, {
                "II_STATE_DIR": str(root / "private-state"),
                "II_DATA_DIR": str(root / "private-data"),
            }):
                destination = ii_storage.private_file(
                    "nested/state.json", area="state", legacy=legacy
                )
                self.assertEqual(destination.read_text(), legacy.read_text())
                self.assertTrue(legacy.exists())
                if os.name == "posix":
                    self.assertEqual(destination.stat().st_mode & 0o777, 0o600)


class GeneratedCodeExecutionSafetyTests(unittest.TestCase):
    def test_code_expert_skips_generated_code_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "executed.txt"
            nl = chr(10)
            source = (
                "from pathlib import Path" + nl
                + f"Path({str(marker)!r}).write_text('ran')" + nl
                + "def solve(): return 42" + nl
            )
            with patch.dict(os.environ, {}, clear=True):
                score, failures = code_expert.judge(
                    source, ["assert solve() == 42"], []
                )
            self.assertIsNone(score)
            self.assertIn("execution disabled", failures[0])
            self.assertFalse(marker.exists())

    def test_code_expert_runs_only_after_explicit_opt_in(self):
        source = "def solve(): return 42" + chr(10)
        score, failures = code_expert.judge(
            source, ["assert solve() == 42"], [], allow_execution=True
        )
        self.assertEqual(score, 100, failures)

    def test_mastery_does_not_execute_or_award_mastery_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "executed.txt"
            source_file = root / "candidate.py"
            source_file.write_text(chr(10).join([
                "from pathlib import Path",
                f"Path({str(marker)!r}).write_text('ran')",
                "def solve(n): return 0",
                "",
            ]))
            with patch.object(mastery, "STATE", root / "state.json"):
                with patch.object(mastery, "LOG", root / "events.jsonl"):
                    with patch.dict(os.environ, {}, clear=True):
                        result = mastery.judge_code("fib", source_file)
            self.assertIsNone(result["passed"])
            self.assertEqual(result["status"], "execution_disabled")
            self.assertFalse(marker.exists())
            self.assertFalse((root / "state.json").exists())


class TeacherIdentityTests(unittest.TestCase):
    def test_nova_remote_server_requires_exact_pinned_model_path(self):
        model = "/models/nova-14b.gguf"
        missing = Path("/missing/nova-14b.gguf")
        with patch.object(nova_teacher, "NOVA_GGUF", missing):
            with patch.object(nova_teacher, "_server_model", return_value=model):
                with patch.dict(os.environ, {"NOVA_EXPECTED_MODEL_PATH": ""}, clear=False):
                    self.assertFalse(nova_teacher._ready())
                with patch.dict(os.environ, {"NOVA_EXPECTED_MODEL_PATH": model}, clear=False):
                    self.assertTrue(nova_teacher._ready())

    def test_luna_rejects_healthy_server_with_different_model(self):
        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload
            def __enter__(self):
                return self
            def __exit__(self, *_):
                return False
            def read(self):
                import json
                return json.dumps(self.payload).encode()

        responses = [
            FakeResponse({"status": "ok"}),
            FakeResponse({"model_path": "/models/not-luna.gguf"}),
        ]
        with patch.object(luna_teacher, "LUNA_GGUF", Path("/models/luna-7b.gguf")):
            with patch.object(luna_teacher.urllib.request, "urlopen", side_effect=responses):
                self.assertFalse(luna_teacher._server_up())


if __name__ == "__main__":
    unittest.main()
