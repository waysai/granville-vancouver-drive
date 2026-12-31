"""Run via Editor.ps1. Builds /Game/Yaletown/Vehicle/SM_GermanSedan_* and /Game/Yaletown/Audio/MS_GermanSedanEngine."""
import json
from pathlib import Path
import unreal as u

root = Path(u.Paths.project_dir()).resolve()
sedan_data = json.loads((root / 'Tools/FirstDrive/sedan.json').read_text(encoding='utf8'))
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
edit = u.MaterialEditingLibrary

veh_folder = '/Game/Yaletown/Vehicle'
aud_folder = '/Game/Yaletown/Audio'


def set_opt(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
    except Exception as ex:
        u.log_warning(f'Skip {prop}: {ex}')


# 1. Create sleek metallic German Sports Sedan materials (all ISM + Nanite enabled for parked cars too!)
# (base_rgb, roughness, metallic, specular, emissive_rgb_or_None)
veh_mats = {
    'Body':          ((0.095, 0.118, 0.160), 0.18, 0.90, 0.92, None),               # Metallic Daytona Graphite Clear Coat
    'Glass':         ((0.015, 0.025, 0.038), 0.03, 0.22, 0.98, None),               # Deep tinted wet-night automotive glass
    'Trim':          ((0.025, 0.028, 0.034), 0.20, 0.80, 0.78, None),               # Gloss shadowline black & dark chrome
    'HeadLights':    ((1.0, 0.97, 0.92),    0.08, 0.00, 0.80, (18.0, 17.2, 15.5)),  # Crisp Xenon/LED DRL blades
    'TailLights':    ((0.95, 0.04, 0.03),   0.08, 0.00, 0.85, (10.5, 0.22, 0.12)),  # Signature German OLED crimson lightbar
    'BrakeLights':   ((1.0, 0.04, 0.03),    0.08, 0.00, 0.80, (28.0, 0.70, 0.35)),  # High-intensity crimson brake flare
    'ReverseLights': ((0.98, 0.99, 1.0),    0.08, 0.00, 0.80, (16.0, 16.5, 18.0)),  # Crisp cool-white LED reverse lamps
    'TurnL':         ((1.0, 0.52, 0.04),    0.08, 0.00, 0.80, (22.0, 9.5, 0.6)),    # Crisp amber left blinker blade
    'TurnR':         ((1.0, 0.52, 0.04),    0.08, 0.00, 0.80, (22.0, 9.5, 0.6)),    # Crisp amber right blinker blade
    'SteerWheel':    ((0.022, 0.024, 0.028),0.36, 0.35, 0.60, None),                # Perforated black leather sports wheel
    'DashGlow':      ((0.18, 0.78, 0.92),   0.14, 0.00, 0.80, (0.55, 2.20, 2.85)),  # Illuminated digital cockpit cluster & nav
    'BrakeGlow':     ((1.0, 0.24, 0.04),    0.20, 0.40, 0.70, (18.0, 3.20, 0.30)),  # Hot glowing brake rotors under heavy braking
}
default_mat_spec = ((0.05, 0.055, 0.065), 0.24, 0.65, 0.70, None)

# Ensure every material in veh_mats AND any additional part key present in sedan.json gets a material
all_mat_keys = list(veh_mats.keys()) + [k for k in sedan_data.keys() if k not in veh_mats]
built_mats = {}

for k in all_mat_keys:
    base_rgb, rough_v, metal_v, spec_v, emis_rgb = veh_mats.get(k, default_mat_spec)
    mpath = f'{veh_folder}/M_Sedan_{k}'
    if lib.does_asset_exist(mpath):
        lib.delete_asset(mpath)
    mat = tools.create_asset(f'M_Sedan_{k}', veh_folder, u.Material, u.MaterialFactoryNew())

    c_node = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, -100)
    c_node.set_editor_property('constant', u.LinearColor(*base_rgb, 1.0))
    edit.connect_material_property(c_node, '', u.MaterialProperty.MP_BASE_COLOR)

    r_node = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 60)
    r_node.set_editor_property('r', rough_v)
    edit.connect_material_property(r_node, '', u.MaterialProperty.MP_ROUGHNESS)

    if metal_v > 0.0:
        me_node = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 180)
        me_node.set_editor_property('r', metal_v)
        edit.connect_material_property(me_node, '', u.MaterialProperty.MP_METALLIC)

    sp_node = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 280)
    sp_node.set_editor_property('r', spec_v)
    edit.connect_material_property(sp_node, '', u.MaterialProperty.MP_SPECULAR)

    if emis_rgb:
        em_node = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 400)
        em_node.set_editor_property('constant', u.LinearColor(*emis_rgb, 1.0))
        edit.connect_material_property(em_node, '', u.MaterialProperty.MP_EMISSIVE_COLOR)

    if k == 'Body':
        # Automotive Clear Coat lacquer (reflects neon signs & streetlights sharply over metallic flake!)
        set_opt(mat, 'shading_model', u.MaterialShadingModel.MSM_CLEAR_COAT)
        cc_amt = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 380)
        cc_amt.set_editor_property('r', 1.0)
        edit.connect_material_property(cc_amt, '', u.MaterialProperty.MP_CUSTOM_DATA0)
        cc_rgh = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 460)
        cc_rgh.set_editor_property('r', 0.04)
        edit.connect_material_property(cc_rgh, '', u.MaterialProperty.MP_CUSTOM_DATA1)

    set_opt(mat, 'used_with_instanced_static_meshes', True)
    set_opt(mat, 'used_with_nanite', True)
    assert lib.save_loaded_asset(mat, False)
    built_mats[k] = mat

