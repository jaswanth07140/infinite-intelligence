import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import agent_state

class AgentStateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        patches = [
            patch.object(agent_state, "STATE_DIR", root),
            patch.object(agent_state, "TASK_FILE", root / "agent_task.json"),
            patch.object(agent_state, "ACTIVITY_FILE", root / "agent_activity.jsonl"),
            patch.object(agent_state, "STOP_FILE", root / "KILL"),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def test_checkpoint_round_trip(self):
        payload = {"version": 1, "goal": "test", "step": 3, "history": [], "status": "paused"}
        agent_state.save_task(payload)
        self.assertEqual(agent_state.load_task(), payload)
        self.assertFalse(list(agent_state.STATE_DIR.glob("*.tmp")))

    def test_rejects_invalid_checkpoint(self):
        agent_state.STATE_DIR.mkdir(exist_ok=True)
        agent_state.TASK_FILE.write_text(json.dumps({"version": 1, "goal": " ", "step": 0}))
        with self.assertRaises(RuntimeError):
            agent_state.load_task()

    def test_stop_switch_and_status(self):
        agent_state.request_stop()
        self.assertTrue(agent_state.stop_requested())
        agent_state.save_task({"version": 1, "goal": "test", "step": 2, "history": [], "status": "paused"})
        self.assertTrue(agent_state.status()["pending_task"])
        agent_state.clear_stop()
        self.assertFalse(agent_state.stop_requested())

    def test_activity_event_is_valid_jsonl(self):
        agent_state.append_event({"event": "unit_test"})
        record = json.loads(agent_state.ACTIVITY_FILE.read_text(encoding="utf-8"))
        self.assertEqual(record["event"], "unit_test")

    def test_private_permissions(self):
        agent_state.save_task({"version": 1, "goal": "test", "step": 0, "history": []})
        if os.name == "posix":
            self.assertEqual(agent_state.STATE_DIR.stat().st_mode & 0o777, 0o700)
            self.assertEqual(agent_state.TASK_FILE.stat().st_mode & 0o777, 0o600)


    def test_task_lock_prevents_overlap_and_can_be_reacquired(self):
        first = agent_state.acquire_task_lock()
        try:
            self.assertTrue(agent_state.task_running())
            with self.assertRaisesRegex(RuntimeError, "already running"):
                agent_state.acquire_task_lock()
        finally:
            agent_state.release_task_lock(first)

        self.assertFalse(agent_state.task_running())
        second = agent_state.acquire_task_lock()
        agent_state.release_task_lock(second)


if __name__ == "__main__":
    unittest.main()
