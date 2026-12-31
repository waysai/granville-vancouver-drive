"""Offline pictures of the twelve buildings, run by geo_unique.py --render [names]. Simple sun, shadow map and windows drawn from the uv grid. Not the game's look.
Writes Saved/Gfx/variety/unique_<name>.jpg: left from the road camera, right a second direction, seen from higher up."""
from PIL import Image, ImageDraw
OUTDIR = ROOT / 'Saved/Gfx/variety'; OUTDIR.mkdir(parents=True, exist_ok=True)
WIN = {0: (.14, .86, .20, .86), 1: (.27, .73, .20, .86), 2: (.09, .91, .18, .86), 3: (.24, .76, .30, .82), 4: (0, 1, .33, .80), 5: (.10, .90, .26, .82), 6: (.10, .90, .03, .84), 7: (.09, .91, .13, .87), 8: (0, 1, .25, 1), 9: (.33, .67, .05, .95), 10: (.27, .73, .28, .80)}; PANE = {0: (2, 2), 1: (1, 2), 2: (4, 4), 3: (2, 1), 4: (3, 1), 5: (3, 1), 6: (2, 1), 7: (1, 1), 8: (2, 1), 9: (1, 1), 10: (2, 3)}


def raster(S, tri_, W, H):
    """S: screen x, y and depth value (bigger = nearer) per vertex. Returns triangle index and barycentrics."""
    Z = np.full((H, W), -1e18); I = np.full((H, W), -1); BU = np.zeros((H, W)); BV = np.zeros((H, W)); P = S[tri_]
    for i in np.flatnonzero((P[:, :, 0].max(1) > 0) & (P[:, :, 0].min(1) < W) & (P[:, :, 1].max(1) > 0) & (P[:, :, 1].min(1) < H)):
        a, b, c = P[i]; x0, x1 = max(0, int(min(a[0], b[0], c[0]))), min(W, int(max(a[0], b[0], c[0])) + 2); y0, y1 = max(0, int(min(a[1], b[1], c[1]))), min(H, int(max(a[1], b[1], c[1])) + 2); det = (b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])
        if abs(det) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); u = ((X-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(Y-a[1])) / det; v = ((b[0]-a[0])*(Y-a[1]) - (X-a[0])*(b[1]-a[1])) / det; z = a[2] + u*(b[2]-a[2]) + v*(c[2]-a[2]); m = (u >= -1e-6) & (v >= -1e-6) & (u+v <= 1+1e-6) & (z > Z[y0:y1, x0:x1])
        Z[y0:y1, x0:x1][m] = z[m]; I[y0:y1, x0:x1][m] = i; BU[y0:y1, x0:x1][m] = u[m]; BV[y0:y1, x0:x1][m] = v[m]
    return Z, I, BU, BV


def picture(bs, cam, look, fov, W=820, H=760, sun=None):
    V, N, UV, C, X, T_, isb = [], [], [], [], [], [], []; o = 0
    for (ro, b), (w, n, uv, t, L) in WORLD.items():
        if b not in bs: continue
        k = len(w); V.append(w); N.append(n); UV.append(uv); C.append(L['col'][:, :3]); x = np.zeros((k, 9)); x[:, 8] = L['uv1'][:, 0] if ro != 'UBld' else 0
        if ro == 'UBld': x[:, 0] = L['uv1'][:, 1]; x[:, 1:3] = L['uv2']; x[:, 3] = L['uv3'][:, 1]; x[:, 4] = L['uv4'][:, 0]; x[:, 5] = b; x[:, 7] = L['uv1'][:, 0]
        else: x[:, 0] = -9; x[:, 6] = L['uv2'][:, 0]
        X.append(x); T_.append(t + o); o += k
    here = np.mean([POLY[b].centroid.coords[0] for b in bs], 0)
    for j in range(len(POLY)):                                                 # grey neighbours, the ground and the streets
        if j in bs or np.hypot(*(np.array(POLY[j].centroid.coords[0])-here)) > 170 or POLY[j].geom_type != 'Polygon': continue
        r = np.asarray(POLY[j].exterior.coords)[:-1]; g = BB[j]['ground'] - 4; z = SH[j]['roof']
        if sh.Point(cam[:2]).within(POLY[j]) and cam[2] < z: continue
        for a, b_ in zip(r, np.roll(r, -1, 0)): d_ = b_ - a; n = np.array([d_[1], -d_[0], 0]) / max(np.hypot(*d_), 1e-6); V.append(np.array([[*a, g], [*a, z], [*b_, z], [*b_, g]])); N.append(np.tile(n, (4, 1))); UV.append(np.zeros((4, 2))); C.append(np.full((4, 3), .60)); x = np.zeros((4, 9)); x[:, 0] = -9; X.append(x); T_.append(np.array([[0, 1, 2], [0, 2, 3]]) + o); o += 4
        for t in sh.get_parts(sh.constrained_delaunay_triangles(POLY[j])): q = np.asarray(t.exterior.coords)[:3]; V.append(np.c_[q, np.full(3, z)]); N.append(np.tile([0, 0, 1.], (3, 1))); UV.append(np.zeros((3, 2))); C.append(np.full((3, 3), .5)); x = np.zeros((3, 9)); x[:, 0] = -9; X.append(x); T_.append(np.array([[0, 1, 2]]) + o); o += 3
    rv = np.asarray(ext['Road']['v'], float) / 100; rt_ = np.asarray(ext['Road']['t']); near = np.hypot(*(rv[rt_].mean(1)[:, :2] - here).T) < 190; q = rv[rt_[near]].reshape(-1, 3) - [0, 0, .02]; V.append(q); N.append(np.tile([0, 0, 1.], (len(q), 1))); UV.append(np.zeros((len(q), 2))); C.append(np.full((len(q), 3), .36)); x = np.zeros((len(q), 9)); x[:, 0] = -9; X.append(x); T_.append(np.arange(len(q)).reshape(-1, 3) + o)
    V, N, UV, C, X, T_ = np.vstack(V), np.vstack(N), np.vstack(UV), np.vstack(C), np.vstack(X), np.vstack(T_); sun = unit(sun)
    fw = unit(look - cam); rt = unit(np.cross([0, 0, 1.], fw)); up = np.cross(fw, rt); F_ = W / 2 / math.tan(math.radians(fov/2)); R = V - cam; z = R @ fw       # x to the right as in Unreal (left-handed)
    ok = (z[T_] > .4).all(1); T_ = T_[ok]; zz = np.maximum(z, .01); Sx = np.c_[W/2 + (R @ rt)/zz*F_, H/2 - (R @ up)/zz*F_, 1/zz]; Z, I, U, Vv = raster(Sx, T_, W, H); hit = I >= 0; t = T_[I[hit]]; w = np.stack([1-U[hit]-Vv[hit], U[hit], Vv[hit]], 1) / zz[t]; w /= w.sum(1, keepdims=True); mix = lambda A: (A[t] * w[..., None]).sum(1)
    P, n, uv, c, x = mix(V), mix(N), mix(UV), mix(C), X[t[:, 0]].copy(); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; view = cam - P; view /= np.linalg.norm(view, axis=1)[:, None]
    # windows from the uv grid
    base = c.copy(); emi = np.zeros(len(c)); gloss = np.zeros(len(c)); depthd = 1 / Z[hit]; ws = x[:, 0]; ws = np.where((ws < -1.5) & (ws > -8), np.where(depthd > 260, -ws-2, -1), ws); isw = (ws > -.5) & (abs(n[:, 2]) < .7)
    if isw.any():
        wi = ws[isw].astype(int); fh, bw, Hh, gh = np.maximum(x[isw, 1], 2.2), np.maximum(x[isw, 2], .5), x[isw, 3], np.maximum(x[isw, 4], 2.4); m = uv[isw]; gf = m[:, 1] < gh; cy = np.where(gf, gh, fh); y = np.where(gf, m[:, 1], m[:, 1]-gh); ix, iy = np.floor(m[:, 0]/bw), np.floor(y/cy); px, py = m[:, 0]/bw - ix, y/cy - iy; r = np.array([WIN[i] for i in wi]); pn = np.array([PANE[i] for i in wi]); whole = gf | ((iy+1)*fh+gh < Hh-.1); s0, s1 = (px-r[:, 0])/(r[:, 1]-r[:, 0]), (py-r[:, 2])/(r[:, 3]-r[:, 2]); top = np.where(wi == 0, 1 - .3*(2*np.abs(s0-.5))**2*1.0, 1)
        op = (s0 > 0) & (s0 < 1) & (s1 > 0) & (s1 < top) & whole & (m[:, 1] > .05) & (m[:, 1] < Hh-.25); gl = np.array([ROWS.get(int(b), {}).get('glass', (.3, .4, .45)) for b in x[isw, 5]]); tr_ = np.array([ROWS.get(int(b), {}).get('trim', (.5, .5, .5)) for b in x[isw, 5]]); wm, hm = (r[:, 1]-r[:, 0])*bw/pn[:, 0], (r[:, 3]-r[:, 2])*cy/pn[:, 1]; fx, fy = (s0*pn[:, 0]) % 1, (s1*pn[:, 1]) % 1; bar = (np.minimum(fx, 1-fx)*wm < .045) | (np.minimum(fy, 1-fy)*hm < .045); rnd = np.modf(np.sin(ix*12.9+iy*78.2+x[isw, 5])*43758.5)[0] % 1; vv = view[isw]; nn = n[isw]; rf_ = 2*(vv*nn).sum(1)[:, None]*nn - vv; sky = np.clip(.45 + .55*rf_[:, 2:3], .15, 1)*np.array([.62, .74, .86]); g_ = gl*.55*(.7+.6*rnd[:, None]) + sky*np.where(wi[:, None] == 8, .30, .16); g_ = np.where(bar[:, None] & (depthd[isw] < 150)[:, None], tr_*.8, g_); bb = base[isw]; bb[op] = g_[op]; base[isw] = bb; G_ = gloss[isw]; G_[op] = 1; gloss[isw] = G_
    # shadow map
    a1 = unit(np.cross(sun, [0, 0, 1.])); a2 = np.cross(a1, sun); ctr = np.r_[here, np.mean([BB[b]['ground'] for b in bs])]; SZ = 1100; span = max(70, 1.5*max(BB[b]['height'] for b in bs)) if len(bs) == 1 else 60; k = SZ / 2 / span; Q = (V - ctr); Sh = np.c_[SZ/2 + (Q @ a1)*k, SZ/2 - (Q @ a2)*k - 0, Q @ sun]; ZZ = raster(Sh, np.vstack(T_)[:], SZ, SZ)[0]; p = P + n*.12 - ctr; xi, yi = (SZ/2 + (p @ a1)*k).astype(int), (SZ/2 - (p @ a2)*k).astype(int); inn = (xi >= 0) & (yi >= 0) & (xi < SZ) & (yi < SZ); lit = np.ones(len(p)); lit[inn] = (p[inn] @ sun > ZZ[yi[inn], xi[inn]] - .35)
    dif = np.clip(n @ sun, 0, 1)*lit*(1-.6*gloss); amb = .42 + .16*n[:, 2] + .06*(n @ np.array([.6, -.5, 0])); col = base*(amb[:, None]*np.array([.86, .94, 1.08]) + dif[:, None]*np.array([1.0, .92, .78])*.82) + (c*x[:, 6:7])*.55; fog = np.clip((depthd-150)/900, 0, .5)[:, None]; col = col*(1-fog) + np.array([.70, .78, .86])*fog
    im = np.zeros((H, W, 3)); im[:] = np.linspace(0, 1, H)[:, None, None]*np.array([.18, .12, .06]) + np.array([.58, .70, .84]); im[hit] = col; return Image.fromarray((np.clip(im, 0, 1)**.92*255).astype('u1'))


ask = [a for a in sys.argv[sys.argv.index('--render')+1:]]
for key, d, name, idea in done:
    if ask and key not in ask: continue
    bs = [711, 708, 1953, 709, 710, 728, 1954] if key == 'houses' else [d.b]; ctr = np.r_[np.mean([POLY[b].centroid.coords[0] for b in bs], 0), d.g]; pics = []; size = max(np.sqrt(sum(POLY[b].area for b in bs))*1.25, d.h*1.15) if key != 'houses' else 62
    for n_, (p, yaw, pit) in enumerate(CAMS[key]):
        look = ctr + [0, 0, d.h*.52 if key != 'houses' else 4.5]; cam = p.copy()
        if n_: v = unit(p[:2] - ctr[:2]); cam = np.r_[ctr[:2] + v*size*1.35, d.g + d.h*.55 + size*.62]
        dist = np.linalg.norm(look-cam); fov = min(96, 2*math.degrees(math.atan(size*.60/dist))*1.10); v = unit(cam[:2]-ctr[:2]); side = np.array([-v[1], v[0]]); pics.append(picture(bs, cam, look, fov, sun=[*(v*.75+side*.75), .95]))
    im = Image.new('RGB', (sum(p.width for p in pics)+8, pics[0].height), 'white'); x = 0
    for p in pics: im.paste(p, (x, 0)); x += p.width+8
    ImageDraw.Draw(im).text((8, 6), f'{name}  b={bs}  {idea}', fill=(0, 0, 0)); im.save(OUTDIR / f'unique_{key}.jpg', quality=90); say('picture', key)
