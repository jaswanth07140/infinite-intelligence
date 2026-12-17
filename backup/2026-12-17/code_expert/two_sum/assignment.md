# two_sum (algorithms)

Human assignment: Hey, interview classic: solve(xs,target) should return the indices [i,j] (i<j) of two numbers that add up to target, or [] if none. Can you do it in one pass?

Spec: def solve(xs,target): return [i,j] with i<j and xs[i]+xs[j]==target, else []. Exactly one solution when it exists.

Luna teacher (labeled teacher, never engine) lesson: One pass with a dict of seen value->index; for each x check if target-x was seen.
