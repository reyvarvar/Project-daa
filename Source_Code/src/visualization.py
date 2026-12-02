import matplotlib.pyplot as plt
import numpy as np


def visualize(graph, results, profiles, start, goal, out, show):
    t = graph.terrain
    # Local km membuat skala peta isotropik; northing meningkat ke utara.
    x = (t.x-t.x[0])/1000
    y = (t.y-t.y[-1])/1000
    fig, ax = plt.subplots(figsize=(10,9), constrained_layout=True)
    contours = ax.contourf(x,y,t.z,levels=24,cmap='terrain')
    fig.colorbar(contours,ax=ax,label='Elevasi (mdpl)',shrink=.85)
    lines = ax.contour(x,y,t.z,levels=12,colors='k',linewidths=.35,alpha=.35)
    ax.clabel(lines,fmt='%d',fontsize=7)
    blocked = np.where(~graph.passable & t.inside, 1., np.nan)
    ax.contourf(x,y,blocked,levels=[.5,1.5],colors=['#5b1820'],alpha=.48)
    ax.plot([],[],color='#5b1820',lw=7,alpha=.48,label='Sel terlarang (slope / kawah / NoData)')
    colors = ['#0047ab','#ff8c00','#8a298c']
    for k,res in enumerate(results):
        if res.path is None:
            continue
        rr,cc = np.divmod(res.path,len(x))
        ax.plot(x[cc],y[rr],color=colors[k],lw=3 if k==0 else 1.9,
                ls='-' if k==0 else '--',label=res.name,zorder=5+k)
    for i,mark,label in [(start,'o','Start'),(goal,'*','Goal')]:
        r,c = divmod(i,len(x))
        ax.scatter(x[c],y[r],s=135,marker=mark,c='white',edgecolors='black',zorder=9,label=label)
    ax.set(xlabel='Timur lokal (km)',ylabel='Utara lokal (km)',aspect='equal',
           title=f'Rute least-cost Gunung Raung\n{t.source} | EPSG:32750')
    ax.legend(loc='lower right',fontsize=8)
    fig.savefig(out/'rute_overlay.png',dpi=300)
    fig2, ax2 = plt.subplots(figsize=(10,5),constrained_layout=True)
    for k,(res,profile) in enumerate(zip(results,profiles)):
        if profile is not None:
            d,z = profile
            ax2.plot(d/1000,z,color=colors[k],lw=3 if k==0 else 1.9,
                     ls='-' if k==0 else '--',label=res.name)
    if any(p is not None for p in profiles):
        ax2.legend()
    else:
        ax2.text(.5,.5,'Tidak ada rute yang memenuhi batasan model',ha='center',transform=ax2.transAxes)
    ax2.set(xlabel='Jarak permukaan kumulatif (km)',ylabel='Elevasi (mdpl)',
            title=f'Profil elevasi — {t.source}')
    ax2.grid(alpha=.25)
    fig2.savefig(out/'profil_elevasi.png',dpi=300)
    if show:
        plt.show()
    plt.close(fig)
    plt.close(fig2)



def terrain_maps(graph, output, include_mask=True):
    t = graph.terrain
    dx = t.resolution / 2
    extent = ((t.x[0]-dx)/1000, (t.x[-1]+dx)/1000,
              (t.y[-1]-dx)/1000, (t.y[0]+dx)/1000)
    layers = [
        ('elevasi', t.z, 'Elevasi (m)', 'terrain'),
        ('kontur', t.z, 'Elevasi (m)', 'terrain'),
        ('kemiringan', graph.slope, 'Kemiringan (°)', 'magma'),
        ('area_terlarang', np.where(t.inside, ~graph.passable, np.nan),
         'Sel terlarang (1 = ya)', 'Greys'),
    ]
    for name, values, label, palette in (layers if include_mask else layers[:3]):
        fig, ax = plt.subplots(figsize=(6, 5), layout='constrained')
        surface = ax.imshow(values, extent=extent, cmap=palette)
        if name == 'area_terlarang':
            surface.set_clim(0, 1)
        if name == 'kontur' and np.nanmax(values) > np.nanmin(values):
            lines = ax.contour(t.x/1000, t.y/1000, values, levels=12,
                               colors='black', linewidths=.55)
            ax.clabel(lines, fontsize=6)
        fig.colorbar(surface, ax=ax, label=label)
        ax.set(xlabel='Easting UTM (km)', ylabel='Northing UTM (km)',
               title=f'{label}\n{t.source} | EPSG:32750')
        fig.savefig(output / f'{name}.png', dpi=300)
        plt.close(fig)


