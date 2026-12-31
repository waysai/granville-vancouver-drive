"""Real land and water from the height survey against the game's ground, on a 2 m grid in metres (Unreal x, y).
uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow --with rasterio --with pyproj python Tools/Gfx/duet/landmap.py
Writes Saved/Gfx/duet/_landmap.npz: H survey height, G game ground, W water sheets, with x0, y0, step. place_water.py's cache must exist."""
import json, math; from pathlib import Path
import numpy as np, rasterio; from affine import Affine; from pyproj import Transformer; from rasterio.features import rasterize; from scipy.ndimage import map_coordinates; import shapely as sh; from PIL import Image
R = Path(__file__).resolve().parents[3]; rd = lambda p: json.loads((R / p).read_text(encoding='utf8')); O = R / 'Saved/Gfx/duet'
lon, lat = rd('Tools/Yaletown/network.json')['nodes']['MD']['lonlat']; datum = rd('Tools/Yaletown/profiles.json')['datum_m']; q = 1 - .00669437999014 * math.sin(math.radians(lat)) ** 2
east = math.pi / 180 * 6378137 * math.cos(math.radians(lat)) / math.sqrt(q); south = math.pi / 180 * 6378137 * (1 - .00669437999014) / q ** 1.5
X0, Y0, X1, Y1, STEP = -2400, -2700, 2100, 1100, 2; nx, ny = (X1 - X0) // STEP, (Y1 - Y0) // STEP
x, y = np.meshgrid(X0 + (np.arange(nx) + .5) * STEP, Y0 + (np.arange(ny) + .5) * STEP)
with rasterio.open(R / 'Tools/Downtown/Source/dtm.tif') as s:
    u, v = ~s.transform * Transformer.from_crs(4326, s.crs, always_xy=True).transform(lon + x / east, lat - y / south); d = s.read(1); H = map_coordinates(d, [v - .5, u - .5], order=0, mode='constant', cval=-32767); H = np.where(H < -1000, np.nan, H - datum)
Z = np.load(O / '_water_cache.npz'); A = Affine(STEP, 0, X0, 0, STEP, Y0)
def ras(t): p = sh.polygons(t[:, :, :2].astype(float)); p = p[sh.area(p) > 1e-4]; return rasterize(((g, 1) for g in p), (ny, nx), transform=A, all_touched=False, dtype='u1').astype(bool)
G = ras(Z['T']); W = np.any([ras(Z['w_' + k]) for k in ('fc', 'ch', 'eb')], 0)
np.savez_compressed(O / '_landmap.npz', H=H.astype('f4'), G=G, W=W, x0=X0, y0=Y0, step=STEP)
if __name__ == '__main__':
    h = np.nan_to_num(H, nan=-99); print('survey missing', round(float(np.isnan(H).mean()), 3), 'lowest heights', np.unique(h[h > -50].round(1), return_counts=True)[0][:12]); c, n = np.histogram(h[h > -50], np.arange(-12, 6, .5)); print(list(zip(n.round(1), c)))
    im = np.zeros((ny, nx, 3), 'u1'); im[...] = 40, 60, 110; land = h > -7; im[land] = 200, 90, 60; im[G] = 120, 120, 120; im[G & ~land] = 230, 210, 60; im[land & W] = 255, 60, 200; im[h < -50] = im[h < -50] // 2
    Image.fromarray(im).save(O / 'landmap.png')
