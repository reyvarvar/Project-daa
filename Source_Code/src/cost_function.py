import math
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Config:
    resolution: float = 90.0
    mass: float = 75.0
    terrain_limit: float = 40.0
    edge_limit: float = 35.0
    risk_weight: float = 3.0
    risk_onset: float = 15.0
    objective: str = 'combined'

    def __post_init__(self):
        numbers = (self.resolution, self.mass, self.terrain_limit,
                   self.edge_limit, self.risk_weight, self.risk_onset)
        if (not all(map(math.isfinite, numbers)) or self.resolution <= 0
                or self.mass <= 0 or self.risk_weight < 0
                or not 0 <= self.risk_onset < self.terrain_limit < 90
                or not 0 < self.edge_limit < 90
                or self.objective not in ('distance', 'energy', 'combined')):
            raise ValueError('Parameter model tidak valid.')


def minetti(grade):
    """Biaya berjalan dalam J/kg/m, hanya untuk gradien eksperimen."""
    grade = np.asarray(grade, dtype=float)
    if np.any(~np.isfinite(grade) | (abs(grade) > .45)):
        raise ValueError('Gradien Minetti harus berada pada interval [-0,45; 0,45].')
    return (((((280.5*grade - 58.7)*grade - 76.8)*grade + 51.9)*grade
             + 19.6)*grade + 2.5)


def edge_quantities(z1, z2, horizontal, slope1, slope2, cfg):
    """Biaya edge terarah. Energi murni dipisahkan dari penalti risiko."""
    dz = z2 - z1
    grade = dz / horizontal
    angle = np.degrees(np.arctan(abs(grade)))
    length = np.hypot(horizontal, dz)
    energy = minetti(grade) * cfg.mass * length / 4184.0  # kcal
    severity = np.maximum(angle, np.maximum(slope1, slope2))
    risk = (np.maximum(0., severity-cfg.risk_onset) /
            (cfg.terrain_limit-cfg.risk_onset))**2
    speed = 6.0 * np.exp(-3.5 * abs(grade + .05))  # km/h
    hours = horizontal / 1000.0 / speed
    return dz, grade, angle, length, energy, risk, hours




def objective_cost(cfg, length, energy, risk):
    if cfg.objective == 'distance':
        return length
    if cfg.objective == 'energy':
        return energy
    return energy * (1 + cfg.risk_weight * risk)
