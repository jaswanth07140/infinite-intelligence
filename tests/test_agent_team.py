import unittest

from agent_team import TeamBrain


class FakeBrain:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def invent(self, generation, extra=None):
        self.calls.append((generation, dict(extra or {})))
        if not self.responses:
            raise AssertionError("unexpected extra model call")
        return self.responses.pop(0)


def role_done(text):
    return {"done": text}


class TeamBrainTests(unittest.TestCase):
    def setUp(self):
        self.findings = [
            role_done("Plan: inspect, implement, validate."),
            role_done("Specialist: research uncertain details before changing files."),
            role_done("QA: run focused tests and inspect the final diff."),
        ]

    def test_prepares_roles_and_reviews_action_before_returning_it(self):
        action = {"tool": "read_file", "args": {"path": "README.md"}}
        fake = FakeBrain(self.findings + [action, role_done("APPROVE: relevant read-only inspection.")])
        team = TeamBrain("Improve the project", brain=fake)

        result = team.invent(1, {"agent_goal": "Improve the project",
                                 "available_tools": [{"name": "read_file"}]})

        self.assertEqual(result, action)
        roles = [call[1].get("agent_team_role") for call in fake.calls]
        self.assertEqual(roles[:3], ["strategist", "domain_specialist", "quality_engineer"])
        self.assertEqual(roles[4], "action_reviewer")
        self.assertIn("quality_engineer", fake.calls[3][1]["agent_team_findings"])

    def test_rejected_action_is_revised_and_reviewed_again(self):
        first = {"tool": "delete_file", "args": {"path": "important.txt"}}
        second = {"tool": "read_file", "args": {"path": "important.txt"}}
        fake = FakeBrain(
            self.findings
            + [first, role_done("REJECT: deletion is unnecessary; inspect the file first."),
               second, role_done("APPROVE: read-only inspection is appropriate.")]
        )
        result = TeamBrain("Safely inspect this file", brain=fake).invent(1, {})

        self.assertEqual(result, second)
        self.assertIn("REJECT:", fake.calls[5][1]["agent_team_context"]["previous_reviewer_feedback"])

    def test_completion_must_pass_completion_audit(self):
        first_action = role_done("Everything is complete.")
        next_action = {"tool": "read_file", "args": {"path": "output.txt"}}
        fake = FakeBrain(
            self.findings
            + [first_action, role_done("REJECT: no output was inspected."),
               next_action, role_done("APPROVE: inspection is a valid next step.")]
        )
        result = TeamBrain("Create and verify output", brain=fake).invent(1, {})

        self.assertEqual(result, next_action)
        self.assertEqual(fake.calls[4][1]["agent_team_role"], "completion_auditor")

    def test_missing_reviewer_approval_fails_closed(self):
        fake = FakeBrain(
            self.findings
            + [{"tool": "write_file", "args": {"path": "x.txt", "content": "x"}},
               role_done("Maybe this is okay."),
               {"tool": "write_file", "args": {"path": "x.txt", "content": "x"}},
               role_done("Still not certain."),
               {"tool": "write_file", "args": {"path": "x.txt", "content": "x"}},
               role_done("No clear approval.")]
        )
        team = TeamBrain("Write a file", brain=fake, max_revision_attempts=2)
        with self.assertRaisesRegex(RuntimeError, "did not approve"):
            team.invent(1, {})

    def test_invalid_goal_and_revision_limit_are_rejected(self):
        with self.assertRaises(ValueError):
            TeamBrain(" ")
        with self.assertRaises(ValueError):
            TeamBrain("goal", brain=FakeBrain([]), max_revision_attempts=6)


if __name__ == "__main__":
    unittest.main()
