# rle (strings)

Human assignment: Can you do run-length encoding? solve(s) turns 'aaabbc' into 'a3b2c1', and '' into ''.

Spec: def solve(s): return run-length encoding: each run as char followed by its count. solve('')==''.

Nova teacher (14B, labeled teacher - never the engine) lesson: Walk once counting the current run; flush char+count when the char changes and at the end.
