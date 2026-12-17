import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import spark


class SparkDoctorTests(unittest.TestCase):
    def test_doctor_reports_presence_without_disclosing_credentials(self):
        secret = "super-secret-test-key"
        with tempfile.TemporaryDirectory() as td:
            config = Path(td) / "teachers-config.php"
            config.write_text(
                "'key' => '" + secret + "',\n"
                "'model' => 'example-model',\n"
                "'base_url' => 'https://provider.invalid/v1',\n"
                "'searchapi_key' => 'search-secret',\n"
            )
            with patch.object(spark, "TEACHER_CONFIG", config), \
                 patch.dict(os.environ, {}, clear=True), \
                 patch("antigravity.gemini_key", return_value=None), \
                 patch("antigravity.AGY", None):
                report = spark.doctor()
            rendered = json.dumps(report)
            self.assertTrue(report["checks_are_static_only"])
            self.assertTrue(report["providers"]["teacher_config"]["key_present"])
            self.assertTrue(report["providers"]["teacher_config"]["model_present"])
            self.assertNotIn(secret, rendered)
            self.assertNotIn("search-secret", rendered)
            self.assertIn("does not contact hosted providers", report["notes"][0])


if __name__ == "__main__":
    unittest.main()
