"""Demo langsung penelitian Raung. Memakai modul penelitian, bukan hasil CSV lama."""
import argparse
import csv
from dataclasses import replace
from pathlib import Path
import xml.etree.ElementTree as ET
import os
import sys
import webbrowser
from time import perf_counter

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.geometry import LineString

import src.dem_loader as loader
from src.cost_function import Config
from src.terrain import build_graph
from src.astar import astar, dijkstra
from src.dynamic_programming import dynamic_programming
from src.evaluation import path_metrics
from eksperimen_koridor import corridor_mask
from validasi_aktual import distances

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / 'Hasil_Eksperimen' / 'Demo_Live'
ALGORITHMS = {'A*': astar, 'Dijkstra': dijkstra, 'Bellman-Ford': dynamic_programming}
TILES = ['1607-62', '1607-64', '1707-41', '1707-43']


class Demo:
    def __init__(self, open_images=True):
        self.open_images = open_images
        self.terrains = {}
        self.rows = []
        self.dem = [ROOT / 'Dataset' / 'DEMNAS' / f'DEMNAS_{n}_v1.0.tif' for n in TILES]
        self.gpx_file = ROOT / 'Dataset' / 'GPX' / 'mount-raung-puncak-sejati-true-summit-via-kalibaru.gpx'
        self.caldera = HERE / 'caldera_interpretasi.geojson'
        for file in [*self.dem, self.gpx_file, self.caldera]:
            if not file.is_file():
                raise FileNotFoundError(f'File belum tersedia: {file}')
        segments = ET.parse(self.gpx_file).getroot().findall('.//{*}trkseg')
        if len(segments) != 1:
            raise ValueError('Demo ini mengikuti data penelitian: GPX satu segmen.')
        track = np.array([(float(p.attrib['lat']), float(p.attrib['lon']), float(p.find('{*}ele').text))
                          for p in segments[0].findall('{*}trkpt')])
        if len(track) < 2 or not np.isfinite(track).all():
            raise ValueError('GPX tidak valid.')
        # Ambil kandidat perjalanan naik, seperti eksperimen artikel.
        self.track = track[:int(np.argmax(track[:, 2]))+1]
        x, y = loader.TO_UTM.transform(self.track[:, 1], self.track[:, 0])
        self.gpx = LineString(np.column_stack([x, y]))
        loader.BBOX = (113.96, -8.30, 114.075, -8.10)
        OUT.mkdir(parents=True, exist_ok=True)
        print(f'GPX: {len(self.track)} titik kandidat naik, panjang horizontal {self.gpx.length/1000:.2f} km')
        print('Titik awal = titik pertama GPX; tujuan = elevasi GPS maksimum pertama.')
        print('Hasil penelitian komputasional, BUKAN panduan navigasi.')

    def terrain(self, res):
        if res not in self.terrains:
            print(f'\nMembaca 4 DEMNAS, reproyeksi UTM, grid {res} m ...', flush=True)
            tic = perf_counter()
            self.terrains[res] = loader.load_dem(self.dem, Config(resolution=res), self.caldera, source_crs='EPSG:4326')
            t = self.terrains[res]
            print(f'Grid: {t.z.shape[0]} x {t.z.shape[1]} = {t.z.size:,} sel; preprocessing DEM {perf_counter()-tic:.2f} s')
        return self.terrains[res]

    def run_case(self, res, weight, radius, names, label):
        t = self.terrain(res)
        cfg = Config(resolution=res, risk_weight=weight)
        mask = corridor_mask(t, self.gpx, radius)
        # Gunakan DEM utuh untuk gradien; hanya mask ruang pencarian yang berubah.
        g = build_graph(replace(t, inside=mask), cfg)
        start = t.cell(self.track[0, :2].tolist())
        goal = t.cell(self.track[-1, :2].tolist())
        print(f'\n{label}: {res} m | lambda={weight} | koridor={radius or "bebas"}')
        print(f'Simpul dapat dilalui: {g.passable.sum():,}; sisi berarah: {(g.target>=0).sum():,}')
        routes = []
        for name in names:
            if not g.passable.ravel()[[start, goal]].all():
                m = {'status': 'ENDPOINT_BLOCKED'}
                coords = None
            else:
                result = ALGORITHMS[name](g, start, goal)
                m, _ = path_metrics(g, result, cfg)
                coords = None
                if result.path is not None:
                    r,c = np.divmod(result.path, len(t.x))
                    coords = np.column_stack([t.x[c], t.y[r]])
                    m['deviasi_m'] = float(distances(LineString(coords), self.gpx).mean())
            row = dict(skenario=label, resolusi_m=res, lambda_risiko=weight,
                       radius_m=radius, algoritma=name, **m)
            self.rows.append(row)
            if coords is not None:
                print(f'{name:14s} | biaya {m["cost"]:8.2f} | energi {m["energy_kcal"]:8.2f} | '
                      f'paparan {m["risk_exposure_kcal"]:7.2f} | simpul {m["explored_nodes"]:6d} | '
                      f'{m["runtime_s"]:.4f} s | deviasi {m["deviasi_m"]:.2f} m')
            else:
                print(f'{name}: {m["status"]}')
            routes.append((name, coords, m))
        if len(routes) > 1:
            statuses = {m['status'] for _,_,m in routes}
            if len(statuses) != 1 or (statuses == {'OK'} and not np.allclose([m['cost'] for _,_,m in routes], routes[0][2]['cost'], rtol=1e-9, atol=1e-7)):
                raise RuntimeError('Hasil algoritma tidak sepakat.')
        return t, g, routes

    def show(self, fig, filename):
        path = OUT / filename
        fig.savefig(path, dpi=150, bbox_inches='tight')
        plt.close(fig)
        print(f'Grafik baru: {path}')
        if self.open_images:
            try:
                if sys.platform == 'win32': os.startfile(str(path))
                else: webbrowser.open(path.as_uri())
            except OSError:
                print('Buka gambar secara manual dari folder Demo_Live.')

    def map(self, ax, t, g, routes, title, show_mask=False):
        p = t.resolution/2
        extent = [(t.x[0]-p)/1000,(t.x[-1]+p)/1000,(t.y[-1]-p)/1000,(t.y[0]+p)/1000]
        im = ax.imshow(t.z, extent=extent, cmap='terrain', origin='upper', alpha=.85)
        if show_mask:
            ax.imshow(np.ma.masked_where(g.terrain.inside, np.ones(t.z.shape)), extent=extent,
                      cmap='Greys', vmin=0, vmax=1, alpha=.40, origin='upper')
        x,y = np.asarray(self.gpx.coords).T/1000
        ax.plot(x,y,'--',color='#333333',lw=1.4,label='GPX acuan')
        colors = ['#e63946','#2563eb','#7c3aed']
        for i,(name,coords,m) in enumerate(routes):
            if coords is not None:
                ax.plot(coords[:,0]/1000,coords[:,1]/1000,color=colors[i%3],lw=2.6-i*.75,
                        linestyle=['-','--',':'][i%3],label=name)
        ax.scatter([x[0],x[-1]],[y[0],y[-1]],c=['#16a34a','#dc2626'],s=35,zorder=5)
        ax.set(title=title, xlabel='Easting UTM (km)', ylabel='Northing UTM (km)',aspect='equal')
        ax.legend(fontsize=8,loc='best')
        return im

    def data(self):
        t = self.terrain(90)
        g = build_graph(t, Config())
        p=t.resolution/2
        extent=[(t.x[0]-p)/1000,(t.x[-1]+p)/1000,(t.y[-1]-p)/1000,(t.y[0]+p)/1000]
        fig, axs=plt.subplots(1,3,figsize=(13,6),layout='constrained')
        for ax,values,cmap,title,unit in zip(axs,[t.z,g.slope,g.passable.astype(float)],['terrain','magma','Greens'],['Elevasi DEMNAS','Kemiringan permukaan','Simpul yang memenuhi batas model'],['m','derajat','0/1']):
            im=ax.imshow(values,extent=extent,origin='upper',cmap=cmap); ax.set(title=title,xlabel='Easting (km)',ylabel='Northing (km)'); fig.colorbar(im,ax=ax,shrink=.6,label=unit)
        print(f'Graf 8 tetangga: {g.passable.sum():,} simpul dapat dilalui; {(g.target>=0).sum():,} sisi.')
        self.show(fig,'01_data_graf.png')

    def compare(self):
        t,g,routes=self.run_case(90,3,None,list(ALGORITHMS),'komparasi')
        fig,axs=plt.subplots(1,2,figsize=(11,6),layout='constrained')
        self.map(axs[0],t,g,routes,'Lintasan ketiga algoritma (dapat berimpit)')
        names=[n for n,_,m in routes if m['status']=='OK']; vals=[m['runtime_s'] for _,_,m in routes if m['status']=='OK']
        axs[1].bar(names,vals); axs[1].set(title='Runtime sekali jalan (bukan median artikel)',ylabel='detik'); axs[1].tick_params(axis='x',rotation=15)
        self.show(fig,'02_komparasi.png')

    def weights(self, weight=3):
        fig,axs=plt.subplots(1,2,figsize=(11,7),layout='constrained')
        for ax,w in zip(axs,[0,weight]):
            t,g,routes=self.run_case(90,w,None,['A*'],f'lambda_{w}')
            m=routes[0][2]; title=f'Lambda {w}: energi {m["energy_kcal"]:.1f}, paparan {m["risk_exposure_kcal"]:.1f}' if m['status']=='OK' else f'Lambda {w}: {m["status"]}'
            self.map(ax,t,g,routes,title)
        fig.suptitle('Pengaruh bobot penalti; energi dan paparan dalam kcal')
        self.show(fig,'03_lambda.png')

    def corridors(self, radii=(90,180)):
        values=[None,*radii]
        fig,axs=plt.subplots(1,len(values),figsize=(4.8*len(values),7),layout='constrained',squeeze=False)
        for ax,r in zip(axs[0],values):
            label='bebas' if r is None else str(r)
            t,g,routes=self.run_case(60,3,r,['A*'],f'koridor_{label}')
            m=routes[0][2]
            title=f'{label}: deviasi {m["deviasi_m"]:.1f} m' if m['status']=='OK' else f'{label}: {m["status"]}'
            self.map(ax,t,g,routes,title,show_mask=r is not None)
        fig.suptitle('Koridor GPX (radius dalam meter), resolusi grid 60 m')
        self.show(fig,'04_koridor.png')

    def save(self):
        if not self.rows: return
        keys=list(dict.fromkeys(k for row in self.rows for k in row))
        with (OUT/'metrik_demo.csv').open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(self.rows)
        print(f'CSV hasil live: {OUT / "metrik_demo.csv"}')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--all',action='store_true',help='Jalankan empat demo default tanpa menu')
    p.add_argument('--no-open',action='store_true',help='Simpan grafik tanpa membuka jendela gambar')
    args=p.parse_args(); demo=Demo(not args.no_open)
    if args.all:
        demo.data();demo.compare();demo.weights();demo.corridors();demo.save();return
    while True:
        print('\n=== DEMO OPTIMASI LINTASAN ===\n1. DEMNAS -> graf\n2. Komparasi tiga algoritma (90 m)\n3. Ubah bobot lambda (90 m)\n4. Ubah radius koridor (60 m)\n5. Jalankan semua skenario standar\n0. Keluar')
        choice=input('Pilih: ').strip()
        if choice=='0': break
        try:
            if choice=='1': demo.data()
            elif choice=='2': demo.compare()
            elif choice=='3':
                w=float(input('Lambda pembanding (default 3): ') or 3)
                if not np.isfinite(w) or w<0: raise ValueError('Lambda harus nonnegatif dan finite.')
                demo.weights(w)
            elif choice=='4':
                rr=[int(x) for x in (input('Radius dalam meter, pisahkan koma (default 90,180): ') or '90,180').split(',')]
                if not 1<=len(rr)<=3 or any(x<=0 for x in rr): raise ValueError('Masukkan 1-3 radius positif.')
                demo.corridors(rr)
            elif choice=='5': demo.data();demo.compare();demo.weights();demo.corridors()
            else: print('Pilihan tidak tersedia.'); continue
            demo.save()
        except ValueError as ex: print(f'Input/konfigurasi tidak valid: {ex}')

if __name__=='__main__': main()
