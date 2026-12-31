"""Imports every Duet asset of jobs 1, 2, 4, 5 and 6 (cars, people, plants, transport, waterfront) into /Game/Yaletown/Duet, with three detail levels, collision boxes and materials.
Editor.ps1 -Script <full path>/import_duet.py, then check_duet.py. DUET_ONLY=materials rebuilds only the materials, DUET_ONLY=sizes only the distances where detail drops. The meshes keep their slots either way.
Eight numbers per copy: 0-2 main colour, 3-5 second colour, 6 brake, 7 lights (see CONTRACT.md)."""
import csv, glob, json, os, sys, time, unreal as u
R = u.Paths.convert_relative_path_to_full(u.Paths.project_dir()); sys.path.insert(0, R + 'Tools/Gfx/variety'); import kit as K
from unreal import MaterialProperty as P
K.OUT = O = '/Game/Yaletown/Duet'; J = R + 'Tools/PhotoAsset/Incoming/DuetJobs/'; ONLY = os.environ.get('DUET_ONLY', ''); T0 = time.time(); lib, tools = K.lib, K.tools
AU, OK = u.GeometryScript_AssetUtils, u.GeometryScriptOutcomePins.SUCCESS; MATS = u.GeometryScript_Materials; SM = u.get_default_object(u.StaticMeshEditorSubsystem); S = u.MaterialSamplerType
say = lambda *a: u.log(f'DUET {time.time() - T0:.0f}s ' + ' '.join(map(str, a)))
rows, seen = [], set()
for f in sorted(glob.glob(J + '**/manifest.csv', recursive=True)):
    if '_Source' in f: continue
    for r in csv.DictReader(open(f, encoding='utf-8-sig')):
        if r['name'] not in seen: seen.add(r['name']); rows.append((os.path.dirname(f) + '/', r))
assert len(rows) == 102, len(rows)

# ---- textures
SETS = {}
for f in sorted(glob.glob(J + '**/Textures/T_*_BC.png', recursive=True)):
    if '_Source' not in f: SETS.setdefault(os.path.basename(f)[:-7], f[:-7])
assert len(SETS) == 13 or len(SETS) == 14, sorted(SETS)
if not ONLY:
    for s, path in SETS.items():
        for k in ('BC', 'N', 'ORM', 'E'):
            if not os.path.exists(f'{path}_{k}.png'): assert k == 'E', path; continue
            t = u.AssetImportTask(); t.filename = f'{path}_{k}.png'; t.destination_path = O; t.destination_name = f'{s}_{k}'; t.automated = t.replace_existing = True; t.save = False; tools.import_asset_tasks([t]); x = u.load_asset(f'{O}/{s}_{k}'); assert x, s
            C = u.TextureCompressionSettings; x.set_editor_property('srgb', k in ('BC', 'E')); x.set_editor_property('compression_settings', C.TC_NORMALMAP if k == 'N' else C.TC_MASKS if k == 'ORM' else C.TC_DEFAULT)
            if k == 'N': x.set_editor_property('flip_green_channel', False)
            if s == 'T_PlantsLeaves' and k == 'BC': x.set_editor_property('do_scale_mips_for_alpha_coverage', True); x.set_editor_property('alpha_coverage_thresholds', u.Vector4(0, 0, 0, .4))
            lib.save_loaded_asset(x, False)
    say('texture sets', len(SETS))

# ---- materials
ISM = dict(used_with_instanced_static_meshes=True)
def samp(m, s, k): x = u.load_asset(f'{O}/{s}_{k}'); assert x, (s, k); return K.node(m, u.MaterialExpressionTextureSample, texture=x, sampler_type=dict(BC=S.SAMPLERTYPE_COLOR, E=S.SAMPLERTYPE_COLOR, N=S.SAMPLERTYPE_NORMAL, ORM=S.SAMPLERTYPE_MASKS)[k])
def own(m, i, v): return K.node(m, u.MaterialExpressionPerInstanceCustomData, data_index=i, const_default_value=v)
def own3(m, i): return K.node(m, u.MaterialExpressionPerInstanceCustomData3Vector, data_index=i, const_default_value=u.LinearColor(1, 1, 1, 1))
SKIN = 'C *= lerp(1, float3(.80, .60, .49), saturate(dot(C, .333) * 1.35)); '   # the light skin tones wash out to white in daylight
BLOSSOM = 'C *= lerp(1, float3(1.04, .80, .76), saturate((C.r - C.g) * 6) * step(.3, C.b)); '   # blue sky light turned the pink blossom purple
def plain(name, s, at=None, wet=.8, fix='', **props):
    m = K.material(name, **ISM, **props); c, n, o = (samp(m, s, k) for k in ('BC', 'N', 'ORM')); w = K.param(m, 'Wetness'); v = own3(m, at) if at is not None else K.node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(1, 1, 1, 1))
    K.out(K.custom(m, f'{fix}return C * T * lerp(1, {wet}, W);', 3, C=(c[0], 'RGB'), T=v, W=w), P.MP_BASE_COLOR); K.out((n[0], 'RGB'), P.MP_NORMAL); K.out(K.custom(m, 'return clamp(R * lerp(1, .72, W), .06, 1);', 1, R=(o[0], 'G'), W=w), P.MP_ROUGHNESS); K.out((o[0], 'B'), P.MP_METALLIC); K.out((o[0], 'R'), P.MP_AMBIENT_OCCLUSION)
    return m, c, o, w, v
