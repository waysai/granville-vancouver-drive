"""Rough offline pictures of geo_extras.json from its own cameras (no GPU): walls with window grids, roofs, relief and trees around the new parts.
  uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/variety/extras_look.py [word in the name] [first] [count] [zoom] [out.jpg]"""
import json, math, sys, time
import numpy as np
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
from geo_extras import HERE, DT, ROOT, Extras, load, read
W, H = 800, 450; t0 = time.time(); arg = sys.argv[1:] + [''] * 9; word, first, count, zoom, out = arg[0], int(arg[1] or 0), int(arg[2] or 12), float(arg[3] or 1), arg[4] or 'extras_look.jpg'
E = load(HERE / 'geo_extras.json'); P = [p for p in E['places'] if p['name'].startswith(word)][first:first+count]; atlas = np.array(Image.open(HERE.parent / 'Textures/T_Mural47.png')).astype('f4')/255; B = load(HERE / 'buildings47.json')['buildings']; blank = {tuple(x) for x in E['blank']}
eyes = np.array([[float(x) for x in p['camera'].split()[:2]] for p in P]); R = 26000
class Soup: V, C, K, U, X = [], [], [], [], []
def add(v, col, kind, uv, extra):
    """Triangles (n,3,3) in cm near any camera."""
    c = v.mean(1)[:, :2]; ok = (np.abs(c[:, None] - eyes[None]).max(2).min(1) < R); Soup.V.append(v[ok].astype('f4')); Soup.C.append(np.broadcast_to(col, (len(v), 3))[ok].astype('f4')); Soup.K.append(np.full(ok.sum(), kind)); Soup.U.append(uv[ok].astype('f4')); Soup.X.append(np.broadcast_to(extra, (len(v), 8))[ok].astype('f4'))
def take(meshes, kind, keep=lambda k: True, col=None):
    for k, m in meshes.items():
        if not keep(k) or not m.get('v'): continue
        v = np.array(m['v'], 'f4'); t = np.array(m['t']); f = t[:, 0]; uv = np.array(m['uv'], 'f4')[t]; c = np.array(m['col'], 'f4')[f, :3] if 'col' in m else np.array(col or (.5, .5, .5)); x = np.zeros((len(t), 8), 'f4')
        if kind == 1: u = [np.array(m[f'uv{i}'], 'f4')[f] for i in (1, 2, 3, 4)]; x = np.concatenate(u, 1)
        if kind == 0 and 'uv2' in m: x[:, 0] = np.array(m['uv2'], 'f4')[f, 0]
        add(v[t], c, kind, uv, x)
skin = load(HERE / 'geo_skin.json')['meshes']; take(skin, 1)
unique = set(read('geo_unique.json').get('replace', []))
for n in ('geo_depth.json', 'geo_roofs.json'): m = read(n).get('meshes', {}); take(m, 1, lambda k: k.startswith('Bld')); take(m, 0, lambda k: not k.startswith('Bld'))
take(load(HERE.parent / 'geo45.json')['meshes'], 3, lambda k: k.startswith(('Leaf', 'Frond', 'WestLeaf', 'WestTrunk')), (.25, .36, .17))
D = load(DT / 'district.json')['meshes']; take({'Road': D['Road'] | {'uv': [[0, 0]]*len(D['Road']['v'])}, 'Pavement': D['Pavement'] | {'uv': [[0, 0]]*len(D['Pavement']['v'])}}, 0, col=(.30, .30, .31))
take(E['meshes'], 0, lambda k: k.startswith('UTrim')); take(E['meshes'], 2, lambda k: k.startswith('Mural')); V, C, K, U, X = (np.concatenate(getattr(Soup, k)) for k in 'VCKUX'); print(f'{time.time()-t0:.1f}s triangles', len(V))
core = [];
for b in load(ROOT / 'Tools/Yaletown/buildings.json')['buildings']:
    if not b['height_m']: continue
    r = np.array(b['rings'][0])*100
    for p, q in zip(r, r[1:]): a, c = b['base_z_m']*100-300, (b['base_z_m']+b['height_m'])*100; core += [[[*p, a], [*p, c], [*q, c]], [[*p, a], [*q, c], [*q, a]]]
add(np.array(core), np.array((.55, .45, .40)), 0, np.zeros((len(core), 3, 2)), np.zeros(8)); V, C, K, U, X = (np.concatenate(getattr(Soup, k)) for k in 'VCKUX')
print('look: blank walls', len(blank))
WIN = np.array([Extras.WINDOW[i] for i in range(12)]); sun = np.array([.45, -.55, .7]); sun /= np.linalg.norm(sun)
low = {}                                                        # which wall a skin quad is: found by the building and the middle of its wall
ring = {b: np.array(load(DT / 'shells.json')[b]['outline'])*100 for b, _ in {(b, 0) for b, _ in blank}}


