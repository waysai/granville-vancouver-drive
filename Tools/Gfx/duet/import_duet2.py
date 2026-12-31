"""Second Duet delivery (jobs 7-11, 13, 14) -> /Game/Yaletown/Duet. Run import_duet.py first (once). DUET_PART = city (landmarks, ships, street, site, light mast) or cars (city vehicles, player cars), or a comma list.
Editor.ps1 -Script <full path>/import_duet2.py. Sheets and rules: DUET_ROUND2_PLAN.md. Data only is read from the downloaded folders."""
import csv, glob, json, os, sys, time, unreal as u
R = u.Paths.convert_relative_path_to_full(u.Paths.project_dir()); sys.path.insert(0, R + 'Tools/Gfx/variety'); import kit as K
J = R + 'Tools/PhotoAsset/Incoming/DuetJobs2/'; O = K.OUT = '/Game/Yaletown/Duet'; PART = (os.environ.get('DUET_PART') or 'city,cars').split(','); ONLY = os.environ.get('DUET_ONLY') or ''
T0 = time.time(); lib = u.EditorAssetLibrary; tools = u.AssetToolsHelpers.get_asset_tools(); P = u.MaterialProperty; S = u.MaterialSamplerType; SM = u.get_default_object(u.StaticMeshEditorSubsystem); AU, OK = u.GeometryScript_AssetUtils, u.GeometryScriptOutcomePins.SUCCESS; MATS = u.GeometryScript_Materials
say = lambda *a: u.log(f'DUET2 {time.time() - T0:.0f}s ' + ' '.join(map(str, a)))
JOBS = dict(city=('Job7_', 'Job10_', 'Job11_', 'Job13_', 'Job14_'), cars=('Job8_', 'Job9_')); want = [j for p in PART for j in JOBS[p]]
rows, seen, SETS = [], set(), {}
for d in sorted(glob.glob(J + '*/')):
    b = os.path.basename(d.rstrip('/\\'))
    if not b.startswith(tuple(want)): continue
    m = glob.glob(d + '**/manifest*.csv', recursive=True)[0]; base = os.path.dirname(m).replace('\\', '/') + '/'
    for r in csv.DictReader(open(m, encoding='utf-8-sig')):
        if r['name'] not in seen: seen.add(r['name']); rows.append((base, r))
    for f in glob.glob(d + '**/T_*_BC.png', recursive=True):
        s = os.path.basename(f)[:-7]; SETS.setdefault(s.replace('T_ST_', 'T_SI_') if b.startswith('Job14') else s, f[:-7])      # jobs 13 and 14 use the same names for different pictures
say('models', len(rows), 'texture sets', sorted(SETS))

def texture(path, name, k):
    t = u.AssetImportTask(); t.filename = path; t.destination_path = O; t.destination_name = name; t.automated = t.replace_existing = True; t.save = False; tools.import_asset_tasks([t]); x = u.load_asset(f'{O}/{name}'); assert x, name
    C = u.TextureCompressionSettings; x.set_editor_property('srgb', k in ('BC', 'E')); x.set_editor_property('compression_settings', C.TC_NORMALMAP if k == 'N' else C.TC_MASKS if k == 'ORM' else C.TC_BC7 if name.startswith('T_SI_GlassGlow_BC') or name.startswith('T_Hero_Exterior_BC') else C.TC_DEFAULT)
    if k == 'N': x.set_editor_property('flip_green_channel', False)
    lib.save_loaded_asset(x, False)
if not ONLY:
    for s, path in SETS.items():
        for k in ('BC', 'N', 'ORM', 'E'):
            if os.path.exists(f'{path}_{k}.png'): texture(f'{path}_{k}.png', f'{s}_{k}', k)
            else: assert k == 'E', path
    if 'cars' in PART and os.path.exists(R + 'Saved/Gfx/duet/T_Car_Plates_BC.png'): texture(R + 'Saved/Gfx/duet/T_Car_Plates_BC.png', 'T_Car_Plates_BC', 'BC')
    say('textures')

