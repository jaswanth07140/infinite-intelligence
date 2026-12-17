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
                def read(self):
                    return json.dumps({"organic_results": [{
                        "title": "C++ guide", "link": "https://example.com",
                        "snippet": "A guide about C++"
                    }]}).encode()
            with patch.object(spark, "TEACHER_CONFIG", cfg), \
                 patch("urllib.request.urlopen", return_value=Response()) as urlopen:
                result = spark.web_search("C++ & Unicode café")
            request = urlopen.call_args.args[0]
            self.assertIn("C%2B%2B%20%26%20Unicode%20caf%C3%A9", request.full_url)
            self.assertEqual(request.get_header("Authorization"), "Bearer " + secret)
            self.assertEqual(result[0]["title"], "C++ guide")
            self.assertNotIn(secret, str(result))


if __name__ == "__main__":
    unittest.main()
