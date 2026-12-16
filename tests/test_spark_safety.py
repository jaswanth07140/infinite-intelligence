import io
import json
import tempfile
import unittest
from unittest.mock import patch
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


    def test_strict_agent_parser_rejects_plain_prose(self):
        with self.assertRaisesRegex(ValueError, "structured JSON"):
            spark.parse("I will inspect the project now.", strict=True)

    def test_strict_agent_parser_rejects_malformed_json(self):
        with self.assertRaisesRegex(ValueError, "structured JSON"):
            spark.parse('{"tool": "write_file",}', strict=True)

    def test_strict_agent_parser_rejects_empty_completion(self):
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            spark.parse('{"done": ""}', strict=True)

    def test_strict_agent_parser_requires_object_tool_args(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            spark.parse('{"tool": "write_file", "args": ["bad"]}', strict=True)

    def test_strict_agent_parser_accepts_structured_tool(self):
        parsed = spark.parse('{"tool": "read_file", "args": {"path": "README.md"}}', strict=True)
        self.assertEqual(parsed["tool"], "read_file")
        self.assertEqual(parsed["args"]["path"], "README.md")

    def test_strict_agent_parser_accepts_python_fence(self):
        parsed = spark.parse("```python\nprint('safe')\n```", strict=True)
        self.assertEqual(parsed["file"], "created.py")
        self.assertIn("print('safe')", parsed["code"])
    def test_read_any_allows_project_readme(self):
        result = spark.read_any("README.md")
        self.assertIsInstance(result, str)
        self.assertIn("Infinite Intelligence", result)

    def test_read_any_rejects_outside_project(self):
        with tempfile.NamedTemporaryFile() as outside:
            result = spark.read_any(outside.name)
        self.assertIsInstance(result, dict)
        self.assertIn("error", result)

    def test_existing_files_skips_symlinks_and_missing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = spark.SELF
            try:
                spark.SELF = Path(tmp) / "missing"
                self.assertEqual(spark.existing_files(), {})
                spark.SELF.mkdir()
                outside = Path(tmp) / "outside.py"
                outside.write_text("secret = True")
                (spark.SELF / "innocent.py").symlink_to(outside)
                self.assertEqual(spark.existing_files(), {})
            finally:
                spark.SELF = original

    def test_read_any_rejects_sensitive_filename(self):
        result = spark.read_any("lifetime_memory.json")
        self.assertEqual(result, {"error": "path is not readable"})


class ProviderReliabilityTests(unittest.TestCase):
    def test_router_circuit_breaker_skips_repeatedly_failing_provider(self):
        class FailingProvider:
            calls = 0
            def invent(self, generation, extra=None):
                self.calls += 1
                raise RuntimeError("offline")
        class HealthyProvider:
            calls = 0
            def invent(self, generation, extra=None):
                self.calls += 1
                return {"done": "completed"}
        router = spark.RouterBrain.__new__(spark.RouterBrain)
        failing, healthy = FailingProvider(), HealthyProvider()
        router.sources = [("flaky", failing), ("healthy", healthy)]
        router._provider_failures = {}
        router._provider_retry_at = {}
        router._provider_latency = {}
        router.name = "router"
        with patch.object(spark, "log"):
            first = router.invent(1)
            second = router.invent(2)
        self.assertEqual(first["done"], "completed")
        self.assertEqual(second["done"], "completed")
        self.assertEqual(failing.calls, 1)
        self.assertEqual(healthy.calls, 2)
        self.assertEqual(router.health_snapshot()[0]["consecutive_failures"], 1)

    def test_router_circuit_breaker_probes_when_all_providers_are_cooling(self):
        class FailingProvider:
            calls = 0
            def invent(self, generation, extra=None):
                self.calls += 1
                raise RuntimeError("offline")
        router = spark.RouterBrain.__new__(spark.RouterBrain)
        failing = FailingProvider()
        router.sources = [("flaky", failing)]
        router._provider_failures = {}
        router._provider_retry_at = {}
        router._provider_latency = {}
        router.name = "router"
        with patch.object(spark, "log"):
            with self.assertRaisesRegex(RuntimeError, "offline"):
                router.invent(1)
            with self.assertRaisesRegex(RuntimeError, "offline"):
                router.invent(2)
        self.assertEqual(failing.calls, 2)

    def test_bad_optional_teacher_config_does_not_block_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "teachers-config.php"
            config.write_text("<?php return ['broken' => true];")
            with patch.object(spark, "TEACHER_CONFIG", config), patch.object(spark, "log"):
                router = spark.RouterBrain()
            labels = [label for label, _ in router.sources]
            self.assertNotIn("configured teacher", labels)
            self.assertIn("Vision engine", labels)
            self.assertIn("Pollinations text", labels)

    def test_teacher_config_missing_fields_has_clear_error_without_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "teachers-config.php"
            config.write_text("<?php return ['key' => 'do-not-leak'];")
            with patch.object(spark, "TEACHER_CONFIG", config):
                with self.assertRaisesRegex(ValueError, "model"):
                    spark.TeacherBrain()

    def test_provider_post_uses_stdlib_and_parses_json(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, limit): return b'{"choices": []}'
        with patch("urllib.request.urlopen", return_value=FakeResponse()) as opened:
            result = spark._curl_json("https://provider.example/v1", {"hello": "world"})
        self.assertEqual(result, {"choices": []})
        self.assertEqual(opened.call_args.kwargs["timeout"], 180)

    def test_provider_http_errors_are_descriptive(self):
        from urllib.error import HTTPError
        error = HTTPError("https://provider.example", 429, "rate limited", {}, io.BytesIO(b'{"error":"rate limited"}'))
        with patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
                spark._curl_json("https://provider.example/v1", {"x": 1})


    def test_provider_doctor_never_prints_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "teachers-config.php"
            config.write_text(
                "<?php return ['key' => 'TOP-SECRET-TEACHER', "
                "'model' => 'example-model', 'base_url' => 'https://provider.example', "
                "'searchapi_key' => 'TOP-SECRET-SEARCH'];"
            )
            with patch.object(spark, "TEACHER_CONFIG", config):
                status = spark.provider_status()
        serialized = json.dumps(status)
        self.assertNotIn("TOP-SECRET-TEACHER", serialized)
        self.assertNotIn("TOP-SECRET-SEARCH", serialized)
        values = {item["name"]: item for item in status["providers"]}
        self.assertTrue(values["configured_teacher"]["ready_to_start"])
        self.assertTrue(values["searchapi"]["ready_to_start"])
        self.assertIsNone(values["vision_fallback"]["ready_to_start"])

    def test_provider_post_rejects_invalid_json(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, limit): return b"not-json"
        with patch("urllib.request.urlopen", return_value=FakeResponse()):
            with self.assertRaisesRegex(RuntimeError, "invalid JSON"):
                spark._curl_json("https://provider.example/v1", {"x": 1})

    def test_llama_nonzero_exit_surfaces_stderr(self):
        from types import SimpleNamespace
        brain = spark.LlamaBrain("model.gguf")
        failed = SimpleNamespace(returncode=1, stderr="model load failed", stdout="")
        with patch("spark.subprocess.run", return_value=failed):
            with self.assertRaisesRegex(RuntimeError, "model load failed"):
                brain.invent(0)

    def test_search_missing_key_is_reported_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "teachers-config.php"
            config.write_text("<?php return ['key' => 'present'];")
            with patch.object(spark, "TEACHER_CONFIG", config):
                result = spark.web_search("test")
        self.assertIn("searchapi_key", result["error"])


if __name__ == "__main__":
    unittest.main()
