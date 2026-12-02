"""Validasi spasial deskriptif GPX dan benchmark memori terpisah dari runtime."""
import argparse
from dataclasses import replace
import gc
import json
from pathlib import Path
import subprocess
import sys
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import psutil
import shapely
from shapely.geometry import LineString

from src.astar import astar, dijkstra
from src.cost_function import Config
from src.dynamic_programming import dynamic_programming
import src.dem_loader as loader
from src.terrain import build_graph

ALGORITHMS = {'astar': astar, 'dijkstra': dijkstra, 'bellman_ford': dynamic_programming}


def graph_from_metadata(args, resolution):
    meta = json.loads((args.results / 'metadata.json').read_text(encoding='utf-8'))
    loader.BBOX = tuple(meta['geographic_bbox'])
    cfg = replace(Config(**meta['config']), resolution=resolution)
    graph = build_graph(loader.load_dem(args.dem, cfg, args.caldera, args.blocked,
                                       source_crs='EPSG:4326'), cfg)
    return graph, meta


def sample_line(line, spacing=30):
    # Segment samples at midpoints of equal length intervals, length-weighted.
    count = max(1, int(np.ceil(line.length / spacing)))
    d = (np.arange(count) + .5) * line.length / count
    return shapely.line_interpolate_point(line, d)


def distances(a, b):
    return shapely.distance(sample_line(a), b)


def summarize_dist(d, prefix):
    return {f'{prefix}_mean_m': float(d.mean()), f'{prefix}_median_m': float(np.median(d)),
            f'{prefix}_p95_m': float(np.percentile(d, 95)), f'{prefix}_max_m': float(d.max()),
            **{f'{prefix}_within_{r}m_pct': float((d <= r).mean()*100) for r in (90,180,270)}}


def validate(args):
    meta = json.loads((args.results/'metadata.json').read_text(encoding='utf-8'))
    graph, _ = graph_from_metadata(args, meta['config']['resolution'])
    t = graph.terrain
    track = pd.read_csv(args.results/'gpx_referensi.csv')
    x, y = loader.TO_UTM.transform(track.longitude.to_numpy(), track.latitude.to_numpy())
    gpx = LineString(np.column_stack([x,y]))
    samples = sample_line(gpx)
    xx, yy = shapely.get_x(samples), shapely.get_y(samples)
    cc = np.rint((xx-t.x[0])/t.resolution).astype(int)
    rr = np.rint((t.y[0]-yy)/t.resolution).astype(int)
    inside = (rr>=0)&(rr<len(t.y))&(cc>=0)&(cc<len(t.x))
    passable = np.zeros(len(rr),dtype=bool)
    passable[inside] = graph.passable[rr[inside],cc[inside]]
    rows = []
    fig, ax = plt.subplots(figsize=(8,4),layout='constrained')
    for name in ALGORITHMS:
        route = pd.read_csv(args.results/f'rute_{name}.csv')
        line = LineString(route[['easting_m','northing_m']].to_numpy())
        forward, backward = distances(line,gpx), distances(gpx,line)
        rows.append(dict(algorithm=name, resolution_m=t.resolution, sample_spacing_max_m=30,
                         gpx_horizontal_m=gpx.length, model_horizontal_m=line.length,
                         model_minus_gpx_horizontal_pct=100*(line.length/gpx.length-1),
                         gpx_samples=len(samples), gpx_samples_passable_pct=100*passable.mean(),
                         **summarize_dist(forward,'model_to_gpx'), **summarize_dist(backward,'gpx_to_model')))
        ax.plot(np.sort(forward), np.arange(1,len(forward)+1)/len(forward)*100, label=name)
    ax.set(xlabel='Jarak horizontal ke garis GPX (m)',ylabel='Persentase sampel kumulatif (%)',
           title='Deviasi lintasan model terhadap satu rekaman GPX')
    ax.legend(); ax.grid(alpha=.25); fig.savefig(args.results/'deviasi_gpx.png',dpi=180); plt.close(fig)
    pd.DataFrame(rows).to_csv(args.results/'validasi_spasial.csv',index=False)
    print(pd.DataFrame(rows).to_string(index=False),flush=True)


def worker(args):
    graph, meta = graph_from_metadata(args, args.resolution)
    start = graph.terrain.cell(meta['source']['start']['latlon'])
    goal = graph.terrain.cell(meta['source']['goal']['latlon'])
    if not graph.passable.ravel()[[start,goal]].all():
        raise ValueError('Endpoint blocked')
    gc.collect()
    print('READY',flush=True)
    if sys.stdin.readline().strip() != 'GO':
        raise RuntimeError('Missing GO')
    result = ALGORITHMS[args.worker](graph,start,goal)
    print(json.dumps({'cost':result.cost,'nodes':result.nodes}),flush=True)
    # Keep result alive for the final RSS sample.
    sys.stdin.readline()


def memory(args):
    rows=[]
    for res in (90,60,30):
        for name in ALGORITHMS:
            cmd=[sys.executable,str(Path(__file__).resolve()),'--results',str(args.results),'--dem',*[str(p) for p in args.dem],
                 '--caldera',str(args.caldera),'--resolution',str(res),'--worker',name]
            if args.blocked:
                cmd+=['--blocked',*[str(p) for p in args.blocked]]
            with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as p:
                try:
                    if p.stdout.readline().strip()!='READY':
                        raise RuntimeError('Worker gagal menyiapkan graf')
                    proc=psutil.Process(p.pid)
                    baseline=proc.memory_info().rss; peak=baseline
                    p.stdin.write('GO\n');p.stdin.flush()
                    # Read completion from a separate thread to support Windows.
                    import threading
                    result=[]
                    th=threading.Thread(target=lambda: result.append(p.stdout.readline()),daemon=True);th.start()
                    while th.is_alive():
                        peak=max(peak,proc.memory_info().rss)
                        th.join(.001)
                    peak=max(peak,proc.memory_info().rss)
                    output=json.loads(result[0]);p.stdin.write('STOP\n');p.stdin.flush()
                    rows.append(dict(resolution_m=res,algorithm=name,baseline_rss_mib=baseline/2**20,
                                     peak_rss_sampled_mib=peak/2**20,increment_rss_sampled_mib=(peak-baseline)/2**20,
                                     cost=output['cost'],nodes=output['nodes'],sampling_target_ms=1))
                    print(rows[-1],flush=True)
                finally:
                    if p.poll() is None:
                        p.terminate()
    df=pd.DataFrame(rows);df.to_csv(args.results/'memori_rss.csv',index=False)
    ax=df.pivot(index='resolution_m',columns='algorithm',values='increment_rss_sampled_mib').sort_index(ascending=False).plot.bar(figsize=(8,4),rot=0)
    ax.set(xlabel='Resolusi graf (m)',ylabel='Tambahan RSS teramati (MiB)',title='Pengukuran memori terpisah (1 run per konfigurasi)')
    ax.figure.tight_layout();ax.figure.savefig(args.results/'memori_rss.png',dpi=180);plt.close(ax.figure)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,required=True)
    p.add_argument('--dem',type=Path,nargs='+',required=True)
    p.add_argument('--caldera',type=Path,required=True)
    p.add_argument('--blocked',type=Path,nargs='*',default=[])
    p.add_argument('--worker',choices=ALGORITHMS)
    p.add_argument('--resolution',type=int,default=90)
    args=p.parse_args()
    if args.worker: worker(args)
    else:
        validate(args)
        memory(args)

if __name__=='__main__': main()
