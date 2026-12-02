from time import perf_counter
import numpy as np
from .evaluation import Result, reconstruct


def dynamic_programming(graph, start, goal):
    """Bellman-Ford berbasis DP, synchronous active frontier.
    D_k(v) = min(D_{k-1}(v), min_u D_{k-1}(u) + c(u,v)).
    Hanya node yang nilainya berubah di ronde sebelumnya perlu merelaksasi edge.
    Tidak mengasumsikan elevasi selalu naik atau graf tanpa siklus.
    """
    tic = perf_counter()
    n = len(graph.target)
    dist = np.full(n, np.inf)
    dist[start] = 0.
    parent = np.full(n, -1, dtype=np.int32)
    frontier = np.array([start], dtype=np.int32)
    seen = np.zeros(n, dtype=bool)
    expansions = rounds = 0
    # Semua biaya positif: jalur optimum sederhana memiliki <= N-1 edge.
    while frontier.size and rounds < n:
        rounds += 1
        seen[frontier] = True
        expansions += frontier.size
        to = graph.target[frontier].ravel()
        w = graph.cost[frontier].ravel()
        src = np.repeat(frontier, graph.target.shape[1])
        valid = to >= 0
        to, src, w = to[valid], src[valid], w[valid]
        candidate = dist[src] + w  # snapshot sebelum update ronde ini
        next_dist = dist.copy()
        np.minimum.at(next_dist, to, candidate)
        changed = next_dist < dist
        frontier = np.flatnonzero(changed).astype(np.int32)
        # Pilih predecessor deterministik dari kandidat minimum pada node berubah.
        winners = changed[to] & (candidate == next_dist[to])
        parent[frontier] = n
        np.minimum.at(parent, to[winners], src[winners])
        dist = next_dist
    if frontier.size:
        raise RuntimeError('DP tidak konvergen dalam N ronde.')
    p = reconstruct(parent, start, goal) if np.isfinite(dist[goal]) else None
    return Result('DP (Bellman-Ford)', p, float(dist[goal]), int(seen.sum()),
                  int(expansions), perf_counter()-tic, rounds)

