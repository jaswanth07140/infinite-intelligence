import io
import json
import unittest
from types import SimpleNamespace

from eval_battery import run_brain


class FakeBrain:
    label = "fake"
    model = "deterministic"

    def __init__(self, answer):
        self.answer = answer
        self.pace = 0

    def ask(self, prompt, max_tokens, temperature, timeout):
        return self.answer


class EvaluationMetricsTests(unittest.TestCase):
    def test_skipped_code_checks_are_not_counted_as_model_failures(self):
        question = {
            "id": "code-example",
            "category": "code",
            "prompt": "Write a function.",
            "expected": "A function passing checks.",
            "check": {"type": "code_test", "test_code": "assert add(2, 3) == 5"},
            "max_tokens": 100,
        }
        args = SimpleNamespace(
            pace=0, max_tokens=None, temp=0, timeout=2,
            allow_code_execution=False,
        )
        output = io.StringIO()
        metrics = run_brain(
            FakeBrain("def add(a, b): return a + b"),
            [question], args, "test-run", output,
        )
        self.assertEqual(metrics["passed"], 0)
        self.assertEqual(metrics["failed"], 0)
        self.assertEqual(metrics["skipped"], 1)
        self.assertEqual(metrics["categories"]["code"]["skipped"], 1)
        row = json.loads(output.getvalue())
        self.assertIsNone(row["pass"])
        self.assertEqual(row["status"], "SKIP")

    def test_category_accuracy_excludes_skipped_items(self):
        questions = [
            {
                "id": "math-answer", "category": "math", "prompt": "What is 6 x 7?",
                "expected": "42", "check": {"type": "numeric", "value": 42},
                "max_tokens": 32,
            },
            {
                "id": "code-answer", "category": "code", "prompt": "Write code.",
                "expected": "code passes", "check": {
                    "type": "code_test", "test_code": "assert add(1, 1) == 2"
                }, "max_tokens": 64,
            },
        ]
        metrics = run_brain(
            FakeBrain("42"),
            questions,
            SimpleNamespace(pace=0, max_tokens=None, temp=0, timeout=2,
                            allow_code_execution=False),
            "category-test", io.StringIO(),
        )
        self.assertEqual(metrics["passed"], 1)
        self.assertEqual(metrics["failed"], 0)
        self.assertEqual(metrics["skipped"], 1)
        self.assertEqual(metrics["categories"]["math"]["passed"], 1)
        self.assertEqual(metrics["categories"]["code"]["skipped"], 1)


if __name__ == "__main__":
    unittest.main()