# ---- materials
ISM = dict(used_with_instanced_static_meshes=True)
def samp(m, s, k): x = u.load_asset(f'{O}/{s}_{k}'); assert x, (s, k); return K.node(m, u.MaterialExpressionTextureSample, texture=x, sampler_type=dict(BC=S.SAMPLERTYPE_COLOR, E=S.SAMPLERTYPE_COLOR, N=S.SAMPLERTYPE_NORMAL, ORM=S.SAMPLERTYPE_MASKS)[k])
def own(m, i, v): return K.node(m, u.MaterialExpressionPerInstanceCustomData, data_index=i, const_default_value=v)
def own3(m, i): return K.node(m, u.MaterialExpressionPerInstanceCustomData3Vector, data_index=i, const_default_value=u.LinearColor(1, 1, 1, 1))
def plain(name, s, at=None, wet=.8, fix='', ism=ISM, **props):
    m = K.material(name, **ism, **props); c, n, o = (samp(m, s, k) for k in ('BC', 'N', 'ORM')); w = K.param(m, 'Wetness'); v = own3(m, at) if at is not None else K.node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(1, 1, 1, 1))
    K.out(K.custom(m, f'{fix}return C * T * lerp(1, {wet}, W);', 3, C=(c[0], 'RGB'), T=v, W=w), P.MP_BASE_COLOR); K.out((n[0], 'RGB'), P.MP_NORMAL); K.out(K.custom(m, 'return clamp(R * lerp(1, .72, W), .06, 1);', 1, R=(o[0], 'G'), W=w), P.MP_ROUGHNESS); K.out((o[0], 'B'), P.MP_METALLIC); K.out((o[0], 'R'), P.MP_AMBIENT_OCCLUSION)
    return m, c, o, w, v
def lamp(name, s, code):
    """Lit parts. E = the emission picture, N = night, B = brake or flash, L = lights on."""
    m, *_ = plain(name, s); e = samp(m, s, 'E'); K.out(K.custom(m, code, 3, E=(e[0], 'RGB'), N=K.param(m, 'NightFactor'), B=own(m, 6, 0.), L=own(m, 7, 1.)), P.MP_EMISSIVE_COLOR); K.save(m); return m
def dark(name, s):
    m = K.material(name, **ISM); c, n = samp(m, s, 'BC'), samp(m, s, 'N'); K.out(K.custom(m, 'return min(C, .045);', 3, C=(c[0], 'RGB')), P.MP_BASE_COLOR); K.out((n[0], 'RGB'), P.MP_NORMAL); K.out(K.const(m, .09), P.MP_ROUGHNESS); K.out(K.const(m, .7), P.MP_SPECULAR); K.save(m); return m
def flat(name, c, rough, metal=0.):
    m = K.material(name, **ISM); K.out(K.node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(*c, 1)), P.MP_BASE_COLOR); K.out(K.const(m, rough), P.MP_ROUGHNESS); K.out(K.const(m, metal), P.MP_METALLIC); K.save(m); return m
FLOATS = [('SM_Landmark_', 'LM'), ('SM_Boat_', 'SH'), ('SM_Street_', 'ST'), ('SM_Site_', 'SI')]; CIVIC = ('Library', 'ArtGallery', 'HockeyArena', 'ChinatownGate', 'PublicMarket', 'BridgeGateTowers')
if ONLY != 'meshes':
    if 'city' in PART:
        for k in ('SH', 'CL', 'ST', 'SI'):
            K.save(plain(f'M_{k}_Body', f'T_{k}_Body', 0)[0]); K.save(plain(f'M_{k}_Trim', f'T_{k}_Trim')[0]); lamp(f'M_{k}_Glow', f'T_{k}_GlassGlow', f'return E * L * lerp({".25" if k == "ST" else ".08"}, {dict(SH=2.2, CL=1.8, ST=2.6, SI=2.4)[k]}, saturate(N));')
            if k != 'SI': dark(f'M_{k}_Glass', f'T_{k}_GlassGlow')
        m, c, *_ = plain('M_SI_Glass', 'T_SI_GlassGlow', two_sided=True, blend_mode=u.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.38); K.out((c[0], 'A'), P.MP_OPACITY_MASK); K.save(m)       # safety nets and chain-link
        K.save(plain('M_LM_Body', 'T_LM_Shell', 0)[0]); K.save(plain('M_LM_Trim', 'T_LM_Shell')[0]); dark('M_LM_Glass', 'T_LM_GlassLight'); lamp('M_LM_Glow', 'T_LM_GlassLight', 'return E * L * lerp(.08, 2.2, saturate(N));')
        flat('M_Sig_Pole', (.16, .17, .18), .45, .6); flat('M_Sig_Dark', (.012, .012, .013), .7); flat('M_Sig_Yellow', (.60, .36, .02), .5)
    if 'cars' in PART: exec(open(R + 'Tools/Gfx/duet/cars2_materials.py', encoding='utf-8').read())
    say('materials')
