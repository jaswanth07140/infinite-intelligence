# dijkstra (graphs)

Human assignment: Can you write solve(graph,start,end) for shortest path cost? graph[node] is a list of [neighbour,cost]. Return the min total cost, or -1 if unreachable.

Spec: def solve(graph,start,end): graph maps node->[ [neighbour,cost], ... ]; return minimum total cost from start to end, or -1 if unreachable. start==end costs 0.

Nova teacher (14B, labeled teacher - never the engine) lesson: Heap of (cost,node); pop cheapest, skip stale entries, relax neighbours. heapq is allowed.
