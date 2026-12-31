"""Missing land and the new ground map.  Holes inside the city's ground (sea showed through) are closed with land from the height survey, and every open lot becomes clearly lawn, gravel or paving.
uv run --no-project --with numpy --with scipy --with "shapely>=2.1" --with pillow python Tools/Gfx/duet/ground61.py   (landmap.py first)
Writes Saved/Gfx/duet/ground.json (mesh in cm: fill, skirt), T_GroundKind61.png, T_Lawn61.png, T_Gravel61.png and ground61_map.png."""
import json, math, time; from pathlib import Path
import numpy as np, shapely as sh; from PIL import Image; from scipy.ndimage import distance_transform_edt as edt, label, binary_opening, gaussian_filter, map_coordinates; from scipy.spatial import Delaunay, cKDTree; from scipy.sparse import coo_matrix, diags; from scipy.sparse.linalg import spsolve
R = Path(__file__).resolve().parents[3]; O = R / 'Saved/Gfx/duet'; T0 = time.time(); say = lambda *a: print(f'{time.time() - T0:5.1f}s', *a, flush=True)
Z = np.load(O / '_landmap.npz'); X0, Y0, ST = int(Z['x0']), int(Z['y0']), int(Z['step']); G = Z['G']
H = Z['H'].astype(float); bad = np.isnan(H) | (H < -6.2); ix = edt(bad, return_distances=False, return_indices=True); H = gaussian_filter(np.where(bad, H[tuple(ix)], H), 2)      # sea and gaps take the nearest land height
surv = lambda p: map_coordinates(H, [(p[:, 1] - Y0) / ST - .5, (p[:, 0] - X0) / ST - .5], order=1, mode='nearest')
road = json.load(open(R / 'Tools/Downtown/district.json'))['meshes']['Road']; V = np.asarray(road['v'], float)[:, :3] / 100; T = np.asarray(road['t'])
E = np.sort(np.vstack([T[:, [i, (i + 1) % 3]] for i in range(3)]), 1)
_, rep = np.unique(V.round(2), axis=0, return_inverse=True); rep = rep.ravel(); first = np.full(rep.max() + 1, -1); first[rep[::-1]] = np.arange(len(V))[::-1]      # weld equal points
E = np.sort(first[rep[np.vstack([T[:, [i, (i + 1) % 3]] for i in range(3)])]], 1); e, c = np.unique(E, axis=0, return_counts=True); B = e[(c == 1) & (e[:, 0] != e[:, 1])]; say('open ground edges', len(B))
polys = [p for p in sh.get_parts(sh.polygonize(sh.linestrings(V[B][:, :, :2]))) if p.area > 12]; say('rings', len(polys))
shells = [sh.make_valid(sh.Polygon(s['outline'])) for s in json.load(open(R / 'Tools/Downtown/shells.json')) if len(s['outline']) > 3]; tree = sh.STRtree(shells)
at = lambda A, p: A[((p[:, 1] - Y0) // ST).astype(int).clip(0, G.shape[0] - 1), ((p[:, 0] - X0) // ST).astype(int).clip(0, G.shape[1] - 1)]
key = {tuple(p): i for i, p in zip(np.unique(B), V[np.unique(B)][:, :2])}; vs, ts, sk, done = [], [], [], []; base = 0
for p in polys:
    x0, y0, x1, y1 = p.bounds
    if y0 < -1950: continue                                    # Stanley Park has its own land
    g = np.c_[[a.ravel() for a in np.meshgrid(np.arange(x0, x1, 6) + 3, np.arange(y0, y1, 6) + 3)]].T; g = g[sh.contains_xy(p.buffer(-2.5), g)] if p.area > 60 else g[:0]
    t = np.vstack([g, [p.representative_point().coords[0]]])
    if at(G, t).mean() > .5: continue                          # already ground (sidewalk of the original streets)
    rings = [np.array(r.coords)[:-1] for r in (p.exterior, *p.interiors)]; b = np.vstack(rings); bz = np.array([V[key[tuple(q)], 2] for q in b]); P = np.vstack([b, g]); s = surv(P); gap = bz - s[:len(b)]; tie = np.abs(gap) < 1.5
    try: D = Delaunay(P).simplices
    except Exception: continue
    a, q, r = P[D[:, 0]], P[D[:, 1]], P[D[:, 2]]; area = (q[:, 0] - a[:, 0]) * (r[:, 1] - a[:, 1]) - (q[:, 1] - a[:, 1]) * (r[:, 0] - a[:, 0]); D = D[(np.abs(area) > 1e-3) & sh.contains_xy(p.buffer(.01), P[D].mean(1))]
    n, nb = len(P), len(b); ed = np.unique(np.sort(np.vstack([D[:, [i, (i + 1) % 3]] for i in range(3)]), 1), axis=0); w = 1 / np.linalg.norm(P[ed[:, 0]] - P[ed[:, 1]], axis=1).clip(.3) ** 2
    A = coo_matrix((np.r_[w, w], (np.r_[ed[:, 0], ed[:, 1]], np.r_[ed[:, 1], ed[:, 0]])), (n, n)).tocsr(); L = diags(np.asarray(A.sum(1)).ravel() + 1 / 100) - A; c0 = np.where(tie, gap, 0); z = s.copy(); z[:nb] += c0      # the seam meets the old ground, and the difference fades over about 10 m
    if n > nb: z[nb:] += np.atleast_1d(spsolve(L[nb:, nb:].tocsc(), -(L[nb:, :nb] @ c0)))
    o = np.cross(np.c_[q - a, np.zeros(len(a))], np.c_[r - a, np.zeros(len(a))])[:, 2] if 0 else None
    d = P[D]; cw = (d[:, 1, 0] - d[:, 0, 0]) * (d[:, 2, 1] - d[:, 0, 1]) - (d[:, 1, 1] - d[:, 0, 1]) * (d[:, 2, 0] - d[:, 0, 0]); D[cw > 0] = D[cw > 0][:, ::-1]      # same winding as the road mesh, checked below
    vs.append(np.c_[P, z]); ts.append(D + base); base += n; done.append(p); k = 0
    for ring in rings:
        m = len(ring)
        for i in range(m):
            i0, i1 = k + i, k + (i + 1) % m
            if not (tie[i0] and tie[i1]): sk.append([[*b[i0], bz[i0]], [*b[i1], bz[i1]], [*b[i1], z[i1]], [*b[i0], z[i0]]])
        k += m
t = V[T[:2000]]; cw = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2]; flip = (cw > 0).mean() > .5
F, FT = np.vstack(vs), np.vstack(ts); FT = FT[:, ::-1] if flip else FT; fz = F[FT]; fn = np.cross(fz[:, 1] - fz[:, 0], fz[:, 2] - fz[:, 0]); slope = np.degrees(np.arctan2(np.linalg.norm(fn[:, :2], axis=1), np.abs(fn[:, 2])))
say('land closed', len(done), 'holes', round(sum(p.area for p in done)), 'm2', len(FT), 'triangles; walls', len(sk), '; steepest 1%', round(float(np.percentile(slope, 99)), 1), 'deg; lowest', F[:, 2].min().round(1), 'road mesh winding', 'up' if flip else 'down', round(float((cw > 0).mean()), 3))
sk = np.array(sk).reshape(-1, 4, 3); SV = np.vstack([sk.reshape(-1, 3)] * 2); ST_ = np.arange(len(sk) * 4).reshape(-1, 4); n4 = len(sk) * 4; ST_ = np.vstack([ST_[:, [0, 1, 2]], ST_[:, [0, 2, 3]], ST_[:, [0, 2, 1]] + n4, ST_[:, [0, 3, 2]] + n4])      # both sides
json.dump(dict(fill=dict(v=(F * 100).round(1).tolist(), t=FT.tolist()), skirt=dict(v=(SV * 100).round(1).tolist(), t=ST_.tolist())), open(O / 'ground.json', 'w'), separators=(',', ':'))
# ---------------------------------------------------------------- the ground map, 0.83 m a pixel, same square as T_GroundMask45
mx, my, size, N = -1780., -2300., 3400., 4096; px = size / N; g = (np.arange(N) + .5) * px; X, Y = np.meshgrid(mx + g, my + g)
from PIL import ImageDraw
def paint(polys, buf=0):
    im = Image.new('1', (N, N)); d = ImageDraw.Draw(im); f = lambda r: [((x - mx) / px - .5, (y - my) / px - .5) for x, y in r.coords]
    for p in polys:
        for q in sh.get_parts(p.buffer(buf) if buf else p):
            if q.geom_type == 'Polygon' and q.area > 0: d.polygon(f(q.exterior), 1); [d.polygon(f(r), 0) for r in q.interiors]
    return np.array(im)
C = np.load(O / '_water_cache.npz'); tri = C['T'][C['kind'] <= 1][:, :, :2].astype(float); tp = sh.polygons(tri); land = paint(tp[sh.area(tp) > 1e-4]) | paint(done)
from scipy.ndimage import binary_closing; land = binary_closing(land, iterations=2); say('land painted')
built = paint(shells); lanes = [np.asarray(l['pts'], float)[:, :2] / 100 for l in json.load(open(R / 'Content/Yaletown/Data/downtown.json'))['lanes'] if len(l['pts']) > 1]; dens = np.vstack([sh.get_coordinates(sh.segmentize(sh.LineString(l), 1.)) for l in lanes])
im = np.ones((N, N), bool); i = ((dens - [mx, my]) / px).astype(int); ok = ((i >= 0) & (i < N)).all(1); im[i[ok, 1], i[ok, 0]] = False; dl = edt(im) * px; db = edt(~built) * px; ds = edt(np.pad(land, 1)) [1:-1, 1:-1] * px; say('distances')
open_ = land & (dl > 19) & (db > 3.) & (ds > 1.2); open_ = binary_opening(open_, iterations=4); lab, n = label(open_); area = np.bincount(lab.ravel(), minlength=n + 1) * px * px
pl = json.load(open(O / 'plants.json'))['pieces']; pp = np.array([r[:2] for k, v in pl.items() for r in v]) / 100; i = ((pp - [mx, my]) / px).astype(int); ok = ((i >= 0) & (i < N)).all(1); green = np.bincount(lab[i[ok, 1], i[ok, 0]], minlength=n + 1)
sea = edt(land) * px; k = np.unique(lab[(ds < 60) & open_]); shore = np.zeros(n + 1, bool); shore[k] = True
rng = np.random.default_rng(61); r = rng.random(n + 1); kind = np.where(area < 60, 0, np.where(shore | (green > area / 500) | (area > 9000), 1, np.where(r < .30, 1, np.where(r < .62, 2, 0)))); kind[0] = 0
c = lambda x, y: lab[int((y - my) / px), int((x - mx) / px)]
for x, y, q in ((711, -194, 0), (751, -566, 2)):
    y0, x0 = int((y - my) / px), int((x - mx) / px); w = lab[y0 - 40:y0 + 41, x0 - 40:x0 + 41]; w = w[w > 0]
    if len(w): kind[np.bincount(w).argmax()] = q
    else: say('no open lot at', x, y)      # BC Place stands on paving; the lot between Cambie and Beatty is gravel
bc = (np.abs(X - 741) < 175) & (np.abs(Y + 240) < 165)
def sdf(m): return gaussian_filter((edt(m) - edt(~m)) * px, 2.2)      # smoothed, or edges follow the pixels
K = kind[lab]; grass, grav = (K == 1) & ~bc, K == 2; enc = lambda d, w: ((np.clip(d / w, -1, 1) * .5 + .5) * 255).round().astype('u1')
Image.fromarray(np.dstack([enc(sdf(grass), 4), enc(sdf(grav), 4), (np.clip(ds / 8, 0, 1) * 255).round().astype('u1')])).save(O / 'T_GroundKind61.png')
pic = np.full((N, N, 3), (45, 80, 125), 'u1'); pic[land] = 150, 148, 142; pic[(dl < 6) & land] = 70, 70, 75; pic[grass] = 90, 150, 50; pic[grav] = 190, 160, 110; pic[built] = 60, 50, 50; f = paint(done) & ~built; pic[f] = (pic[f] * .6 + np.array([110, 0, 90])).clip(0, 255).astype('u1'); Image.fromarray(pic[1000:3700, 300:4096]).resize((1500, 1067)).save(O / 'ground61_map.png')
say('lots: lawn', int((kind == 1).sum()), round(area[kind == 1].sum()), 'm2, gravel', int((kind == 2).sum()), round(area[kind == 2].sum()), 'm2')
# ---------------------------------------------------------------- tileable pictures made here, nothing downloaded
M = 1024
def fr(scale, seed, asp=1.): f = np.fft.fft2(np.random.default_rng(seed).normal(size=(M, M))); fy, fx = np.meshgrid(np.fft.fftfreq(M) * M, np.fft.fftfreq(M) * M, indexing='ij'); q = np.hypot(fx * asp, fy / asp) / scale; a = np.fft.ifft2(f * np.exp(-(q - 1) ** 2 * 3)).real; return a / a.std()
blade = np.maximum(fr(150, 1, .35), fr(170, 2, 2.6)); blade = np.maximum(blade, fr(200, 7)); lo = fr(9, 3) * .5 + fr(28, 4) * .5; h = (blade - blade.mean()) / blade.std(); sh_ = np.clip(.62 + .24 * h, .12, 1.25); mix = np.clip(.5 + .28 * lo, 0, 1)[..., None]
lawn = (np.array([.23, .33, .09]) * (1 - mix) + np.array([.33, .40, .15]) * mix) * sh_[..., None]; dry = np.clip((fr(120, 5) - 1.9) * .8, 0, 1)[..., None]; lawn = lawn * (1 - dry) + np.array([.50, .46, .27]) * dry; Image.fromarray((lawn.clip(0, 1) * 255).astype('u1')).save(O / 'T_Lawn61.png')
rg = np.random.default_rng(9); pts = rg.random((9000, 2)) * M; col = rg.normal(.5, .13, 9000); warm = rg.normal(0, .035, 9000); gy, gx = np.mgrid[:M, :M]; ct = cKDTree(pts, boxsize=M); d, j = ct.query(np.c_[gx.ravel(), gy.ravel()] % M, k=2, workers=8); edge = np.clip((d[:, 1] - d[:, 0]) / 3.2, 0, 1); off = np.c_[gx.ravel(), gy.ravel()] - pts[j[:, 0]]; off = (off + M / 2) % M - M / 2; lit = 1 - (off @ np.array([.6, .8])) * .035
v = (col[j[:, 0]] * lit * (.35 + .65 * edge)).reshape(M, M); wm = warm[j[:, 0]].reshape(M, M); v *= 1 + .10 * fr(10, 11); grv = np.dstack([v * 1.06 + wm, v, v * .90 - wm]); Image.fromarray((grv.clip(0, 1) * 255).astype('u1')).save(O / 'T_Gravel61.png'); [Image.open(O / f'{n}.png').save(R / f'Tools/Gfx/Textures/{n}.png') for n in ('T_GroundKind61', 'T_Lawn61', 'T_Gravel61')]; np.savez_compressed(O / '_ground61.npz', V=np.vstack([V[np.unique(T)], F]).astype('f4'), grav=grav); say('done')
