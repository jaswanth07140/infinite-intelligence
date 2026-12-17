import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import supermemory


class SupermemoryRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = self.root / "memory.json"
        self.store_patch = patch.object(supermemory, "STORE", self.store)
        self.store_patch.start()
        self.env_patch = patch.dict(os.environ, {
            "XDG_STATE_HOME": str(self.root / "xdg-state"),
        })
        self.env_patch.start()
        self.memory = supermemory.Supermemory("retrieval-tests")

    def tearDown(self):
        self.env_patch.stop()
        self.store_patch.stop()
        self.temp.cleanup()

    def add(self, content, *, kind="fact", tag=None, pinned=False, updated=None):
        self.memory.add(
            content,
            container_tag=tag,
            metadata={"type": kind},
            extract=False,
            pinned=pinned,
            _remote=False,
        )
        if updated is not None:
            record = next(
                m for m in self.memory.data["memories"]
                if m["content"] == content
            )
            record["updated"] = updated

    def test_tokenizer_handles_unicode_and_compatibility_characters(self):
        terms = supermemory.tokens("CAFÉ ＡＩ naïve Ελληνικά")
        self.assertIn("café", terms)
        self.assertIn("ai", terms)
        self.assertIn("naïve", terms)
        self.assertIn("ελληνικά", terms)

    def test_bm25_prefers_rare_specific_terms_over_generic_overlap(self):
        self.add("Python is useful for writing small automation scripts.")
        self.add(
            "Python retrieval benchmark uses BM25 inverse document frequency "
            "and a specialized sparse index."
        )
        results = self.memory.search("BM25 inverse document frequency", k=2)
        self.assertTrue(results)
        self.assertIn("BM25", results[0]["content"])
        self.assertIn("bm25", results[0]["score_components"])
        self.assertIn("frequency", results[0]["matched_terms"])

    def test_metadata_and_type_filters_are_applied(self):
        self.add("The project uses Python for coding tasks.", kind="skill")
        self.add("Python memory search uses a retrieval index.", kind="fact")
        skills = self.memory.search("Python", memory_types={"skill"}, k=5)
        self.assertEqual(len(skills), 1)
        self.assertEqual(skills[0]["metadata"]["type"], "skill")

        facts = self.memory.search(
            "Python", metadata_filter={"type": "fact"}, k=5
        )
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts[0]["metadata"]["type"], "fact")

    def test_container_tags_remain_isolated(self):
        self.add("Python research belongs to the personal workspace.")
        self.add(
            "Python research belongs to another project.",
            tag="other-project",
        )
        results = self.memory.search("Python research", k=10)
        self.assertEqual(len(results), 1)
        self.assertIn("personal workspace", results[0]["content"])

    def test_pinned_and_since_filters(self):
        now = time.time()
        self.add("Important Python setup preference.", pinned=True, updated=now)
        self.add("Old Python setup note.", pinned=False, updated=now - 86400 * 20)
        pinned = self.memory.search("Python setup", pinned_only=True)
        self.assertEqual(len(pinned), 1)
        self.assertTrue(pinned[0]["pinned"])
        recent = self.memory.search("Python setup", since=now - 3600)
        self.assertEqual(len(recent), 1)
        self.assertIn("Important", recent[0]["content"])

    def test_k_validation_and_empty_queries(self):
        self.add("A memory about Python and retrieval.")
        self.assertEqual(self.memory.search("", k=5), [])
        self.assertEqual(self.memory.search("Python", k=0), [])
        with self.assertRaises(ValueError):
            self.memory.search("Python", k=-1)
        with self.assertRaises(ValueError):
            self.memory.search("Python", k=101)

    def test_index_is_invalidated_after_new_memory_is_added(self):
        self.add("The first memory describes a local project.")
        self.assertEqual(self.memory.search("quantum retrieval", k=5), [])
        self.add("Quantum retrieval is used in this second memory.")
        results = self.memory.search("quantum retrieval", k=5)
        self.assertEqual(len(results), 1)
        self.assertIn("Quantum", results[0]["content"])

    def test_diversity_prefers_a_different_memory_when_scores_are_close(self):
        self.add("agent memory alpha beta")
        self.add("agent memory alpha gamma")
        self.add("agent robotics motors chassis")
        ordinary = self.memory.search("agent", k=2)
        diverse = self.memory.search("agent", k=2, diversify=True)
        self.assertEqual(len(ordinary), 2)
        self.assertEqual(len(diverse), 2)
        self.assertTrue(any("robotics" in row["content"] for row in diverse))

    def test_duplicate_strengthening_updates_cached_memory(self):
        self.add("Python memory strengths improve with repetition.")
        first = self.memory.search("Python memory", k=1)[0]
        self.memory.add(
            "Python memory strengths improve with repetition.",
            metadata={"type": "fact"}, extract=False, _remote=False,
        )
        second = self.memory.search("Python memory", k=1)[0]
        self.assertEqual(first["id"], second["id"])
        self.assertGreater(
            next(m for m in self.memory.data["memories"]
                 if m["id"] == first["id"])["repetitions"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
