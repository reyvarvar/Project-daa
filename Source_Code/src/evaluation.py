from dataclasses import dataclass
import numpy as np
from .cost_function import edge_quantities, objective_cost


@dataclass
class Result:
    name: str
    path: np.ndarray | None
    cost: float
    nodes: int  # jumlah node unik yang diproses
    expansions: int  # termasuk node yang diproses berulang
    runtime: float
    rounds: int = 0



def reconstruct(parent, start, goal):
    path = [int(goal)]
    while path[-1] != start:
        p = int(parent[path[-1]])
        if p < 0 or len(path) > len(parent):
            raise RuntimeError('Rantai predecessor tidak valid.')
        path.append(p)
    return np.asarray(path[::-1], dtype=np.int32)



def path_metrics(graph, result, cfg):
    """Jarak 3D, slope gerak (rata-rata berbobot panjang), energi, durasi."""
    info = dict(algorithm=result.name, status='NO_PATH' if result.path is None else 'OK',
                cost=result.cost if result.path is not None else None, explored_nodes=result.nodes,
                expansions=result.expansions, runtime_s=result.runtime, dp_rounds=result.rounds)
    if result.path is None:
        return info, None
    t = graph.terrain
    r, c = np.divmod(result.path, len(t.x))
    z = t.z[r,c]
    horizontal = t.resolution * np.hypot(np.diff(r), np.diff(c))
    dz, grade, angle, length, energy, risk, hours = edge_quantities(
        z[:-1], z[1:], horizontal, graph.slope[r[:-1],c[:-1]],
        graph.slope[r[1:],c[1:]], cfg)
    # Validasi jalur: semua edge benar-benar tersedia dan biaya rekonstruksi cocok.
    if len(result.path) > 1:
        matches = graph.target[result.path[:-1]] == result.path[1:,None]
        assert np.all(matches.sum(axis=1) == 1), 'Edge jalur tidak valid'
    assert np.isclose(objective_cost(cfg, length, energy, risk).sum(), result.cost, rtol=1e-9, atol=1e-7)
    info.update(distance_m=float(length.sum()), horizontal_m=float(horizontal.sum()),
                gain_m=float(np.maximum(dz,0).sum()), loss_m=float(np.maximum(-dz,0).sum()),
                energy_kcal=float(energy.sum()), risk_index_sum=float(risk.sum()),
                risk_exposure_kcal=float((energy*risk).sum()),
                weighted_penalty_kcal=float((cfg.risk_weight*energy*risk).sum()) if cfg.objective == "combined" else 0.,
                mean_slope_deg=float(np.average(angle,weights=length)) if length.size else 0.,
                max_slope_deg=float(angle.max()) if angle.size else 0.,
                max_terrain_slope_deg=float(graph.slope[r,c].max()),
                walking_hours=float(hours.sum()), outside_minetti_edges=int((abs(grade)>.45).sum()))
    return info, (np.r_[0.,np.cumsum(length)], z)