# 1b. Create 6 live Clear Coat metallic hero paint presets + 4 fast standard metallic parked-car paints
hero_paints = [
    (0, (0.095, 0.118, 0.160)),  # Daytona Graphite
    (1, (0.860, 0.880, 0.900)),  # Alpine White
    (2, (0.032, 0.082, 0.240)),  # Midnight Sapphire
    (3, (0.026, 0.165, 0.112)),  # Vancouver Emerald
    (4, (0.420, 0.032, 0.042)),  # Crimson Metallic
    (5, (0.340, 0.360, 0.390)),  # Nardo Grey
]
for pidx, prgb in hero_paints:
    pname = f'M_Sedan_Paint_{pidx}'
    ppath = f'{veh_folder}/{pname}'
    if lib.does_asset_exist(ppath):
        lib.delete_asset(ppath)
    pmat = tools.create_asset(pname, veh_folder, u.Material, u.MaterialFactoryNew())
    cn = edit.create_material_expression(pmat, u.MaterialExpressionConstant3Vector, -420, -100)
    cn.set_editor_property('constant', u.LinearColor(*prgb, 1.0))
    edit.connect_material_property(cn, '', u.MaterialProperty.MP_BASE_COLOR)
    rn = edit.create_material_expression(pmat, u.MaterialExpressionConstant, -420, 60)
    rn.set_editor_property('r', 0.17)
    edit.connect_material_property(rn, '', u.MaterialProperty.MP_ROUGHNESS)
    mn = edit.create_material_expression(pmat, u.MaterialExpressionConstant, -420, 180)
    mn.set_editor_property('r', 0.88 if pidx != 1 else 0.45)
    edit.connect_material_property(mn, '', u.MaterialProperty.MP_METALLIC)
    sn = edit.create_material_expression(pmat, u.MaterialExpressionConstant, -420, 280)
    sn.set_editor_property('r', 0.92)
    edit.connect_material_property(sn, '', u.MaterialProperty.MP_SPECULAR)
    set_opt(pmat, 'shading_model', u.MaterialShadingModel.MSM_CLEAR_COAT)
    c0 = edit.create_material_expression(pmat, u.MaterialExpressionConstant, -420, 380)
    c0.set_editor_property('r', 1.0)
    edit.connect_material_property(c0, '', u.MaterialProperty.MP_CUSTOM_DATA0)
    c1 = edit.create_material_expression(pmat, u.MaterialExpressionConstant, -420, 460)
    c1.set_editor_property('r', 0.04)
    edit.connect_material_property(c1, '', u.MaterialProperty.MP_CUSTOM_DATA1)
    set_opt(pmat, 'used_with_instanced_static_meshes', True)
    set_opt(pmat, 'used_with_nanite', True)
    assert lib.save_loaded_asset(pmat, False)

# 1c. Phase 6: Yellow Vancouver Cab material + TransLink Trolleybus meshes & materials
taxi_path = f'{veh_folder}/M_Taxi_Body'
if lib.does_asset_exist(taxi_path):
    lib.delete_asset(taxi_path)
tmat = tools.create_asset('M_Taxi_Body', veh_folder, u.Material, u.MaterialFactoryNew())
tc = edit.create_material_expression(tmat, u.MaterialExpressionConstant3Vector, -420, -100)
tc.set_editor_property('constant', u.LinearColor(0.92, 0.62, 0.035, 1.0))
edit.connect_material_property(tc, '', u.MaterialProperty.MP_BASE_COLOR)
tr = edit.create_material_expression(tmat, u.MaterialExpressionConstant, -420, 60)
tr.set_editor_property('r', 0.16)
edit.connect_material_property(tr, '', u.MaterialProperty.MP_ROUGHNESS)
tm = edit.create_material_expression(tmat, u.MaterialExpressionConstant, -420, 180)
tm.set_editor_property('r', 0.35)
edit.connect_material_property(tm, '', u.MaterialProperty.MP_METALLIC)
set_opt(tmat, 'used_with_instanced_static_meshes', True)
set_opt(tmat, 'used_with_nanite', True)
assert lib.save_loaded_asset(tmat, False)

