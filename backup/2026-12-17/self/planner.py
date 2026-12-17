"""Generation 3 - planner. He decides his own next step."""
from pathlib import Path
WANTED = ["identity.py","memory.py","tools.py","planner.py","model.py","chat.py","trainer.py"]
def have():
    here = Path(__file__).parent
    return sorted(p.name for p in here.glob("*.py"))
def next_step():
    missing = [w for w in WANTED if w not in have()]
    return missing[0] if missing else "improve what exists"
if __name__ == "__main__":
    print("I have:", ", ".join(have()))
    print("Next I will create:", next_step())
