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
import fcntl, hashlib, json, math, os, re, time, urllib.request, urllib.error
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORE = Path(os.environ.get("SUPERMEMORY_STORE", ROOT / "supermemory_store.json"))
API_KEY = os.environ.get("SUPERMEMORY_API_KEY")
API_BASE = os.environ.get("SUPERMEMORY_API_BASE", "https://api.supermemory.ai")
DEFAULT_TAG = "infinite-intelligence"
DIM = 512
LABEL = ("supermemory api (api.supermemory.ai)" if API_KEY
         else "supermemory-style local (no SUPERMEMORY_API_KEY; not the hosted service)")
# Search index cache, keyed by store file (mtime,size,tag): rebuilding
# IDF/vectors/graph adjacency per query made a 68-question final take
# ~20 min (11k edges x 1.5k memories, twice per question).
_INDEX_CACHE = {}

STOP = set("the a an and or of to in is are was were be been it its this that "
           "i you he she we they my his her our their me him them with for on "
           "at by from as not no yes do does did have has had will would can "
           "could should what when where who how why all any each".split())

@contextmanager
def _lock():
    with open(ROOT / ".supermemory.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield

def tokens(text):
    return re.findall(r"[a-z0-9]+(?:[./^][a-z0-9]+)*", str(text).lower())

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

    def save(self):
        tmp = STORE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1))
        tmp.replace(STORE)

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

    def _index(self, tag):
        """Cached search index; rebuilt only when the store file changes."""
        try:
            st = STORE.stat(); key = (st.st_mtime_ns, st.st_size, tag)
        except OSError:
            key = (0, 0, tag)
        hit = _INDEX_CACHE.get("idx")
        if hit and hit[0] == key:
            return hit[1]
        if STORE.exists():  # another writer may have updated the store
            try: self.data = json.loads(STORE.read_text())
            except Exception: pass
            self.data.setdefault("memories", []); self.data.setdefault("edges", {})
        mems = [m for m in self.data["memories"]
                if m.get("containerTag", DEFAULT_TAG) == tag]
        tok_lists = [tokens(m["content"]) for m in mems]
        tok_sets = [set(t) for t in tok_lists]
        df = {}
        for ts in tok_sets:
            for t in ts: df[t] = df.get(t, 0) + 1
        n = max(1, len(mems))
        idf = {t: math.log(1 + n / c) for t, c in df.items()}
        vecs = []
        for tl in tok_lists:
            vec = [0.0] * DIM
            for t in tl:
                d, sign = _hash_dim(t); vec[d] += sign * idf.get(t, 1.0)
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vecs.append([v / norm for v in vec])
        ent_sets = [set(m.get("entities", [])) for m in mems]
        adj = {}
        for ekey, w in self.data["edges"].items():
            a, b = ekey.split("|", 1)
            adj.setdefault(a, []).append((b, w))
            adj.setdefault(b, []).append((a, w))
        idx = {"mems": mems, "tok_sets": tok_sets, "idf": idf,
               "vecs": vecs, "ent_sets": ent_sets, "adj": adj}
        _INDEX_CACHE["idx"] = (key, idx)
        return idx

    def search(self, query, k=5, container_tag=None):
        """Hybrid: vector cosine + keyword IDF + graph boost + strength/recency."""
        tag = container_tag or self.tag
        if API_KEY:
            try:
                r = self._api("/v3/search", {"q": query, "containerTags": [tag],
                                             "limit": k})
                results = r.get("results", r) if isinstance(r, dict) else r
                out = [{"content": x.get("content") or x.get("memory") or str(x),
                        "score": x.get("score"), "source": LABEL}
                       for x in results][:k]
                if out:
                    return out
            except Exception:
                pass  # fall through to local, labeled in results
        idx = self._index(tag)
        mems = idx["mems"]
        if not mems:
            return []
        idf = idx["idf"]
        # Sparse query vector: same cosine, no 512-wide dot per memory.
        qraw = {}
        for t in tokens(query):
            d, sign = _hash_dim(t); qraw[d] = qraw.get(d, 0.0) + sign * idf.get(t, 1.0)
        qnorm = math.sqrt(sum(v * v for v in qraw.values())) or 1.0
        qvec = {d: v / qnorm for d, v in qraw.items()}
        qtoks = set(tokens(query))
        qents = set(entities(query)) | qtoks
        # Graph-neighbor boost via adjacency of query entities only
        # (was: every edge x every memory). g[e] = boost a memory gets
        # for containing entity e; edges with both ends in the query
        # are counted once, exactly as the old per-edge scan did.
        g = {}
        for q in qents:
            for other, w in idx["adj"].get(q, ()):
                g[other] = g.get(other, 0.0) + min(w, 5) * 0.03
        internal = [(a, b, w) for a in qents
                    for b, w in idx["adj"].get(a, ()) if b in qents and a < b]
        now = time.time()
        scored = []
        for i, m in enumerate(mems):
            vec = idx["vecs"][i]
            cos = sum(v * vec[d] for d, v in qvec.items())
            overlap = qtoks & idx["tok_sets"][i]
            kw = sum(idf.get(t, 1.0) for t in overlap)
            ents = idx["ent_sets"][i]
            graph = len(qents & ents) * 0.35 + sum(g.get(e, 0.0) for e in ents)
            for a, b, w in internal:
                if a in ents and b in ents:
                    graph -= min(w, 5) * 0.03
            recency = 1.0 / (1.0 + (now - m.get("updated", now)) / 86400.0)
            score = 3.0 * cos + 0.6 * kw + graph \
                + 0.15 * m.get("strength", 1.0) + 0.1 * recency
            if overlap or cos > 0.25:
                scored.append((score, m))
        scored.sort(key=lambda x: -x[0])
        out, seen = [], set()
        for score, m in scored:
            if m["content"] in seen:
                continue
            seen.add(m["content"])
            out.append({"content": m["content"], "score": round(score, 4),
                        "id": m["id"], "entities": m.get("entities", []),
                        "metadata": m.get("metadata", {}), "source": LABEL})
            if len(out) >= k:
                break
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
    src = ROOT / "lifetime_memory.json"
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