def mat(n, slot):
    if n.startswith('SM_Hero_'): k = hero_material(n, slot)
    elif n.startswith('SM_Car_Wheel'): k = 'M_CV_Wheel'
    elif n.startswith('SM_Car'): k = 'M_CV_' + slot
    else: p = next(v for a, v in FLOATS if n.startswith(a)); k = f'M_{"CL" if p == "LM" and any(c in n for c in CIVIC) else p}_{slot}'
    x = u.load_asset(f'{O}/{k}'); assert x, (n, k); return x
def hero_material(n, slot): return 'M_Hero_Wheel' if any(w in n for w in ('Wheel', 'Brake', 'Caliper')) and 'Steering' not in n else 'M_Hero_' + slot
def sizes(n):
    if 'Wheel_' in n and 'Hero' not in n: return [1., .055, .02]
    if n.startswith('SM_Hero'): return [1., .10, .03] if n.count('_') > 1 and any(w in n for w in ('Wheel', 'Brake', 'Caliper')) else [1., .22, .06]
    return [1., .30, .11] if n.startswith('SM_Car') else [1., .45, .13] if n.startswith('SM_Landmark') else [1., .30, .10]

# ---- meshes (as in import_duet.py)
def options(col):
    o = u.FbxImportUI(); o.import_mesh = True; o.import_materials = o.import_textures = o.import_as_skeletal = False; o.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH; o.automated_import_should_detect_type = False
    for k, v in dict(combine_meshes=True, auto_generate_collision=col, generate_lightmap_u_vs=False, build_nanite=False, normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS, convert_scene=True, convert_scene_unit=True).items(): o.static_mesh_import_data.set_editor_property(k, v)
    return o
def load(f, name, col=False):
    t = u.AssetImportTask(); t.filename = f; t.destination_path = O; t.destination_name = name; t.automated = t.replace_existing = True; t.save = False; t.options = options(col); tools.import_asset_tasks([t]); a = u.load_asset(f'{O}/{name}'); assert a, name; return a
names = lambda m: [str(x.material_slot_name) for x in m.static_materials]
def grab(sm, lod=0):
    dm = u.DynamicMesh(); q = u.GeometryScriptMeshReadLOD(); q.lod_type = u.GeometryScriptLODType.SOURCE_MODEL; q.lod_index = lod; _, res = AU.copy_mesh_from_static_mesh_v2(sm, dm, u.GeometryScriptCopyMeshFromAssetOptions(), q); assert res == OK, (sm.get_name(), lod); return dm
def put(dm, sm, lod, mats=None):
    w = u.GeometryScriptMeshWriteLOD(); w.lod_index = lod; o = u.GeometryScriptCopyMeshToAssetOptions(); o.enable_recompute_normals = o.enable_recompute_tangents = False; o.replace_materials = bool(mats)
    if mats: o.new_materials = [m for _, m in mats]; o.new_material_slot_names = [s for s, _ in mats]
    _, res = AU.copy_mesh_to_static_mesh(dm, sm, o, w); assert res == OK, (sm.get_name(), lod)
def remap(dm, ids):
    for i in ids: MATS.remap_material_i_ds(dm, i, 100 + ids[i])
    for j in set(ids.values()): MATS.remap_material_i_ds(dm, 100 + j, j)
rep = {}
def note(sm, r=None):
    b = sm.get_bounding_box(); rep[sm.get_name()] = dict(min=[round(v, 1) for v in b.min.to_tuple()], max=[round(v, 1) for v in b.max.to_tuple()], tris=[sm.get_num_triangles(i) for i in range(sm.get_num_lods())], slots=names(sm), mats=[x.material_interface.get_name() for x in sm.static_materials])