transit_json = root / 'Tools/FirstDrive/transit21.json'
if transit_json.exists():
    bus_data = json.loads(transit_json.read_text(encoding='utf8'))
    bus_mat_specs = {
        'Body':       ((0.82, 0.85, 0.88), 0.24, 0.25, None),
        'Stripe':     ((0.025, 0.16, 0.48), 0.28, 0.35, None),
        'Glass':      ((0.28, 0.24, 0.16), 0.08, 0.10, (0.95, 0.72, 0.36)),
        'Lights':     ((1.0, 0.76, 0.22),  0.10, 0.00, (12.0, 7.6, 1.8)),
        'TailLights': ((1.0, 0.06, 0.04),  0.10, 0.00, (14.0, 0.5, 0.25)),
    }
    bus_mats = {}
    for bk, (brgb, brgh, bmet, bemis) in bus_mat_specs.items():
        bmpath = f'{veh_folder}/M_Bus_{bk}'
        if lib.does_asset_exist(bmpath):
            lib.delete_asset(bmpath)
        bm = tools.create_asset(f'M_Bus_{bk}', veh_folder, u.Material, u.MaterialFactoryNew())
        bc = edit.create_material_expression(bm, u.MaterialExpressionConstant3Vector, -420, -100)
        bc.set_editor_property('constant', u.LinearColor(*brgb, 1.0))
        edit.connect_material_property(bc, '', u.MaterialProperty.MP_BASE_COLOR)
        br = edit.create_material_expression(bm, u.MaterialExpressionConstant, -420, 60)
        br.set_editor_property('r', brgh)
        edit.connect_material_property(br, '', u.MaterialProperty.MP_ROUGHNESS)
        if bmet > 0.0:
            bme = edit.create_material_expression(bm, u.MaterialExpressionConstant, -420, 180)
            bme.set_editor_property('r', bmet)
            edit.connect_material_property(bme, '', u.MaterialProperty.MP_METALLIC)
        if bemis:
            bem = edit.create_material_expression(bm, u.MaterialExpressionConstant3Vector, -420, 300)
            bem.set_editor_property('constant', u.LinearColor(*bemis, 1.0))
            edit.connect_material_property(bem, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        set_opt(bm, 'used_with_instanced_static_meshes', True)
        set_opt(bm, 'used_with_nanite', True)
        assert lib.save_loaded_asset(bm, False)
        bus_mats[bk] = bm

    for bk, bd in bus_data.items():
        bspath = f'{veh_folder}/SM_TransLinkBus_{bk}'
        if lib.does_asset_exist(bspath):
            lib.delete_asset(bspath)
        bbuf = u.GeometryScriptSimpleMeshBuffers()
        bbuf.vertices = [u.Vector(*v) for v in bd['v']]
        bbuf.triangles = [u.IntVector(*t) for t in bd['t']]
        bbuf.uv0 = [u.Vector2D(x / 300.0, z / 300.0) for x, y, z in bd['v']]
        bdm = u.DynamicMesh()
        u.GeometryScript_MeshEdits.append_buffers_to_mesh(bdm, bbuf)
        u.GeometryScript_Normals.set_per_face_normals(bdm)
        bopts = u.GeometryScriptCreateNewStaticMeshAssetOptions()
        bopts.enable_collision = (bk == 'Body')
        bopts.collision_mode = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        bopts.enable_nanite = False
        bsm, bstat = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(bdm, bspath, bopts)
        assert bsm, f'Failed to create {bspath}: {bstat}'
        bsm.set_material(0, bus_mats[bk])
        assert lib.save_loaded_asset(bsm, False)
        u.log(f'Created TransLink bus mesh: {bspath} ({len(bd["t"])} tris)')

parked_paints = [
    (0, (0.095, 0.118, 0.155), 0.82),  # Dark Graphite
    (1, (0.680, 0.710, 0.750), 0.78),  # Metallic Silver
    (2, (0.042, 0.095, 0.220), 0.80),  # Midnight Blue
    (3, (0.820, 0.840, 0.860), 0.35),  # Pearl White
]
for pidx, prgb, pmet in parked_paints:
    pname = f'M_Parked_Paint_{pidx}'
    ppath = f'{veh_folder}/{pname}'
    if lib.does_asset_exist(ppath):
        lib.delete_asset(ppath)
    pmat = tools.create_asset(pname, veh_folder, u.Material, u.MaterialFactoryNew())
    cn = edit.create_material_expression(pmat, u.MaterialExpressionConstant3Vector, -420, -100)
    cn.set_editor_property('constant', u.LinearColor(*prgb, 1.0))
    edit.connect_material_property(cn, '', u.MaterialProperty.MP_BASE_COLOR)
    rn = edit.create_material_expression(pmat, u.MaterialExpressionConstant, -420, 60)
    rn.set_editor_property('r', 0.16)
    edit.connect_material_property(rn, '', u.MaterialProperty.MP_ROUGHNESS)
    mn = edit.create_material_expression(pmat, u.MaterialExpressionConstant, -420, 180)
    mn.set_editor_property('r', pmet)
    edit.connect_material_property(mn, '', u.MaterialProperty.MP_METALLIC)
    set_opt(pmat, 'used_with_instanced_static_meshes', True)
    set_opt(pmat, 'used_with_nanite', True)
    assert lib.save_loaded_asset(pmat, False)

# 1c. Phase 6: Yellow Vancouver Cab material + TransLink Trolleybus meshes & materials
taxi_path = f'{veh_folder}/M_Taxi_Body'
if lib.does_asset_exist(taxi_path):
    lib.delete_asset(taxi_path)
tmat = tools.create_asset('M_Taxi_Body', veh_folder, u.Material, u.MaterialFactoryNew())
tc = edit.create_material_expression(tmat, u.MaterialExpressionConstant3Vector, -420, -100)
tc.set_editor_property('constant', u.LinearColor(0.92, 0.62, 0.035, 1.0))
edit.connect_material_property(tc, '', u.MaterialProperty.MP_BASE_COLOR)
tr = edit.create_material_expression(tmat, u.MaterialExpressionConstant, -420, 60)
tr.set_editor_property('r', 0.16)
edit.connect_material_property(tr, '', u.MaterialProperty.MP_ROUGHNESS)
tm = edit.create_material_expression(tmat, u.MaterialExpressionConstant, -420, 180)
tm.set_editor_property('r', 0.35)
edit.connect_material_property(tm, '', u.MaterialProperty.MP_METALLIC)
set_opt(tmat, 'used_with_instanced_static_meshes', True)
set_opt(tmat, 'used_with_nanite', True)
assert lib.save_loaded_asset(tmat, False)

transit_json = root / 'Tools/FirstDrive/transit21.json'
if transit_json.exists():
    bus_data = json.loads(transit_json.read_text(encoding='utf8'))
    bus_mat_specs = {
        'Body':       ((0.82, 0.85, 0.88), 0.24, 0.25, None),
        'Stripe':     ((0.025, 0.16, 0.48), 0.28, 0.35, None),
        'Glass':      ((0.28, 0.24, 0.16), 0.08, 0.10, (0.95, 0.72, 0.36)),
        'Lights':     ((1.0, 0.76, 0.22),  0.10, 0.00, (12.0, 7.6, 1.8)),
        'TailLights': ((1.0, 0.06, 0.04),  0.10, 0.00, (14.0, 0.5, 0.25)),
    }
    bus_mats = {}
    for bk, (brgb, brgh, bmet, bemis) in bus_mat_specs.items():
        bmpath = f'{veh_folder}/M_Bus_{bk}'
        if lib.does_asset_exist(bmpath):
            lib.delete_asset(bmpath)
        bm = tools.create_asset(f'M_Bus_{bk}', veh_folder, u.Material, u.MaterialFactoryNew())
        bc = edit.create_material_expression(bm, u.MaterialExpressionConstant3Vector, -420, -100)
        bc.set_editor_property('constant', u.LinearColor(*brgb, 1.0))
        edit.connect_material_property(bc, '', u.MaterialProperty.MP_BASE_COLOR)
        br = edit.create_material_expression(bm, u.MaterialExpressionConstant, -420, 60)
        br.set_editor_property('r', brgh)
        edit.connect_material_property(br, '', u.MaterialProperty.MP_ROUGHNESS)
        if bmet > 0.0:
            bme = edit.create_material_expression(bm, u.MaterialExpressionConstant, -420, 180)
            bme.set_editor_property('r', bmet)
            edit.connect_material_property(bme, '', u.MaterialProperty.MP_METALLIC)
        if bemis:
            bem = edit.create_material_expression(bm, u.MaterialExpressionConstant3Vector, -420, 300)
            bem.set_editor_property('constant', u.LinearColor(*bemis, 1.0))
            edit.connect_material_property(bem, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        set_opt(bm, 'used_with_instanced_static_meshes', True)
        set_opt(bm, 'used_with_nanite', True)
        assert lib.save_loaded_asset(bm, False)
        bus_mats[bk] = bm

    for bk, bd in bus_data.items():
        bspath = f'{veh_folder}/SM_TransLinkBus_{bk}'
        if lib.does_asset_exist(bspath):
            lib.delete_asset(bspath)
        bbuf = u.GeometryScriptSimpleMeshBuffers()
        bbuf.vertices = [u.Vector(*v) for v in bd['v']]
        bbuf.triangles = [u.IntVector(*t) for t in bd['t']]
        bbuf.uv0 = [u.Vector2D(x / 300.0, z / 300.0) for x, y, z in bd['v']]
        bdm = u.DynamicMesh()
        u.GeometryScript_MeshEdits.append_buffers_to_mesh(bdm, bbuf)
        u.GeometryScript_Normals.set_per_face_normals(bdm)
        bopts = u.GeometryScriptCreateNewStaticMeshAssetOptions()
        bopts.enable_collision = (bk == 'Body')
        bopts.collision_mode = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        bopts.enable_nanite = False
        bsm, bstat = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(bdm, bspath, bopts)
        assert bsm, f'Failed to create {bspath}: {bstat}'
        bsm.set_material(0, bus_mats[bk])
        assert lib.save_loaded_asset(bsm, False)
        u.log(f'Created TransLink bus mesh: {bspath} ({len(bd["t"])} tris)')

# 2. Build static meshes dynamically for ALL parts present in Tools/FirstDrive/sedan.json
for k, d in sedan_data.items():
    if not d.get('v') or not d.get('t'):
        u.log_warning(f'Skipping empty sedan mesh part: {k}')
        continue
    spath = f'{veh_folder}/SM_GermanSedan_{k}'
    if lib.does_asset_exist(spath):
        lib.delete_asset(spath)
    buf = u.GeometryScriptSimpleMeshBuffers()
    buf.vertices = [u.Vector(*v) for v in d['v']]
    buf.triangles = [u.IntVector(*t) for t in d['t']]
    buf.uv0 = [u.Vector2D(x / 200.0, (y + z) / 200.0) for x, y, z in d['v']]
    dm = u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, buf)
    if k in ('Body', 'Glass'):
        # Smooth automotive sheetmetal & curved glass shading
        try:
            u.GeometryScript_Normals.recompute_normals(dm, u.GeometryScriptCalculateNormalsOptions())
        except Exception:
            u.GeometryScript_Normals.set_per_face_normals(dm)
    else:
        u.GeometryScript_Normals.set_per_face_normals(dm)
    opts = u.GeometryScriptCreateNewStaticMeshAssetOptions()
    opts.enable_collision = (k == 'Body')
    opts.collision_mode = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
    opts.enable_nanite = False
    sm, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, spath, opts)
    assert sm, f'Failed to create {spath}: {status}'
    sm.set_material(0, built_mats[k])
    assert lib.save_loaded_asset(sm, False)
    u.log(f'Created sedan mesh: {spath} ({len(d["v"])} verts, {len(d["t"])} tris)')

