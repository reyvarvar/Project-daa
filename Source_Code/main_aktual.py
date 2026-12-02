"""Eksperimen akademik biaya lintasan DEM."""
import argparse
from dataclasses import asdict, replace
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import platform
from time import perf_counter

import matplotlib
matplotlib.use('Agg')

import numpy as np
import pandas as pd

from src.astar import astar, dijkstra
from src.cost_function import Config
import src.dem_loader as loader
import xml.etree.ElementTree as ET
from src.dem_loader import (BBOX, CRS, GOAL_K, START_K, TO_LL, TO_UTM, endpoint, load_dem,
                            synthetic_dem)
from src.dynamic_programming import dynamic_programming
from src.evaluation import path_metrics
from src.terrain import build_graph
from src.visualization import terrain_maps, visualize, plot_experiments

METRICS = ['algorithm', 'status', 'cost', 'explored_nodes', 'expansions',
           'runtime_s', 'dp_rounds', 'distance_m', 'horizontal_m', 'gain_m',
           'loss_m', 'energy_kcal', 'risk_index_sum', 'risk_exposure_kcal',
           'weighted_penalty_kcal', 'mean_slope_deg', 'max_slope_deg',
           'max_terrain_slope_deg', 'walking_hours', 'outside_minetti_edges']


def scenarios(cfg, suite):
    yield 'utama', cfg, (astar, dijkstra, dynamic_programming)
    if suite:
        for objective in ('distance', 'energy'):
            yield objective, replace(cfg, objective=objective), (astar,)
        for weight in (0, 1, 3, 5, 10):
            if weight != cfg.risk_weight:
                yield f'lambda_{weight}', replace(cfg, risk_weight=weight), (astar,)
        for resolution in (90, 60, 30):
            if resolution != cfg.resolution:
                yield f'resolusi_{resolution}', replace(cfg, resolution=resolution), (
                    astar, dijkstra, dynamic_programming)


