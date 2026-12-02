from dataclasses import replace
import math
import unittest

import numpy as np

from src.astar import astar, heuristic
from src.cost_function import Config, edge_quantities, minetti
from src.dem_loader import Terrain
from src.dynamic_programming import dynamic_programming
from src.evaluation import path_metrics
from src.terrain import build_graph


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.cfg = Config(resolution=10)

    def graph(self, z=None, blocked=(), cfg=None):
        z = np.zeros((5, 5)) if z is None else z
        mask = np.zeros(z.shape, dtype=bool)
        mask.ravel()[list(blocked)] = True
        return build_graph(Terrain(z, np.arange(5)*10, np.arange(4, -1, -1)*10,
                                   10, 'simulasi uji', ~np.zeros_like(mask), mask),
                           cfg or self.cfg)

    def test_distances_slope_and_energy(self):
        dz, grade, angle, length, energy, risk, hours = edge_quantities(
            10, 13, 10, 4, 5, self.cfg)
        self.assertEqual(dz, 3)
        self.assertEqual(grade, .3)
        self.assertAlmostEqual(angle, math.degrees(math.atan(.3)))
        self.assertAlmostEqual(length, math.sqrt(109))
        self.assertAlmostEqual(energy, float(minetti(.3)) * 75 * length / 4184)
        self.assertGreater(float(minetti(.3)), float(minetti(-.3)))
        self.assertGreater(risk, 0)
        self.assertGreater(hours, 0)
        self.assertEqual(float(minetti(0)), 2.5)
        with self.assertRaises(ValueError):
            minetti(.450001)

    def test_domain_and_no_corner_cutting(self):
        z = np.tile(np.arange(5)*5., (5, 1))
        graph = self.graph(z)
        self.assertTrue(graph.passable.all())
        self.assertNotIn(1, graph.target[0])
        self.assertIn(5, graph.target[0])
        self.assertNotIn(6, self.graph(blocked=[1]).target[0])
        steep = np.tile(np.arange(5)*10., (5, 1))
        self.assertFalse(self.graph(steep).passable.any())

    def test_consistency_and_global_optimum(self):
        z = np.array([[0, 0, 0, 0, 0], [0, 1, 2, 3, 1], [0, 2, 2, 1, 0],
                      [0, 1, 3, 4, 1], [0, 0, 0, 1, 2]], dtype=float)
        for objective in ('combined', 'energy', 'distance'):
            cfg = replace(self.cfg, objective=objective)
            g = self.graph(z, blocked=[11], cfg=cfg)
            goal = 24
            h = heuristic(g, goal)
            self.assertEqual(h[goal], 0)
            u, d = np.where(g.target >= 0)
            self.assertTrue(np.all(h[u] <= g.cost[u, d] + h[g.target[u, d]] + 1e-12))
            for start in (0, 6, 18, goal):
                a, b = astar(g, start, goal), dynamic_programming(g, start, goal)
                self.assertAlmostEqual(a.cost, b.cost, places=10)
                self.assertLessEqual(h[start], a.cost + 1e-12)
                for result in (a, b):
                    self.assertEqual(result.path[0], start)
                    self.assertEqual(result.path[-1], goal)
                    row, _ = path_metrics(g, result, cfg)
                    self.assertEqual(row['status'], 'OK')

    def test_no_path(self):
        g = self.graph(blocked=[10, 11, 12, 13, 14])
        for solver in (astar, dynamic_programming):
            result = solver(g, 0, 24)
            self.assertIsNone(result.path)
            self.assertEqual(path_metrics(g, result, self.cfg)[0]['status'], 'NO_PATH')

    def test_flat_distance(self):
        g = self.graph(cfg=replace(self.cfg, objective='distance'))
        self.assertAlmostEqual(astar(g, 0, 24).cost, 40 * math.sqrt(2))


if __name__ == '__main__':
    unittest.main()
