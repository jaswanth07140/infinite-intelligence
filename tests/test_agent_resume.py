import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import agent
import agent_state
import spark

class FakeBrain:
    def __init__(self, responses): self.responses = list(responses)
    def invent(self, generation, context): return self.responses.pop(0)

class AgentResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        for name, path in [
            ("STATE_DIR", root / "state"),
            ("TASK_FILE", root / "state" / "agent_task.json"),
            ("ACTIVITY_FILE", root / "state" / "agent_activity.jsonl"),
            ("STOP_FILE", root / "state" / "KILL"),
        ]:
            patcher = patch.object(agent_state, name, path)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.workspace = root / "workspace"
        self.memory = patch.object(agent, "_memory_context", return_value=None)
        self.remember = patch.object(agent, "_remember")
        self.memory.start(); self.remember.start()
        self.addCleanup(self.memory.stop); self.addCleanup(self.remember.stop)

    def test_pause_then_resume_completes_same_task(self):
        first = FakeBrain([{"tool": "write_file", "args": {"path": "self/output.txt", "content": "persisted"}}])
        with patch.object(spark, "pick_brain", return_value=first):
            paused = agent.run_goal("create a test file", 1, "workspace", str(self.workspace))
        self.assertEqual(paused["status"], "step_limit")
        saved = agent_state.load_task()
        self.assertEqual(saved["step"], 1)
        self.assertEqual(len(saved["history"]), 1)

        second = FakeBrain([{"done": "The file was created."}])
        with patch.object(spark, "pick_brain", return_value=second):
            completed = agent.run_goal(saved["goal"], 1, saved["mode"], saved["workspace"], resume_state=saved)
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["steps"], 2)
        self.assertIsNone(agent_state.load_task())
        self.assertEqual((self.workspace / "self" / "output.txt").read_text(), "persisted")


    def test_stop_during_model_request_prevents_tool_execution(self):
        response = {"tool": "write_file", "args": {
            "path": "must-not-exist.txt", "content": "blocked"
        }}
        with patch.object(spark, "pick_brain", return_value=FakeBrain([response])):
            with patch.object(agent_state, "stop_requested", side_effect=[False, True]):
                result = agent.run_goal("stop before execution", 1, "workspace",
                                        str(self.workspace))
        self.assertEqual(result["status"], "stopped")
        self.assertFalse((self.workspace / "must-not-exist.txt").exists())
        saved = agent_state.load_task()
        self.assertEqual(saved["status"], "stopped")
        self.assertEqual(saved["step"], 0)

    def test_stop_preserves_checkpoint(self):
        agent_state.request_stop()
        with patch.object(spark, "pick_brain", return_value=FakeBrain([])):
            stopped = agent.run_goal("stop me safely", 1, "workspace", str(self.workspace))
        self.assertEqual(stopped["status"], "stopped")
        self.assertEqual(agent_state.load_task()["status"], "stopped")

if __name__ == "__main__":
    unittest.main()
