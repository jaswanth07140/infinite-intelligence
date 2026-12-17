import unittest

from tools.repo_hygiene import classify_tracked_path


class RepoHygieneTests(unittest.TestCase):
    def test_runtime_directories_are_flagged(self):
        for path in (
            "self/generated.py", "experience/nurse/shift1.txt",
            "jobs/chef/task1.txt", "code_expert/fib/attempt1.py",
        ):
            with self.subTest(path=path):
                self.assertEqual(
                    classify_tracked_path(path), "generated_or_runtime_directory"
                )

    def test_runtime_state_and_logs_are_flagged(self):
        for path in (
            "lifetime_memory.json", "mastery_state.json",
            "antigravity_artifacts.jsonl", "nested/provenance.jsonl",
        ):
            with self.subTest(path=path):
                self.assertEqual(
                    classify_tracked_path(path), "runtime_state_or_log"
                )

    def test_normal_source_files_are_not_flagged(self):
        for path in ("agent.py", "spark.py", "tests/test_agent_paths.py"):
            with self.subTest(path=path):
                self.assertIsNone(classify_tracked_path(path))


if __name__ == "__main__":
    unittest.main()
