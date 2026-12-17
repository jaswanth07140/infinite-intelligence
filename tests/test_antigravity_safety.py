import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import antigravity


class AntigravitySafetyTests(unittest.TestCase):
    def test_command_parser_rejects_shell_operators(self):
        for value in (
            "python3 task.py; rm -rf .",
            "echo hi | cat",
            "python3 $(touch owned)",
            "echo hi > output.txt",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                antigravity._command_argv(value)

    def test_command_parser_returns_argv(self):
        self.assertEqual(
            antigravity._command_argv('python3 "folder with spaces/task.py"'),
            ["python3", "folder with spaces/task.py"],
        )

    def test_automation_add_stores_argv_not_shell_command(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "automations.json"
            with patch.object(antigravity, "AUTOMATIONS", path):
                result = antigravity.automation_add("daily", 15, "python3 life.py morning")
                self.assertEqual(result["argv"], ["python3", "life.py", "morning"])
                self.assertNotIn('"command"', path.read_text())

    def test_automation_runner_never_uses_shell(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "automations.json"
            path.write_text(json.dumps({"jobs": [{
                "name": "daily", "every_minutes": 15,
                "argv": ["python3", "--version"], "last_run": None, "runs": []
            }]}))
            with patch.object(antigravity, "AUTOMATIONS", path), \
                 patch.object(antigravity, "record_artifact"), \
                 patch.object(antigravity.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = "Python\n"
                run.return_value.stderr = ""
                result = antigravity.automations_run_due(now=1000)
                self.assertTrue(result[0]["ok"])
                self.assertFalse(run.call_args.kwargs.get("shell", False))


if __name__ == "__main__":
    unittest.main()
