def solve(a, b): return a if not b else solve(b, a % b)
