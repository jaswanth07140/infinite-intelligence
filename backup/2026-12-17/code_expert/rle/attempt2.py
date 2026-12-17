def solve(s):
    if not s: return ''
    res, i = '', 0
    while i < len(s):
        j = i + 1
        while j < len(s) and s[j] == s[i]:
            j += 1
        res += s[i] + str(j - i)
        i = j
    return res
