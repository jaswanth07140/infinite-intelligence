import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import spark


class WebSearchTests(unittest.TestCase):
    def test_search_query_is_url_encoded_and_key_stays_in_header(self):
        secret = "test-api-token-that-must-not-leak"
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "teachers-config.php"
            cfg.write_text("'searchapi_key' => '" + secret + "'")
            class Response:
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return False
                def read(self, size=-1):
                    payload = json.dumps({"organic_results": [{
                        "title": "C++ guide", "link": "https://example.com",
                        "snippet": "A guide about C++"
                    }]}).encode()
                    return payload if size < 0 else payload[:size]
            with patch.object(spark, "TEACHER_CONFIG", cfg), \
                 patch("urllib.request.urlopen", return_value=Response()) as urlopen:
                result = spark.web_search("C++ & Unicode café")
            request = urlopen.call_args.args[0]
            self.assertIn("C%2B%2B%20%26%20Unicode%20caf%C3%A9", request.full_url)
            self.assertEqual(request.get_header("Authorization"), "Bearer " + secret)
            self.assertEqual(result[0]["title"], "C++ guide")
            self.assertTrue(result[0]["source_id"].startswith("SRC-"))
            self.assertEqual(result[0]["evidence_status"], "search_snippet_unverified")
            self.assertNotIn(secret, str(result))

    def test_normalize_results_rejects_unsafe_urls_and_deduplicates(self):
        results = spark.normalize_search_results([
            {"title": "good", "link": "https://Example.com/path#fragment", "snippet": "ok"},
            {"title": "duplicate", "link": "https://example.com/path#other"},
            {"title": "local", "link": "http://127.0.0.1/private"},
            {"title": "ipv6 local", "link": "http://[::1]/private"},
            {"title": "credentials", "link": "https://user:pass@example.com/"},
            {"title": "scheme", "link": "javascript:alert(1)"},
            {"title": "local name", "link": "http://service.internal/"},
            {"title": "second", "link": "https://other.example.org/"},
        ])
        self.assertEqual(len({item["source_id"] for item in results}), 2)
        self.assertTrue(all(item["source_id"].startswith("SRC-") for item in results))
        self.assertEqual(results[0]["link"], "https://example.com/path")
        self.assertEqual(results[0]["host"], "example.com")

    def test_normalize_results_bounds_fields_and_result_count(self):
        raw = [
            {"title": "t" * 500, "link": f"https://example{i}.com", "snippet": "s" * 2000}
            for i in range(12)
        ]
        results = spark.normalize_search_results(raw, limit=99)
        self.assertEqual(len(results), 8)
        self.assertEqual(len(results[0]["title"]), 300)
        self.assertEqual(len(results[0]["snippet"]), 1200)

    def test_search_rejects_oversized_query_without_network(self):
        with patch("urllib.request.urlopen") as urlopen:
            result = spark.web_search("x" * 4001)
        self.assertEqual(result["error"], "ValueError")
        urlopen.assert_not_called()

    def test_search_reports_missing_config_without_secret_leak(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "teachers-config.php"
            cfg.write_text("no credentials here")
            with patch.object(spark, "TEACHER_CONFIG", cfg):
                result = spark.web_search("test")
        self.assertEqual(result["error"], "RuntimeError")
        self.assertNotIn("key", result.get("detail", "").lower())


if __name__ == "__main__":
    unittest.main()
