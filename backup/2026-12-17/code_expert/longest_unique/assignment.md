# longest_unique (strings)

Human assignment: Can you write solve(s) returning the length of the longest substring without repeating characters? 'abcabcbb' should give 3.

Spec: def solve(s): return length of longest substring of s with all unique characters.

Nova teacher (14B, labeled teacher - never the engine) lesson: Sliding window: last-seen index dict, move left bound past repeats, track max window.