def plot_experiments(frame, output, dataset_type):
    main = frame.loc[frame.scenario.eq('utama') & frame.repetition.eq(1)]
    med = frame.groupby(['scenario', 'resolution_m', 'algorithm'], as_index=False).runtime_s.median()
    config = [
        ('energi', main, 'algorithm', 'energy_kcal', 'Energi estimasi (kcal)'),
        ('simpul', main, 'algorithm', 'explored_nodes', 'Simpul unik dieksplorasi'),
        ('runtime', med[med.scenario.eq('utama')], 'algorithm', 'runtime_s', 'Median runtime (s)'),
    ]
    for name, data, x, y, label in config:
        data = data.dropna(subset=[y])
        if data.empty:
            continue
        fig, ax = plt.subplots(figsize=(6, 4), layout='constrained')
        ax.bar(data[x], data[y], color=['#24665c', '#ba6748'][:len(data)])
        ax.set(ylabel=label, title=f'{label} | {dataset_type}')
        ax.grid(axis='y', alpha=.2)
        fig.savefig(output / f'{name}.png', dpi=300)
        plt.close(fig)
    weights = frame[(frame.scenario.eq('utama') | frame.scenario.str.startswith('lambda_'))
                    & frame.algorithm.eq('A*') & frame.repetition.eq(1)].sort_values('risk_weight')
    if len(weights.dropna(subset=['energy_kcal'])) > 1:
        fig, axes = plt.subplots(2, 2, figsize=(8, 6), layout='constrained')
        for ax, key, label, factor in zip(axes.flat,
                ('distance_m', 'energy_kcal', 'risk_exposure_kcal', 'max_slope_deg'),
                ('Panjang 3D (km)', 'Energi (kcal)', 'Paparan ΣER (kcal)', 'Kemiringan maks. (°)'),
                (.001, 1, 1, 1)):
            ax.plot(weights.risk_weight, factor * weights[key], marker='o', color='#24665c')
            ax.set(xlabel='Bobot λ', ylabel=label)
            ax.grid(alpha=.2)
        fig.suptitle(f'Sensitivitas bobot | {dataset_type}')
        fig.savefig(output / 'sensitivitas.png', dpi=300)
        plt.close(fig)

    levels = med[med.scenario.eq('utama') | med.scenario.str.startswith('resolusi_')]
    if levels.resolution_m.nunique() > 1 and not levels.runtime_s.isna().all():
        fig, axes = plt.subplots(1, 2, figsize=(8, 4), layout='constrained')
        for name, data in levels.groupby('algorithm'):
            data = data.sort_values('resolution_m')
            axes[0].plot(data.resolution_m, data.runtime_s, marker='o', label=name)
        grids = (frame[frame.scenario.eq('utama') | frame.scenario.str.startswith('resolusi_')]
                 .drop_duplicates('resolution_m').sort_values('resolution_m'))
        axes[1].plot(grids.resolution_m, grids.graph_bytes/2**20, marker='o', color='#24665c')
        for ax, title in zip(axes, ('Median runtime (s)', 'Array graf (MiB)')):
            ax.set(xlabel='Ukuran piksel (m)', ylabel=title)
            ax.grid(alpha=.2)
        axes[0].legend()
        fig.suptitle(f'Pengaruh resolusi | {dataset_type}')
        fig.savefig(output / 'resolusi.png', dpi=300)
        plt.close(fig)