def software():
    versions = {}
    for package in ('numpy', 'matplotlib', 'pyproj', 'rasterio', 'pandas'):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = None
    return versions


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def run(args, cfg, provenance):
    rows = []
    grid_records = []
    track = args.track
    xx, yy = TO_UTM.transform(track[:,1],track[:,0])
    horizontal = np.hypot(np.diff(xx),np.diff(yy))
    dz = np.diff(track[:,2]); length = np.hypot(horizontal,dz)
    pd.DataFrame(dict(latitude=track[:,0],longitude=track[:,1],gps_elevation_m=track[:,2],distance_3d_cumulative_m=np.r_[0,np.cumsum(length)])).to_csv(args.output/'gpx_referensi.csv',index=False)
    provenance['gpx'].update(horizontal_m=float(horizontal.sum()),distance_3d_gps_m=float(length.sum()),gain_gps_m=float(np.maximum(dz,0).sum()),loss_gps_m=float(np.maximum(-dz,0).sum()))
    start_ll = provenance['start']['latlon'] if args.dem else START_K
    goal_ll = provenance['goal']['latlon'] if args.dem else GOAL_K
    source = provenance['dataset']['name'] if args.dem else 'DEM sintetis'
    dataset_type = 'aktual' if args.dem else 'simulasi'
    for scenario, config, algorithms in scenarios(cfg, args.suite):
        terrain = (load_dem(args.dem, config, args.caldera, args.blocked, source_crs="EPSG:4326")
                   if args.dem else synthetic_dem(config)[0])
        tic = perf_counter()
        graph = build_graph(terrain, config)
        preprocessing_s = perf_counter() - tic
        start = endpoint(graph, start_ll, 'Start')
        goal = endpoint(graph, goal_ll, 'Goal')
        endpoint_cells = np.asarray([start, goal])
        blocked = ~graph.passable.ravel()[endpoint_cells]
        endpoints = []
        for cell, is_blocked, location in zip(endpoint_cells, blocked, (start_ll, goal_ll)):
            r, c = divmod(int(cell), len(terrain.x))
            lon, lat = TO_LL.transform(terrain.x[c], terrain.y[r])
            x_input, y_input = TO_UTM.transform(location[1], location[0])
            elevation = float(terrain.z[r, c])
            endpoints.append(dict(input_latlon=location, cell_latlon=[lat, lon],
                                  offset_m=float(np.hypot(terrain.x[c]-x_input, terrain.y[r]-y_input)),
                                  elevation_m=elevation if np.isfinite(elevation) else None,
                                  passable=not bool(is_blocked)))
        graph_bytes = sum(array.nbytes for array in (graph.target, graph.cost,
                                                     graph.slope, graph.passable))
        stats = dict(scenario=scenario, dataset=source, dataset_type=dataset_type,
                     resolution_m=config.resolution, objective=config.objective,
                     risk_weight=config.risk_weight, grid_nodes=terrain.z.size,
                     traversable_nodes=int(graph.passable.sum()),
                     edges=int(np.count_nonzero(graph.target >= 0)), graph_bytes=graph_bytes,
                     graph_build_s=preprocessing_s,
                     cost_unit='m' if config.objective == 'distance' else (
                         'kcal' if config.objective == 'energy' else 'kcal-equivalent'))
        grid_records.append(dict(stats, endpoints=endpoints))
        if blocked.any():
            for algorithm in algorithms:
                rows.append(dict(stats, repetition=None,
                                 algorithm={astar:'A*',dijkstra:'Dijkstra',dynamic_programming:'DP (Bellman-Ford)'}[algorithm],
                                 status='ENDPOINT_BLOCKED'))
            if scenario == 'utama':
                terrain_maps(graph, args.output)
                plot_gpx(graph, args.track, args.output)
            continue
        for repetition in range(1, args.repeats + 1):
            order = algorithms[(repetition-1)%len(algorithms):] + algorithms[:(repetition-1)%len(algorithms)]
            by_algorithm = {algorithm: algorithm(graph, start, goal) for algorithm in order}
            results = [by_algorithm[algorithm] for algorithm in algorithms]
            if not np.allclose([r.cost for r in results], results[0].cost, rtol=1e-9, atol=1e-7):
                raise RuntimeError(f'Biaya optimum berbeda pada {scenario}.')
            metrics, profiles = zip(*(path_metrics(graph, result, config)
                                      for result in results))
            rows.extend(dict(stats, repetition=repetition, **metric) for metric in metrics)
            if scenario == 'utama' and repetition == 1:
                terrain_maps(graph, args.output)
                plot_gpx(graph, args.track, args.output, results)
                visualize(graph, results, profiles, start, goal, args.output, False)
                for result in results:
                    if result.path is not None:
                        rr, cc = np.divmod(result.path, len(terrain.x))
                        name = {'A*':'astar','Dijkstra':'dijkstra','DP (Bellman-Ford)':'bellman_ford'}[result.name]
                        pd.DataFrame(dict(easting_m=terrain.x[cc], northing_m=terrain.y[rr],
                                          elevation_m=terrain.z[rr, cc])).to_csv(
                            args.output / f'rute_{name}.csv', index=False)
                if all(result.path is not None for result in results):
                    grid_records[-1]['same_path'] = bool(
                        all(np.array_equal(results[0].path, r.path) for r in results[1:]))
        print(f'{scenario}: {len(terrain.x)} × {len(terrain.y)} sel')
    frame = pd.DataFrame(rows)
    for name in METRICS:
        if name not in frame:
            frame[name] = np.nan
    frame.to_csv(args.output / 'metrik.csv', index=False)
    timings = frame.groupby(['scenario', 'resolution_m', 'algorithm'])['runtime_s']
    timings.agg(['count', 'mean', 'median', 'std', 'min', 'max']).to_csv(
        args.output / 'runtime_ringkas.csv')
    plot_experiments(frame, args.output, dataset_type)
    cpu = platform.processor() or platform.machine()
    cpuinfo = Path('/proc/cpuinfo')
    if cpuinfo.is_file():
        cpu = next((line.partition(':')[2].strip()
                    for line in cpuinfo.read_text().splitlines()
                    if line.startswith('model name')), cpu)
    metadata = dict(run_type=dataset_type, source=provenance, geographic_bbox=loader.BBOX,
                    projected_crs=CRS, config=asdict(cfg), python=platform.python_version(),
                    cpu=cpu, platform=platform.platform(), packages=software(),
                    repeats=args.repeats, suite=args.suite, scenarios=grid_records)
    if args.dem:
        metadata['input_sha256'] = {str(path): digest(path) for path in
                                    [*args.dem, args.caldera, *args.blocked]}
    (args.output / 'metadata.json').write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding='utf-8')