# 3. Build REAL Unreal MetaSound Source (/Game/Yaletown/Audio/MS_GermanSedanEngine)
# Driven live from Chaos Vehicle RPM (float), Throttle (float 0..1), and OnShift (Trigger)
ms_path = f'{aud_folder}/MS_GermanSedanEngine'
if lib.does_asset_exist(ms_path):
    lib.delete_asset(ms_path)

msb = u.get_engine_subsystem(u.MetaSoundBuilderSubsystem)
mse = u.get_editor_subsystem(u.MetaSoundEditorSubsystem)

sb, on_play, on_fin, audio_outs, res = msb.create_source_builder(
    'MS_GermanSedanEngine', u.MetaSoundOutputAudioFormat.MONO, False)
assert res == u.MetaSoundBuilderResult.SUCCEEDED, f'create_source_builder failed: {res}'


def try_add_n(ns, name, var='', major_ver=1):
    try:
        cn = u.MetasoundFrontendClassName(namespace=ns, name=name, variant=var)
        nh, r = sb.add_node_by_class_name(cn, major_ver)
        if r == u.MetaSoundBuilderResult.SUCCEEDED:
            return nh
    except Exception:
        pass
    return None


def add_n(ns, name, var='', major_ver=1):
    nh = try_add_n(ns, name, var, major_ver)
    assert nh is not None, f'add_node {ns}:{name}:{var} failed'
    return nh


