def solve(s): return {w.lower(): s.split().count(w.lower()) for w in set(s.split())}
