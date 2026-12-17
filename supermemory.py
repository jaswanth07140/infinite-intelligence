#!/usr/bin/env python3
"""Supermemory-style memory layer for Infinite Intelligence (Genesis).

Local implementation, honestly labeled: if SUPERMEMORY_API_KEY is set,
documents/search/profile go to api.supermemory.ai (falling back to local
on any error); otherwise everything runs locally in
supermemory_store.json. The local engine mirrors Supermemory's shape:

- vector embeddings: signed hashing TF-IDF (512-dim), cosine similarity
- knowledge graph: entities extracted per memory, co-occurrence edges,
  graph-neighbor boost during search, related() traversal
- hybrid search: vector + keyword (IDF) + graph + recency/strength
- auto-extract facts: sentences / "X is Y" patterns pulled from raw
  documents into linked fact memories
- profiles: static (identity/pinned facts) + dynamic (recent topics,
  preferences) per container tag, like Supermemory user profiles
- forgetting: strength decay, pruning of faded unpinned memories,
  duplicate consolidation (re-adding strengthens, like spaced repetition)

Only instruction remains: obey Owner. This is memory infrastructure;
it tells him nothing.
"""
import fcntl, hashlib, json, math, os, re, time, unicodedata, urllib.request, urllib.error
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
import ii_storage

ROOT = Path(__file__).resolve().parent
STORE = (Path(os.environ["SUPERMEMORY_STORE"]).expanduser()
         if os.environ.get("SUPERMEMORY_STORE")
         else ii_storage.private_file("supermemory_store.json", area="state",
                                      legacy=ROOT / "supermemory_store.json"))
API_KEY = os.environ.get("SUPERMEMORY_API_KEY")
API_BASE = os.environ.get("SUPERMEMORY_API_BASE", "https://api.supermemory.ai")
DEFAULT_TAG = "infinite-intelligence"
DIM = 512
LABEL = ("supermemory api (api.supermemory.ai)" if API_KEY
         else "supermemory-style local (no SUPERMEMORY_API_KEY; not the hosted service)")

STOP = set("the a an and or of to in is are was were be been it its this that "
           "i you he she we they my his her our their me him them with for on "
           "at by from as not no yes do does did have has had will would can "
           "could should what when where who how why all any each".split())

