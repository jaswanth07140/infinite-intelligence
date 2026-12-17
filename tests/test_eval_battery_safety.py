import os
import tempfile
import unittest
from pathlib import Path

from eval_battery import score_code_test


class EvaluationExecutionSafetyTests(unittest.TestCase):
    def test_generated_code_is_not_executed_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            marker = Path(td) / "executed.txt"
            answer = (
                "from pathlib import Path\n"
                + f"Path({str(marker)!r}).write_text('ran')\n"
                + "def answer(): return 1\n"
            )
            passed, detail = score_code_test(
                answer, {"test_code": "assert answer() == 1"}
            )
            self.assertIsNone(passed)
            self.assertIn("disabled", detail)
            self.assertFalse(marker.exists())

    def test_code_test_runs_only_when_explicitly_enabled(self):
        answer = "def answer(): return 42\n"
        passed, detail = score_code_test(
            answer, {"test_code": "assert answer() == 42"},
            allow_execution=True,
        )
        self.assertTrue(passed, detail)


if __name__ == "__main__":
    unittest.main()
