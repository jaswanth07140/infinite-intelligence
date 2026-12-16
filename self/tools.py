"""Generation 2 - tools. Hands to build with."""
import subprocess, sys
from pathlib import Path
def write_file(name, code):
    p = Path(__file__).with_name(name); p.write_text(code); return p
def run_code(code):
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()
if __name__ == "__main__":
    code, out = run_code("print(6*7)")
    print("tool run_code ->", code, out)
    assert out == "42"
