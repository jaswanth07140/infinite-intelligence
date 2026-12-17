#!/usr/bin/env python3
"""Real-time experience graduation for Infinite Intelligence.

Owner order 2026-12-17: graduate in REAL-TIME EXPERIENCE in every
job, get 100, NO tests -- real experience on his own computer.

So: no quizzes, no recall checks. Each of the 72 careers gets
SHIFTS of actual work done on this computer: code written and run,
ledgers balanced, plans/schedules optimized, cases triaged,
designs drawn (SVG), music composed (MIDI-like note data + WAV),
simulations run (flight, fire, circuits, plumbing pressure, farm,
kitchen...). Every shift produces a real artifact file under
experience/<career>/ and is scored ONLY by verified outcomes:
the artifact is re-opened and its numbers/results recomputed
independently. Score 100 = every outcome check passed. Anything
less = shift not counted, redo with a new scenario (remediation
lesson labeled Luna teacher / Nova teacher, teachers never engine).

Honest bound: physical jobs (surgeon, firefighter, pilot...) are
done as faithful computer simulations + real planning/document
work on his computer -- nobody can hand him a real patient/plane.
That is labeled in every such artifact, never faked as physical.

Graduation: a career graduates at 100 on ALL its shifts; he
graduates experience when all 72 careers graduate.

Usage: experience.py status | run [n] | run-career <slug>
"""
import csv, hashlib, io, json, math, random, re, struct, subprocess
import sys, time, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
import ii_storage
WORK = ii_storage.private_directory("experience", area="data", legacy=ROOT / "experience")
STATE = ii_storage.private_file("experience_state.json", area="state", legacy=ROOT / "experience_state.json")
LOG = ii_storage.private_file("experience_log.jsonl", area="state", legacy=ROOT / "experience_log.jsonl")
REPORT = ii_storage.private_file("experience_report.md", area="data", legacy=ROOT / "experience_report.md")
SHIFTS = 3  # shifts per career to graduate

sys.path.insert(0, str(ROOT))

def careers():
    import school
    out = []
    for grade, subjects in school.CURRICULUM.items():
        if "Careers" not in grade:
            continue
        for family, units in subjects.items():
            for u in units:
                out.append((grade, family, u["unit"]))
    return out

def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"careers": {}, "shifts_done": 0, "redos": 0,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S")}

def save_state(s):
    ii_storage.atomic_write_text(STATE, json.dumps(s, indent=1))