def shot(p, fov=78/zoom):
    ex, ey, ez, yaw = (float(q) for q in p['camera'].split()); a = math.radians(yaw); tgt = np.array(p['centre_cm'], float); eye = np.array([ex, ey, ez]); pitch = math.atan2(tgt[2]-ez, math.dist(tgt[:2], eye[:2])) * (.55 if zoom == 1 else 1); f = np.array([math.cos(a)*math.cos(pitch), math.sin(a)*math.cos(pitch), math.sin(pitch)]); r = np.array([-math.sin(a), math.cos(a), 0]); up = np.array([-math.cos(a)*math.sin(pitch), -math.sin(a)*math.sin(pitch), math.cos(pitch)]); F = W/2/math.tan(math.radians(fov/2))
    near = np.abs(V.mean(1)[:, :2]-eye[:2]).max(1) < R; v = V[near]-eye; c, k, u, x = C[near], K[near], U[near], X[near]; cam = np.stack([v@r, v@up, v@f], 2); n = np.cross(v[:, 2]-v[:, 0], v[:, 1]-v[:, 0]); L = np.linalg.norm(n, axis=1); n = n/np.maximum(L, 1e-6)[:, None]
    front = (n*v[:, 0]).sum(1) < 0; ok = (cam[..., 2].max(1) > 20) & (front | (k == 3)); cam, c, k, u, x, n = cam[ok], c[ok], k[ok], u[ok], x[ok], n[ok]; light = .45 + .6*np.clip(n@sun, 0, 1) + .08*n[:, 2]; T = []
    img = np.zeros((H, W, 3), 'f4'); g = np.linspace(0, 1, H)[:, None]; img[:] = np.array([.52, .66, .80])*(1-g[..., None]) + np.array([.82, .86, .88])*g[..., None]; zb = np.full((H, W), 0., 'f4')
    for i in range(len(cam)):                                   # clip against the near plane, then fill
        q = [np.r_[cam[i, j], u[i, j]] for j in range(3)]; o = []
        for j in range(3):
            p0, p1 = q[j-1], q[j]
            if (p0[2] > 20) != (p1[2] > 20): s = (20-p0[2])/(p1[2]-p0[2]); o.append(p0+(p1-p0)*s)
            if p1[2] > 20: o.append(p1)
        for j in range(1, len(o)-1):
            t = np.array([o[0], o[j], o[j+1]]); iz = 1/t[:, 2]; sx = W/2 + F*t[:, 0]*iz; sy = H/2 - F*t[:, 1]*iz; x0, x1, y0, y1 = max(0, int(sx.min())), min(W-1, int(sx.max())+1), max(0, int(sy.min())), min(H-1, int(sy.max())+1)
            if x1 < x0 or y1 < y0: continue
            den = (sy[1]-sy[2])*(sx[0]-sx[2]) + (sx[2]-sx[1])*(sy[0]-sy[2])
            if abs(den) < 1e-6: continue
            Y, XX = np.mgrid[y0:y1+1, x0:x1+1]; a0 = ((sy[1]-sy[2])*(XX-sx[2]) + (sx[2]-sx[1])*(Y-sy[2]))/den; a1 = ((sy[2]-sy[0])*(XX-sx[2]) + (sx[0]-sx[2])*(Y-sy[2]))/den; a2 = 1-a0-a1; m = (a0 >= -1e-4) & (a1 >= -1e-4) & (a2 >= -1e-4)
            if not m.any(): continue
            z = a0*iz[0]+a1*iz[1]+a2*iz[2]; m &= z > zb[y0:y1+1, x0:x1+1]*(1.00001)
            if not m.any(): continue
            col = np.broadcast_to(c[i]*light[i], (int(m.sum()), 3)).copy()
            if k[i] in (1, 2): w = np.stack([a0[m]*iz[0], a1[m]*iz[1], a2[m]*iz[2]], 1)/z[m][:, None]; uv = w@t[:, 3:]
            if k[i] == 2:
                tx = atlas[np.clip((uv[:, 1]*4096).astype(int), 0, 4095), np.clip((uv[:, 0]*4096).astype(int), 0, 4095)]; al = tx[:, 3:]; m2 = np.zeros_like(m); m2[m] = al[:, 0] > .3; col = tx[:, :3]*(light[i]*.95); col = col[al[:, 0] > .3]; m = m2
            elif k[i] == 1 and x[i, 1] >= 0 or k[i] == 1 and x[i, 1] < -1.5:
                win = int(x[i, 1]) if x[i, 1] >= 0 else int(-x[i, 1]-2); fh, bw, gh, b, hh = x[i, 2], x[i, 3], x[i, 6], int(x[i, 7]), x[i, 5]; o4 = WIN[win]; mid = V[near][ok][i].mean(0)[:2] if 0 else None
                y = uv[:, 1]; gf = y < gh; py = np.where(gf, y/gh, ((y-gh) % fh)/fh); px = (uv[:, 0] % bw)/bw; hit = (px > o4[0]) & (px < o4[1]) & (py > o4[2]) & (py < o4[3]) & (y > 0) & (y < hh-.3)
                if (b, wall_of(b, V[near][ok][i])) in blank: hit &= False
                col[hit] = (.16, .20, .24)
            zb[y0:y1+1, x0:x1+1][m] = z[m]; img[y0:y1+1, x0:x1+1][m] = col + (x[i, 0]*c[i]*.35 if k[i] == 0 else 0)
    return (np.clip(img, 0, 1)**.9*255).astype('u1')
memo = {}
def wall_of(b, tri):
    if b not in ring: return -1
    r = ring[b]; m = tri[:, :2]; best = None
    for i in range(len(r)-1):
        e = r[i+1]-r[i]; l = np.hypot(*e)
        if l < 1: continue
        d = np.abs((m-r[i])@np.array([e[1], -e[0]])/l).max()
        along = (m.mean(0)-r[i])@e/l
        if d < 4 and 0 < along < l: return i
    return -1


pics = []
for p in P:
    im = Image.fromarray(shot(p)); d = ImageDraw.Draw(im); d.rectangle([0, 0, W, 15], fill=(0, 0, 0)); d.text((4, 2), f"{p['name']}  b={p['b']}  {p['street']}  {p['distance_m']} m", fill=(255, 255, 255)); pics.append(im)
n = 3 if len(pics) > 4 else 2; sheet = Image.new('RGB', (n*W, math.ceil(len(pics)/n)*H))
for i, im in enumerate(pics): sheet.paste(im, (i % n*W, i//n*H))
sheet.save(ROOT / 'Saved/Gfx/variety' / out, quality=88); print(f'{time.time()-t0:.1f}s', len(pics), 'pictures')
