import unittest
from unittest.mock import patch

import spark
from agent_team import TeamBrain


class Provider:
    def __init__(self, name, result=None, error=None):
        self.name = name
        self.result = result or {"done": f"answer from {name}"}
        self.error = error
        self.calls = 0

    def invent(self, generation, extra=None):
        self.calls += 1
        if self.error:
            raise self.error
        return dict(self.result)


class TeamProviderDiversityTests(unittest.TestCase):
    def test_router_starts_from_requested_provider_then_falls_back(self):
        first = Provider("first")
        second = Provider("second")
        router = spark.RouterBrain.__new__(spark.RouterBrain)
        router.sources = [("first", first), ("second", second)]
        router.failures = {}
        router.retry_after = {}
        router.last_latency = {}
        router.name = "router"
        with patch("spark.log"):
            answer = router.invent(1, {
                "agent_goal": "test provider selection",
                "agent_provider_index": 1,
            })
        self.assertEqual(answer["_brain"], "second")
        self.assertEqual(first.calls, 0)
        self.assertEqual(second.calls, 1)

    def test_router_falls_back_when_preferred_provider_fails(self):
        first = Provider("first", error=RuntimeError("offline"))
        second = Provider("second")
        router = spark.RouterBrain.__new__(spark.RouterBrain)
        router.sources = [("first", first), ("second", second)]
        router.failures = {}
        router.retry_after = {}
        router.last_latency = {}
        router.name = "router"
        with patch("spark.log"):
            answer = router.invent(1, {
                "agent_goal": "test fallback",
                "agent_provider_index": 0,
            })
        self.assertEqual(answer["_brain"], "second")
        self.assertEqual(first.calls, 1)
        self.assertEqual(second.calls, 1)

    def test_team_roles_select_distinct_provider_slots(self):
        class RecordingBrain:
            provider_count = 3
            def __init__(self):
                self.calls = []
            def invent(self, generation, extra=None):
                self.calls.append(dict(extra or {}))
                role = (extra or {}).get("agent_team_role", "coordinator")
                if role == "strategist":
                    return {"done": "APPROVE: plan", "_brain": "provider-A"}
                if role == "domain_specialist":
                    return {"done": "specialist details", "_brain": "provider-B"}
                if role == "quality_engineer":
                    return {"done": "quality criteria", "_brain": "provider-C"}
                if role == "action_reviewer":
                    return {"done": "APPROVE: action looks appropriate", "_brain": "provider-B"}
                return {"tool": "read_file", "args": {"path": "README.md"}}

        fake = RecordingBrain()
        team = TeamBrain("Inspect project", brain=fake)
        result = team.invent(1, {"available_tools": [{"name": "read_file"}]})
        self.assertEqual(result["tool"], "read_file")
        slots = [
            call["agent_provider_index"]
            for call in fake.calls
            if call.get("agent_team_role") in {"strategist", "domain_specialist", "quality_engineer"}
        ]
        self.assertEqual(slots, [0, 1, 2])
        self.assertEqual(team.role_sources["domain_specialist"], "provider-B")

    def test_provider_attribution_does_not_break_approval(self):
        self.assertTrue(TeamBrain._approved(
            "[provider: reviewer-model] APPROVE: evidence supports the action"
        ))
        self.assertFalse(TeamBrain._approved(
            "[provider: reviewer-model] REJECT: evidence is missing"
        ))


if __name__ == "__main__":
    unittest.main()
