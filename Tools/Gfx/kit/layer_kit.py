"""Kit test maps: Generated49 plus one test street made from the Vancouver Building Kit, on the empty lot by the vyale view. Nothing in Generated49 is written to.
Run import_kit.py first (both sets for street 2), then Editor.ps1 -Script <full path>/layer_kit.py with GFX_REBUILD=1.
KIT_STREET unset: street1.py into /Game/Yaletown/Generated50Kit. KIT_STREET=2: street2.py into /Game/Yaletown/Generated51Kit."""
import os, sys, json, glob, math, unreal as u
R = u.Paths.convert_relative_path_to_full(u.Paths.project_dir()); sys.path.insert(0, R + 'Tools/Gfx/variety'); import kit as K
from unreal import MaterialProperty as P
STREET = os.environ.get('KIT_STREET') or '1'; SRC, OLD = '/Game/Yaletown/BuildingKit', '/Game/Yaletown/Generated49'; world = K.start(OLD, {'1': '/Game/Yaletown/Generated50Kit', '2': '/Game/Yaletown/Generated51Kit'}[STREET]); S = u.MaterialSamplerType; M = u.MaterialEditingLibrary
want = {n: r['want'] for f in ('', '_bonus')[:int(STREET)] for n, r in json.load(open(f'{R}Saved/Gfx/kit_import{f}.json')).items()}; tint = {}
for f in glob.glob(R + 'Tools/PhotoAsset/Incoming/*_Source/VancouverBuildingKit/Source/*/reports/*_0[123].json'): d = json.load(open(f)); tint[d['name']] = {k: [.62, .30, .22] if v[0] > .55 and v[1] < .4 else v for k, v in d['tints'].items()}   # brick a little redder, to sit with the city's own
T = lambda s, k: u.load_asset(f'{SRC}/T_VBK_{s}_{k}')
def samp(m, t, kind): return K.node(m, u.MaterialExpressionTextureSample, texture=t, sampler_type={'BC': S.SAMPLERTYPE_COLOR, 'E': S.SAMPLERTYPE_COLOR, 'N': S.SAMPLERTYPE_NORMAL, 'ORM': S.SAMPLERTYPE_MASKS}[kind])
def master(s):
    m = K.material('M_VBK_' + s); c, n, o = (samp(m, T(s, k), k) for k in ('BC', 'N', 'ORM')); v = K.node(m, u.MaterialExpressionVectorParameter, parameter_name='Tint', default_value=u.LinearColor(1, 1, 1, 1)); w = K.param(m, 'Wetness', 0.)
    K.out(K.custom(m, 'return C * T * lerp(1, .8, W);', 3, C=(c[0], 'RGB'), T=(v[0], ''), W=w), P.MP_BASE_COLOR); K.out((n[0], 'RGB'), P.MP_NORMAL); K.out(K.custom(m, 'return clamp(R * lerp(1, .72, W), .08, 1);', 1, R=(o[0], 'G'), W=w), P.MP_ROUGHNESS); K.out((o[0], 'B'), P.MP_METALLIC); K.out((o[0], 'R'), P.MP_AMBIENT_OCCLUSION); K.save(m); return m
def glow(s, name):
    m = K.material(name); c, e = samp(m, T(s, 'BC'), 'BC'), samp(m, T(s, 'E'), 'E'); K.out(K.custom(m, 'return C * .45;', 3, C=(c[0], 'RGB')), P.MP_BASE_COLOR); K.out(K.const(m, .7), P.MP_ROUGHNESS)
    K.out(K.custom(m, 'return E * lerp(.22, 1.1, saturate(N));', 3, E=(e[0], 'RGB'), N=K.param(m, 'NightFactor')), P.MP_EMISSIVE_COLOR); K.save(m); return m