def mast():
    """Light mast: the pole stands at the pivot, traffic comes from -Y, the arm reaches over the road along +X. YaletownWorldManager::SpawnStreetLamps knows where the lenses are."""
    G = u.GeometryScript_Primitives; dm = u.DynamicMesh(); o = u.GeometryScriptPrimitiveOptions()
    def box(i, c, s): d = u.DynamicMesh(); G.append_box(d, o, u.Transform(u.Vector(c[0], c[1], c[2] - s[2] / 2)), *s); MATS.remap_material_i_ds(d, 0, i); u.GeometryScript_MeshEdits.append_mesh(dm, d, u.Transform())
    def tube(i, c, r, h, rot): d = u.DynamicMesh(); G.append_cylinder(d, o, u.Transform(u.Vector(*c), rot), r, h, 10, 0); MATS.remap_material_i_ds(d, 0, i); u.GeometryScript_MeshEdits.append_mesh(dm, d, u.Transform())
    tube(0, (0, 0, 0), 15, 40, u.Rotator()); tube(0, (0, 0, 0), 9, 625, u.Rotator()); tube(0, (0, 0, 606), 6, 470, u.Rotator(pitch=-90))
    for x, y, z in ((440, 0, 540), (0, -17, 330)):
        box(1, (x, y - 3, z), (34, 24, 116)); box(1, (x, y - 5, z), (56, 3, 138)); box(2, (x, y - 4, z), (62, 2, 144))
        for h in (-36, 0, 36): box(1, (x, y - 25, z + h + 17), (32, 20, 2))
    mats = [('Pole', u.load_asset(f'{O}/M_Sig_Pole')), ('Dark', u.load_asset(f'{O}/M_Sig_Dark')), ('Yellow', u.load_asset(f'{O}/M_Sig_Yellow'))]
    if lib.does_asset_exist(f'{O}/SM_Signal_Mast'): lib.delete_asset(f'{O}/SM_Signal_Mast')
    a = u.GeometryScriptCreateNewStaticMeshAssetOptions(); a.enable_collision = False; a.enable_nanite = False; a.enable_recompute_normals = False; sm, st = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, f'{O}/SM_Signal_Mast', a); assert sm, st
    put(dm, sm, 0, mats); [sm.set_material(j, m) for j, (_, m) in enumerate(mats)]; note(sm); lib.save_loaded_asset(sm, False)
if ONLY != 'materials':
    if 'city' in PART: mast()
    for i, (D, r) in enumerate(rows):
        n = r['name']; f = next(iter(glob.glob(f'{D}**/{n}.fbx', recursive=True))).replace('\\', '/'); sm = load(f, n, b'UBX_' in open(f, 'rb').read()); A = names(sm)
        for l in (1, 2):
            far = load(f.replace('.fbx', f'_LOD{l}.fbx'), f'{n}_LOD{l}'); dm = grab(far); F = names(far); assert set(F) <= set(A), (n, F, A); remap(dm, {j: A.index(x) for j, x in enumerate(F)}); put(dm, sm, l); lib.delete_asset(f'{O}/{n}_LOD{l}')
        for j, x in enumerate(A): sm.set_material(j, mat(n, x))
        SM.set_lod_screen_sizes(sm, sizes(n)); note(sm); lib.save_loaded_asset(sm, False)
        if i % 15 == 14: say(i + 1, 'of', len(rows))
    for D, r in rows:   # vehicles with their wheels joined on, for parking
        n = r['name']; col = next((k for k in r if k and k.startswith('wheel_positions (')), None)
        if not n.startswith('SM_Car_') or not col or not r[col]: continue
        src = u.load_asset(f'{O}/{n}'); spots = []
        for q in r[col].split('|'): a = q[q.index('(') + 1:q.index(';')].split(','); spots.append((q.split(':')[1].split('(')[0].strip().replace('.fbx', ''), *map(float, a), float(q.split('yaw')[1].strip(' )'))))
        new = n.replace('SM_Car_', 'SM_CarP_')
        if lib.does_asset_exist(f'{O}/{new}'): lib.delete_asset(f'{O}/{new}')
        sm = lib.duplicate_asset(f'{O}/{n}', f'{O}/{new}'); A = names(src); wheel = {w: u.load_asset(f'{O}/{w}') for w, *_ in spots}; W = names(next(iter(wheel.values()))); mats = [(x, mat(n, x)) for x in A] + [(f'Wheel{x}', mat('SM_Car_Wheel', x)) for x in W]
        for l in range(3):
            body = grab(src, l); got = {w: grab(m, l) for w, m in wheel.items()}
            for w in got: remap(got[w], {j: len(A) + W.index(x) for j, x in enumerate(names(wheel[w]))})
            for w, x, y, z, yaw in spots: u.GeometryScript_MeshEdits.append_mesh(body, got[w], u.Transform(u.Vector(100 * x, -100 * y, 100 * z), u.Rotator(yaw=-yaw), u.Vector(1, 1, 1)))
            put(body, sm, l, mats if l == 0 else None)
        for j, (_, x) in enumerate(mats): sm.set_material(j, x)
        SM.set_lod_screen_sizes(sm, sizes(n)); note(sm); lib.save_loaded_asset(sm, False)
f = R + f'Saved/Gfx/duet_import2_{"_".join(PART)}.json'; json.dump(rep, open(f, 'w'), indent=1)
u.log(f'FIRSTDRIVE_OK import_duet2 {len(rep)} in {time.time() - T0:.0f}s')
