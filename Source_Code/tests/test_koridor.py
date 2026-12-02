import unittest
from dataclasses import replace
import numpy as np
from shapely.geometry import LineString
from src.dem_loader import Terrain
from src.cost_function import Config
from src.terrain import build_graph
from eksperimen_koridor import corridor_mask

class CorridorTest(unittest.TestCase):
    def setUp(self):
        z = np.arange(25,dtype=float).reshape(5,5)
        self.t = Terrain(z, np.arange(5)*10., np.arange(4,-1,-1)*10., 10., 'test', np.ones((5,5),bool), np.zeros((5,5),bool))
        self.line = LineString([(0,20),(40,20)])
    def test_nested_masks(self):
        small = corridor_mask(self.t,self.line,5)
        large = corridor_mask(self.t,self.line,15)
        self.assertEqual(small.sum(),5)
        self.assertEqual(large.sum(),15)
        self.assertTrue(np.all(~small | large))
        np.testing.assert_array_equal(corridor_mask(self.t,self.line,None),self.t.inside)
    def test_slope_preserved(self):
        cfg=Config(resolution=10.)
        full=build_graph(self.t,cfg)
        mask=corridor_mask(self.t,self.line,5)
        restricted=build_graph(replace(self.t,inside=mask),cfg)
        np.testing.assert_allclose(full.slope,restricted.slope)
        self.assertTrue(np.all(~restricted.passable | mask))
    def test_existing_mask_preserved(self):
        self.t.inside[2,2]=False
        mask=corridor_mask(self.t,self.line,15)
        self.assertFalse(mask[2,2])
    def test_invalid_radius(self):
        with self.assertRaises(ValueError): corridor_mask(self.t,self.line,0)
