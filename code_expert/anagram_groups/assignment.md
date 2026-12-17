# anagram_groups (strings)

Human assignment: Can you group anagrams? solve(words) should return a list of groups, each group a list of words that are anagrams, groups in order of first appearance.

Spec: def solve(words): return list of anagram groups (each a list), ordered by first appearance of the group; words within a group keep input order.

Nova teacher (14B, labeled teacher - never the engine) lesson: Key each word by its sorted letters; dict of key->group preserves first-appearance order.
