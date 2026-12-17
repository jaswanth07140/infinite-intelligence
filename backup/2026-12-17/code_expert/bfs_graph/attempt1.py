from collections import deque

def solve(graph,start):
    q = deque([start])
    visited = {start}
    res = []
    while q:
        node = q.popleft()
        res.append(node)
        for n in graph[node]:
            if n not in visited:
                visited.add(n)
                q.append(n)
    return res
