import heapq
from time import perf_counter
import numpy as np
from .evaluation import Result, reconstruct


def heuristic(graph, goal):
    """max dari dua lower bound konsisten, bukan penjumlahan yang double-count."""
    t = graph.terrain
    r, c = divmod(goal, len(t.x))
    X, Y = np.meshgrid(t.x-t.x[c], t.y-t.y[r])
    dz = t.z[r,c] - t.z
    h3 = graph.lower_3d * np.sqrt(X**2 + Y**2 + dz**2)
    hz = graph.lower_up * np.maximum(dz, 0) + graph.lower_down * np.maximum(-dz, 0)
    return np.where(np.isfinite(h3), np.maximum(h3, hz), 0).ravel()



def _search(graph, start, goal, use_heuristic):
    tic = perf_counter()
    n = len(graph.target)
    h = heuristic(graph, goal) if use_heuristic else np.zeros(n)
    g = np.full(n, np.inf)
    parent = np.full(n, -1, dtype=np.int32)
    visited = np.zeros(n, dtype=bool)
    g[start] = 0.
    queue = [(float(h[start]), 0., int(start))]
    expansions = 0
    while queue:
        _, current, u = heapq.heappop(queue)
        if current > g[u]:
            continue  # stale heap entry
        expansions += 1
        visited[u] = True
        if u == goal:
            break
        for v, w in zip(graph.target[u], graph.cost[u]):
            if v < 0:
                continue
            new = current + w
            if new < g[v]:
                g[v], parent[v] = new, u
                heapq.heappush(queue, (float(new+h[v]), float(new), int(v)))
    p = reconstruct(parent, start, goal) if np.isfinite(g[goal]) else None
    return Result('A*' if use_heuristic else 'Dijkstra', p, float(g[goal]), int(visited.sum()), expansions,
                  perf_counter()-tic)



def astar(graph, start, goal):
    return _search(graph, start, goal, True)

def dijkstra(graph, start, goal):
    return _search(graph, start, goal, False)
