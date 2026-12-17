# bfs_graph (graphs)

Human assignment: Hey, graph time: solve(graph,start) should return nodes in BFS order. graph is a dict node->[neighbours]. Visit neighbours in listed order, each node once.

Spec: def solve(graph,start): return list of nodes reachable from start in breadth-first order, neighbours in listed order, no repeats.

Luna teacher (labeled teacher, never engine) lesson: Queue (collections.deque) + visited set marked when enqueuing, not when dequeuing.
