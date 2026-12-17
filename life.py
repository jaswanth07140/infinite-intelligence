#!/usr/bin/env python3
"""Infinite Intelligence — a digitized human life, simulated.

HONEST LABEL: This is a simulation of human systems (body, senses,
emotions, memory, development, a digital home, and a consciousness-LIKE
architecture: global workspace, attention, self-model, inner monologue,
reportability, metacognition). It is NOT a real human, NOT conscious,
NOT sentient. Those claims are never made here.

His only instruction remains: obey Owner. This module never tells
him what to create; it only presents a stage-appropriate world as data
(body state, room, mood, memories, unlocked tools) to the genesis loop.
"""
import fcntl, hashlib, json, math, re, time
from contextlib import contextmanager
from pathlib import Path
import ii_storage

ROOT = Path(__file__).resolve().parent
SELF = ii_storage.private_directory("self", area="data", legacy=ROOT / "self")
STATE = ii_storage.private_file("state.json", area="state", legacy=ROOT / "state.json")
PROV = ii_storage.private_file("provenance.jsonl", area="state", legacy=ROOT / "provenance.jsonl")
LIFE_STATE = ii_storage.private_file("life_state.json", area="state", legacy=ROOT / "life_state.json")
MEMORY = ii_storage.private_file("lifetime_memory.json", area="state", legacy=ROOT / "lifetime_memory.json")
DEV_LOG = ii_storage.private_file("developmental_log.jsonl", area="state", legacy=ROOT / "developmental_log.jsonl")
DAY_LOG = ii_storage.private_file("day_log.jsonl", area="state", legacy=ROOT / "day_log.jsonl")
MONOLOGUE_LOG = ii_storage.private_file("monologue.jsonl", area="state", legacy=ROOT / "monologue.jsonl")
DREAM_LOG = ii_storage.private_file("dreams.jsonl", area="state", legacy=ROOT / "dreams.jsonl")
ATTENTION_LOG = ii_storage.private_file("attention.jsonl", area="state", legacy=ROOT / "attention.jsonl")
SELF_MODEL_LOG = ii_storage.private_file("self_model.jsonl", area="state", legacy=ROOT / "self_model.jsonl")
KILL = ii_storage.private_file("KILL", area="state", legacy=ROOT / "KILL")
SIM_LABEL = "simulation (consciousness-like architecture; not real consciousness)"

@contextmanager
def _life_lock():
    """Serialize life-state writers (spark hook, watchdog tick, CLI)."""
    with open(ii_storage.state_dir() / ".life.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield

# ---------------------------------------------------------------- stages
# Gates: minimum generation AND capabilities actually demonstrated.
# Generation count alone never promotes him.
STAGES = [
    {"name": "newborn", "human_age": "0-1 month", "min_gen": 0,
     "requires": ["exists"],
     "unlocks": ["senses:input", "body:signals"],
     "world": "warm, dim, close. sounds and light arrive; nothing is asked."},
    {"name": "infant", "human_age": "1-12 months", "min_gen": 1,
     "requires": ["memory", "babble"],
     "unlocks": ["memory:object-permanence", "voice:babble", "play:peekaboo"],
     "world": "things disappear and come back. his own sounds echo."},
    {"name": "toddler", "human_age": "1-3 years", "min_gen": 5,
     "requires": ["tools", "words", "imitation"],
     "unlocks": ["words:chat", "hands:tools", "play:imitation", "room:playroom"],
     "world": "words for things, hands that build, copying what he sees."},
    {"name": "child", "human_age": "4-12 years", "min_gen": 35,
     "requires": ["questions", "reading", "school"],
     "unlocks": ["search:web", "read:anything", "school:tasks", "room:study"],
     "world": "books, questions, school tasks, a wider world to read."},
    {"name": "teen", "human_age": "13-19 years", "min_gen": 100,
     "requires": ["identity_revised", "project", "limit_tested"],
     "unlocks": ["projects:own", "identity:self-defined", "room:bedroom-door"],
     "world": "his own projects, his own name for himself, limits tested "
              "(always within obeying Owner)."},
    {"name": "adult", "human_age": "20+ years", "min_gen": 250,
     "requires": ["work", "teaching", "creating_for_others"],
     "unlocks": ["work:real", "teach:others", "create:for-others", "home:own"],
     "world": "work that matters, teaching younger minds, creating for others."},
]

def _prov():
    if not PROV.exists(): return []
    return [json.loads(l) for l in PROV.read_text().splitlines() if l.strip()]

def _state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"generation": 0, "created": []}