def plot_gpx(graph, track, out, results=()):
    import matplotlib.pyplot as plt
    t = graph.terrain
    x,y = TO_UTM.transform(track[:,1],track[:,0])
    fig,ax = plt.subplots(figsize=(8,9),layout='constrained')
    im=ax.contourf(t.x/1000,t.y/1000,t.z,levels=24,cmap='terrain')
    fig.colorbar(im,ax=ax,label='Elevasi DEMNAS (m)')
    ax.contourf(t.x/1000,t.y/1000,np.where(t.crater,1.,np.nan),levels=[.5,1.5],colors=['#5b1820'],alpha=.7)
    ax.plot(x/1000,y/1000,color='black',lw=1,label='GPX referensi')
    for result in results:
        if result.path is not None:
            r,c=np.divmod(result.path,len(t.x))
            ax.plot(t.x[c]/1000,t.y[r]/1000,lw=1.5,label=result.name)
    ax.set(aspect='equal',xlabel='Easting UTM (km)',ylabel='Northing UTM (km)',title='Eksperimen DEMNAS, bukan rekomendasi jalur')
    ax.legend();fig.savefig(out/'gpx_overlay.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4),layout='constrained')
    d=np.r_[0,np.cumsum(np.hypot(np.hypot(np.diff(x),np.diff(y)),np.diff(track[:,2])))]
    ax.plot(d/1000,track[:,2],label='GPX (elevasi GPS mentah)',color='black',alpha=.7)
    for result in results:
        if result.path is not None:
            r,c=np.divmod(result.path,len(t.x)); z=t.z[r,c]
            dist=np.r_[0,np.cumsum(np.hypot(t.resolution*np.hypot(np.diff(r),np.diff(c)),np.diff(z)))]
            ax.plot(dist/1000,z,label=result.name)
    ax.set(xlabel='Jarak 3D kumulatif (km)',ylabel='Elevasi (m)',title='Profil elevasi; datum GPS dan DEM dapat berbeda')
    ax.legend();fig.savefig(out/'gpx_profil_elevasi.png',dpi=180);plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpx', type=Path, required=True)
    parser.add_argument('--config', type=Path, default=Path(__file__).with_name('config.json'))
    parser.add_argument('--dem', type=Path, nargs='+')
    parser.add_argument('--caldera', type=Path)
    parser.add_argument('--blocked', type=Path, nargs='*', default=[])
    parser.add_argument('--provenance', type=Path)
    parser.add_argument('--output', type=Path, default=Path('results'))
    parser.add_argument('--suite', action='store_true')
    parser.add_argument('--repeats', type=int, default=1)
    args = parser.parse_args()
    if not args.dem:
        parser.error('Mode aktual memerlukan --dem.')
    loader.BBOX = (113.96, -8.30, 114.075, -8.10)
    if args.repeats < 1:
        parser.error('--repeats harus positif.')
    if args.dem and not (args.caldera and args.provenance):
        parser.error('DEM aktual memerlukan --caldera dan --provenance.')
    if not args.dem and (args.caldera or args.provenance or args.blocked):
        parser.error('Lapisan dan provenance eksternal memerlukan --dem.')
    try:
        cfg = Config(**json.loads(args.config.read_text(encoding='utf-8')))
        if cfg.objective != 'combined':
            raise ValueError('Konfigurasi skenario utama harus memakai objective combined.')
        provenance = json.loads(args.provenance.read_text(encoding='utf-8')) if args.dem else {}
        segments = ET.parse(args.gpx).getroot().findall('.//{*}trkseg')
        if len(segments) != 1:
            raise ValueError('GPX harus memiliki tepat satu segmen kontinu.')
        track = np.array([(float(p.attrib['lat']),float(p.attrib['lon']),float(p.find('{*}ele').text)) for p in segments[0].findall('{*}trkpt')])
        if len(track)<2 or not np.isfinite(track).all():
            raise ValueError('GPX tidak valid.')
        track = track[:int(np.argmax(track[:,2]))+1]
        provenance['start'] = {'latlon':track[0,:2].tolist(),'source':'Titik pertama GPX, bukan basecamp resmi'}
        provenance['goal'] = {'latlon':track[-1,:2].tolist(),'source':'Titik elevasi GPS maksimum pertama, kandidat puncak'}
        provenance['gpx'] = {'file':args.gpx.name,'sha256':digest(args.gpx),'points_ascent_candidate':len(track),'source':'Wikiloc 174536200; elevasi GPS mentah'}
        provenance['dataset']['crs_assumption'] = 'EPSG:4326 jika CRS kosong; belum tervalidasi independen'
        provenance['basecamp_candidate'] = [-8.2683,113.9881]
        args.track = track
        if args.dem:
            for key in ('dataset', 'start', 'goal', 'caldera'):
                if not provenance[key].get('source'):
                    raise ValueError(f'Sumber {key} wajib diisi.')
            if not provenance['dataset'].get('datum_vertikal'):
                raise ValueError('Datum vertikal dataset wajib diisi.')
            if args.blocked and len(provenance.get('blocked', [])) != len(args.blocked):
                raise ValueError('Isi sumber masing-masing mask di provenance.blocked.')
        if args.output.is_dir() and any(args.output.iterdir()):
            raise ValueError('Pilih folder keluaran kosong agar hasil lama tidak tercampur.')
        args.output.mkdir(parents=True, exist_ok=True)
        run(args, cfg, provenance)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
