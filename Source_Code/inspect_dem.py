"""Inventaris raster aktual dan peta topografi tanpa optimasi lintasan."""
import argparse
from dataclasses import replace
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')

import numpy as np
import rasterio

from main import digest
from src.cost_function import Config
from src.dem_loader import BBOX, CRS, load_dem
from src.terrain import build_graph
from src.visualization import terrain_maps


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('dem', type=Path)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--source-label', required=True)
    args = cli.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with rasterio.open(args.dem) as src:
        z = src.read(1, masked=True).compressed()
        inventory = dict(file=args.dem.name, sha256=digest(args.dem),
                         native_crs=src.crs.to_string(), native_pixel_size=src.res,
                         native_bounds=list(src.bounds), native_shape=list(src.shape),
                         nodata=src.nodata, valid_pixels=int(z.size),
                         total_pixels=src.height*src.width,
                         native_min_elevation_m=float(z.min()),
                         native_max_elevation_m=float(z.max()),
                         processing_crs=CRS, processing_bbox=BBOX,
                         source_label=args.source_label, grids=[])
    for resolution in (90, 60, 30):
        cfg = Config(resolution=resolution)
        t = load_dem([args.dem], cfg)
        z = t.z[np.isfinite(t.z)]
        graph = build_graph(replace(t, source=args.source_label), cfg)
        finite_slope = graph.slope[t.inside & np.isfinite(graph.slope)]
        inventory['grids'].append(dict(resolution_m=resolution, shape=list(t.z.shape),
            valid_count=int(z.size), valid_inside_fraction=float(z.size/t.inside.sum()),
            elevation_min_m=float(z.min()), elevation_max_m=float(z.max()),
            median_surface_slope_deg=float(np.median(finite_slope))))
        if resolution == 30:
            terrain_maps(graph, args.output, include_mask=False)
    (args.output / 'inventaris_dem.json').write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