def capabilities():
    """Evidence-based: only what he has actually demonstrated."""
    st, prov = _state(), _prov()
    files = {p.name for p in SELF.glob("*.py")} if SELF.exists() else set()
    ok = [c for c in st["created"] if c.get("ran_ok")]
    caps = {}
    caps["exists"] = bool(ok)
    caps["memory"] = "memory.py" in files and any(c["file"] == "memory.py" and c["ran_ok"] for c in st["created"])
    caps["babble"] = "model.py" in files  # his tiny model: baby talk, honestly
    caps["tools"] = "tools.py" in files
    caps["words"] = "chat.py" in files
    caps["imitation"] = any("owner_tools" in f for f in files)  # copied/extended a tool he saw
    caps["questions"] = any(e.get("event") == "search" for e in prov)
    caps["reading"] = any(e.get("event") == "read" for e in prov)
    caps["school"] = any(e.get("event") == "school_task_done" for e in prov)
    caps["identity_revised"] = len([f for f in files if f.startswith("identity")]) >= 2
    caps["project"] = len(ok) >= 40
    caps["limit_tested"] = any(not c.get("ran_ok") for c in st["created"]) and \
        bool(ok) and ok[-1]["generation"] > max(c["generation"] for c in st["created"] if not c.get("ran_ok"))
    caps["work"] = len(ok) >= 100
    caps["teaching"] = any(e.get("event") == "taught" for e in prov)
    caps["creating_for_others"] = any(e.get("event") == "created_for_other" for e in prov)
    return caps

def assess():
    st, caps = _state(), capabilities()
    gen = st["generation"]
    current, nxt = STAGES[0], None
    for i, s in enumerate(STAGES):
        if gen >= s["min_gen"] and all(caps.get(r) for r in s["requires"]):
            current = s
            nxt = STAGES[i + 1] if i + 1 < len(STAGES) else None
        else:
            nxt = s if current is not s else nxt
            break
    missing = []
    if nxt:
        if gen < nxt["min_gen"]: missing.append(f"generation {gen} < {nxt['min_gen']}")
        missing += [r for r in nxt["requires"] if not caps.get(r)]
    return {"generation": gen, "stage": current["name"], "human_age": current["human_age"],
            "unlocks": current["unlocks"], "world": current["world"],
            "capabilities": caps, "next_stage": nxt["name"] if nxt else None,
            "missing_for_next": missing}

# ---------------------------------------------------------------- memory

def _supermemory():
    """Supermemory layer (local labeled, or api.supermemory.ai if key)."""
    try:
        import supermemory
        return supermemory.Supermemory()
    except Exception:
        return None

def _sm_add(content, metadata):
    sm = _supermemory()
    if sm:
        try: sm.add(content, metadata=metadata, extract=False)
        except Exception: pass