def office():   # the office tower repeats one room picture: each panel gets its own brightness, and half of them are mirrored
    m = K.material('M_VBK_GlowOffice'); at = K.node(m, u.MaterialExpressionObjectPositionWS); uv = K.node(m, u.MaterialExpressionTextureCoordinate); H = 'float h = frac(sin(dot(floor(O / 50), float3(12.99, 78.23, 37.72))) * 43758.5); '
    q = K.custom(m, H + 'return float2(frac(h * 7) > .5 ? .9375 - U.x : U.x, U.y);', 2, O=(at[0], ''), U=(uv[0], '')); c, e = samp(m, T('SignsRooms', 'BC'), 'BC'), samp(m, T('SignsRooms', 'E'), 'E')
    for x in (c, e): K.wire(q, x, 'UVs')
    K.out(K.custom(m, 'return C * .06;', 3, C=(c[0], 'RGB')), P.MP_BASE_COLOR); K.out(K.const(m, .7), P.MP_ROUGHNESS)
    K.out(K.custom(m, H + 'return E * lerp(.03 + .07 * h, h < .45 ? .02 : .25 + .6 * h, saturate(N));', 3, E=(e[0], 'RGB'), O=(at[0], ''), N=K.param(m, 'NightFactor')), P.MP_EMISSIVE_COLOR); K.save(m); return m
def glass():
    m = K.material('M_VBK_Glass', blend_mode=u.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING); K.out(K.node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(.02, .028, .03, 1)), P.MP_BASE_COLOR); K.out(K.const(m, .06), P.MP_ROUGHNESS); K.out(K.const(m, .9), P.MP_SPECULAR); K.out(K.const(m, .22), P.MP_OPACITY); K.save(m); return m
def leaves():
    m = K.material('M_VBK_Leaves', blend_mode=u.BlendMode.BLEND_MASKED, two_sided=True); c, n, o = (samp(m, T('SignsRooms', k), k) for k in ('BC', 'N', 'ORM')); K.out((c[0], 'RGB'), P.MP_BASE_COLOR); K.out((c[0], 'A'), P.MP_OPACITY_MASK); K.out((n[0], 'RGB'), P.MP_NORMAL); K.out(K.const(m, .75), P.MP_ROUGHNESS); K.save(m); return m
base = {s: master(s) for s in ('Masonry', 'PaintedWood', 'MetalConcrete')}; GLOW, GLASS = {'GlassInterior': glow('GlassInterior', 'M_VBK_Glow')}, glass(); inst = {}
if STREET == '2': GLOW['SignsRooms'] = glow('SignsRooms', 'M_VBK_GlowRooms'); LEAVES = leaves(); OFFICE = office()
def mat(s, c):
    k = (s, tuple(c))
    if k not in inst: i = K.tools.create_asset(f'MI_VBK_{len(inst):02d}', K.OUT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()); M.set_material_instance_parent(i, base[s]); M.set_material_instance_vector_parameter_value(i, 'Tint', u.LinearColor(*c, 1)); K.save(i); inst[k] = i
    return inst[k]
OX, OY, YAW = -35360., -23040., -46.; A = math.radians(YAW); F, L = (math.cos(A), math.sin(A)), (math.sin(A), -math.cos(A))   # u metres along the road, w metres away from it
def pos(x, w): return OX + 100 * (F[0] * x + L[0] * w), OY + 100 * (F[1] * x + L[1] * w)
def ground(x, w):
    X, Y = pos(x, w); h = u.SystemLibrary.line_trace_single(world, u.Vector(X, Y, 9000), u.Vector(X, Y, -3000), u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], u.DrawDebugTrace.NONE, True); return h.to_tuple()[4].z / 100 if h else None
