def solve(s):
    import re
    s = re.sub(r'\W+', '', s).lower()
    return s == s[::-1]
