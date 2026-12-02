"""Sensitivitas koridor GPX pada DEMNAS. Bukan panduan navigasi."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import LineString
import src.dem_loader as loader
from src.cost_function import Config
from src.terrain import build_graph
from src.evaluation import path_metrics
from validasi_aktual import ALGORITHMS, distances, summarize_dist
from main_aktual import digest, software


def corridor_mask(t, line, radius):
    """Mask pusat sel dalam buffer GPX; radius bukan diameter."""
    if radius is None:
        return t.inside.copy()
    if not np.isfinite(radius) or radius <= 0 or line.is_empty or line.length == 0:
        raise ValueError('Radius dan garis GPX harus valid.')
    transform = from_origin(t.x[0]-t.resolution/2,t.y[0]+t.resolution/2,t.resolution,t.resolution)
    mask = rasterize([(line.buffer(radius),1)],out_shape=t.z.shape,transform=transform,all_touched=False).astype(bool)
    return t.inside & mask


def run(args):
    meta=json.loads((args.results/'metadata.json').read_text(encoding='utf-8'))
    hashes={p.name:digest(p) for p in [*args.dem,args.caldera,*args.blocked]}
    if meta.get('input_sha256') and sorted(hashes.values())!=sorted(meta['input_sha256'].values()):
        raise ValueError('DEM/poligon tidak sama dengan baseline.')
    loader.BBOX=tuple(meta['geographic_bbox']); base=Config(**meta['config'])
    ref=args.results/'gpx_referensi.csv'; track=pd.read_csv(ref)
    x,y=loader.TO_UTM.transform(track.longitude.to_numpy(),track.latitude.to_numpy())
    gpx=LineString(np.column_stack([x,y]))
    if args.output.exists() and any(args.output.iterdir()): raise ValueError('Pilih folder output kosong.')
    args.output.mkdir(parents=True,exist_ok=True)
    rows=[]; routes=[]
    for res in args.resolutions:
        cfg=replace(base,resolution=res)
        t=loader.load_dem(args.dem,cfg,args.caldera,args.blocked,source_crs='EPSG:4326')
        start=t.cell(meta['source']['start']['latlon']); goal=t.cell(meta['source']['goal']['latlon'])
        for radius in [None,*args.radii]:
            label='bebas' if radius is None else str(radius)
            mask=corridor_mask(t,gpx,radius)
            # Elevasi tetap utuh untuk perhitungan gradien di tepi koridor.
            graph=build_graph(replace(t,inside=mask),cfg)
            stat=dict(resolution_m=res,corridor=label,corridor_radius_m=radius,eligible_cells=int(mask.sum()),traversable_nodes=int(graph.passable.sum()),edges=int((graph.target>=0).sum()),start_passable=bool(graph.passable.ravel()[start]),goal_passable=bool(graph.passable.ravel()[goal]))
            if not (stat['start_passable'] and stat['goal_passable']):
                for name in ALGORITHMS: rows.append(dict(stat,algorithm=name,status='ENDPOINT_BLOCKED'))
                print(res,label,'ENDPOINT_BLOCKED',flush=True); continue
            costs=[]; statuses=[]
            for name,algorithm in ALGORITHMS.items():
                result=algorithm(graph,start,goal); metrics,_=path_metrics(graph,result,cfg); metrics['algorithm']=name
                record=dict(stat,**metrics)
                if result.path is not None:
                    rr,cc=np.divmod(result.path,len(t.x)); coords=np.column_stack([t.x[cc],t.y[rr]])
                    line=LineString(coords)
                    record.update(summarize_dist(distances(line,gpx),'model_to_gpx'),**summarize_dist(distances(gpx,line),'gpx_to_model'))
                    if name=='astar': routes.append((res,label,coords))
                costs.append(result.cost); statuses.append(metrics['status']); rows.append(record)
            if len(set(statuses))!=1 or not np.allclose(costs,costs[0],rtol=1e-9,atol=1e-7): raise RuntimeError(f'Algoritma tidak sepakat: {res}, {label}')
            print(res,label,statuses[0],costs[0],flush=True)
    df=pd.DataFrame(rows); df.to_csv(args.output/'metrik_koridor.csv',index=False)
    a=df[df.algorithm=='astar'].copy(); a.to_csv(args.output/'ringkasan_koridor.csv',index=False)
    for res in args.resolutions:
        sub=a[a.resolution_m==res]; ok=sub[sub.status=='OK']
        fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
        for ax,key,title in zip(axes,['cost','model_to_gpx_mean_m'],['Biaya objektif (kcal-ekuivalen)','Rata-rata deviasi model → GPX (m)']):
            if not ok.empty: ax.bar(ok.corridor,ok[key]); ax.tick_params(axis='x',rotation=35)
            ax.set(xlabel='Radius (m); bebas = tanpa koridor',ylabel=title); ax.grid(axis='y',alpha=.2)
        fig.suptitle(f'Sensitivitas koridor — {res} m (hanya rute ditemukan)')
        fig.savefig(args.output/f'perbandingan_koridor_{res}m.png',dpi=180); plt.close(fig)
        fig,ax=plt.subplots(figsize=(7,8),layout='constrained'); ax.plot(x,y,color='black',lw=1.4,label='GPX referensi')
        for r,label,coords in routes:
            if r==res: ax.plot(coords[:,0],coords[:,1],lw=1,label=f'A* {label}'+(' m' if label!='bebas' else ''))
        ax.set(aspect='equal',xlabel='Easting UTM (m)',ylabel='Northing UTM (m)',title=f'Lintasan model ({res} m) — bukan navigasi'); ax.legend(fontsize=8); ax.grid(alpha=.2)
        fig.savefig(args.output/f'overlay_koridor_{res}m.png',dpi=180); plt.close(fig)
    (args.output/'metadata_koridor.json').write_text(json.dumps(dict(baseline_metadata_sha256=digest(args.results/'metadata.json'),gpx_reference_sha256=digest(ref),input_sha256=hashes,resolutions=args.resolutions,radii=args.radii,config=meta['config'],bbox=loader.BBOX,crs=loader.CRS,packages=software(),repeats=1,mask='buffer GPX pada pusat sel; no corner cutting; slope dari DEM penuh',limitations='GPX yang sama membentuk dan menilai koridor; bukan validasi independen. CRS kosong diasumsikan EPSG:4326. Kaldera sementara; KRB bukan mask. Tidak untuk navigasi.'),indent=2,ensure_ascii=False),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,required=True); p.add_argument('--dem',type=Path,nargs='+',required=True); p.add_argument('--caldera',type=Path,required=True); p.add_argument('--blocked',type=Path,nargs='*',default=[]); p.add_argument('--output',type=Path,required=True)
    p.add_argument('--resolutions',type=int,nargs='+',default=[90,60]); p.add_argument('--radii',type=int,nargs='+',default=[90,180,270,500,1000,2000]); args=p.parse_args()
    if any(n<=0 for n in args.radii+args.resolutions): p.error('Resolusi dan radius harus positif.')
    run(args)

if __name__=='__main__': main()
