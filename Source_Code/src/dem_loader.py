from dataclasses import dataclass
import json
import math
from pathlib import Path
import numpy as np
from pyproj import Transformer

BBOX = (113.95, -8.25, 114.12, -8.03)
CRS = 'EPSG:32750'
TO_UTM = Transformer.from_crs('EPSG:4326', CRS, always_xy=True)
TO_LL = Transformer.from_crs(CRS, 'EPSG:4326', always_xy=True)
START_K = (-8.215, 114.005)
GOAL_K = (-8.1250, 114.0417)
START_S = (-8.047, 113.995)


@dataclass
class Terrain:
    z: np.ndarray
    x: np.ndarray  # koordinat pusat kolom, eastings
    y: np.ndarray  # koordinat pusat baris, northings (menurun)
    resolution: float
    source: str
    inside: np.ndarray
    crater: np.ndarray

    def cell(self, latlon):
        if not isinstance(latlon, (list, tuple)) or len(latlon) != 2:
            raise ValueError('Titik harus memiliki latitude dan longitude yang terverifikasi.')
        lat, lon = latlon
        if not (BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]):
            raise ValueError(f'Titik {latlon} berada di luar BBOX.')
        x, y = TO_UTM.transform(lon, lat)
        c = int(np.argmin(abs(self.x - x)))
        r = int(np.argmin(abs(self.y - y)))
        return r * len(self.x) + c



def make_grid(resolution):
    """BBOX geografis -> grid persegi UTM. Mask pusat piksel di luar BBOX."""
    west, south, east, north = BBOX
    lon = np.r_[np.linspace(west, east, 101), np.linspace(west, east, 101),
                np.full(101, west), np.full(101, east)]
    lat = np.r_[np.full(101, south), np.full(101, north),
                np.linspace(south, north, 101), np.linspace(south, north, 101)]
    bx, by = TO_UTM.transform(lon, lat)
    left, top = float(min(bx)), float(max(by))
    nx = math.ceil((max(bx) - left) / resolution)
    ny = math.ceil((top - min(by)) / resolution)
    x = left + (np.arange(nx) + .5) * resolution
    y = top - (np.arange(ny) + .5) * resolution
    X, Y = np.meshgrid(x, y)
    LON, LAT = TO_LL.transform(X, Y)
    inside = ((LON >= west) & (LON <= east) & (LAT >= south) & (LAT <= north))
    return x, y, X, Y, inside



def synthetic_dem(cfg):
    """Kerucut beralur radial, punggungan, kaldera dan puncak buatan.
    Bukan rekonstruksi topografi Raung yang terukur.
    """
    x, y, X, Y, inside = make_grid(cfg.resolution)
    gx, gy = TO_UTM.transform(GOAL_K[1], GOAL_K[0])
    # Letakkan puncak simulasi pada bibir luar kaldera, bukan tengah kawah.
    cx, cy = gx - 780.0, gy + 1040.0
    sx, sy = TO_UTM.transform(START_K[1], START_K[0])
    r = np.hypot(X - cx, Y - cy)
    theta = np.arctan2(Y - cy, X - cx)
    r_start = math.hypot(sx - cx, sy - cy)
    q = np.maximum(r - 1300.0, 0.0)
    fall = np.hypot(q, 350.0) - 350.0
    scale = (3200.0 - 570.0) / (math.hypot(r_start - 1300, 350) - 350)
    z = np.maximum(235.0, 3200.0 - scale * fall)
    # Relief yang halus dan deterministik; tidak menggunakan noise piksel putih.
    ridge_amp = 115.0 * (1 - np.exp(-q / 800)) * np.exp(-q / 8500)
    z += ridge_amp * (np.cos(7 * theta + r / 3200) + .45 * np.sin(11 * theta))
    z += 22 * np.sin((X-cx)/650) * np.cos((Y-cy)/790) * (1-np.exp(-q/900))
    # Dinding berpusat pada radius 1000 m; dasar ~500 m di bawah bibir.
    z -= 500.0 / (1.0 + np.exp(np.clip((r - 1000.0) / 65.0, -60, 60)))
    t = Terrain(z, x, y, cfg.resolution, 'DEM sintetis (simulasi)', inside, r < 1150)
    # Target pembanding: bibir barat laut SINTETIS (bukan Puncak Bendera asli).
    lon_s, lat_s = TO_LL.transform(cx - 780, cy + 1040)
    goal_s = (lat_s, lon_s)
    # Kalibrasi halus elevasi empat titik simulasi; jangan dipakai pada DEM nyata.
    for point, elev, sigma in [(START_K, 570, 650), (START_S, 730, 950),
                               (goal_s, 3154, 450), (GOAL_K, 3344, 450)]:
        rr, cc = divmod(t.cell(point), len(x))
        z += (elev - z[rr, cc]) * np.exp(-((X-x[cc])**2+(Y-y[rr])**2)/(2*sigma**2))
    z[~inside] = np.nan
    return t, goal_s