def lamp(name, s, code):
    """Lit parts. E = the emission picture, N = night, B = brake, L = lights on."""
    m, *_ = plain(name, s); e = samp(m, s, 'E'); K.out(K.custom(m, code, 3, E=(e[0], 'RGB'), N=K.param(m, 'NightFactor'), B=own(m, 6, 0.), L=own(m, 7, 1.)), P.MP_EMISSIVE_COLOR); K.save(m); return m
def clear(name, s, a):
    m = K.material(name, blend_mode=u.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING, **ISM); c = samp(m, s, 'BC'); K.out(K.custom(m, 'return C * .25;', 3, C=(c[0], 'RGB')), P.MP_BASE_COLOR); K.out(K.const(m, .08), P.MP_ROUGHNESS); K.out(K.const(m, .6), P.MP_SPECULAR); K.out(K.const(m, a), P.MP_OPACITY); K.save(m); return m
def dark(name, s):
    """Car and boat windows: dark, solid and shiny. See-through glass on hundreds of cars would cost too much."""
    m = K.material(name, **ISM); c, n = samp(m, s, 'BC'), samp(m, s, 'N'); K.out(K.custom(m, 'return min(C, .045);', 3, C=(c[0], 'RGB')), P.MP_BASE_COLOR); K.out((n[0], 'RGB'), P.MP_NORMAL); K.out(K.const(m, .09), P.MP_ROUGHNESS); K.out(K.const(m, .7), P.MP_SPECULAR); K.save(m); return m
if ONLY != 'sizes':
    for name, s, at in (('M_Car_Body', 'T_Car_Exterior', 0), ('M_Car_Trim', 'T_Car_Exterior', None), ('M_Car_Wheel', 'T_Car_Wheel', None), ('M_Ped_Skin', 'T_PeopleSkin', None), ('M_Ped_Top', 'T_PeopleCloth', 0), ('M_Ped_Bottom', 'T_PeopleCloth', 3), ('M_Ped_Extra', 'T_PeopleGear', None), ('M_Plants_Body', 'T_PlantsBark', None),
                        ('M_TR_Vehicle_Body', 'T_TR_Vehicle', 0), ('M_TR_Vehicle_Trim', 'T_TR_Vehicle', None), ('M_TR_Structure_Body', 'T_TR_Structure', 0), ('M_TR_Structure_Trim', 'T_TR_Structure', None), ('M_WF_Body', 'T_WF_Body', 0), ('M_WF_Trim', 'T_WF_Trim', None)): K.save(plain(name, s, at, fix=SKIN if name == 'M_Ped_Skin' else 'C *= .55; ' if name == 'M_Car_Wheel' else '')[0])
    lamp('M_Car_GlowFront', 'T_Car_Lights', 'return E * L * lerp(.35, 7, saturate(N));'); lamp('M_Car_GlowRear', 'T_Car_Lights', 'return E * L * (lerp(.12, 1.6, saturate(N)) + B * lerp(3, 6, saturate(N)));')
    lamp('M_TR_Glow', 'T_TR_GlassLight', 'return E * L * lerp(.35, 2.6, saturate(N));'); lamp('M_WF_Glow', 'T_WF_GlassGlow', 'return E * L * lerp(.15, 2.4, saturate(N));'); dark('M_Car_Glass', 'T_Car_Exterior'); dark('M_WF_Glass', 'T_WF_GlassGlow'); clear('M_TR_Glass', 'T_TR_GlassLight', .34)
    m, c, o, w, v = plain('M_Plants_Leaves', 'T_PlantsLeaves', 0, .82, BLOSSOM, blend_mode=u.BlendMode.BLEND_MASKED, shading_model=u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True, opacity_mask_clip_value=.4); K.out((c[0], 'A'), P.MP_OPACITY_MASK); K.out(K.custom(m, BLOSSOM + 'return C * T * .45;', 3, C=(c[0], 'RGB'), T=v), P.MP_SUBSURFACE_COLOR); K.save(m)
    say('materials')
