import heapq

def solve(graph,start,end):
    pq = [(0,start)]
    seen = set()
    while pq:
        cost,node = heapq.heappop(pq)
        if node == end: return cost
        if node in seen: continue
        seen.add(node)
        for nei,c in graph[node]:
            heapq.heappush(pq,(cost+c,nei))
    return -1
