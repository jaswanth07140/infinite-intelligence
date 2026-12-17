from collections import deque

def solve(graph,start):
    q = deque([start])
    visited = {start}
    while q:
        node = q.popleft()
        for n in graph[node]:
            if n not in visited:
                visited.add(n)
                q.append(n)
        yield node
