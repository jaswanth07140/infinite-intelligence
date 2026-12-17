import unittest

import agent


class AgentEvidenceTests(unittest.TestCase):
    def test_source_registry_keeps_only_real_normalized_sources(self):
        history = [
            {"tool": "web_search", "result": [
                {
                    "source_id": "SRC-123", "title": "Example",
                    "link": "https://example.com/article", "host": "example.com",
                    "evidence_status": "search_snippet_unverified",
                },
                {"source_id": "bad", "title": "No URL"},
            ]},
            {"tool": "web_search", "result": [
                {
                    "source_id": "SRC-123", "title": "Duplicate",
                    "link": "https://example.com/article", "host": "example.com",
                    "evidence_status": "search_snippet_unverified",
                },
                {
                    "source_id": "SRC-456", "title": "Second",
                    "link": "https://other.example.org/", "host": "other.example.org",
                    "evidence_status": "search_snippet_unverified",
                },
            ]},
            {"tool": "web_search", "result": {"error": "provider offline"}},
        ]
        sources = agent._source_registry(history)
        self.assertEqual(len(sources), 2)
        self.assertEqual(sources[0]["source_id"], "SRC-123")
        self.assertEqual(sources[1]["source_id"], "SRC-456")
        self.assertEqual(sources[0]["evidence_status"], "search_snippet_unverified")

    def test_source_registry_caps_returned_sources(self):
        history = [{"result": [{
            "source_id": f"SRC-{index}", "title": "Source",
            "link": f"https://example{index}.com/", "host": f"example{index}.com",
            "evidence_status": "search_snippet_unverified",
        } for index in range(40)]}]
        self.assertEqual(len(agent._source_registry(history, limit=5)), 5)


if __name__ == "__main__":
    unittest.main()