G = {(x, w): ground(x, w) for x in range(14, 96, 4) for w in range(4, 48, 4)}; json.dump([[*k, v] for k, v in G.items()], open(R + 'Saved/Gfx/kit_ground.json', 'w')); assert sum(v is not None for v in G.values()) > 100, 'no ground found'
used = {}
def piece(short, x, w, z, yaw=0, paint=None):
    n = f'SM_VBK_{short}' + ('' if short[-3:] in ('_02', '_03') else '_01'); sm = u.load_asset(f'{SRC}/{n}'); X, Y = pos(x, w); a = K.actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(X, Y, z * 100), u.Rotator(yaw=YAW + yaw)); used[n] = used.get(n, 0) + 1; a.set_actor_label(f'Kit_{short}_{used[n]}'); c = a.static_mesh_component; c.set_static_mesh(sm)
    for i, q in enumerate(want[n]['slots'].split(';')): slot, s = q.split('='); c.set_material(i, GLASS if slot == 'Glass' else (OFFICE if short == 'Window_CurtainWallPanel' else GLOW[s]) if slot == 'Glow' else LEAVES if slot == 'Leaves' else mat(s, (paint or {}).get(slot) or tint[n][slot]))
    c.set_collision_profile_name('BlockAll' if want[n]['collision'] != 'none' else 'NoCollision'); c.set_editor_property('visible_in_ray_tracing', False)
WALL = u.load_asset(OLD + '/M_Street47')
def faces(name, polys):   # polys: (3 or 4 corners as (x, w, z), outward direction in the same axes, wall kind, colour)
    v, t, n, uv3, col = [], [], [], [], []
    for pts, out, wall, rgb in polys:
        f = [(*pos(x, w), z * 100) for x, w, z in pts]; d = (F[0] * out[0] + L[0] * out[1], F[1] * out[0] + L[1] * out[1], out[2]); e1, e2 = [[f[i][c] - f[0][c] for c in range(3)] for i in (1, 2)]; cr = (e2[1] * e1[2] - e2[2] * e1[1], e2[2] * e1[0] - e2[0] * e1[2], e2[0] * e1[1] - e2[1] * e1[0]); o, k = len(v), len(f); v += f; n += [d] * k; uv3 += [(wall, 0)] * k; col += [rgb] * k
        for a in range(1, k - 1): t.append([o, o + a, o + a + 1] if sum(p * q for p, q in zip(cr, d)) > 0 else [o, o + a + 1, o + a])
    k = len(v); K.place('Kit_Box_' + name, K.mesh('KitBox_' + name, dict(v=v, t=t, n=n, uv=[(0, 0)] * k, uv1=[(.85, 0)] * k, uv2=[(0, 0)] * k, uv3=uv3, col=[tuple(c) for c in col]), True), WALL, shadow=True, field=True, collide=True)
def block(name, x0, x1, w0, w1, z0, z1, wall, rgb):
    lim = ((x0, x1), (w0, w1), (z0, z1)); P6 = []
    for ax in range(3):
        for s in (0, 1):
            c = []
            for q in ((0, 0), (1, 0), (1, 1), (0, 1)): p = list(q); p.insert(ax, s); c.append(tuple(lim[i][p[i]] for i in range(3)))
            P6.append((c, tuple((1 if s else -1) if i == ax else 0 for i in range(3)), 7 if ax == 2 else wall, rgb))
    faces(name, P6)
def level(x0, x1, w0, w1): g = [v for (x, w), v in G.items() if v is not None and x0 - 3 <= x <= x1 + 3 and w0 - 3 <= w <= w1 + 3 and v < 60]; return max(v for (x, w), v in G.items() if v is not None and x0 - 2 <= x <= x1 + 2 and w0 - 3 <= w <= w0 + 1), min(g)
W = 15.; BR, STONE = (.60, .34, .27), (.74, .70, .61); note = {}
exec(compile(open(f'{R}Tools/Gfx/kit/street{STREET}.py', encoding='utf-8').read(), f'street{STREET}.py', 'exec'))
# The test build starts in the right-hand lane of Granville Street, just before the kit buildings
ps = [x for x in K.actors.get_all_level_actors() if isinstance(x, u.PlayerStart)]; assert len(ps) == 1, len(ps); X, Y = pos(-6, -3.4); ps[0].set_actor_location_and_rotation(u.Vector(X, Y, ground(-6, -3.4) * 100 + 50), u.Rotator(yaw=YAW), False, False)
miss = [n for n in want if n not in used]; u.log(f'KIT levels {note} missing {miss}'); K.finish(world, f'layer_kit pieces={sum(used.values())} kinds={len(used)} of {len(want)}')
