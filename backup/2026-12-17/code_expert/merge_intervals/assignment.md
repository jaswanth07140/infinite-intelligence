# merge_intervals (algorithms)

Human assignment: Can you write solve(intervals) that merges overlapping intervals? [[1,3],[2,6],[8,10]] should become [[1,6],[8,10]].

Spec: def solve(intervals): given list of [start,end], return merged list sorted by start.

Nova teacher (14B, labeled teacher - never the engine) lesson: Sort by start; walk once, extending the last merged interval when the next overlaps it.