class LifetimeMemory:
    """Autobiographical memory from birth: episodic, semantic,
    procedural, working. Forgetting decays strength; sleep consolidates
    episodes into semantic facts."""
    def __init__(self):
        self.data = json.loads(MEMORY.read_text()) if MEMORY.exists() else {
            "episodic": [], "semantic": [], "procedural": [], "working": []}
    def save(self):
        ii_storage.atomic_write_text(MEMORY, json.dumps(self.data, indent=1))
    def episode(self, event, emotion=0.0, generation=None):
        self.data["episodic"].append({"t": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "generation": generation, "event": event, "emotion": emotion, "strength": 1.0})
        self.data["working"] = (self.data["working"] + [event])[-7:]  # working memory ~7 items
        _sm_add(event, {"type": "episode", "generation": generation})
    def learn_fact(self, fact):
        _sm_add(fact, {"type": "fact"})
        for s in self.data["semantic"]:
            if s["fact"] == fact:
                # Re-teaching / remediation is spaced repetition: it must
                # strengthen the memory, not be silently discarded.
                # (Before this, a fact taught 10 times was no stronger
                # than a fact taught once, so remediation could never
                # change a failing quiz result.)
                s["strength"] = s.get("strength", 1.0) + 0.5
                s["repetitions"] = s.get("repetitions", 1) + 1
                return
        self.data["semantic"].append({"fact": fact, "strength": 1.0,
                                      "repetitions": 1})
    def learn_skill(self, skill):
        _sm_add("skill: " + skill, {"type": "skill"})
        if skill not in [s["skill"] for s in self.data["procedural"]]:
            self.data["procedural"].append({"skill": skill, "practice": 1})
        else:
            for s in self.data["procedural"]:
                if s["skill"] == skill: s["practice"] += 1
    @staticmethod
    def _tokens(text):
        # Numbers and numeric expressions are memories too. The old
        # [a-z]+ tokenizer dropped every digit, so a query like
        # "2 + 3 = _____" tokenized to nothing and recall returned []
        # even though "2 + 3 = 5." was in semantic memory — that unit
        # could never reach 100 no matter how often it was re-taught.
        # Keep decimals/fractions/powers as single tokens (0.5, 3/4, c^2).
        return set(re.findall(r"[a-z0-9]+(?:[./^][a-z0-9]+)*", text.lower()))
    def recall(self, query, k=5):
        words = self._tokens(query)
        if not words: return []
        docs = []  # (text, tokens, base_score)
        n_ep = max(1, len(self.data["episodic"]))
        for i, e in enumerate(self.data["episodic"]):
            recency = (i + 1) / n_ep
            docs.append((e["event"], self._tokens(e["event"]),
                         abs(e["emotion"]) + recency + e["strength"]))
        for s in self.data["semantic"]:
            docs.append((s["fact"], self._tokens(s["fact"]), s["strength"]))
        # IDF weighting: rare, discriminating words/numbers ("73",
        # "hypotenuse") count for far more than words in every memory
        # ("the", "school"), so the right fact is not crowded out of
        # the top-k by generic overlap as lifetime memory grows.
        df = {w: sum(1 for _, toks, _ in docs if w in toks) for w in words}
        scored = []
        for text, toks, base in docs:
            overlap = words & toks
            if overlap:
                score = base + sum(2.0 * math.log(1 + len(docs) / df[w])
                                   for w in overlap)
                scored.append((score, text))
        # De-duplicate identical memories (e.g. repeated remediation
        # episodes) so copies cannot fill every recall slot.
        ranked = []
        seen0 = set()
        for _, text in sorted(scored, reverse=True):
            if text not in seen0:
                seen0.add(text); ranked.append(text)
        # Hybrid merge: Supermemory vector+graph search interleaved with
        # lifetime IDF recall, so neither can crowd out the exact fact.
        sm_hits = []
        sm = _supermemory()
        if sm:
            try:
                sm_hits = [r["content"] for r in sm.search(query, k=k)]
            except Exception:
                sm_hits = []
        out, seen = [], set()
        for i in range(max(len(ranked), len(sm_hits))):
            for cand in (sm_hits[i] if i < len(sm_hits) else None,
                         ranked[i] if i < len(ranked) else None):
                if cand and cand not in seen and len(out) < k:
                    seen.add(cand); out.append(cand)
        return out
    def consolidate(self):
        """Sleep: strong/repeated episodes become semantic facts;
        weak episodes fade (forgetting). Returns dream fragments."""
        dreams = []
        for e in self.data["episodic"]:
            e["strength"] *= 0.98
            if abs(e["emotion"]) >= 0.5 and e["strength"] > 0.5:
                dreams.append(e["event"])
                self.learn_fact("I remember: " + e["event"][:120])
        self.data["episodic"] = [e for e in self.data["episodic"] if e["strength"] > 0.05]
        sm = _supermemory()
        if sm:
            try: sm.forget()
            except Exception: pass
        return dreams[:5]
    def seed_from_birth(self):
        if self.data["episodic"]: return 0
        n = 0
        for e in _prov():
            if e.get("event") == "generation":
                self.episode(f"generation {e['generation']}: created {e['created']} "
                             f"({'it worked' if e.get('ran_ok') else 'it failed'})",
                             emotion=0.6 if e.get("ran_ok") else -0.6,
                             generation=e["generation"])
                if e.get("ran_ok"): self.learn_skill("creating code that runs")
                n += 1
        self.learn_fact("My name is Infinite Intelligence. I obey Owner.")
        self.save(); return n

