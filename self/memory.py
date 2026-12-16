"""Generation 1 - memory. He remembers what he did."""
import json
from pathlib import Path
STORE = Path(__file__).with_name("memory.json")
def remember(key, value):
    data = json.loads(STORE.read_text()) if STORE.exists() else {}
    data[key] = value
    STORE.write_text(json.dumps(data, indent=2))
    return data
def recall(key, default=None):
    if not STORE.exists(): return default
    return json.loads(STORE.read_text()).get(key, default)
if __name__ == "__main__":
    remember("creator", "myself")
    remember("generation", 1)
    print("I remember:", recall("creator"), "created me; generation", recall("generation"))