def load_dem(paths, cfg, caldera=None, blocked=(), source_crs=None):
    """Proyeksikan GeoTIFF dan rasterkan poligon pembatas WGS 84."""
    import rasterio
    from rasterio.features import rasterize
    from rasterio.merge import merge
    from rasterio.transform import from_origin
    from rasterio.warp import reproject, Resampling, transform_geom

    x, y, X, _, inside = make_grid(cfg.resolution)
    z = np.full(X.shape, np.nan, dtype=np.float32)
    transform = from_origin(x[0]-cfg.resolution/2, y[0]+cfg.resolution/2,
                            cfg.resolution, cfg.resolution)
    # Reproject tiles individually, with explicit opt-in for missing CRS.
    for path in paths:
        with rasterio.open(path) as src:
            crs = src.crs or source_crs
            if crs is None:
                raise ValueError('GeoTIFF tidak mempunyai CRS; nyatakan asumsi secara eksplisit.')
            source = src.read(1, masked=True).astype(np.float32).filled(np.nan)
            source[~np.isfinite(source)] = np.nan
            if np.any((source < -1000) | (source > 7000)):
                raise ValueError('Elevasi di luar rentang pemeriksaan Raung.')
            tile = np.full(z.shape, np.nan, dtype=np.float32)
            reproject(source=source, destination=tile, src_transform=src.transform,
                      src_crs=crs, src_nodata=np.nan, dst_transform=transform,
                      dst_crs=CRS, dst_nodata=np.nan, resampling=Resampling.bilinear)
            valid = np.isfinite(tile)
            z[valid] = tile[valid]
    z = z.astype(float)
    z[~inside] = np.nan
    if not np.any(np.isfinite(z)):
        raise ValueError('DEM tidak memiliki data valid di BBOX penelitian.')
    mask = np.zeros(z.shape, dtype=bool)
    for path in ((caldera, *blocked) if caldera is not None else blocked):
        obj = json.loads(Path(path).read_text(encoding='utf-8'))
        kind = obj.get('type')
        if kind == 'FeatureCollection':
            geometries = [feature['geometry'] for feature in obj['features']]
        elif kind == 'Feature':
            geometries = [obj['geometry']]
        else:
            geometries = [obj]
        if not geometries or any(g.get('type') not in ('Polygon', 'MultiPolygon')
                                 for g in geometries):
            raise ValueError(f'Lapisan harus berupa poligon WGS 84: {path}')
        shapes = [transform_geom('EPSG:4326', CRS, geom) for geom in geometries]
        layer = rasterize(shapes, out_shape=z.shape, transform=transform,
                          all_touched=True).astype(bool)
        if path == caldera and not np.any(layer & inside):
            raise ValueError('Poligon kaldera tidak beririsan dengan area penelitian.')
        mask |= layer
    return Terrain(z, x, y, cfg.resolution, 'DEM aktual (lihat metadata.json)', inside, mask)


def endpoint(graph, latlon, name):
    """Tidak melakukan snapping diam-diam ke node jauh atau ke sisi lain kawah."""
    t = graph.terrain
    i = t.cell(latlon)
    r, c = divmod(i, len(t.x))
    lon, lat = TO_LL.transform(t.x[c], t.y[r])
    xx, yy = TO_UTM.transform(latlon[1], latlon[0])
    shift = math.hypot(t.x[c]-xx, t.y[r]-yy)
    print(f'{name}: input={latlon}, grid=({lat:.6f}, {lon:.6f}), '
          f'offset={shift:.1f} m, elevasi={t.z[r,c]:.1f} m, slope={graph.slope[r,c]:.1f}°')
    return i