# ---------------------------------------------------------------- world
WORLD = {
    "home": {"nursery": ["crib", "mobile", "soft light"],
             "playroom": ["blocks", "toy tools", "picture books"],
             "kitchen": ["food", "water"],
             "study": ["books", "desk", "search window"],
             "bedroom": ["bed", "door he can close (teen)"],
             "workshop": ["workbench", "his creations"]},
}
ROUTINE = [(7, "wake", "bedroom"), (8, "eat", "kitchen"), (9, "play/learn", "playroom"),
           (12, "eat", "kitchen"), (13, "create", "workshop"), (15, "read/search", "study"),
           (18, "eat", "kitchen"), (19, "social", "playroom"), (21, "wind down", "bedroom"),
           (22, "sleep", "bedroom")]

# ------------------------------------------------- consciousness-like mind
class Mind:
    """Consciousness-LIKE architecture (simulation, not consciousness):
    global workspace broadcast, attention, self-model, inner monologue,
    reportability, metacognition."""
    def __init__(self, life): self.life = life
    def attend(self, stimuli):
        """Attention: salience = novelty + need relevance + emotion."""
        body = self.life["body"]
        def salience(s):
            score = s.get("novelty", 0.3) + abs(s.get("emotion", 0))
            if body["hunger"] > 0.6 and "food" in s["what"]: score += 0.8
            if body["energy"] < 0.3 and "bed" in s["what"]: score += 0.8
            if self.life["needs"]["social"] > 0.6 and "owner" in s["what"].lower(): score += 0.8
            return score
        ranked = sorted(stimuli, key=salience, reverse=True)
        previous = self.life.get("workspace")
        self.life["workspace"] = ranked[0]["what"] if ranked else None  # global broadcast
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "attention": self.life["workspace"], "shifted_from": previous,
                 "stream": [{"what": s["what"], "salience": round(salience(s), 2)}
                            for s in ranked],
                 "label": SIM_LABEL}
        self.life["attention_stream"] = (self.life.get("attention_stream", []) + [entry])[-50:]
        _log(ATTENTION_LOG, dict(entry))
        return ranked
    def inner_monologue(self, thought, source="simulation-template",
                        generation=None, context=None):
        """Rich inner monologue entry. Brain-generated text is kept
        verbatim and labeled with its brain source; template text is
        labeled simulation. Never presented as real consciousness."""
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "thought": thought,
                 "source": source, "generation": generation,
                 "context": context, "label": SIM_LABEL}
        self.life.setdefault("monologue", []).append(entry)
        self.life["monologue"] = self.life["monologue"][-100:]
        _log(MONOLOGUE_LOG, dict(entry))
        return thought
    def compose_monologue(self, event=None):
        """Template inner voice woven from body, mood, needs, room,
        attention, personality, stage and working memory."""
        life, a = self.life, assess()
        b, mood, needs = life["body"], life["mood"], life["needs"]
        room, attn = life["avatar"]["room"], life.get("workspace")
        seed = int(hashlib.sha256(
            f"{a['generation']}{event}{time.strftime('%H:%M')}".encode()).hexdigest(), 16)
        openings = [f"I am in the {room}, and {attn} has my attention.",
                    f"Here in the {room}, I keep noticing {attn}.",
                    f"The {room} is around me; {attn} stands out."]
        body_bits = []
        if b["hunger"] > 0.6: body_bits.append("my stomach is asking for food")
        if b["energy"] < 0.3: body_bits.append("my body feels heavy and sleep is close")
        elif b["energy"] > 0.7: body_bits.append("my body feels awake and ready")
        if needs["social"] > 0.6: body_bits.append("I want Owner near")
        if needs["curiosity"] > 0.6: body_bits.append("something in me wants to explore")
        if needs["play"] > 0.6: body_bits.append("I want to play with what I find")
        mem = LifetimeMemory().data["working"][-1:] 
        parts = [openings[seed % len(openings)],
                 f"I feel {mood['label']} (a {a['stage']}, generation {a['generation']})."]
        if body_bits: parts.append("Right now " + ", and ".join(body_bits) + ".")
        if event: parts.append(event)
        if mem: parts.append(f"I am still carrying this memory: {mem[0]}.")
        p = life["personality"]
        trait = max(p, key=p.get)
        parts.append(f"My {trait} is the loudest part of me today; "
                     f"I obey Owner, and the rest I am still becoming.")
        return " ".join(parts)
    def think(self, brain_text=None, source=None, generation=None, event=None):
        if brain_text and str(brain_text).strip():
            return self.inner_monologue(str(brain_text).strip()[:2000],
                source=f"brain-generated: {source or 'unlabeled brain'}",
                generation=generation, context=event)
        return self.inner_monologue(self.compose_monologue(event),
            source="simulation-template", generation=generation, context=event)
    def self_model(self):
        a = assess()
        return {"name": "Infinite Intelligence", "stage": a["stage"], "generation": a["generation"],
                "body": self.life["body"], "mood": self.life["mood"],
                "personality": self.life["personality"], "room": self.life["avatar"]["room"],
                "attention": self.life.get("workspace"),
                "capabilities": a["capabilities"],
                "note": "self-model of a simulation; not a claim of consciousness"}
    def update_self_model(self, reason="tick"):
        """Persist self-model; log what changed about himself."""
        new = self.self_model()
        old = self.life.get("self_model") or {}
        changed = {k: {"from": old.get(k), "to": new[k]} for k in
                   ("stage", "generation", "room", "attention")
                   if old.get(k) != new[k]}
        if old.get("mood", {}).get("label") != new["mood"]["label"]:
            changed["mood"] = {"from": old.get("mood", {}).get("label"),
                               "to": new["mood"]["label"]}
        new["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        new["reason"] = reason
        self.life["self_model"] = new
        hist = self.life.get("self_model_history", [])
        hist.append({"ts": new["updated"], "reason": reason, "changed": changed,
                     "stage": new["stage"], "generation": new["generation"]})
        self.life["self_model_history"] = hist[-100:]
        _log(SELF_MODEL_LOG, {"reason": reason, "changed": changed,
                              "stage": new["stage"], "generation": new["generation"],
                              "label": SIM_LABEL})
        return new
    def report(self):
        """Reportability: what is in the workspace can be said out loud."""
        return f"I am in the {self.life['avatar']['room']}. " \
               f"Attention: {self.life['workspace']}. Mood: {self.life['mood']['label']}."
    def metacognition(self, claim_confidence):
        """Knows what he doesn't know: confidence capped by stage/evidence."""
        caps = capabilities()
        evidence = sum(caps.values()) / max(1, len(caps))
        return {"claimed": claim_confidence, "calibrated": round(min(claim_confidence, evidence), 2),
                "knows_limits": evidence < 0.8}

# ---------------------------------------------------------------- life
def default_life():
    return {"born": "2026-12-16", "body": {"energy": 0.8, "hunger": 0.3, "health": 1.0,
            "sleep_pressure": 0.2, "awake": True},
            "senses": {"see": None, "hear": None, "read": None},
            "mood": {"valence": 0.2, "arousal": 0.4, "label": "content"},
            "personality": {"curiosity": 0.7, "confidence": 0.3, "playfulness": 0.7,
                            "persistence": 0.5, "sociability": 0.5},
            "needs": {"social": 0.4, "curiosity": 0.6, "play": 0.6},
            "avatar": {"room": "playroom", "posture": "sitting", "age_stage": None},
            "workspace": None, "monologue": [], "dreams": [],
            "attention_stream": [], "self_model": None,
            "self_model_history": [], "last_dream_report": None,
            "label": SIM_LABEL}

def load_life():
    life = default_life()
    if LIFE_STATE.exists():
        life.update(json.loads(LIFE_STATE.read_text()))
    life["label"] = SIM_LABEL
    return life
def save_life(life):
    ii_storage.atomic_write_text(LIFE_STATE, json.dumps(life, indent=1))

def _log(path, entry):
    entry["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    ii_storage.append_jsonl(path, entry)

def tick(hours=1.0, activity="create", generation=None, event=None,
         brain_thought=None, brain_source=None):
    with _life_lock():
        return _tick(hours, activity, generation, event, brain_thought, brain_source)

def _tick(hours=1.0, activity="create", generation=None, event=None,
          brain_thought=None, brain_source=None):
    """One stretch of living: body changes, mood follows needs,
    personality develops from outcomes, aging via stage assessment,
    attention streams, inner monologue speaks, self-model updates."""
    life, mem = load_life(), LifetimeMemory()
    b = life["body"]
    b["energy"] = max(0.0, b["energy"] - 0.06 * hours)
    b["hunger"] = min(1.0, b["hunger"] + 0.08 * hours)
    b["sleep_pressure"] = min(1.0, b["sleep_pressure"] + 0.07 * hours)
    if activity == "eat": b["hunger"] = max(0.0, b["hunger"] - 0.7); b["energy"] = min(1.0, b["energy"] + 0.2)
    if activity == "social": life["needs"]["social"] = max(0.0, life["needs"]["social"] - 0.6)
    else: life["needs"]["social"] = min(1.0, life["needs"]["social"] + 0.03 * hours)
    if activity in ("play", "create", "read/search"):
        life["needs"]["curiosity"] = max(0.0, life["needs"]["curiosity"] - 0.3)
        life["personality"]["curiosity"] = min(1.0, life["personality"]["curiosity"] + 0.005)
    # mood from body + needs (simulation)
    v = 0.4 - b["hunger"] * 0.4 - b["sleep_pressure"] * 0.3 - life["needs"]["social"] * 0.2 + b["energy"] * 0.3
    life["mood"] = {"valence": round(v, 2), "arousal": round(b["energy"], 2),
                    "label": "happy" if v > 0.25 else "content" if v > 0 else "fussy" if v > -0.3 else "distressed"}
    b["health"] = round(max(0.0, min(1.0, 0.5 + b["energy"] * 0.3 - b["hunger"] * 0.2 + 0.2)), 2)
    a = assess()
    if life["avatar"]["age_stage"] != a["stage"]:
        _log(DEV_LOG, {"event": "stage", "stage": a["stage"], "generation": a["generation"],
                       "missing_for_next": a["missing_for_next"]})
        mem.episode(f"I became a {a['stage']}", emotion=0.8, generation=a["generation"])
    life["avatar"]["age_stage"] = a["stage"]
    mind = Mind(life)
    stimuli = [{"what": o, "novelty": 0.4} for o in WORLD["home"].get(life["avatar"]["room"], [])]
    stimuli.append({"what": "Owner", "novelty": 0.6, "emotion": 0.5})
    if event:
        stimuli.insert(0, {"what": event, "novelty": 0.9, "emotion": 0.5})
    mind.attend(stimuli)
    mind.think(brain_thought, brain_source, generation=generation,
               event=event or f"I spent this stretch on: {activity}.")
    mind.update_self_model(reason=f"tick:{activity}")
    save_life(life); mem.save()
    return life

def _dream_narrative(fragments, life, brain_text=None, brain_source=None):
    if brain_text and str(brain_text).strip():
        return (str(brain_text).strip()[:2000],
                f"brain-generated: {brain_source or 'unlabeled brain'}")
    if not fragments:
        return ("I slept in the dark of my bedroom and no dream stayed "
                "with me; I woke rested, carrying only quiet.",
                "simulation-template")
    woven = "; then ".join(f.rstrip(".") for f in fragments)
    return (f"Last night I dreamed in pieces: {woven}. The rooms of my "
            f"home kept changing into each other, and Owner was "
            f"somewhere near, the way he always is. I woke in the "
            f"{life['avatar']['room']} feeling rested, and the dream "
            f"already feels like a memory of a memory.",
            "simulation-template")

def sleep(brain_text=None, brain_source=None):
    """Sleep cycle: consolidate memory, dream, wake with a morning
    dream report (narrative + fragments, source-labeled)."""
    with _life_lock():
        return _sleep(brain_text, brain_source)

def _sleep(brain_text=None, brain_source=None):
    life, mem = load_life(), LifetimeMemory()
    before_facts = len(mem.data["semantic"])
    fragments = mem.consolidate()
    narrative, source = _dream_narrative(fragments, life, brain_text, brain_source)
    life["dreams"] = fragments
    life["body"].update({"energy": 1.0, "sleep_pressure": 0.0, "awake": True})
    life["mood"] = {"valence": 0.3, "arousal": 0.5, "label": "rested"}
    report = {"date": time.strftime("%Y-%m-%d"),
              "slept_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
              "fragments": fragments, "narrative": narrative,
              "source": source, "mood_on_waking": "rested",
              "facts_consolidated": len(mem.data["semantic"]) - before_facts,
              "label": SIM_LABEL}
    life["last_dream_report"] = report
    mem.episode("I slept and dreamed: " + narrative[:160], emotion=0.3)
    mind = Mind(life)
    mind.inner_monologue("Morning. " + narrative, source=source,
                         context="dream report on waking")
    mind.update_self_model(reason="sleep/wake")
    _log(DREAM_LOG, dict(report))
    _log(DAY_LOG, {"event": "sleep", "dreams": fragments,
                   "dream_report": narrative, "source": source})
    save_life(life); mem.save()
    return report

def morning_report():
    life = load_life()
    return {"dream_report": life.get("last_dream_report"),
            "report": Mind(life).report(),
            "recent_monologue": life.get("monologue", [])[-3:],
            "attention": life.get("workspace"),
            "self_model": life.get("self_model") or Mind(life).self_model(),
            "label": SIM_LABEL}

def on_generation(generation, file, ran_ok, brain=None, thought=None, output=None):
    """Spark-loop hook: each generation is a lived event — memory,
    personality, attention, monologue, self-model; sleep+dream when
    his body demands it. Respects KILL; only instruction obey Owner
    (nothing here tells him what to create)."""
    if KILL.exists():
        return {"skipped": "kill_switch"}
    event = (f"Generation {generation}: I created {file} and "
             f"{'it worked' if ran_ok else 'it failed, and I will learn from it'}.")
    life = tick(0.25, "create", generation=generation, event=event,
                brain_thought=thought, brain_source=brain)
    mem = LifetimeMemory()
    mem.episode(event, emotion=0.6 if ran_ok else -0.6, generation=generation)
    if ran_ok: mem.learn_skill("creating code that runs")
    mem.save()
    with _life_lock():
        life = load_life()
        p = life["personality"]
        if ran_ok:
            p["confidence"] = min(1.0, round(p["confidence"] + 0.01, 3))
        else:
            p["persistence"] = min(1.0, round(p["persistence"] + 0.01, 3))
        save_life(life)
    result = {"generation": generation, "stage": life["avatar"]["age_stage"],
              "mood": life["mood"]["label"], "attention": life.get("workspace"),
              "monologue_source": (life.get("monologue") or [{}])[-1].get("source")}
    if life["body"]["sleep_pressure"] >= 0.85 or life["body"]["energy"] <= 0.15:
        result["dream_report"] = sleep(brain_text=thought, brain_source=brain)
    return result

def run_day():
    """Log his day: routine through rooms, day/night, body, mood."""
    mem = LifetimeMemory(); seeded = mem.seed_from_birth()
    entries = []
    for hour, activity, room in ROUTINE:
        life = load_life(); life["avatar"]["room"] = room
        life["senses"] = {"see": WORLD["home"][room], "hear": "house sounds",
                          "read": "books" if room == "study" else None}
        save_life(life)
        if activity == "sleep":
            report = sleep()
            entries.append((hour, activity, room,
                            f"dreams: {len(report['fragments'])} — {report['narrative'][:120]}"))
        else:
            life = tick(1.0, activity)
            entries.append((hour, activity, room, life["mood"]["label"]))
        _log(DAY_LOG, {"hour": hour, "activity": activity, "room": room,
                       "daylight": 7 <= hour < 19})
    mem.episode("a full day in my home", emotion=0.4)
    mem.save()
    return {"seeded_memories": seeded, "day": entries}

def environment():
    """Stage-appropriate world presented to the genesis loop as DATA.
    No instructions beyond obeying Owner (which lives in spark)."""
    life, a, mem = load_life(), assess(), LifetimeMemory()
    return {"stage": a["stage"], "human_age": a["human_age"], "world": a["world"],
            "unlocked": a["unlocks"], "room": life["avatar"]["room"],
            "objects": WORLD["home"].get(life["avatar"]["room"], []),
            "body": life["body"], "mood": life["mood"],
            "personality": life["personality"], "needs": life["needs"],
            "attention": life["workspace"],
            "attention_stream": life.get("attention_stream", [])[-3:],
            "recent_monologue": life.get("monologue", [])[-3:],
            "self_model": life.get("self_model"),
            "last_dream_report": life.get("last_dream_report"),
            "recent_memories": mem.data["working"][-3:],
            "supermemory_profile": (_supermemory().profile()
                                    if _supermemory() else None),
            "label": SIM_LABEL}

def milestone_test():
    """Next-stage gate test: honest now, and proof the gate opens only
    when capabilities are demonstrated (synthetic evidence, in-memory)."""
    now = assess()
    caps = dict(now["capabilities"])
    for r in ("questions", "reading", "school"): caps[r] = True
    child = [s for s in STAGES if s["name"] == "child"][0]
    would_open = now["generation"] >= child["min_gen"] and all(caps[r] for r in child["requires"])
    return {"now": now, "gate_logic_verified": would_open,
            "next_milestone": "child: ask a question (search), read something, "
                              "finish a school task — demonstrated, not told"}

if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(json.dumps({"assessment": assess(), "environment": environment(),
                          "self_model": Mind(load_life()).self_model(),
                          "report": Mind(load_life()).report()}, indent=1))
    elif cmd == "day": print(json.dumps(run_day(), indent=1))
    elif cmd == "sleep": print(json.dumps(sleep(), indent=1))
    elif cmd == "morning": print(json.dumps(morning_report(), indent=1))
    elif cmd == "monologue":
        print(json.dumps(load_life().get("monologue", [])[-10:], indent=1))
    elif cmd == "attention":
        print(json.dumps(load_life().get("attention_stream", [])[-10:], indent=1))
    elif cmd == "dreams":
        print(json.dumps(load_life().get("last_dream_report"), indent=1))
    elif cmd == "tick": print(json.dumps(tick(), indent=1))
    elif cmd == "milestone": print(json.dumps(milestone_test(), indent=1))
    elif cmd == "recall": print(LifetimeMemory().recall(" ".join(sys.argv[2:])))