def mat(n, slot):
    if n.startswith('SM_CarWheel'): k = 'M_Car_Wheel'
    elif n.startswith('SM_Car'): k = 'M_Car_' + slot
    elif n.startswith('SM_Ped'): k = 'M_Ped_' + slot
    elif n.startswith('SM_Plants'): k = 'M_Plants_' + slot
    elif n.startswith('SM_Transport'): k = 'M_TR_' + slot if slot in ('Glass', 'Glow') else f'M_TR_{"Structure" if "Station" in n else "Vehicle"}_{slot}'
    else: k = 'M_WF_' + slot
    x = u.load_asset(f'{O}/{k}'); assert x, (n, k); return x
def sizes(n):
    if n.startswith('SM_CarWheel'): return [1., .055, .02]
    if n.startswith('SM_Car'): return [1., .30, .11]
    if 'BusWheel' in n: return [1., .06, .02]
    return [1., .26, .085] if n.startswith('SM_Ped') else [1., .45, .16] if n.startswith('SM_Plants') else [1., .30, .10]

# ---- meshes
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
    b = sm.get_bounding_box(); rep[sm.get_name()] = dict(min=[round(v, 1) for v in b.min.to_tuple()], max=[round(v, 1) for v in b.max.to_tuple()], tris=[sm.get_num_triangles(i) for i in range(sm.get_num_lods())], slots=names(sm), mats=[x.material_interface.get_name() for x in sm.static_materials], boxes=u.GeometryScript_Collision.get_simple_collision_shape_count(u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)), want=r)
if not ONLY:
    for i, (D, r) in enumerate(rows):
        n = r['name']; f = f'{D}FBX/{n}.fbx'; sm = load(f, n, b'UBX_' in open(f, 'rb').read()); A = names(sm)
        for l in (1, 2):
            far = load(f'{D}FBX/{n}_LOD{l}.fbx', f'{n}_LOD{l}'); dm = grab(far); remap(dm, {j: A.index(x) for j, x in enumerate(names(far))}); put(dm, sm, l); lib.delete_asset(f'{O}/{n}_LOD{l}')
        for j, x in enumerate(A): sm.set_material(j, mat(n, x))
        SM.set_lod_screen_sizes(sm, sizes(n)); note(sm, dict(r)); lib.save_loaded_asset(sm, False)
        if i % 20 == 19: say(i + 1, 'of', len(rows))
    for D, r in rows:   # cars with their wheels joined on, for parking
        n = r['name']
        if not n.startswith('SM_Car_'): continue
        src, wheel = u.load_asset(f'{O}/{n}'), u.load_asset(f'{O}/{r["wheel_file"].split(".")[0]}'); assert src and wheel, n; new = n.replace('SM_Car_', 'SM_CarP_')
        if lib.does_asset_exist(f'{O}/{new}'): lib.delete_asset(f'{O}/{new}')
        sm = lib.duplicate_asset(f'{O}/{n}', f'{O}/{new}'); A = names(src); W = [f'Wheel{x}' for x in names(wheel)]; mats = [(x, mat(n, x)) for x in A] + [(x, mat('SM_CarWheel', x)) for x in W]
        spots = [(*[float(v) for v in q[q.index('(') + 1:q.index(';')].split(',')], float(q.split('yaw')[1].strip(' )'))) for q in r['wheel_positions (Blender m x,y,z; yaw deg)'].split('|')]; assert len(spots) in (4, 6), (n, spots)
        for l in range(3):
            body, w = grab(src, l), grab(wheel, l); remap(w, {j: len(A) + j for j in range(len(W))})
            for x, y, z, yaw in spots: u.GeometryScript_MeshEdits.append_mesh(body, w, u.Transform(u.Vector(100 * x, -100 * y, 100 * z), u.Rotator(yaw=-yaw), u.Vector(1, 1, 1)))
            put(body, sm, l, mats if l == 0 else None)
        for j, (_, x) in enumerate(mats): sm.set_material(j, x)
        SM.set_lod_screen_sizes(sm, sizes(n)); note(sm, dict(wheels=len(spots))); lib.save_loaded_asset(sm, False)
    json.dump(rep, open(R + 'Saved/Gfx/duet_import.json', 'w'), indent=1)
elif ONLY == 'sizes':
    for _, r in rows:
        for n in (r['name'], r['name'].replace('SM_Car_', 'SM_CarP_')): sm = u.load_asset(f'{O}/{n}'); SM.set_lod_screen_sizes(sm, sizes(n)); lib.save_loaded_asset(sm, False)
u.log(f'FIRSTDRIVE_OK import_duet {len(rep)} in {time.time() - T0:.0f}s')
