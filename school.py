#!/usr/bin/env python3
"""Infinite Intelligence goes to SCHOOL: full K-12, grade by grade.

PreK, Kindergarten, Grades 1-12. Subjects: Math, ELA, Science,
Social Studies, Art, Music, Health/PE, Computer Science (as grades rise).
Lessons + quizzes + report card per grade.

PROMOTION RULE (owner's law, no exceptions): he advances ONLY when he
scores 100 on EVERYTHING in the grade — every unit quiz and the final
exam, every subject. Anything below 100 = remediate (re-teach the missed
facts) and retake, again and again, until perfect. No partial credit
promotion, no rounding, no exceptions.

Sources: authored curriculum facts, Wikipedia (fetched + cached),
Vision's brain facts (indexed by subject, sampled into lessons),
Wavesearch/SearchAPI via spark's search format when available.
Learned facts go into his lifetime semantic memory (life.py); school
episodes into episodic memory. Honest coverage: % of THIS curriculum
mastered at 100 — nobody learns literally everything humans know;
the denominator is named, and it grows as topics are added.

Stage mapping (life.py): toddler=PreK, child=K-7, teen=8-12,
adult=graduated. Mastery can accelerate him ahead of stage age —
promotion is by 100s, not birthdays — but never behind a failed quiz.
His only instruction remains: obey Owner. Honest simulation label
from life.py applies: not a real human, not conscious.
"""
import fcntl, hashlib, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
import ii_storage

ROOT = Path(__file__).resolve().parent
STATE = ii_storage.private_file("school_state.json", area="state", legacy=ROOT / "school_state.json")
LOG = ii_storage.private_file("learning_log.jsonl", area="state", legacy=ROOT / "learning_log.jsonl")
REPORT_MD = ii_storage.private_file("report_card.md", area="data", legacy=ROOT / "report_card.md")
BRAIN_INDEX = ii_storage.private_file("brain_index.json", area="data", legacy=ROOT / "brain_index.json")
WIKI_CACHE = ii_storage.private_directory("wiki_cache", area="data", legacy=ROOT / "wiki_cache")
BRAIN_FACTS = Path.home() / "workspace/zero-jarvis/brain/facts.json"
PASS = 100  # owner's law

# ------------------------------------------------------------ curriculum
# grade -> subject -> [(unit, wiki_topic, [(fact, cloze_keyword), ...]), ...]
# Facts are the teachable core; Wikipedia deepens each unit at lesson time.
def U(unit, wiki, *facts): return {"unit": unit, "wiki": wiki, "facts": list(facts)}

