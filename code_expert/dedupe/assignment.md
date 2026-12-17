# dedupe (data-structures)

Human assignment: Hey, solve(xs) please: remove duplicates but keep the first occurrence order. [3,1,3,2,1] -> [3,1,2].

Spec: def solve(xs): return list with duplicates removed, first-occurrence order preserved.

Luna teacher (labeled teacher, never engine) lesson: Track a seen set; append only items not in seen, then add them.