def safe_remove_nodes(nodes):
    for n in nodes:
        if n is not None:
            try:
                sb.remove_node(n)
            except Exception:
                pass


def find_in(node, want_name=None, want_type=None, idx=0):
    ins, r = sb.find_node_inputs(node)
    assert r == u.MetaSoundBuilderResult.SUCCEEDED and ins
    matches = []
    for h in ins:
        n, dt, _ = sb.get_node_input_data(h)
        if want_name and str(n).lower() == want_name.lower():
            return h
        if want_type is None or str(dt).lower() == want_type.lower():
            matches.append(h)
    return matches[idx]


def find_in_by_name(node, want_name, want_type=None):
    ins, r = sb.find_node_inputs(node)
    if r != u.MetaSoundBuilderResult.SUCCEEDED or not ins:
        return None
    for h in ins:
        n, dt, _ = sb.get_node_input_data(h)
        if str(n).lower() == want_name.lower():
            if want_type is None or str(dt).lower() == want_type.lower():
                return h
    return None


def find_out(node, want_name=None, want_type=None, idx=0):
    outs, r = sb.find_node_outputs(node)
    assert r == u.MetaSoundBuilderResult.SUCCEEDED and outs
    matches = []
    for h in outs:
        n, dt, _ = sb.get_node_output_data(h)
        if want_name and str(n).lower() == want_name.lower():
            return h
        if want_type is None or str(dt).lower() == want_type.lower():
            matches.append(h)
    return matches[idx]


