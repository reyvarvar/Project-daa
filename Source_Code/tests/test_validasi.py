import unittest
import numpy as np
from shapely.geometry import LineString
from validasi_aktual import distances, summarize_dist

class ValidationTest(unittest.TestCase):
    def test_identical_line(self):
        a=LineString([(0,0),(100,0),(200,0)])
        np.testing.assert_allclose(distances(a,a),0)
    def test_parallel_lines(self):
        a=LineString([(0,0),(200,0)])
        b=LineString([(0,100),(200,100)])
        d=distances(a,b)
        np.testing.assert_allclose(d,100)
        stats=summarize_dist(d,'test')
        self.assertEqual(stats['test_within_90m_pct'],0)
        self.assertEqual(stats['test_within_180m_pct'],100)
