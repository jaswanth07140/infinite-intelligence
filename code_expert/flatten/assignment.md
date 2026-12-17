# flatten (data-structures)

Human assignment: I have nested lists like [1,[2,[3,4]],5]. Can you write solve(xs) that flattens any depth into one flat list?

Spec: def solve(xs): return flat list of all non-list elements of nested list xs, in order.

Nova teacher (14B, labeled teacher - never the engine) lesson: Recursion: for each item, if it is a list extend with solve(item), else append it.