def find_out_by_name(node, want_name, want_type=None):
    outs, r = sb.find_node_outputs(node)
    if r != u.MetaSoundBuilderResult.SUCCEEDED or not outs:
        return None
    for h in outs:
        n, dt, _ = sb.get_node_output_data(h)
        if str(n).lower() == want_name.lower():
            if want_type is None or str(dt).lower() == want_type.lower():
                return h
    return None


def conn(out_h, in_h):
    r = sb.connect_nodes(out_h, in_h)
    assert r == u.MetaSoundBuilderResult.SUCCEEDED, 'connect_nodes failed'


def set_f(in_h, val):
    lit, _ = msb.create_float_meta_sound_literal(float(val))
    r = sb.set_node_input_default(in_h, lit)
    assert r == u.MetaSoundBuilderResult.SUCCEEDED, f'set_node_input_default {val} failed'


def discover_node_triples(pattern, inputs, outputs):
    """Safely query MetaSoundEditorSubsystem.find_node_classes without failing on cold scan."""
    found = []
    try:
        if hasattr(mse, 'find_node_classes'):
            async_res = mse.find_node_classes(pattern, inputs, outputs, False, 12, 0, 8)
            val = getattr(async_res, 'value', None)
            groups = getattr(val, 'results', None) if val is not None else None
            if groups:
                for g in groups:
                    ns = str(getattr(g, 'namespace', ''))
                    nm = str(getattr(g, 'name', ''))
                    ver = int(getattr(g, 'major_version', 1) or 1)
                    variants = list(getattr(g, 'variants', []) or [''])
                    for v in variants:
                        found.append((ns, nm, str(v), ver))
    except Exception as ex:
        u.log_warning(f'MetaSound discovery skipped for "{pattern}": {ex}')
    return found


def add_lpf_node(aud_in_out, cutoff_float_out=None, cutoff_const_hz=None):
    """Route audio through a MetaSound Low-Pass Filter with multi-node fallback. Never raises."""
    candidates = [
        ('UE', 'One-Pole Low Pass Filter', 'Audio', 1),
        ('UE', 'Ladder Filter', 'Audio', 1),
        ('UE', 'State Variable Filter', 'Audio', 1),
        ('UE', 'One-Pole Low Pass Filter', '', 1),
        ('UE', 'Ladder Filter', '', 1),
        ('UE', 'State Variable Filter', '', 1),
    ]
    for triple in discover_node_triples('Low Pass Filter', ['Audio', 'Float'], ['Audio']):
        if triple not in candidates:
            candidates.append(triple)

    for ns, name, var, ver in candidates:
        nh = try_add_n(ns, name, var, ver)
        if nh is None:
            continue
        try:
            in_aud = find_in_by_name(nh, 'In', 'Audio')
            if in_aud is None:
                in_aud = find_in(nh, want_type='Audio', idx=0)

            in_cut = find_in_by_name(nh, 'Cutoff Frequency', 'Float')
            if in_cut is None:
                in_cut = find_in_by_name(nh, 'Frequency', 'Float')
            if in_cut is None:
                in_cut = find_in(nh, want_type='Float', idx=0)

            conn(aud_in_out, in_aud)
            if cutoff_float_out is not None:
                conn(cutoff_float_out, in_cut)
            elif cutoff_const_hz is not None:
                set_f(in_cut, cutoff_const_hz)

            # Set gentle musical resonance ONLY on filters that actually expose a Resonance pin
            res_in = find_in_by_name(nh, 'Resonance', 'Float')
            if res_in is not None:
                try:
                    set_f(res_in, 1.15 if 'Ladder' in name else 0.75)
                except Exception:
                    pass

            out_aud = None
            for out_name in ('Low Pass Filter', 'Out', 'Audio'):
                out_aud = find_out_by_name(nh, out_name, 'Audio')
                if out_aud is not None:
                    break
            if out_aud is None:
                out_aud = find_out(nh, want_type='Audio', idx=0)
            u.log(f'MetaSound LPF wired: {ns}:{name}:{var} (v{ver})')
            return out_aud, nh
        except Exception as ex:
            u.log_warning(f'MetaSound LPF candidate {ns}:{name}:{var} wiring failed: {ex}')
            safe_remove_nodes([nh])
    u.log_warning('MetaSound LPF unavailable; using unfiltered fallback signal')
    return aud_in_out, None