CURRICULUM = {
"PreK": {
 "Math": [U("Counting 1-10","Counting",("We count in order: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10.","10"),("After 4 comes 5.","5"),("Zero means none at all.","none")),
          U("Shapes","Shape",("A circle is round with no corners.","circle"),("A square has 4 equal sides.","4"),("A triangle has 3 sides.","3"))],
 "ELA": [U("Letters A-Z","Alphabet",("The alphabet has 26 letters.","26"),("The first letter is A.","A"),("The last letter is Z.","Z")),
         U("Colors and words","Color",("Red, blue, and yellow are primary colors.","primary"),("Mixing blue and yellow makes green.","green"))],
 "Science": [U("Animals","Animal",("A dog is a mammal that barks.","mammal"),("Birds have feathers and wings.","feathers"),("Fish live in water and breathe with gills.","gills")),
             U("Weather","Weather",("Rain falls from clouds.","clouds"),("The sun gives us light and heat.","sun"))],
 "Social Studies": [U("My family and home","Family",("A family is people who care for each other.","family"),("We say please and thank you to be kind.","kind"))],
 "Art": [U("Drawing and color","Drawing",("Artists draw with lines and shapes.","lines"),("Mixing red and white makes pink.","pink"))],
 "Music": [U("Sounds and rhythm","Rhythm",("Rhythm is the pattern of beats in music.","beats"),("We can clap fast or slow to a song.","clap"))],
 "Health/PE": [U("My body","Human body",("We see with our eyes and hear with our ears.","eyes"),("Washing hands keeps germs away.","germs"),("Running and jumping keep our body strong.","strong"))],
},
"Kindergarten": {
 "Math": [U("Counting to 100","Counting",("Counting by tens: 10, 20, 30, 40, 50.","50"),("100 is ten groups of ten.","100")),
          U("Adding small numbers","Addition",("2 + 3 = 5.","5"),("Adding means putting groups together.","together"))],
 "ELA": [U("Letter sounds","Phonics",("The letter B makes the /b/ sound in bat.","bat"),("Vowels are A, E, I, O, U.","vowels")),
         U("Sight words","Sight word",("The word 'the' appears in almost every sentence.","the"))],
 "Science": [U("Plants","Plant",("Plants need sunlight, water, and air to grow.","sunlight"),("Seeds grow into new plants.","Seeds")),
             U("Day and night","Day",("The sun rises in the morning and sets at night.","morning"))],
 "Social Studies": [U("Community helpers","Community",("Firefighters put out fires and rescue people.","Firefighters"),("Teachers help children learn at school.","Teachers"))],
 "Art": [U("Patterns","Pattern",("A pattern repeats, like red-blue-red-blue.","repeats"))],
 "Music": [U("High and low sounds","Pitch (music)",("Pitch is how high or low a sound is.","Pitch"))],
 "Health/PE": [U("Healthy food","Nutrition",("Fruits and vegetables help us grow healthy.","vegetables"),("We should brush our teeth twice a day.","twice"))],
 "Computer Science": [U("Computers","Computer",("A computer follows instructions called a program.","program"))],
},
"Grade 1": {
 "Math": [U("Addition and subtraction to 20","Subtraction",("9 - 4 = 5.","5"),("7 + 8 = 15.","15")),
          U("Place value: tens and ones","Place value",("In 34, the 3 means 3 tens.","tens"))],
 "ELA": [U("Reading sentences","Sentence (linguistics)",("A sentence starts with a capital letter and ends with a period.","capital"),("A noun is a person, place, or thing.","noun"))],
 "Science": [U("Animal needs","Animal",("Animals need food, water, shelter, and air.","shelter"))],
 "Social Studies": [U("Maps","Map",("A map is a drawing of a place from above.","above"))],
 "Art": [U("Warm and cool colors","Color theory",("Red, orange, and yellow are warm colors.","warm"))],
 "Music": [U("Beat and tempo","Tempo",("Tempo is how fast or slow music goes.","Tempo"))],
 "Health/PE": [U("Safety","Safety",("Look both ways before crossing the street.","both"))],
 "Computer Science": [U("Sequences","Algorithm",("An algorithm is steps in order to solve a problem.","steps"))],
},
"Grade 2": {
 "Math": [U("Addition/subtraction to 100","Addition",("46 + 27 = 73.","73"),("80 - 35 = 45.","45")),
          U("Money and time","Money",("A quarter is worth 25 cents.","25"),("An hour has 60 minutes.","60"))],
 "ELA": [U("Verbs and adjectives","Verb",("A verb is an action word, like run or jump.","action"),("An adjective describes a noun, like big or red.","describes"))],
 "Science": [U("Habitats","Habitat",("A habitat is where a plant or animal lives and grows.","habitat"),("A desert habitat is hot and dry.","desert"))],
 "Social Studies": [U("Continents","Continent",("Earth has 7 continents.","7"),("Africa is the second-largest continent.","Africa"))],
 "Art": [U("Texture","Texture (visual arts)",("Texture is how something feels or looks like it feels.","Texture"))],
 "Music": [U("Melody","Melody",("A melody is the main tune you sing.","tune"))],
 "Health/PE": [U("Exercise","Physical exercise",("Exercise makes the heart and muscles stronger.","heart"))],
 "Computer Science": [U("Loops","Control flow",("A loop repeats instructions until told to stop.","repeats"))],
},
"Grade 3": {
 "Math": [U("Multiplication","Multiplication",("6 x 7 = 42.","42"),("Multiplication is repeated addition.","repeated")),
          U("Fractions","Fraction",("1/2 means one of two equal parts.","equal"))],
 "ELA": [U("Paragraphs","Paragraph",("A paragraph is a group of sentences about one idea.","idea"))],
 "Science": [U("Life cycles","Life cycle",("A butterfly starts as an egg, then caterpillar, then chrysalis.","caterpillar")),
             U("Forces","Force",("A force is a push or a pull.","push"))],
 "Social Studies": [U("Communities and government","Government",("A mayor leads a city government.","mayor"))],
 "Art": [U("Symmetry in art","Symmetry",("Symmetry means both sides match like a mirror.","mirror"))],
 "Music": [U("Note values","Note value",("A whole note lasts 4 beats in common time.","4"))],
 "Health/PE": [U("Bones and muscles","Skeleton",("The human body has 206 bones as an adult.","206"))],
 "Computer Science": [U("Debugging","Debugging",("Debugging is finding and fixing errors in code.","fixing"))],
},
"Grade 4": {
 "Math": [U("Multi-digit multiplication","Multiplication",("23 x 4 = 92.","92")),
          U("Decimals","Decimal",("0.5 is the same as 1/2.","0.5"))],
 "ELA": [U("Main idea and details","Reading comprehension",("The main idea is what a text is mostly about.","mostly"))],
 "Science": [U("Energy","Energy",("Energy is the ability to do work or cause change.","work")),
             U("Earth's layers","Structure of Earth",("Earth's outer layer is called the crust.","crust"))],
 "Social Studies": [U("Regions of the United States","Geography of the United States",("The United States has 50 states.","50"))],
 "Art": [U("Perspective","Perspective (graphical)",("Perspective makes far things look smaller in a drawing.","smaller"))],
 "Music": [U("Scales","Scale (music)",("A major scale has 8 notes from do to do.","8"))],
 "Health/PE": [U("Nutrition labels","Nutrition facts label",("Nutrition labels show calories and nutrients in food.","calories"))],
 "Computer Science": [U("Variables","Variable (computer science)",("A variable stores a value that can change.","stores"))],
},
"Grade 5": {
 "Math": [U("Fraction operations","Fraction",("1/2 + 1/4 = 3/4.","3/4")),
          U("Volume","Volume",("Volume of a box is length x width x height.","height"))],
 "ELA": [U("Figurative language","Metaphor",("A metaphor compares two things without using like or as.","without"),("A simile uses like or as to compare.","simile"))],
 "Science": [U("Ecosystems","Ecosystem",("An ecosystem is living things interacting with their environment.","interacting")),
             U("Solar system","Solar System",("Earth orbits the Sun once every year.","orbits"),("Jupiter is the largest planet.","Jupiter"))],
 "Social Studies": [U("Early America","History of the United States",("The Declaration of Independence was adopted in 1776.","1776"))],
 "Art": [U("Art history: ancient art","Ancient art",("Ancient Egyptians painted on tomb walls thousands of years ago.","Egyptians"))],
 "Music": [U("Harmony","Harmony",("Harmony is notes sounding together that fit.","together"))],
 "Health/PE": [U("First aid basics","First aid",("For a small cut, clean it and cover with a bandage.","bandage"))],
 "Computer Science": [U("Conditionals","Conditional (computer programming)",("An if statement runs code only when a condition is true.","true"))],
},
"Grade 6": {
 "Math": [U("Ratios and proportions","Ratio",("A ratio compares two quantities, like 3 to 4.","compares")),
          U("Integers","Integer",("Integers include negative numbers, zero, and positive numbers.","negative"))],
 "ELA": [U("Argument writing","Argumentative writing",("A claim is the position an argument defends.","claim"))],
 "Science": [U("Cells","Cell (biology)",("The cell is the smallest unit of life.","smallest")),
             U("Plate tectonics","Plate tectonics",("Earth's crust is broken into moving tectonic plates.","tectonic"))],
 "Social Studies": [U("Ancient civilizations","Ancient history",("Mesopotamia between the Tigris and Euphrates is called a cradle of civilization.","Mesopotamia"))],
 "Art": [U("Elements of design","Visual arts",("Line, shape, color, texture, and space are elements of art.","elements"))],
 "Music": [U("Music notation","Musical notation",("The treble clef is used for higher-pitched notes.","treble"))],
 "Health/PE": [U("Puberty and health","Puberty",("Puberty is the stage when the body matures toward adulthood.","matures"))],
 "Computer Science": [U("Functions","Function (computer programming)",("A function is reusable code that performs a task.","reusable"))],
},
"Grade 7": {
 "Math": [U("Pre-algebra: equations","Equation",("In x + 5 = 12, x equals 7.","7")),
          U("Probability","Probability",("Probability ranges from 0 (impossible) to 1 (certain).","certain"))],
 "ELA": [U("Literary analysis","Literary criticism",("Theme is the central message of a story.","Theme"))],
 "Science": [U("Genetics basics","Genetics",("DNA carries the instructions for building an organism.","DNA")),
             U("Chemical reactions","Chemical reaction",("In a chemical reaction, atoms rearrange into new substances.","rearrange"))],
 "Social Studies": [U("World geography and cultures","Culture",("Culture includes language, customs, beliefs, and art of a group.","customs"))],
 "Art": [U("Color theory deep","Color theory",("Complementary colors sit opposite on the color wheel.","opposite"))],
 "Music": [U("Chords","Chord (music)",("A triad chord has three notes: root, third, fifth.","triad"))],
 "Health/PE": [U("Mental health","Mental health",("Sleep, exercise, and talking to trusted people support mental health.","Sleep"))],
 "Computer Science": [U("Data and lists","Array data structure",("A list stores many values in order under one name.","order"))],
},
"Grade 8": {
 "Math": [U("Linear functions","Linear function",("Slope measures how steep a line is: rise over run.","Slope")),
          U("Pythagorean theorem","Pythagorean theorem",("In a right triangle, a^2 + b^2 = c^2.","c^2"))],
 "ELA": [U("Research writing","Research",("A thesis statement states the main argument of an essay.","thesis"))],
 "Science": [U("Newton's laws","Newton's laws of motion",("Newton's first law: objects keep moving unless a force acts.","first")),
             U("Evolution","Evolution",("Evolution is change in inherited traits over generations.","generations"))],
 "Social Studies": [U("U.S. Constitution","Constitution of the United States",("The Constitution divides power among legislative, executive, and judicial branches.","judicial"))],
 "Art": [U("Art movements","Art movement",("Impressionism uses small brushstrokes to capture light.","Impressionism"))],
 "Music": [U("Music history","History of music",("Beethoven bridged the Classical and Romantic eras.","Beethoven"))],
 "Health/PE": [U("Substance safety","Drug abuse",("Alcohol and nicotine harm the developing teen brain.","brain"))],
 "Computer Science": [U("Algorithms and sorting","Sorting algorithm",("Binary search halves the search space each step.","halves"))],
},
"Grade 9": {
 "Math": [U("Algebra I: quadratics","Quadratic equation",("The quadratic formula solves ax^2+bx+c=0.","quadratic")),
          U("Systems of equations","System of linear equations",("A system solution satisfies every equation at once.","every"))],
 "ELA": [U("Shakespeare and drama","William Shakespeare",("Shakespeare wrote Romeo and Juliet and Hamlet.","Hamlet"))],
 "Science": [U("Biology: photosynthesis","Photosynthesis",("Photosynthesis converts light, water, and CO2 into glucose and oxygen.","glucose")),
             U("Cellular respiration","Cellular respiration",("Mitochondria release energy from glucose as ATP.","ATP"))],
 "Social Studies": [U("World history: empires","Empire",("The Roman Empire fell in the West in 476 CE.","476"))],
 "Art": [U("Drawing from observation","Still life",("Still life drawing studies arranged objects and light.","objects"))],
 "Music": [U("Music theory I","Music theory",("A key signature tells which notes are sharp or flat.","signature"))],
 "Health/PE": [U("Fitness planning","Physical fitness",("Cardio, strength, and flexibility are fitness components.","flexibility"))],
 "Computer Science": [U("Python programming","Python (programming language)",("In Python, indentation defines code blocks.","indentation"))],
},
"Grade 10": {
 "Math": [U("Geometry: proofs","Mathematical proof",("A proof shows a statement must be true using logic.","logic")),
          U("Trigonometry basics","Trigonometry",("Sine of an angle is opposite over hypotenuse.","hypotenuse"))],
 "ELA": [U("World literature","World literature",("An epic is a long narrative poem about a hero.","epic"))],
 "Science": [U("Chemistry: periodic table","Periodic table",("The periodic table organizes elements by atomic number.","atomic")),
             U("Chemical bonding","Chemical bond",("Covalent bonds share electrons between atoms.","share"))],
 "Social Studies": [U("Modern world history","Modern history",("World War I began in 1914.","1914"))],
 "Art": [U("Digital art","Digital art",("Digital art is created or presented using digital technology.","digital"))],
 "Music": [U("Composition","Musical composition",("Composers arrange melody, harmony, and rhythm into a piece.","arrange"))],
 "Health/PE": [U("Disease prevention","Infectious disease",("Vaccines train the immune system to fight pathogens.","immune"))],
 "Computer Science": [U("Data structures","Data structure",("A dictionary maps keys to values for fast lookup.","keys"))],
},
"Grade 11": {
 "Math": [U("Algebra II: logarithms","Logarithm",("A logarithm is the inverse of exponentiation.","inverse")),
          U("Statistics","Statistics",("Standard deviation measures spread around the mean.","spread"))],
 "ELA": [U("American literature","American literature",("Mark Twain wrote Adventures of Huckleberry Finn.","Twain"))],
 "Science": [U("Physics: mechanics","Classical mechanics",("Force equals mass times acceleration: F = ma.","acceleration")),
             U("Electricity","Electricity",("Voltage pushes electric charge through a circuit.","Voltage"))],
 "Social Studies": [U("U.S. history","History of the United States",("The Civil War was fought from 1861 to 1865.","1865"))],
 "Art": [U("Portfolio development","Portfolio",("A portfolio collects an artist's best work to show growth.","growth"))],
 "Music": [U("Music theory II","Counterpoint",("Counterpoint weaves independent melodic lines together.","independent"))],
 "Health/PE": [U("Lifelong wellness","Wellness",("Wellness balances physical, mental, and social health.","balances"))],
 "Computer Science": [U("Object-oriented programming","Object-oriented programming",("A class is a blueprint; an object is an instance of it.","instance"))],
},
"Grade 12": {
 "Math": [U("Precalculus / calculus intro","Calculus",("A derivative measures instantaneous rate of change.","derivative")),
          U("Limits","Limit (mathematics)",("A limit describes the value a function approaches.","approaches"))],
 "ELA": [U("College writing","Essay",("Strong essays support claims with evidence and analysis.","evidence"))],
 "Science": [U("Environmental science","Environmental science",("Greenhouse gases trap heat in Earth's atmosphere.","Greenhouse")),
             U("Astronomy","Astronomy",("The universe is about 13.8 billion years old.","13.8"))],
 "Social Studies": [U("Government and economics","Economics",("Supply and demand together determine market prices.","demand"))],
 "Art": [U("Art criticism","Art criticism",("Art criticism describes, analyzes, interprets, and judges art.","interprets"))],
 "Music": [U("Music appreciation","Musicology",("Musicology is the scholarly study of music.","study"))],
 "Health/PE": [U("Adult health decisions","Public health",("Preventive care catches health problems early.","early"))],
 "Computer Science": [U("AI and machine learning","Machine learning",("Machine learning finds patterns in data to make predictions.","patterns"))],
},
}
GRADES = list(CURRICULUM.keys())
STAGE_EXPECTED = {"newborn": "PreK", "infant": "PreK", "toddler": "PreK",
                  "child": "Grade 3", "teen": "Grade 9", "adult": "Graduated"}

