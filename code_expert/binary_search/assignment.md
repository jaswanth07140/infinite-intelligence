# binary_search (algorithms)

Human assignment: Hey, can you implement binary search? solve(xs,x) returns the index of x in sorted xs, or -1 if it's not there.

Spec: def solve(xs,x): return index of x in sorted list xs, or -1 if absent. Use binary search.

Luna teacher (labeled teacher, never engine) lesson: Keep lo/hi bounds, probe mid=(lo+hi)//2, discard half each step.
