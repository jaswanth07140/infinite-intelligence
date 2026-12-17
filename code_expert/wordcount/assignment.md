# wordcount (strings)

Human assignment: Hey, I need solve(s) that counts words in a string and returns a dict of lowercase word counts. Can you build it?

Spec: def solve(s): return dict mapping each lowercase word in s to its count. Words are split on whitespace.

Luna teacher (labeled teacher, never engine) lesson: Lowercase, split on whitespace, tally in a dict with d[w]=d.get(w,0)+1.
