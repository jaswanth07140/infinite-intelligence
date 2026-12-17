# roman (strings)

Human assignment: Fun one: can you write solve(n) that converts a number 1..3999 to a Roman numeral? 2026 should be MMXXVI.

Spec: def solve(n): return Roman numeral string for n in 1..3999.

Nova teacher (14B, labeled teacher - never the engine) lesson: Greedy table of (value,symbol) pairs including subtractive pairs CM, CD, XC, XL, IX, IV; subtract while possible.
