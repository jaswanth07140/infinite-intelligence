import os, tempfile, unittest
from unittest.mock import patch
from agent_runtime import AgentRuntime

class WorkspaceDefaultTests(unittest.TestCase):
    def test_default_workspace_is_outside_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"XDG_DATA_HOME": tmp, "II_AGENT_WORKSPACE": ""}):
                runtime = AgentRuntime(mode="workspace")
            self.assertEqual(runtime.workspace, (Path(tmp) / "infinite-intelligence" / "workspace").resolve())

if __name__ == "__main__":
    from pathlib import Path
    unittest.main()
