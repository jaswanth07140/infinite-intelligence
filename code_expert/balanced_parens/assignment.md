# balanced_parens (strings)

Human assignment: Hey, can you check brackets for me? solve(s) returns True if (), [] and {} are all balanced and correctly nested.

Spec: def solve(s): return True iff brackets (), [], {} in s are balanced and correctly nested. Ignore other characters.

Luna teacher (labeled teacher, never engine) lesson: Stack: push opening brackets; a closing bracket must match the top of the stack; stack must end empty.
