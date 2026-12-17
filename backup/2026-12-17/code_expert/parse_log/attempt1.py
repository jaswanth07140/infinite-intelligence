def solve(lines): return {k:v for k,v in (l.split(None, 1)[0], 1) for l in lines if l}