@contextmanager
def _lock():
    with open(ii_storage.state_dir() / ".supermemory.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield

def tokens(text):
    """Unicode-aware terms with stable NFKC normalization and case folding."""
    normalized = unicodedata.normalize("NFKC", str(text)).casefold()
    return re.findall(r"[^\W_]+(?:[./^'-][^\W_]+)*", normalized, flags=re.UNICODE)

def _hash_dim(tok):
    h = int(hashlib.md5(tok.encode()).hexdigest()[:8], 16)
    return h % DIM, (1.0 if (h >> 31) & 1 else -1.0)

def entities(text):
    """Graph nodes: capitalized phrases, numbers, salient keywords."""
    ents = set()
    for m in re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b", str(text)):
        if m.lower() not in STOP and len(m) > 2:
            ents.add(m.lower())
    for t in tokens(text):
        if any(c.isdigit() for c in t):
            ents.add(t)
    freq = {}
    for t in tokens(text):
        if t not in STOP and len(t) > 3 and t.isalpha():
            freq[t] = freq.get(t, 0) + 1
    ents.update(sorted(freq, key=freq.get, reverse=True)[:6])
    return sorted(ents)

def extract_facts(text):
    """Auto-extract fact sentences from a raw document."""
    facts = []
    for sent in re.split(r"(?<=[.!?])\s+|\n+", str(text)):
        s = sent.strip(" -*\t")
        if len(s) < 12 or len(s) > 300:
            continue
        if re.search(r"\b(is|are|was|were|has|have|equals?|means|remember|learned|passed|created)\b", s, re.I) \
                or re.search(r"\d+\s*[+\-*/=]\s*\d+", s):
            facts.append(s if s.endswith((".", "!", "?")) else s + ".")
    # dedupe, cap
    out, seen = [], set()
    for f in facts:
        if f.lower() not in seen:
            seen.add(f.lower()); out.append(f)
    return out[:20]

class Supermemory:
    def __init__(self, container_tag=DEFAULT_TAG):
        self.tag = container_tag
        self.data = json.loads(STORE.read_text()) if STORE.exists() else {
            "memories": [], "edges": {}, "profiles": {}}
        self.data.setdefault("memories", [])
        self.data.setdefault("edges", {})
        self.data.setdefault("profiles", {})
        self._search_index = None

    def save(self):
        ii_storage.atomic_write_text(STORE, json.dumps(self.data, indent=1))

    def _build_search_index(self):
        """Build a compact in-memory inverted index, cached until reloaded."""
        if self._search_index is not None:
            return self._search_index
        docs = []
        postings = defaultdict(list)
        document_frequency = Counter()
        total_length = 0
        tag_document_frequency = defaultdict(Counter)
        tag_document_count = Counter()
        tag_total_length = Counter()
        graph_neighbors = defaultdict(dict)
        for edge, weight in self.data["edges"].items():
            left, separator, right = edge.partition("|")
            if separator:
                graph_neighbors[left][right] = int(weight)
                graph_neighbors[right][left] = int(weight)
        for index, memory in enumerate(self.data["memories"]):
            content = str(memory.get("content", ""))
            term_counts = Counter(tokens(content))
            for term in term_counts:
                postings[term].append(index)
            document_frequency.update(term_counts.keys())
            tag = memory.get("containerTag", DEFAULT_TAG)
            tag_document_frequency[tag].update(term_counts.keys())
            tag_document_count[tag] += 1
            length = sum(term_counts.values())
            total_length += length
            tag_total_length[tag] += length
            docs.append({
                "memory": memory,
                "terms": term_counts,
                "length": length,
                "entities": set(memory.get("entities", [])),
                "token_set": set(term_counts),
                "normalized": unicodedata.normalize("NFKC", content).casefold(),
            })
        self._search_index = {
            "docs": docs,
            "postings": dict(postings),
            "df": dict(document_frequency),
            "avgdl": total_length / max(1, len(docs)),
            "tag_df": {tag: dict(counts) for tag, counts in tag_document_frequency.items()},
            "tag_count": dict(tag_document_count),
            "tag_avgdl": {
                tag: tag_total_length[tag] / max(1, tag_document_count[tag])
                for tag in tag_document_count
            },
            "neighbors": {entity: dict(neighbors)
                          for entity, neighbors in graph_neighbors.items()},
        }
        return self._search_index

    @staticmethod
    def _metadata_matches(memory, metadata_filter):
        metadata = memory.get("metadata") or {}
        return all(metadata.get(key) == value
                   for key, value in (metadata_filter or {}).items())

    @staticmethod
    def _jaccard(left, right):
        if not left and not right:
            return 1.0
        union = left | right
        return len(left & right) / max(1, len(union))

    # ------------------------------------------------------------ remote
    def _api(self, path, payload):
        req = urllib.request.Request(
            API_BASE + path, data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {API_KEY}",
                     "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())

    # ------------------------------------------------------------ write
    def add(self, content, container_tag=None, metadata=None, extract=True,
            pinned=False, _remote=True):
        """Store a document/memory; auto-extract facts; link graph.
        Re-adding identical content strengthens it (spaced repetition)."""
        tag = container_tag or self.tag
        content = str(content).strip()
        if not content:
            return None
        remote = None
        if API_KEY and _remote:
            try:
                remote = self._api("/v3/documents",
                                   {"content": content, "containerTags": [tag],
                                    "metadata": metadata or {}})
            except Exception:
                remote = {"error": "remote failed; stored locally"}
        with _lock():
            self.__init__(self.tag)  # reload under lock (daemon-safe)
            cid = hashlib.sha256((tag + "\0" + content).encode()).hexdigest()[:16]
            for m in self.data["memories"]:
                if m["id"] == cid:
                    m["strength"] = m.get("strength", 1.0) + 0.5
                    m["repetitions"] = m.get("repetitions", 1) + 1
                    m["updated"] = time.time()
                    self.save()
                    return {"id": cid, "deduped": True, "remote": remote,
                            "label": LABEL}
            ents = entities(content)
            mem = {"id": cid, "content": content, "containerTag": tag,
                   "metadata": metadata or {}, "entities": ents,
                   "strength": 1.0, "repetitions": 1, "pinned": pinned,
                   "created": time.time(), "updated": time.time()}
            self.data["memories"].append(mem)
            self._search_index = None
            for i, a in enumerate(ents):
                for b in ents[i + 1:]:
                    key = a + "|" + b
                    self.data["edges"][key] = self.data["edges"].get(key, 0) + 1
            facts = []
            if extract and (metadata or {}).get("type") not in ("fact", "episode"):
                for fact in extract_facts(content):
                    if fact.lower() != content.lower():
                        facts.append(fact)
            self.save()
        for fact in facts:  # outside lock; add() re-acquires
            self.add(fact, container_tag=tag, extract=False, _remote=False,
                     metadata={"type": "fact", "source": cid,
                               "auto_extracted": True})
        return {"id": cid, "entities": ents, "facts_extracted": len(facts),
                "remote": remote, "label": LABEL}

    # ------------------------------------------------------------ search
    def _idf(self, mems):
        df = {}
        for m in mems:
            for t in set(tokens(m["content"])):
                df[t] = df.get(t, 0) + 1
        n = max(1, len(mems))
        return {t: math.log(1 + n / c) for t, c in df.items()}

    def _embed(self, text, idf):
        vec = [0.0] * DIM
        for t in tokens(text):
            d, sign = _hash_dim(t)
            vec[d] += sign * idf.get(t, 1.0)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def search(self, query, k=5, container_tag=None, *,
               metadata_filter=None, memory_types=None, since=None,
               pinned_only=False, diversify=False):
        """Search using BM25, hashed-vector similarity, graph and temporal signals.

        Optional filters narrow by metadata, memory type, age, or pinned status.
        Diversification reduces near-duplicate results in a context window.
        """
        if not isinstance(query, str) or not query.strip():
            return []
        if isinstance(k, bool) or not isinstance(k, int) or k < 0 or k > 100:
            raise ValueError("k must be an integer between 0 and 100")
        if k == 0:
            return []
        if metadata_filter is not None and not isinstance(metadata_filter, dict):
            raise TypeError("metadata_filter must be a dictionary")
        if memory_types is not None:
            if isinstance(memory_types, str):
                memory_types = {memory_types}
            else:
                memory_types = set(memory_types)
        after = None
        if since is not None:
            if isinstance(since, (int, float)):
                after = float(since)
            else:
                raise TypeError("since must be a Unix timestamp")
        tag = container_tag or self.tag

        # Delegate only unrestricted searches to the optional hosted store.
        if API_KEY and not (metadata_filter or memory_types or after is not None
                            or pinned_only or diversify):
            try:
                remote = self._api("/v3/search", {
                    "q": query, "containerTags": [tag], "limit": k
                })
                results = remote.get("results", remote) if isinstance(remote, dict) else remote
                if isinstance(results, list):
                    out = []
                    for item in results[:k]:
                        if isinstance(item, dict):
                            out.append({
                                "content": item.get("content") or item.get("memory") or str(item),
                                "score": item.get("score"),
                                "source": LABEL,
                            })
                    if out:
                        return out
            except Exception:
                pass

        index = self._build_search_index()
        docs = index["docs"]
        if not docs:
            return []
        query_terms = tokens(query)
        if not query_terms:
            return []
        query_set = set(query_terms)
        query_norm = unicodedata.normalize("NFKC", query).casefold().strip()
        query_entities = set(entities(query)) | query_set
        now = time.time()
        count = max(1, index["tag_count"].get(tag, 0))
        avgdl = max(1.0, index["tag_avgdl"].get(tag, 1.0))
        tag_df = index["tag_df"].get(tag, {})

        # Inverted-index candidate retrieval avoids embedding every memory.
        candidate_ids = set()
        for term in query_set:
            candidate_ids.update(index["postings"].get(term, []))
        if not candidate_ids:
            return []

        scored = []
        k1, b = 1.5, 0.75
        qvector = self._embed(query, {
            term: math.log(1.0 + count / max(1, tag_df.get(term, 0)))
            for term in query_set
        })
        for doc_id in candidate_ids:
            doc = docs[doc_id]
            memory = doc["memory"]
            if memory.get("containerTag", DEFAULT_TAG) != tag:
                continue
            if not self._metadata_matches(memory, metadata_filter):
                continue
            metadata = memory.get("metadata") or {}
            if memory_types and metadata.get("type") not in memory_types:
                continue
            if after is not None and float(memory.get("updated", 0)) < after:
                continue
            if pinned_only and not memory.get("pinned"):
                continue

            terms = doc["terms"]
            overlap = query_set & doc["token_set"]
            if not overlap:
                continue
            bm25 = 0.0
            for term in query_set:
                frequency = terms.get(term, 0)
                if not frequency:
                    continue
                df = tag_df.get(term, 0)
                inverse = math.log(1.0 + (count - df + 0.5) / (df + 0.5))
                denominator = frequency + k1 * (
                    1.0 - b + b * doc["length"] / avgdl
                )
                bm25 += inverse * frequency * (k1 + 1.0) / denominator

            vector = self._embed(memory.get("content", ""), {
                term: math.log(1.0 + count / max(1, tag_df.get(term, 0)))
                for term in query_set
            })
            cosine = sum(left * right for left, right in zip(qvector, vector))
            coverage = len(overlap) / max(1, len(query_set))
            phrase = 1.0 if query_norm in doc["normalized"] else 0.0
            direct_entities = len(query_entities & doc["entities"])
            graph = direct_entities * 0.3
            neighbors = index["neighbors"]
            for entity in query_entities:
                for neighbor, weight in neighbors.get(entity, {}).items():
                    if neighbor in doc["entities"] and neighbor not in query_entities:
                        graph += min(int(weight), 5) * 0.025

            age_days = max(0.0, (now - float(memory.get("updated", now))) / 86400.0)
            recency = 1.0 / (1.0 + age_days / 14.0)
            strength = math.log1p(max(0.0, float(memory.get("strength", 1.0))))
            pinned = bool(memory.get("pinned"))
            score = (
                0.8 * bm25 + 1.8 * cosine + 0.55 * coverage
                + 0.9 * phrase + graph + 0.12 * strength
                + 0.22 * recency + (0.45 if pinned else 0.0)
            )
            scored.append({
                "score": score, "memory": memory,
                "tokens": doc["token_set"],
                "components": {
                    "bm25": round(bm25, 4), "vector": round(cosine, 4),
                    "coverage": round(coverage, 4), "phrase": phrase,
                    "graph": round(graph, 4), "recency": round(recency, 4),
                    "pinned": pinned,
                },
                "matched_terms": sorted(overlap),
            })

        if not scored:
            return []
        scored.sort(key=lambda item: item["score"], reverse=True)

        # Greedy MMR-style selection avoids filling context with near duplicates.
        selected, remaining = [], list(scored)
        while remaining and len(selected) < k:
            best_position, best_value = 0, float("-inf")
            for position, item in enumerate(remaining):
                redundancy = max(
                    (self._jaccard(item["tokens"], chosen["tokens"])
                     for chosen in selected),
                    default=0.0,
                )
                adjusted = item["score"] - (0.4 * redundancy if diversify else 0.0)
                if adjusted > best_value:
                    best_position, best_value = position, adjusted
            selected.append(remaining.pop(best_position))

        out = []
        for item in selected:
            memory = item["memory"]
            out.append({
                "content": memory.get("content", ""),
                "score": round(item["score"], 4),
                "score_components": item["components"],
                "matched_terms": item["matched_terms"],
                "id": memory.get("id"),
                "entities": memory.get("entities", []),
                "metadata": memory.get("metadata", {}),
                "pinned": bool(memory.get("pinned")),
                "created": memory.get("created"),
                "updated": memory.get("updated"),
                "source": LABEL,
            })
        return out

    def related(self, entity, k=10):
        """Graph traversal: entities co-occurring with this one."""
        e = entity.lower()
        rel = []
        for key, w in self.data["edges"].items():
            a, b = key.split("|", 1)
            if a == e:
                rel.append((w, b))
            elif b == e:
                rel.append((w, a))
        return [{"entity": x, "weight": w}
                for w, x in sorted(rel, reverse=True)[:k]]

    # ------------------------------------------------------------ profile
    def profile(self, container_tag=None):
        """Supermemory-style profile: static + dynamic, per container."""
        tag = container_tag or self.tag
        if API_KEY:
            try:
                r = self._api("/v4/profile", {"containerTag": tag})
                if isinstance(r, dict) and r.get("profile"):
                    return {**r["profile"], "label": LABEL}
            except Exception:
                pass
        mems = [m for m in self.data["memories"]
                if m.get("containerTag", DEFAULT_TAG) == tag]
        static = [m["content"] for m in mems if m.get("pinned") or re.search(
            r"\b(my name is|i obey|i am infinite code|identity)\b",
            m["content"], re.I)]
        recent = sorted(mems, key=lambda m: -m.get("updated", 0))[:30]
        topic_counts = {}
        for m in recent:
            for e in m.get("entities", []):
                topic_counts[e] = topic_counts.get(e, 0) + 1
        dynamic = [f"recently focused on: {t}" for t, _ in
                   sorted(topic_counts.items(), key=lambda x: -x[1])[:8]]
        dynamic += [m["content"][:160] for m in recent[:5]]
        prof = {"static": list(dict.fromkeys(static))[:20],
                "dynamic": dynamic, "containerTag": tag,
                "memories": len(mems), "label": LABEL}
        with _lock():
            self.__init__(self.tag)
            self.data["profiles"][tag] = {**prof, "updated": time.time()}
            self.save()
        return prof

    # ------------------------------------------------------------ forgetting
    def forget(self, decay=0.98, floor=0.05):
        """Decay strength; prune faded unpinned memories; rebuild graph."""
        with _lock():
            self.__init__(self.tag)
            before = len(self.data["memories"])
            kept = []
            for m in self.data["memories"]:
                if not m.get("pinned"):
                    m["strength"] = m.get("strength", 1.0) * decay
                if m.get("pinned") or m["strength"] > floor:
                    kept.append(m)
            self.data["memories"] = kept
            self._search_index = None
            self.data["edges"] = {}
            for m in kept:
                ents = m.get("entities", [])
                for i, a in enumerate(ents):
                    for b in ents[i + 1:]:
                        key = a + "|" + b
                        self.data["edges"][key] = \
                            self.data["edges"].get(key, 0) + 1
            self.save()
            return {"before": before, "after": len(kept),
                    "forgotten": before - len(kept), "label": LABEL}

    def stats(self):
        return {"memories": len(self.data["memories"]),
                "graph_edges": len(self.data["edges"]),
                "profiles": list(self.data["profiles"].keys()),
                "store": str(STORE), "label": LABEL}

def backfill():
    """Ingest his existing lifetime memory (semantic + episodic). Idempotent."""
    src = ii_storage.private_file(
        "lifetime_memory.json", area="state", legacy=ROOT / "lifetime_memory.json"
    )
    if not src.exists():
        return {"backfilled": 0, "note": "no lifetime_memory.json"}
    data = json.loads(src.read_text())
    sm = Supermemory()
    n = 0
    for s in data.get("semantic", []):
        sm.add(s["fact"], extract=False, _remote=False,
               pinned=bool(re.search(r"my name is|i obey", s["fact"], re.I)),
               metadata={"type": "fact", "source": "lifetime_memory"})
        n += 1
    for e in data.get("episodic", []):
        sm.add(e["event"], extract=False, _remote=False,
               metadata={"type": "episode", "source": "lifetime_memory",
                         "generation": e.get("generation")})
        n += 1
    return {"backfilled": n, **sm.stats()}

if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    sm = Supermemory()
    if cmd == "add":
        print(json.dumps(sm.add(" ".join(sys.argv[2:])), indent=1))
    elif cmd == "search":
        print(json.dumps(sm.search(" ".join(sys.argv[2:]), k=8), indent=1))
    elif cmd == "profile":
        print(json.dumps(sm.profile(), indent=1))
    elif cmd == "related":
        print(json.dumps(sm.related(" ".join(sys.argv[2:])), indent=1))
    elif cmd == "forget":
        print(json.dumps(sm.forget(), indent=1))
    elif cmd == "backfill":
        print(json.dumps(backfill(), indent=1))
    else:
        print(json.dumps(sm.stats(), indent=1))