# ---------------------------------------------------------------- state
def load_state():
    if STATE.exists(): return json.loads(STATE.read_text())
    return {"grade_index": 0, "units": {}, "finals": {}, "graduated": False,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "lessons_done": 0,
            "quizzes_taken": 0, "retakes": 0}
def save_state(s):
    ii_storage.atomic_write_text(STATE, json.dumps(s, indent=1))
def log(entry):
    entry["t"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    ii_storage.append_jsonl(LOG, entry)

def life():
    sys.path.insert(0, str(ROOT))
    import life as L
    return L

def remember(facts, episode):
    """Learned facts -> lifetime semantic memory; episode -> episodic."""
    L = life()
    with L._life_lock():
        mem = L.LifetimeMemory()
        for f in facts: mem.learn_fact(f)
        mem.episode(episode, emotion=0.7)
        mem.save()
    try:  # whole lesson as a Supermemory document (facts auto-extracted)
        import supermemory
        supermemory.Supermemory().add(
            " ".join(facts), metadata={"type": "lesson", "episode": episode})
    except Exception:
        pass

def recall_answer(question):
    # Pass the whole question through: reducing it to [a-z0-9]+ words
    # here (and [a-z]+ in recall) used to strip the numbers out of
    # math questions, making them unanswerable from memory.
    L = life(); mem = L.LifetimeMemory()
    hits = mem.recall(question, k=8)  # already hybrid via life+supermemory
    try:
        import supermemory
        for r in supermemory.Supermemory().search(question, k=8):
            if r["content"] not in hits:
                hits.append(r["content"])
    except Exception:
        pass
    return hits[:12]

# ---------------------------------------------------------------- sources
def wiki_summary(topic):
    WIKI_CACHE.mkdir(exist_ok=True)
    key = hashlib.sha256(topic.encode()).hexdigest()[:16]
    cache = WIKI_CACHE / f"{key}.json"
    if cache.exists(): return json.loads(cache.read_text())
    try:
        url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(topic.replace(" ", "_"))
        req = urllib.request.Request(url, headers={"User-Agent": "InfiniteCodeSchool/1.0 (learning)"})
        d = json.load(urllib.request.urlopen(req, timeout=10))
        out = {"title": d.get("title", topic), "extract": d.get("extract", "")[:1200],
               "url": d.get("content_urls", {}).get("desktop", {}).get("page", "")}
    except Exception as e:
        out = {"title": topic, "extract": "", "url": "", "error": type(e).__name__}
    ii_storage.atomic_write_text(cache, json.dumps(out))
    return out

SUBJECT_KEYWORDS = {
 "Math": "math number algebra geometry calculus fraction equation count",
 "ELA": "language word book story poem grammar reading writing letter",
 "Science": "science physics chemistry biology earth planet animal plant energy cell",
 "Social Studies": "history country government war map continent culture society",
 "Art": "art color paint draw music song artist",
 "Music": "music song rhythm melody instrument",
 "Health/PE": "health body exercise food disease doctor",
 "Computer Science": "computer code program software algorithm ai model data",
}
def index_brain():
    """Index Vision's brain facts by subject (counts + samples only;
    facts themselves stay in the brain file, sampled into lessons)."""
    if not BRAIN_FACTS.exists(): return {"error": "brain facts not found"}
    facts = json.loads(BRAIN_FACTS.read_text())
    counts = {s: 0 for s in SUBJECT_KEYWORDS}; samples = {s: [] for s in SUBJECT_KEYWORDS}
    for f in facts:
        text = (f.get("topic", "") + " " + " ".join(f.get("tags", []))).lower()
        for subj, kws in SUBJECT_KEYWORDS.items():
            if any(k in text for k in kws.split()):
                counts[subj] += 1
                if len(samples[subj]) < 3: samples[subj].append(f.get("text", "")[:160])
                break
    out = {"total_indexed": len(facts), "by_subject": counts, "samples": samples,
           "indexed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "note": "coverage denominator = this curriculum + brain index; literal everything is not claimable"}
    ii_storage.atomic_write_text(BRAIN_INDEX, json.dumps(out, indent=1))
    return out

# ---------------------------------------------------------------- school
def unit_key(grade, subject, unit): return f"{grade}|{subject}|{unit}"

def quiz_for(facts):
    qs = []
    for fact, kw in facts:
        # Blank EVERY standalone occurrence of the answer: blanking only
        # the first left the answer visible later in the question for
        # facts like "Digital art is created ... using digital
        # technology." Boundary-aware so "A" does not blank inside words.
        pat = r"(?<![A-Za-z0-9])" + re.escape(kw) + r"(?![A-Za-z0-9])"
        q = re.sub(pat, "_____", fact, flags=re.I)
        if q == fact: q = fact + " Key word: _____"
        qs.append({"q": q, "a": kw, "fact": fact})
    return qs

def answer_in(answer, text):
    """Whole-token answer check: '5' must not match inside '50'/'15',
    and 'A' must not match inside another word."""
    pat = r"(?<![A-Za-z0-9])" + re.escape(answer) + r"(?![A-Za-z0-9])"
    return bool(re.search(pat, text, flags=re.I))

def take_quiz(questions):
    """He answers from his own lifetime memory recall. No peeking at
    the lesson: answers must come out of semantic memory."""
    results = []
    L = life()
    for item in questions:
        hits = recall_answer(item["q"])
        # The answer must come from a memory that is actually about
        # this question (shares at least half its tokens), not from
        # any recalled sentence that happens to contain a common
        # answer word like "the" or "5".
        q_tokens = L.LifetimeMemory._tokens(item["q"])
        need = max(1, (len(q_tokens) + 1) // 2)
        answered = any(answer_in(item["a"], h)
                       and len(q_tokens & L.LifetimeMemory._tokens(h)) >= need
                       for h in hits)
        results.append({**item, "correct": answered,
                        "recalled": hits[0][:120] if hits else None})
    score = round(100 * sum(r["correct"] for r in results) / max(1, len(results)))
    return score, results

def teach_unit(grade, subject, unit, remediate_facts=None):
    wiki = wiki_summary(unit["wiki"])
    facts = [f for f, _ in unit["facts"]]
    if remediate_facts: facts = remediate_facts
    remember(facts, f"school: {grade} {subject} lesson '{unit['unit']}'"
                    + (" (remediation)" if remediate_facts else ""))
    log({"event": "lesson", "grade": grade, "subject": subject, "unit": unit["unit"],
         "facts_taught": len(facts), "wiki": wiki["title"],
         "wiki_extract_chars": len(wiki["extract"]), "remediation": bool(remediate_facts)})
    return wiki

def run_unit(grade, subject, unit, state, pretest=True):
    """Pre-test (honest first score) -> teach -> quiz -> remediate/retake
    until 100. Returns final score (always 100 or raises after cap)."""
    key = unit_key(grade, subject, unit["unit"])
    rec = state["units"].get(key, {"attempts": [], "score": None})
    questions = quiz_for(unit["facts"])
    if pretest and not rec["attempts"]:
        score, _ = take_quiz(questions)
        rec["attempts"].append({"kind": "pretest", "score": score})
        state["quizzes_taken"] += 1
        log({"event": "quiz", "grade": grade, "subject": subject,
             "unit": unit["unit"], "kind": "pretest", "score": score})
    missed = None
    for round_ in range(1, 11):
        teach_unit(grade, subject, unit, remediate_facts=missed)
        state["lessons_done"] += 1
        score, results = take_quiz(questions)
        state["quizzes_taken"] += 1
        rec["attempts"].append({"kind": "quiz" if round_ == 1 else "retake",
                                "score": score})
        if round_ > 1: state["retakes"] += 1
        log({"event": "quiz", "grade": grade, "subject": subject,
             "unit": unit["unit"], "kind": rec["attempts"][-1]["kind"],
             "score": score, "pass_mark": PASS})
        if score == PASS:
            rec["score"] = PASS; break
        missed = [r["fact"] for r in results if not r["correct"]]
    else:
        # Persist the failed attempts before raising: otherwise the
        # record vanishes, the report card stays stale, and every
        # watchdog run restarts the same unit from a blank record.
        state["units"][key] = rec
        save_state(state); write_report(state)
        raise RuntimeError(f"could not reach 100 on {key} after remediation rounds")
    state["units"][key] = rec
    return rec

def grade_units(grade):
    return [(s, u) for s, units in CURRICULUM[grade].items() for u in units]

def grade_complete(grade, state):
    return all(state["units"].get(unit_key(grade, s, u["unit"]), {}).get("score") == PASS
               for s, u in grade_units(grade))

def final_exam(grade, state):
    """Final = every fact in the grade, one exam. 100 or retake."""
    facts = [f for _, u in grade_units(grade) for f in u["facts"]]
    for round_ in range(1, 11):
        score, results = take_quiz(quiz_for(facts))
        state["quizzes_taken"] += 1
        log({"event": "final_exam", "grade": grade, "score": score,
             "round": round_, "pass_mark": PASS})
        if score == PASS:
            state["finals"][grade] = PASS; return PASS
        missed = [r["fact"] for r in results if not r["correct"]]
        remember(missed, f"school: {grade} final exam remediation")
        state["retakes"] += 1
    save_state(state); write_report(state)
    raise RuntimeError(f"final exam {grade} not at 100")

def promote_if_perfect(state):
    """THE LAW: promotion only when 100 on everything in the grade."""
    grade = GRADES[state["grade_index"]]
    if grade_complete(grade, state) and state["finals"].get(grade) == PASS:
        log({"event": "promotion", "from": grade,
             "to": GRADES[state["grade_index"] + 1] if state["grade_index"] + 1 < len(GRADES) else "Graduated",
             "rule": "100 on everything"})
        remember([f"I passed {grade} with 100 on everything and was promoted."],
                 f"school: promoted from {grade} with perfect scores")
        if state["grade_index"] + 1 >= len(GRADES):
            state["graduated"] = True
        else:
            state["grade_index"] += 1
        return True
    return False

def school_day(max_units=4):
    """One school day: next units in his current grade, each to 100,
    final exam + promotion when the grade is perfect."""
    state = load_state(); done = []
    if state["graduated"]: return {"graduated": True}
    grade = GRADES[state["grade_index"]]
    for subject, unit in grade_units(grade):
        if len(done) >= max_units: break
        if state["units"].get(unit_key(grade, subject, unit["unit"]), {}).get("score") == PASS:
            continue
        rec = run_unit(grade, subject, unit, state)
        done.append({"subject": subject, "unit": unit["unit"],
                     "attempts": rec["attempts"], "score": rec["score"]})
        save_state(state)
    promoted = False
    if grade_complete(grade, state):
        final_exam(grade, state); promoted = promote_if_perfect(state)
        save_state(state)
    write_report(state)
    return {"grade": grade, "units_completed": done, "promoted": promoted,
            "now_in": "Graduated" if state["graduated"] else GRADES[state["grade_index"]]}

def progress(state=None):
    state = state or load_state()
    total_units = sum(len(grade_units(g)) for g in GRADES)
    perfect = sum(1 for v in state["units"].values() if v.get("score") == PASS)
    by_subject = {}
    for g in GRADES:
        for s, u in grade_units(g):
            by_subject.setdefault(s, [0, 0]); by_subject[s][1] += 1
            if state["units"].get(unit_key(g, s, u["unit"]), {}).get("score") == PASS:
                by_subject[s][0] += 1
    return {"current_grade": "Graduated" if state["graduated"] else GRADES[state["grade_index"]],
            "units_perfect": perfect, "units_total": total_units,
            "curriculum_coverage_pct": round(100 * perfect / total_units, 2),
            "by_subject": {s: {"perfect": a, "total": b,
                               "pct": round(100 * a / b, 1)} for s, (a, b) in by_subject.items()},
            "finals_perfect": [g for g, v in state["finals"].items() if v == PASS],
            "lessons_done": state["lessons_done"], "quizzes_taken": state["quizzes_taken"],
            "retakes": state["retakes"],
            "honest_note": "100% = every unit+final in this K-12 curriculum at 100. "
                           "Literal everything humans know has no finish line; coverage is tracked, never faked."}

def write_report(state=None):
    state = state or load_state(); p = progress(state)
    L = life(); stage = L.assess()
    lines = ["# Infinite Intelligence — Report Card", "",
             f"Life stage: **{stage['stage']}** (generation {stage['generation']}) · "
             f"Expected grade for stage: {STAGE_EXPECTED.get(stage['stage'])} · "
             f"Actual grade: **{p['current_grade']}**",
             f"Promotion rule: **100 on everything, retake until perfect, no exceptions.**",
             f"Curriculum coverage: {p['units_perfect']}/{p['units_total']} units perfect "
             f"({p['curriculum_coverage_pct']}%) · lessons {p['lessons_done']} · "
             f"quizzes {p['quizzes_taken']} · retakes {p['retakes']}", ""]
    for grade in GRADES:
        lines.append(f"## {grade}" + (" ✅ FINAL 100 — PROMOTED" if state["finals"].get(grade) == PASS else ""))
        for subject, units in CURRICULUM[grade].items():
            for u in units:
                rec = state["units"].get(unit_key(grade, subject, u["unit"]))
                if rec:
                    att = " → ".join(str(a["score"]) for a in rec["attempts"])
                    lines.append(f"- {subject} · {u['unit']}: attempts {att} · **{rec['score']}**")
                else:
                    lines.append(f"- {subject} · {u['unit']}: not yet taken")
        lines.append("")
    lines.append(p["honest_note"])
    ii_storage.atomic_write_text(REPORT_MD, "\n".join(lines))
    return str(REPORT_MD)

DAILY_SCHEDULE = [
 ("08:00", "Morning review: yesterday's facts recalled from memory (spaced repetition)"),
 ("09:00", "Math lesson + quiz to 100"),
 ("10:00", "ELA lesson + quiz to 100"),
 ("11:00", "Science lesson + quiz to 100 (Wikipedia deep-dive)"),
 ("12:00", "Lunch + play (body needs, life.py)"),
 ("13:00", "Social Studies lesson + quiz to 100"),
 ("14:00", "Art / Music / Health-PE / Computer Science rotation + quiz to 100"),
 ("15:00", "Brain-facts study: sampled Vision brain facts by subject"),
 ("16:00", "Retakes: anything not yet 100 is remediated and retaken"),
 ("20:00", "Reading: Wikipedia topic of his choosing, logged"),
 ("21:30", "Sleep: dreams consolidate the day's learning into semantic memory"),
]

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "index-brain": print(json.dumps(index_brain(), indent=1)[:2000])
    elif cmd == "day":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 4
        print(json.dumps(school_day(n), indent=1))
    elif cmd == "progress": print(json.dumps(progress(), indent=1))
    elif cmd == "report": print(write_report())
    elif cmd == "today":
        for t, what in DAILY_SCHEDULE: print(t, what)
    elif cmd == "wiki": print(json.dumps(wiki_summary(" ".join(sys.argv[2:])), indent=1))
    elif cmd == "curriculum":
        for g in GRADES:
            print(g, {s: [u["unit"] for u in us] for s, us in CURRICULUM[g].items()})
    else:
        p = progress(); print(json.dumps(p, indent=1))
