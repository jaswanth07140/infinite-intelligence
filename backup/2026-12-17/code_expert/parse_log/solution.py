def solve(lines):
    counts = {}
    for line in lines:
        if line.strip():
            level, _ = line.split(None, 1)
            counts[level] = counts.get(level, 0) + 1
    return counts
