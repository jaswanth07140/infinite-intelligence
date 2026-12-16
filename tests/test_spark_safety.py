import tempfile
import unittest
from pathlib import Path

import spark


class SparkSafetyTests(unittest.TestCase):
    def test_parse_strips_path_traversal_from_filename(self):
        result = spark.parse('{"file":"../../safe_name.py","code":"print(1)"}')
        self.assertEqual(result["file"], "safe_name.py")

    def test_parse_rejects_unsupported_extension(self):
        with self.assertRaises(ValueError):
            spark.parse('{"file":"payload.sh","code":"echo unsafe"}')

    def test_parse_rejects_shell_fence(self):
        with self.assertRaises(ValueError):
            spark.parse("```bash\necho unsafe\n```")

    def test_generated_execution_is_off_by_default(self):
        self.assertFalse(spark.ALLOW_GENERATED_EXECUTION)

    def test_read_any_allows_project_readme(self):
        result = spark.read_any("README.md")
        self.assertIsInstance(result, str)
        self.assertIn("Infinite Intelligence", result)

    def test_read_any_rejects_outside_project(self):
        with tempfile.NamedTemporaryFile() as outside:
            result = spark.read_any(outside.name)
        self.assertIsInstance(result, dict)
        self.assertIn("error", result)

    def test_read_any_rejects_sensitive_filename(self):
        result = spark.read_any("lifetime_memory.json")
        self.assertEqual(result, {"error": "path is not readable"})


if __name__ == "__main__":
    unittest.main()
