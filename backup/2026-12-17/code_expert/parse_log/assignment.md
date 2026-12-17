# parse_log (data)

Human assignment: I have log lines like 'ERROR disk full', 'INFO ok', 'ERROR timeout'. Can you write solve(lines) returning a dict counting lines per level (first word)? Empty lines ignored.

Spec: def solve(lines): return dict level->count where level is the first whitespace-separated word of each non-empty line.

Nova teacher (14B, labeled teacher - never the engine) lesson: Skip blank lines, split once, first token is the level; tally in a dict.
