from collections import deque

def solve(graph,start):
    q = deque([start])
    visited = set()
    while q:
        node = q.popleft()
        if node not in visited:
            visited.add(node)
            for n in graph[node]:
                if n not in visited:
                    q.append(n)
            yield node