# Graph Inputs: RPM (default 850.0), Throttle (default 0.15), OnShift (Trigger)
rpm_lit, _ = msb.create_float_meta_sound_literal(850.0)
rpm_out, r1 = sb.add_graph_input_node('RPM', 'Float', rpm_lit, False)
assert r1 == u.MetaSoundBuilderResult.SUCCEEDED

thr_lit, _ = msb.create_float_meta_sound_literal(0.15)
thr_out, r2 = sb.add_graph_input_node('Throttle', 'Float', thr_lit, False)
assert r2 == u.MetaSoundBuilderResult.SUCCEEDED

on_shift_out = None
try:
    shift_lit, _ = msb.create_bool_meta_sound_literal(False)
    on_shift_out, r3 = sb.add_graph_input_node('OnShift', 'Trigger', shift_lit, False)
    if r3 != u.MetaSoundBuilderResult.SUCCEEDED:
        on_shift_out, r3 = sb.add_graph_input_node('OnShift', 'Trigger', u.MetasoundFrontendLiteral(), False)
    assert r3 == u.MetaSoundBuilderResult.SUCCEEDED
    u.log('MetaSound Trigger graph input added: OnShift')
except Exception as ex:
    on_shift_out = None
    u.log_warning(f'Could not add OnShift Trigger input: {ex}')


# Math & DSP graph helpers
def mul_float(src_out, factor):
    n = add_n('UE', 'Multiply', 'Float')
    conn(src_out, find_in(n, idx=0))
    set_f(find_in(n, idx=1), factor)
    return find_out(n, idx=0)


def add_float(src_out, offset):
    n = add_n('UE', 'Add', 'Float')
    conn(src_out, find_in(n, idx=0))
    set_f(find_in(n, idx=1), offset)
    return find_out(n, idx=0)


def add_float_pair(a_out, b_out):
    n = add_n('UE', 'Add', 'Float')
    conn(a_out, find_in(n, idx=0))
    conn(b_out, find_in(n, idx=1))
    return find_out(n, idx=0)


def clamp_float(src_out, lo, hi):
    for ns, name, var in (('Clamp', 'Clamp', 'Float'), ('UE', 'Clamp', 'Float')):
        nh = try_add_n(ns, name, var, 1)
        if nh is None:
            continue
        try:
            conn(src_out, find_in(nh, want_name='In', want_type='Float', idx=0))
            set_f(find_in(nh, want_name='Min', want_type='Float', idx=1), lo)
            set_f(find_in(nh, want_name='Max', want_type='Float', idx=2), hi)
            return find_out(nh, want_name='Value', want_type='Float', idx=0)
        except Exception:
            safe_remove_nodes([nh])
    return src_out


def osc(kind, freq_out):
    n = add_n('UE', kind, 'Audio')
    conn(freq_out, find_in(n, want_name='Frequency', want_type='Float', idx=0))
    return find_out(n, idx=0)


def gain_audio_const(aud_out, gain_val):
    n = add_n('UE', 'Multiply', 'Audio by Float')
    conn(aud_out, find_in(n, want_type='Audio', idx=0))
    set_f(find_in(n, want_type='Float', idx=0), gain_val)
    return find_out(n, idx=0)


def gain_audio_dyn(aud_out, gain_out):
    n = add_n('UE', 'Multiply', 'Audio by Float')
    conn(aud_out, find_in(n, want_type='Audio', idx=0))
    conn(gain_out, find_in(n, want_type='Float', idx=0))
    return find_out(n, idx=0)


def mix_audio(a_out, b_out):
    n = add_n('UE', 'Add', 'Audio')
    conn(a_out, find_in(n, idx=0))
    conn(b_out, find_in(n, idx=1))
    return find_out(n, idx=0)


