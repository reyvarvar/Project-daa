from dataclasses import dataclass
import math
import numpy as np
from .dem_loader import Terrain
from .cost_function import edge_quantities, objective_cost

DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1),
              (-1, -1), (-1, 1), (1, -1), (1, 1)]


@dataclass
class Graph:
    terrain: Terrain
    slope: np.ndarray
    passable: np.ndarray
    target: np.ndarray  # N x 8, -1 bila tidak ada edge
    cost: np.ndarray    # N x 8, inf bila tidak ada edge
    lower_3d: float
    lower_up: float
    lower_down: float



def build_graph(t, cfg):
    """8-neighbour directed graph, hard mask dan larangan potong sudut."""
    z = t.z
    nrow, ncol = z.shape
    n = z.size
    # Turunan permukaan: baris utara->selatan; tanda tidak memengaruhi magnitudo.
    with np.errstate(invalid='ignore'):
        dy, dx = np.gradient(z, t.resolution, t.resolution)
        slope = np.degrees(np.arctan(np.hypot(dx, dy)))
    ok = (t.inside & np.isfinite(z) & np.isfinite(slope) &
          (slope <= cfg.terrain_limit) & ~t.crater)
    target = np.full((n, 8), -1, dtype=np.int32)
    cost = np.full((n, 8), np.inf)
    ids = np.arange(n, dtype=np.int32).reshape(z.shape)
    lower_3d = lower_up = lower_down = np.inf
    for k, (dr, dc) in enumerate(DIRECTIONS):
        rs = slice(max(0, -dr), min(nrow, nrow-dr))
        cs = slice(max(0, -dc), min(ncol, ncol-dc))
        rt = slice(max(0, dr), min(nrow, nrow+dr))
        ct = slice(max(0, dc), min(ncol, ncol+dc))
        valid = ok[rs, cs] & ok[rt, ct]
        if dr and dc:
            valid &= ok[rs, ct] & ok[rt, cs]  # no corner cutting
        a, b = ids[rs, cs][valid], ids[rt, ct][valid]
        if not a.size:
            continue
        distance = t.resolution * math.hypot(dr, dc)
        dz = z.ravel()[b] - z.ravel()[a]
        max_grade = min(.45, math.tan(math.radians(cfg.edge_limit)))
        allowed = abs(dz / distance) <= max_grade
        a, b = a[allowed], b[allowed]
        if not a.size:
            continue
        dz, _, _, length, energy, risk, _ = edge_quantities(
            z.ravel()[a], z.ravel()[b], distance,
            slope.ravel()[a], slope.ravel()[b], cfg)
        c = objective_cost(cfg, length, energy, risk)
        if not (np.isfinite(c).all() and (c > 0).all()):
            raise ValueError('Biaya edge harus positif dan finite.')
        target[a, k], cost[a, k] = b, c
        lower_3d = min(lower_3d, float(np.min(c/length)))
        if np.any(dz > 0):
            lower_up = min(lower_up, float(np.min(c[dz>0]/dz[dz>0])))
        if np.any(dz < 0):
            lower_down = min(lower_down, float(np.min(c[dz<0]/(-dz[dz<0]))))
    # Jika suatu jenis edge tidak ada, bound 0 tetap admissible.
    bounds = [v if np.isfinite(v) else 0. for v in (lower_3d, lower_up, lower_down)]
    return Graph(t, slope, ok, target, cost, *bounds)

