import unittest
import numpy as np
from src.astar import astar, dijkstra
from src.dynamic_programming import dynamic_programming
from src.dem_loader import Terrain
from src.cost_function import Config
from src.terrain import build_graph

class TestDijkstra(unittest.TestCase):
    def test_equal_cost_and_unreachable(self):
        for blocked in (False, True):
            z=np.zeros((5,5)); mask=np.zeros_like(z,dtype=bool)
            if blocked: mask[:,2]=True
            t=Terrain(z,np.arange(5)*30.,np.arange(4,-1,-1)*30.,30.,'test',~np.zeros_like(mask),mask)
            graph=build_graph(t,Config(resolution=30))
            a,d,b=(f(graph,0,24) for f in (astar,dijkstra,dynamic_programming))
            if blocked:
                self.assertTrue(all(r.path is None for r in (a,d,b)))
            else:
                self.assertAlmostEqual(a.cost,d.cost)
                self.assertAlmostEqual(a.cost,b.cost)
                self.assertIsNotNone(d.path)