# Inline-6 German sports sedan firing frequencies:
# Sub baritone: RPM * 0.025 (1.5x/s), Primary 6-cyl: RPM * 0.050 (3x/s), Sporty intake snarl: RPM * 0.100 (6x/s)
try:
    f_sub = mul_float(rpm_out, 0.025)
    f_pri = mul_float(rpm_out, 0.050)
    f_hi = mul_float(rpm_out, 0.100)

    a_sub = gain_audio_const(osc('Sine', f_sub), 0.42)
    a_pri = gain_audio_const(osc('Triangle', f_pri), 0.34)
    # Throttle opens up the sawtooth sporty exhaust/intake growl: 0.04 + Throttle * 0.24
    hi_gain_out = add_float(mul_float(thr_out, 0.24), 0.04)
    a_hi = gain_audio_dyn(osc('Saw', f_hi), hi_gain_out)

    mix1 = mix_audio(a_sub, a_pri)
    mix2 = mix_audio(mix1, a_hi)

    # Throttle-and-RPM-swept Low-Pass Filter: Cutoff = clamp(220 + Throttle * 1600 + RPM * 0.14, 180, 4800)
    # Warm muted German baritone idle (~340 Hz) that snarls open under WOT (~2800 Hz)
    engine_filtered = mix2
    try:
        cutoff_thr = mul_float(thr_out, 1600.0)
        cutoff_rpm = mul_float(rpm_out, 0.14)
        cutoff_raw = add_float(add_float_pair(cutoff_thr, cutoff_rpm), 220.0)
        cutoff_clamped = clamp_float(cutoff_raw, 180.0, 4800.0)
        engine_filtered, _ = add_lpf_node(mix2, cutoff_float_out=cutoff_clamped)
    except Exception as lpf_ex:
        u.log_warning(f'MetaSound LPF sweep skipped safely: {lpf_ex}')
        engine_filtered = mix2

    # Master throttle-reactive engine output level: 0.18 + Throttle * 0.18
    master_gain = add_float(mul_float(thr_out, 0.18), 0.18)
    final_aud = gain_audio_dyn(engine_filtered, master_gain)

    # Gear-shift exhaust burble/pop wired from OnShift Trigger (optional, safe try/except)
    if on_shift_out is not None:
        burble_nodes = []
        try:
            noise_candidates = [('UE', 'Noise', 'Audio', 1), ('UE', 'Noise', '', 1)]
            for triple in discover_node_triples('Noise', [], ['Audio']):
                if triple not in noise_candidates:
                    noise_candidates.append(triple)
            noise_node = None
            for ns, nm, var, ver in noise_candidates:
                noise_node = try_add_n(ns, nm, var, ver)
                if noise_node is not None:
                    break

            env_candidates = [('AD Envelope', 'AD Envelope', 'Float', 1), ('UE', 'AD Envelope', 'Float', 1)]
            for triple in discover_node_triples('AD Envelope', ['Trigger'], ['Float']):
                if triple not in env_candidates:
                    env_candidates.append(triple)
            env_node = None
            for ns, nm, var, ver in env_candidates:
                env_node = try_add_n(ns, nm, var, ver)
                if env_node is not None:
                    break

            if noise_node is not None and env_node is not None:
                burble_nodes.extend([noise_node, env_node])
                noise_out = find_out(noise_node, want_type='Audio', idx=0)
                burble_lpf_out, burble_lpf_node = add_lpf_node(noise_out, cutoff_const_hz=260.0)
                if burble_lpf_node is not None:
                    burble_nodes.append(burble_lpf_node)

                conn(on_shift_out, find_in(env_node, want_name='Trigger', want_type='Trigger', idx=0))
                for pin_name, pin_val in (('Attack Time', 0.008), ('Decay Time', 0.16), ('Decay Curve', 2.2)):
                    pin_h = find_in_by_name(env_node, pin_name)
                    if pin_h is not None:
                        try:
                            set_f(pin_h, pin_val)
                        except Exception as ex_pin:
                            u.log_warning(f'AD Envelope default skipped for {pin_name}: {ex_pin}')

                env_out = find_out_by_name(env_node, 'Out Envelope', 'Float')
                if env_out is None:
                    env_out = find_out(env_node, want_type='Float', idx=0)
                burble_env_gain = mul_float(env_out, 0.22)
                burble_aud = gain_audio_dyn(burble_lpf_out, burble_env_gain)
                final_aud = mix_audio(final_aud, burble_aud)
                u.log('MetaSound OnShift exhaust burble wired successfully')
            else:
                safe_remove_nodes([noise_node, env_node])
                u.log_warning('MetaSound OnShift burble nodes unavailable; skipping burble')
        except Exception as burble_ex:
            safe_remove_nodes(burble_nodes)
            u.log_warning(f'MetaSound OnShift exhaust burble skipped safely: {burble_ex}')

    # Connect final mono audio to MetaSound source audio output
    conn(final_aud, audio_outs[0])
except Exception as ex:
    u.log_error(f'MetaSound graph build error: {ex}')
    raise

# Build & save /Game/Yaletown/Audio/MS_GermanSedanEngine.uasset
ms_asset, build_res = mse.build_to_asset(sb, 'Yaletown', 'MS_GermanSedanEngine', aud_folder, None)
assert build_res == u.MetaSoundBuilderResult.SUCCEEDED and ms_asset, f'build_to_asset failed: {build_res}'
assert lib.save_loaded_asset(ms_asset, False)
u.log(f'Created native MetaSound engine asset: {ms_path}')
u.log('FIRSTDRIVE_OK build_vehicle_audio')
