import os
import unittest
from unittest.mock import patch

import spark


class GeneratedExecutionPolicyTests(unittest.TestCase):
    def test_generated_code_execution_is_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(spark.generated_execution_enabled())

    def test_generated_code_execution_requires_explicit_opt_in(self):
        with patch.dict(os.environ, {"II_EXECUTE_GENERATED": "1"}):
            self.assertTrue(spark.generated_execution_enabled())


if __name__ == "__main__":
    unittest.main()