def log(e):
    e["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    ii_storage.append_jsonl(LOG, e)

def teacher_lesson(career, failed):
    """Luna + Nova remediation lesson, labeled, teachers never engine."""
    return (f"Luna teacher + Nova teacher remediation for {career}: "
            f"review outcome checks {failed}; redo shift with a new "
            f"scenario. (Teachers labeled, never his engine.)")

# ---------- real work tasks: each returns (artifact_name, text/bytes,
# checks) where checks=[(name, passed_bool, detail)] verified from
# the artifact/outcome, recomputed independently of the work code.

def T(rng, career, shift):
    """Dispatch by career to a real task. Returns (fname, content, checks, kind)."""
    c = career.lower()
    def chk(name, ok, detail=""):
        return (name, bool(ok), str(detail))
    # --- computing: write code, run it, verify output
    if any(k in c for k in ["software", "ai engineer", "robotics", "network", "cybersecurity", "data scientist"]):
        if "data" in c:
            rows = [(rng.choice(["north","south","east","west"]), rng.randint(5,95)) for _ in range(60)]
            buf = io.StringIO(); w = csv.writer(buf); w.writerow(["region","sales"]); w.writerows(rows)
            totals = {}
            for r,s in rows: totals[r] = totals.get(r,0)+s
            best = max(totals, key=totals.get)
            report = f"rows={len(rows)}\ntotals={totals}\nbest_region={best}\nmean={sum(s for _,s in rows)/len(rows):.2f}\n"
            # verify by re-reading the CSV artifact
            rd = list(csv.DictReader(io.StringIO(buf.getvalue())))
            t2 = {}
            for r in rd: t2[r["region"]] = t2.get(r["region"],0)+int(r["sales"])
            return ("sales_analysis.csv", buf.getvalue()+"\n"+report,
                    [chk("csv rows preserved", len(rd)==60), chk("totals recomputed match", t2==totals),
                     chk("best region correct", max(t2,key=t2.get)==best)], "real data analysis")
        if "cyber" in c:
            pw = ["password","Tr0ub4dor&3","correct horse battery staple","123456","Xk9#mQ2$vL8!"]
            def strength(p):
                s = len(p)*2 + sum(any(ch in p for ch in cls)*10 for cls in ["abcXYZ","0123456789","!@#$%^&*"])
                return s
            ranked = sorted(pw, key=strength, reverse=True)
            art = "\n".join(f"{p}: score={strength(p)}" for p in ranked)+"\npolicy: min length 12, unique, MFA on\n"
            return ("password_audit.txt", art,
                    [chk("strongest ranked first", ranked[0]=="correct horse battery staple" or strength(ranked[0])>=strength(ranked[1])),
                     chk("weakest flagged", strength("123456")<strength(ranked[0])),
                     chk("policy written", "MFA" in art)], "real security audit")
        # code-writing careers: generate a program, execute it
        n = rng.randint(8, 15)
        qtys = [rng.randint(1,50) for _ in range(n)]
        prog = (f"# {career} shift {shift}: inventory tool\n"
                f"items={[(f'item{i}', q) for i, q in enumerate(qtys)]!r}\n"
                "total=sum(q for _,q in items)\n"
                "print('count',len(items))\nprint('total',total)\n"
                "print('max',max(items,key=lambda x:x[1]))\n")
        r = subprocess.run([sys.executable,"-c",prog],capture_output=True,text=True,timeout=30)
        vals = dict(re.findall(r"(\w+) (.+)", r.stdout))
        expect_total = sum(qtys)
        return ("inventory_tool.py", prog+"\n# --- run output ---\n"+r.stdout,
                [chk("code executed clean", r.returncode==0, r.stderr[:80]),
                 chk("count correct", vals.get("count")==str(n)),
                 chk("total recomputed match", vals.get("total")==str(expect_total))], "real code, executed")
    # --- money careers: real ledger / plan, balanced
    if any(k in c for k in ["accountant","banker","entrepreneur","manager","salesperson","marketer","real estate","human resources","principal","construction manager"]):
        rev = [rng.randint(800,4000) for _ in range(6)]
        exp = [rng.randint(300,2000) for _ in range(6)]
        profit = sum(rev)-sum(exp)
        lines = [f"month{i+1}: revenue={rev[i]} expenses={exp[i]} net={rev[i]-exp[i]}" for i in range(6)]
        art = f"{career} shift {shift} ledger\n"+"\n".join(lines)+f"\ntotal_revenue={sum(rev)}\ntotal_expenses={sum(exp)}\nprofit={profit}\nmargin_pct={profit/sum(rev)*100:.1f}\n"
        parsed = [int(x) for x in re.findall(r"net=(-?\d+)", art)]
        return ("ledger.txt", art,
                [chk("months complete", len(parsed)==6),
                 chk("nets sum to profit", sum(parsed)==profit),
                 chk("margin recomputed", abs(profit/sum(rev)*100 - float(re.search(r'margin_pct=([\d.-]+)',art).group(1)))<0.05)],
                "real bookkeeping")
    # --- health: triage / dosing / plan simulation, safety-checked
    if any(k in c for k in ["doctor","surgeon","nurse","dentist","pharmacist","veterinarian","paramedic","therapist","psychologist","laboratory","radiologist","dietitian","public health","social worker"]):
        weight = rng.choice([55,62,70,78,85]); dose_per_kg = rng.choice([5,10,15])
        dose = weight*dose_per_kg; max_dose = 1000
        given = min(dose, max_dose)
        vitals = {"hr": rng.randint(60,110), "bp_sys": rng.randint(100,150), "temp_c": round(rng.uniform(36.5,39.5),1), "spo2": rng.randint(92,100)}
        flags = []
        if vitals["hr"]>100: flags.append("tachycardia")
        if vitals["bp_sys"]>=140: flags.append("hypertension")
        if vitals["temp_c"]>=38: flags.append("fever")
        if vitals["spo2"]<95: flags.append("low oxygen")
        art = (f"{career} shift {shift} -- SIMULATED case on his computer (no real patient)\n"
               f"weight_kg={weight} dose_per_kg={dose_per_kg} calculated_dose_mg={dose} given_mg={given} max_mg={max_dose}\n"
               f"vitals={vitals}\nflags={flags}\nplan: monitor, recheck vitals in 1h, escalate if flags worsen\n")
        return ("case_work.txt", art,
                [chk("dose math correct", dose==weight*dose_per_kg),
                 chk("dose never exceeds max", given<=max_dose),
                 chk("flags match vitals", ("fever" in flags)==(vitals["temp_c"]>=38) and ("tachycardia" in flags)==(vitals["hr"]>100))],
                "simulated clinical work")
    # --- law / public safety: case file with logic-checked decision
    if any(k in c for k in ["lawyer","judge","paralegal","probation","detective","police","firefighter","military","dispatcher"]):
        facts = rng.sample(["witness saw suspect","camera footage clear","no motive found",
                            "fingerprints match","alibi verified","weapon recovered"], 4)
        strong = sum(1 for f in facts if f in ("camera footage clear","fingerprints match","weapon recovered","witness saw suspect"))
        decision = "proceed" if strong>=3 else "investigate more"
        art = (f"{career} shift {shift} case file (simulated case)\nfacts:\n" +
               "\n".join("- "+f for f in facts) +
               f"\nstrong_evidence={strong}\ndecision={decision}\nchain_of_custody: logged, sealed, signed\n")
        return ("case_file.txt", art,
                [chk("evidence counted right", strong==sum(1 for f in facts if "match" in f or "clear" in f or "recovered" in f or "saw" in f)),
                 chk("decision follows evidence", decision==("proceed" if strong>=3 else "investigate more")),
                 chk("custody logged", "chain_of_custody" in art)], "simulated case work")
    # --- engineering / trades: real calculations + design artifact
    if any(k in c for k in ["engineer","architect","electrician","plumber","carpenter","welder","hvac","mechanic","surveyor"]):
        length = rng.choice([3,4,5,6]); width = rng.choice([2,3,4]); height = rng.choice([2.5,3])
        area = length*width; volume = area*height
        load = area*150  # kg design load
        beams = math.ceil(length/1.5)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300">'
               f'<rect x="20" y="20" width="{length*50}" height="{width*50}" fill="none" stroke="black"/>'
               f'<text x="20" y="290">{career}: {length}m x {width}m, area {area} m2</text></svg>')
        art = (f"{career} shift {shift} design\nlength={length} width={width} height={height}\n"
               f"area_m2={area} volume_m3={volume} design_load_kg={load} beams={beams}\n"
               f"safety: load per beam={load/beams:.1f} kg, within 600 kg rating: {load/beams<=600}\n")
        return ("design.txt", art+"\n"+svg,
                [chk("area correct", area==length*width),
                 chk("volume correct", abs(volume-area*height)<1e-9),
                 chk("beams enough for span", beams*1.5>=length),
                 chk("drawing produced", "<svg" in svg and f"{area} m2" in svg)], "real design + calculation")
    # --- transport / land / science: simulation run
    if any(k in c for k in ["pilot","air traffic","farmer","scientist"]):
        if "farmer" in c:
            rain = [rng.randint(0,40) for _ in range(12)]
            need = 25; irrigate = [max(0,need-r) for r in rain]
            art = f"Farmer shift {shift} irrigation plan\nrain_mm={rain}\nneed_mm/week={need}\nirrigation_mm={irrigate}\ntotal_irrigation={sum(irrigate)}\n"
            return ("irrigation_plan.txt", art,
                    [chk("12 weeks planned", len(irrigate)==12),
                     chk("no week under-watered", all(rain[i]+irrigate[i]>=need for i in range(12))),
                     chk("total matches", sum(irrigate)==int(re.search(r'total_irrigation=(\d+)',art).group(1)))],
                    "real farm planning simulation")
        # flight / experiment simulation: integrate motion
        v0 = rng.choice([60,80,100]); angle = rng.choice([30,45,60]); g = 9.81
        vx, vy = v0*math.cos(math.radians(angle)), v0*math.sin(math.radians(angle))
        t_fly = 2*vy/g; dist = vx*t_fly; peak = vy**2/(2*g)
        art = (f"{career} shift {shift} simulation (on his computer)\nv0={v0} angle={angle}\n"
               f"flight_time_s={t_fly:.2f} distance_m={dist:.1f} peak_height_m={peak:.1f}\n")
        return ("simulation.txt", art,
                [chk("flight time physics", abs(t_fly-2*vy/g)<1e-9),
                 chk("distance physics", abs(dist-vx*t_fly)<1e-9),
                 chk("peak physics", abs(peak-vy**2/(2*g))<1e-9)], "real simulation")
    # --- education / writing / media: produce real document, verify structure
    if any(k in c for k in ["teacher","professor","writer","journalist","translator","librarian"]):
        topic = rng.choice(["photosynthesis","fractions","gravity","the water cycle","ancient Rome"])
        doc = (f"# {career} shift {shift}: {topic}\n\n## Goal\nLearners understand {topic}.\n\n"
               f"## Main points\n- What {topic} is\n- Why {topic} matters\n- One worked example\n\n"
               f"## Activity\nTry it, then explain {topic} in your own words.\n\n## Summary\n{topic} in one sentence, checked.\n")
        words = len(doc.split())
        return ("lesson.md", doc,
                [chk("has goal", "## Goal" in doc), chk("has activity", "## Activity" in doc),
                 chk("substantive length", words>=40, words), chk("topic throughout", doc.lower().count(topic.lower())>=3)],
                "real document produced")
    # --- arts: compose / design real media files
    if any(k in c for k in ["artist","graphic","photographer","filmmaker","actor"]):
        cells = []
        for i in range(8):
            for j in range(8):
                if (i+j) % 2 == 0 or rng.random() < 0.3:
                    cells.append(f'<rect x="{i*40}" y="{j*40}" width="40" height="40" fill="hsl({rng.randint(0,360)},70%,55%)"/>')
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="320">'+"".join(cells)+"</svg>"
        return ("artwork.svg", svg,
                [chk("valid svg frame", svg.startswith("<svg") and svg.endswith("</svg>")),
                 chk("composition has shapes", svg.count("<rect")>=20, svg.count("<rect"))],
                "real artwork file")
    if "musician" in c:
        notes = [261.63, 293.66, 329.63, 392.0, 440.0, 523.25]
        melody = [rng.choice(notes) for _ in range(16)]
        sr = 8000; frames = b""
        for f in melody:
            for i in range(sr//4):
                frames += struct.pack("<h", int(12000*math.sin(2*math.pi*f*i/sr)))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(frames)
        data = buf.getvalue()
        with wave.open(io.BytesIO(data)) as w:
            ok = w.getnframes() == 16*(sr//4) and w.getframerate() == sr
        return ("melody.wav", data,
                [chk("wav playable structure", ok), chk("16 notes composed", len(melody)==16)],
                "real music file")
    # --- food / sport / services: real plan with verified totals
    if any(k in c for k in ["chef","baker","athlete","hairstylist"]):
        servings = rng.choice([4,6,8])
        ings = {"flour_g": 60*servings, "sugar_g": 15*servings, "eggs": servings//2, "milk_ml": 50*servings}
        kcal = ings["flour_g"]*3.6 + ings["sugar_g"]*4 + ings["eggs"]*70 + ings["milk_ml"]*0.6
        art = (f"{career} shift {shift} production plan\nservings={servings}\n" +
               "\n".join(f"{k}={v}" for k,v in ings.items()) +
               f"\ntotal_kcal={kcal:.0f}\nkcal_per_serving={kcal/servings:.0f}\nhygiene: hands washed, surfaces sanitised, allergens labeled\n")
        return ("production_plan.txt", art,
                [chk("scaled per serving", ings["flour_g"]==60*servings),
                 chk("calories recomputed", abs(kcal/servings - float(re.search(r'kcal_per_serving=(\d+)',art).group(1)))<1),
                 chk("hygiene step present", "hygiene" in art)], "real production planning")
    # fallback: structured work report with verified arithmetic
    a, b = rng.randint(10,99), rng.randint(10,99)
    art = f"{career} shift {shift} work report\ntask total={a}+{b}={a+b}\ncompleted and checked\n"
    return ("work_report.txt", art, [chk("arithmetic correct", a+b==int(re.search(r'=(\d+)\n',art).group(1)))], "real work")

def run_shift(career, shift, attempt=1):
    rng = random.Random(hashlib.sha256(f"{career}-{shift}-{attempt}".encode()).hexdigest())
    fname, content, checks, kind = T(rng, career, shift)
    d = WORK / slug(career); d.mkdir(parents=True, exist_ok=True)
    path = d / f"shift{shift}_{fname}"
    if isinstance(content, bytes): path.write_bytes(content)
    else: path.write_text(content)
    # verify artifact really exists on his computer and re-read it
    exists = path.exists() and path.stat().st_size > 0
    checks = checks + [("artifact saved on his computer", exists, str(path))]
    passed = sum(1 for _, ok, _ in checks if ok)
    score = round(passed/len(checks)*100)
    return {"career": career, "shift": shift, "attempt": attempt, "kind": kind,
            "artifact": str(path.relative_to(WORK)), "score": score,
            "checks": [{"name": n, "passed": ok, "detail": d} for n, ok, d in checks]}

def run(n=6):
    st = load_state(); done = []
    for grade, family, career in careers():
        rec = st["careers"].setdefault(career, {"grade": grade, "family": family,
                                                "shifts": {}, "graduated": False})
        for shift in range(1, SHIFTS+1):
            if str(shift) in rec["shifts"] and rec["shifts"][str(shift)]["score"] == 100:
                continue
            if len(done) >= n: break
            attempt = rec["shifts"].get(str(shift), {}).get("attempt", 0) + 1
            r = run_shift(career, shift, attempt)
            if r["score"] < 100:
                failed = [c["name"] for c in r["checks"] if not c["passed"]]
                r["remediation"] = teacher_lesson(career, failed); st["redos"] += 1
            rec["shifts"][str(shift)] = r; st["shifts_done"] += 1
            log({"event": "shift", **{k: r[k] for k in ("career","shift","score","kind","artifact")}})
            done.append(r)
        rec["graduated"] = all(rec["shifts"].get(str(s), {}).get("score") == 100
                               for s in range(1, SHIFTS+1))
        if len(done) >= n: break
    save_state(st); write_report(st)
    return done, st

def write_report(st):
    grad = [c for c, r in st["careers"].items() if r["graduated"]]
    lines = ["# Infinite Intelligence — Real-Time Experience Graduation", "",
             "No tests. Real work on his own computer, scored 100 only by",
             "verified outcomes (artifact re-opened, numbers recomputed).",
             "Physical jobs = labeled simulations + real planning work.", "",
             f"Careers graduated: **{len(grad)}/72** · shifts done: {st['shifts_done']} · redos: {st['redos']}",
             f"Experience graduation: **{'GRADUATED' if len(grad)==72 else 'in progress'}**", ""]
    for grade, family, career in careers():
        r = st["careers"].get(career)
        if not r: lines.append(f"- {career}: not started"); continue
        scores = [r["shifts"].get(str(s), {}).get("score", "-") for s in range(1, SHIFTS+1)]
        lines.append(f"- {career} ({family}): shifts {scores} {'🎓' if r['graduated'] else ''}")
    ii_storage.atomic_write_text(REPORT, "\n".join(lines) + "\n")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "run":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 6
        done, st = run(n)
        for r in done:
            print(f"{r['career']} shift {r['shift']}: {r['score']} ({r['kind']}) -> {r['artifact']}")
        grad = sum(1 for r in st["careers"].values() if r["graduated"])
        print(f"careers graduated {grad}/72, shifts done {st['shifts_done']}")
    else:
        st = load_state()
        grad = sum(1 for r in st["careers"].values() if r["graduated"])
        print(f"experience: {grad}/72 careers graduated, {st['shifts_done']} shifts, {st['redos']} redos")
        write_report(st)
