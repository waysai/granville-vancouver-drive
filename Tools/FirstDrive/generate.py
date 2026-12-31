"""Run via Editor.ps1. Imports 8 CC0 Poly Haven PBR texture sets + custom shaders and builds Generated06 rainy-night Yaletown."""
import json
import math
import sys
from pathlib import Path
import unreal as u

script_dir = Path(__file__).resolve().parent
if str(script_dir) not in sys.path:
    sys.path.insert(0, str(script_dir))

import pbr_shaders

root = Path(u.Paths.project_dir()).resolve()
expanded = globals().get('DOWNTOWN', False)
data = json.loads((root / ('Tools/Downtown/district.json' if expanded else 'Tools/FirstDrive/district.json')).read_text(encoding='utf8'))
tex_dir = root / 'Tools/FirstDrive/Textures'
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
edit = u.MaterialEditingLibrary

folder = '/Game/Yaletown/Generated06'
tex_folder = '/Game/Yaletown/Textures'
output = '/Game/Yaletown/Generated08' if expanded else folder
base_map=output
fronts=globals().get('FRONTS',False)
if fronts:
    output='/Game/Yaletown/Generated09B'
    for group in ['meshes','extension']:
        for old in ['TowerWarm','TowerCool']:
            data[group].pop(old,None)
pilot=globals().get('PILOT',False)
front_folder=output
if pilot:output='/Game/Yaletown/Generated10B'
drive11=globals().get('DRIVE11',False)
drive12=globals().get('DRIVE12',False)
drive13=globals().get('DRIVE13',False)
drive14=globals().get('DRIVE14',False)
drive15=globals().get('DRIVE15',False)
drive16=globals().get('DRIVE16',False)
drive17=globals().get('DRIVE17',False)
drive18=globals().get('DRIVE18',False)
drive19=globals().get('DRIVE19',False)
drive20=globals().get('DRIVE20',False)
drive21=globals().get('DRIVE21',False)
drive22=globals().get('DRIVE22',False)
drive23=globals().get('DRIVE23',False)
drive24=globals().get('DRIVE24',False)
drive25=globals().get('DRIVE25',False)
drive26=globals().get('DRIVE26',False)
drive27=globals().get('DRIVE27',False)
drive28=globals().get('DRIVE28',False)
drive29=globals().get('DRIVE29',False)
drive30=globals().get('DRIVE30',False)
drive31=globals().get('DRIVE31',False)
drive32=globals().get('DRIVE32',False)
drive33=globals().get('DRIVE33',False)
drive34=globals().get('DRIVE34',False)
drive35=globals().get('DRIVE35',False)
drive36=globals().get('DRIVE36',False)
drive37=globals().get('DRIVE37',False)
drive38=globals().get('DRIVE38',False)
drive39=globals().get('DRIVE39',False)
drive41=globals().get('DRIVE41',False)
drive42=globals().get('DRIVE42',False)
drive43=globals().get('DRIVE43',False)
weather_mpc = pbr_shaders.ensure_weather_mpc() if drive42 else None
if drive11:
    default_out = (
        '/Game/Yaletown/Generated43' if drive43 else
        '/Game/Yaletown/Generated42' if drive42 else
        '/Game/Yaletown/Generated41' if drive41 else
        '/Game/Yaletown/Generated39' if drive39 else
        '/Game/Yaletown/Generated38' if drive38 else
        '/Game/Yaletown/Generated37' if drive37 else
        '/Game/Yaletown/Generated36' if drive36 else
        '/Game/Yaletown/Generated35' if drive35 else
        '/Game/Yaletown/Generated34' if drive34 else
        '/Game/Yaletown/Generated33' if drive33 else
        '/Game/Yaletown/Generated32' if drive32 else
        '/Game/Yaletown/Generated31' if drive31 else
        '/Game/Yaletown/Generated30' if drive30 else
        '/Game/Yaletown/Generated29' if drive29 else
        '/Game/Yaletown/Generated28' if drive28 else
        '/Game/Yaletown/Generated27' if drive27 else
        '/Game/Yaletown/Generated26' if drive26 else
        '/Game/Yaletown/Generated25' if drive25 else
        '/Game/Yaletown/Generated24' if drive24 else
        '/Game/Yaletown/Generated23' if drive23 else
        '/Game/Yaletown/Generated22' if drive22 else
        '/Game/Yaletown/Generated21' if drive21 else
        '/Game/Yaletown/Generated20' if drive20 else
        '/Game/Yaletown/Generated19' if drive19 else
        '/Game/Yaletown/Generated18' if drive18 else
        '/Game/Yaletown/Generated17' if drive17 else
        '/Game/Yaletown/Generated16' if drive16 else
        '/Game/Yaletown/Generated15' if drive15 else
        '/Game/Yaletown/Generated14' if drive14 else
        '/Game/Yaletown/Generated13' if drive13 else
        '/Game/Yaletown/Generated12' if drive12 else
        '/Game/Yaletown/Generated11'
    )
    output = globals().get('OUTPUT_FOLDER', default_out)
level = output + '/FirstDrive'
if lib.does_asset_exist(level):
    raise RuntimeError('Refusing to overwrite saved map. Increment folder first.')

actors = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
assert world


def spawn(cls, name, pos=(0, 0, 0), yaw=0.0, pitch=0.0):
    actor = actors.spawn_actor_from_class(cls, u.Vector(*pos), u.Rotator(yaw=yaw, pitch=pitch))
    assert actor
    actor.set_actor_label(name)
    return actor


def set_opt(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
    except Exception as ex:
        u.log_warning(f'Skip {prop}: {ex}')


# 1. Import CC0 Poly Haven PBR texture sets (4K hero maps into Textures4K when drive33, 2K into Textures)
manifest = json.loads((tex_dir / 'manifest.json').read_text(encoding='utf8'))
imported_tex = {}
for role, info in manifest.items():
    imported_tex[role] = {}
    use_4k_dir = drive33 and info.get('resolution') == '4k'
    dest_folder = '/Game/Yaletown/Textures4K' if use_4k_dir else tex_folder
    for kind, fname in info['files'].items():
        asset_name = f'T_{role}_{kind}'
        asset_path = f'{dest_folder}/{asset_name}'
        if not lib.does_asset_exist(asset_path):
            task = u.AssetImportTask()
            task.filename = str(tex_dir / fname)
            task.destination_path = dest_folder
            task.destination_name = asset_name
            task.replace_existing = True
            task.automated = True
            task.save = False
            tools.import_asset_tasks([task])
        tex = u.load_asset(asset_path)
        assert tex, f'Failed to import {asset_path}'
        if kind == 'normal':
            set_opt(tex, 'compression_settings', u.TextureCompressionSettings.TC_NORMALMAP)
            set_opt(tex, 'srgb', False)
            set_opt(tex, 'flip_green_channel', False)
        elif kind == 'rough':
            set_opt(tex, 'compression_settings', u.TextureCompressionSettings.TC_DEFAULT)
            set_opt(tex, 'srgb', False)
        else:
            set_opt(tex, 'srgb', True)
        assert lib.save_loaded_asset(tex, False)
        imported_tex[role][kind] = tex
        u.log(f'Texture ready: {asset_path}')

# 2. Architectural, emissive & landmark materials (supplementing pbr_shaders.py)
# (base_rgb, roughness, metallic, emissive_rgb_or_None, specular_or_None)
mat_specs = {
    'Hydrant':            ((0.550, 0.085, 0.055), 0.32, 0.20, None, None),
    'SignStreet':         ((0.020, 0.160, 0.075), 0.32, 0.15, (0.01, 0.06, 0.03), None),
    'Barrier':            ((0.280, 0.120, 0.030), 0.50, 0.00, (0.18, 0.06, 0.01), None),
    'TreeCanopy':         ((0.025, 0.062, 0.032), 0.55, 0.00, None, None),
    'Storefront':         ((0.750, 0.380, 0.140), 0.12, 0.00, (2.25, 1.00, 0.30), None),
    'StorefrontInterior': ((0.850, 0.500, 0.220), 0.35, 0.00, (2.40, 1.15, 0.36), None),
    'PendantGlow':        ((1.000, 0.840, 0.480), 0.10, 0.00, (9.00, 5.20, 1.80), None),
    'BannerRed':          ((0.680, 0.060, 0.070), 0.48, 0.00, (0.28, 0.02, 0.02), None),
    'SignBlue':           ((0.060, 0.320, 0.850), 0.18, 0.00, (0.22, 1.05, 2.85), None),
    'BCPlaceGlow':        ((0.760, 0.800, 1.000), 0.14, 0.00, (2.20, 2.50, 5.40), None),
    'Water':              ((0.015, 0.028, 0.048), 0.04, 0.12, None, 0.92),
    'PatioHeater':        ((1.000, 0.350, 0.050), 0.15, 0.00, (11.0, 3.20, 0.45), None),
    'SignWarm':           ((0.920, 0.320, 0.140), 0.15, 0.00, (2.60, 0.72, 0.28), None),
    'SignAccent':         ((0.350, 0.850, 0.680), 0.15, 0.00, (0.60, 1.85, 1.38), None),
    'TowerWarm':          ((0.950, 0.720, 0.420), 0.15, 0.00, (1.80, 1.12, 0.48), None),
    'TowerCool':          ((0.680, 0.820, 0.980), 0.15, 0.00, (0.82, 1.22, 1.80), None),
    'LampHead':           ((1.000, 0.900, 0.720), 0.10, 0.00, (14.0, 11.2, 7.6), None),
    'SignalGreen':        ((0.100, 1.000, 0.250), 0.10, 0.00, (0.2, 13.0, 2.0), None),
    'SignalAmber':        ((1.000, 0.680, 0.050), 0.10, 0.00, (14.0, 8.2, 0.4), None),
    'SignalRed':          ((1.000, 0.100, 0.080), 0.10, 0.00, (14.0, 0.5, 0.2), None),
}

no_collision_keys = {
    'Paint', 'LampHead', 'SignalGreen', 'SignalAmber', 'SignalRed',
    'TowerWarm', 'TowerCool', 'Mullion', 'SignWarm', 'SignAccent',
    'SignStreet', 'PatioHeater', 'Cornice', 'StorefrontInterior',
    'PendantGlow', 'BannerRed', 'SignBlue', 'BCPlaceGlow', 'Water',
}
no_shadow_keys = {
    'Paint', 'LampHead', 'SignalGreen', 'SignalAmber', 'SignalRed',
    'Storefront', 'StorefrontInterior', 'PendantGlow', 'SignBlue',
    'BCPlaceGlow', 'Water', 'TowerWarm', 'TowerCool', 'SignWarm',
    'SignAccent', 'PatioHeater',
}
ism_keys = {'Slate', 'Awning', 'LampHead', 'SignalGreen', 'SignalAmber', 'SignalRed'}
tangent_uv_keys = {'Brick', 'Dock', 'Stone', 'Sand', 'Cornice', 'Plaster', 'Awning', 'Pole', 'Mullion', 'TreeTrunk'}


def material(k):
    mname = 'M_' + k
    # Drive33 Textures Upgrade + Drive42 live MPC_Weather dry/wet & NightFactor wiring
    if drive33 and (k in ('Road', 'Pavement', 'Brick', 'PlazaBrick', 'BridgeConcrete') or (drive42 and k in ('Dock', 'LampHead'))):
        p33 = output + '/' + mname
        if lib.does_asset_exist(p33):
            return u.load_asset(p33)
        if k == 'Road':
            return pbr_shaders.build_wet_road_material(
                mname, output, imported_tex['asphalt'],
                tint_rgb=(0.24, 0.25, 0.28), rough_mul=0.52,
                puddle_scale=0.0016, puddle_rough=0.03, ripple_strength=0.14,
                specular=0.78, used_with_ism=False, used_with_nanite=False,
                weather_mpc=weather_mpc,
            )
        if k == 'BridgeConcrete' and 'bridge_concrete' in imported_tex:
            return pbr_shaders.build_pbr_material(
                mname, output, imported_tex['bridge_concrete'],
                tint_rgb=(0.34, 0.34, 0.33), rough_mul=0.66, metallic=0.0, specular=0.56, uv_scale=1.1,
            )
        if k == 'PlazaBrick':
            return pbr_shaders.build_pbr_material(
                mname, output, imported_tex['brick'],
                tint_rgb=(0.64, 0.38, 0.30), rough_mul=0.56, metallic=0.0, specular=0.72, puddle_cfg=(0.0032, 0.12), uv_scale=1.15,
                weather_mpc=weather_mpc,
            )
        if k == 'LampHead':
            base_rgb, rough_val, metal_val, emissive_rgb, spec_val = mat_specs[k]
            lmat = tools.create_asset(mname, output, u.Material, u.MaterialFactoryNew())
            lc_c = edit.create_material_expression(lmat, u.MaterialExpressionConstant3Vector, -420, -100)
            lc_c.set_editor_property('constant', u.LinearColor(*base_rgb, 1.0))
            edit.connect_material_property(lc_c, '', u.MaterialProperty.MP_BASE_COLOR)
            lc_r = edit.create_material_expression(lmat, u.MaterialExpressionConstant, -420, 120)
            lc_r.set_editor_property('r', rough_val)
            edit.connect_material_property(lc_r, '', u.MaterialProperty.MP_ROUGHNESS)
            if emissive_rgb:
                lc_e = edit.create_material_expression(lmat, u.MaterialExpressionConstant3Vector, -420, 260)
                lc_e.set_editor_property('constant', u.LinearColor(*emissive_rgb, 1.0))
                lc_e_out = pbr_shaders.scale_emissive_by_night(lmat, lc_e, weather_mpc, day_floor=0.06, x=-120, y=260)
                edit.connect_material_property(lc_e_out, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
            set_opt(lmat, 'used_with_instanced_static_meshes', True)
            set_opt(lmat, 'used_with_nanite', True)
            assert lib.save_loaded_asset(lmat, False)
            return lmat
        role, tint_rgb, rough_mul, metallic, specular, puddle_cfg, uv_scale = pbr_shaders.PBR_PRESETS[k]
        return pbr_shaders.build_pbr_material(
            mname, output, imported_tex[role],
            tint_rgb=tint_rgb, rough_mul=rough_mul, metallic=metallic, specular=specular, puddle_cfg=puddle_cfg, uv_scale=uv_scale,
            weather_mpc=weather_mpc,
        )
    path = folder + '/' + mname
    if lib.does_asset_exist(path):
        return u.load_asset(path)

    if k == 'Road':
        return pbr_shaders.build_wet_road_material(
            mname, folder, imported_tex['asphalt'],
            tint_rgb=(0.24, 0.25, 0.28), rough_mul=0.52,
            puddle_scale=0.0016, puddle_rough=0.03, ripple_strength=0.14,
            specular=0.78, used_with_ism=False, used_with_nanite=False,
        )
    if k == 'Slate':
        return pbr_shaders.build_glass_tower_material(
            mname, folder,
            used_with_ism=True, used_with_nanite=True,
        )
    if k == 'Paint':
        return pbr_shaders.build_worn_paint_material(
            mname, folder,
            asphalt_tex_set=imported_tex['asphalt'],
            used_with_ism=False, used_with_nanite=False,
        )
    if k == 'PlazaBrick':
        return pbr_shaders.build_pbr_material(
            mname, folder, imported_tex['brick'],
            tint_rgb=(0.64, 0.38, 0.30), rough_mul=0.56,
            metallic=0.0, specular=0.72, puddle_cfg=(0.0032, 0.12),
            uv_scale=1.15, used_with_ism=False, used_with_nanite=False,
        )
    if k in pbr_shaders.PBR_PRESETS:
        role, tint_rgb, rough_mul, metallic, specular, puddle_cfg, uv_scale = pbr_shaders.PBR_PRESETS[k]
        use_ism = (k in ism_keys)
        return pbr_shaders.build_pbr_material(
            mname, folder, imported_tex[role],
            tint_rgb=tint_rgb, rough_mul=rough_mul,
            metallic=metallic, specular=specular,
            puddle_cfg=puddle_cfg, uv_scale=uv_scale,
            used_with_ism=use_ism, used_with_nanite=use_ism,
        )

    base_rgb, rough_val, metal_val, emissive_rgb, spec_val = mat_specs[k]
    mat = tools.create_asset(mname, folder, u.Material, u.MaterialFactoryNew())

    color = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, -100)
    color.set_editor_property('constant', u.LinearColor(*base_rgb, 1.0))
    edit.connect_material_property(color, '', u.MaterialProperty.MP_BASE_COLOR)

    if metal_val > 0.0:
        metal = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 60)
        metal.set_editor_property('r', metal_val)
        edit.connect_material_property(metal, '', u.MaterialProperty.MP_METALLIC)

    rough = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 180)
    rough.set_editor_property('r', rough_val)
    edit.connect_material_property(rough, '', u.MaterialProperty.MP_ROUGHNESS)

    if spec_val is not None:
        spec = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 300)
        spec.set_editor_property('r', spec_val)
        edit.connect_material_property(spec, '', u.MaterialProperty.MP_SPECULAR)

    if emissive_rgb:
        emis = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 420)
        emis.set_editor_property('constant', u.LinearColor(*emissive_rgb, 1.0))
        edit.connect_material_property(emis, '', u.MaterialProperty.MP_EMISSIVE_COLOR)

    if k in ism_keys:
        set_opt(mat, 'used_with_instanced_static_meshes', True)
        set_opt(mat, 'used_with_nanite', True)

    assert lib.save_loaded_asset(mat, False)
    return mat


# Ensure core ISM / dynamic materials exist before spawning cook refs
for k_extra in ('Slate', 'Awning', 'LampHead', 'SignalGreen', 'SignalAmber', 'SignalRed', 'Plaster'):
    material(k_extra)

rain_mat_path = folder + '/M_RainStreak'
if not lib.does_asset_exist(rain_mat_path):
    rmat = tools.create_asset('M_RainStreak', folder, u.Material, u.MaterialFactoryNew())
    set_opt(rmat, 'blend_mode', u.BlendMode.BLEND_ADDITIVE)
    set_opt(rmat, 'shading_model', u.MaterialShadingModel.MSM_UNLIT)
    set_opt(rmat, 'used_with_instanced_static_meshes', True)
    remis = edit.create_material_expression(rmat, u.MaterialExpressionConstant3Vector, -360, 0)
    remis.set_editor_property('constant', u.LinearColor(0.14, 0.18, 0.24, 1.0))
    edit.connect_material_property(remis, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert lib.save_loaded_asset(rmat, False)


# 3. Build static meshes with clean undistorted world-scale UVs
def build_mesh_asset(asset_path, k, d, enable_collision):
    if lib.does_asset_exist(asset_path):
        return u.load_asset(asset_path)
    buf = u.GeometryScriptSimpleMeshBuffers()
    if d.get('uv'):
        buf.vertices = [u.Vector(*v) for v in d['v']]
        buf.triangles = [u.IntVector(*t) for t in d['t']]
        buf.uv0 = [u.Vector2D(*uv) for uv in d['uv']]
    elif k in tangent_uv_keys:
        # Per-face tangent UVs so brick courses, timber planks, concrete walls & brushed steel never stretch
        tile = 240.0 if k in ('Brick', 'Dock') else (300.0 if k in ('Stone', 'Sand', 'Plaster') else 220.0)
        vs = d['v']
        out_v, out_t, out_uv = [], [], []
        for i0, i1, i2 in d['t']:
            a, b, c = vs[i0], vs[i1], vs[i2]
            e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            nx = e1[1] * e2[2] - e1[2] * e2[1]
            ny = e1[2] * e2[0] - e1[0] * e2[2]
            nz = e1[0] * e2[1] - e1[1] * e2[0]
            nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx, ny, nz = nx / nl, ny / nl, nz / nl
            base_i = len(out_v)
            if abs(nz) > 0.65:
                for p in (a, b, c):
                    out_v.append(u.Vector(*p))
                    out_uv.append(u.Vector2D(p[0] / tile, p[1] / tile))
            else:
                hl = math.hypot(nx, ny) or 1.0
                tx, ty = -ny / hl, nx / hl
                for p in (a, b, c):
                    out_v.append(u.Vector(*p))
                    out_uv.append(u.Vector2D((p[0] * tx + p[1] * ty) / tile, p[2] / tile))
            out_t.append(u.IntVector(base_i, base_i + 1, base_i + 2))
        buf.vertices = out_v
        buf.triangles = out_t
        buf.uv0 = out_uv
    else:
        tile = 340.0 if k == 'Road' else (280.0 if k == 'Pavement' else (220.0 if k == 'PlazaBrick' else 400.0))
        buf.vertices = [u.Vector(*v) for v in d['v']]
        buf.triangles = [u.IntVector(*t) for t in d['t']]
        buf.uv0 = [u.Vector2D(x / tile, y / tile) for x, y, z in d['v']]

    dm = u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, buf)
    u.GeometryScript_Normals.set_per_face_normals(dm)
    opts = u.GeometryScriptCreateNewStaticMeshAssetOptions()
    opts.enable_collision = enable_collision
    opts.collision_mode = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
    opts.enable_nanite = False
    sm, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, asset_path, opts)
    assert sm, status
    assert lib.save_loaded_asset(sm, False)
    return sm


# Drive11 pure-Python geometry trimming helpers (zero external deps inside UE Python)
BLOCKING_POLES_M = [
    (-158.9, -156.4),
    (204.7, -509.8),
    (273.9, -425.7),
    (192.6, -508.4),
    (-273.5, -23.4),
    (72.9, -390.7),
    (-43.0, -273.6),
]
ORPHAN_LAMPS_M = [(204.7, -509.8), (-273.5, -23.4)]


def _pt_seg_dist_sq(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    qx, qy = ax + t * dx, ay + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def _pt_in_poly(px, py, ring):
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _build_overlap_trimmer(root_path, shell_ids, margin_m=2.5):
    """Build triangle trimmer stripping geometry inside landmark shell polygons + margin."""
    id_set = {str(sid) for sid in shell_ids}
    shells = json.loads((root_path / 'Tools/Downtown/shells.json').read_text(encoding='utf8'))
    polys = []
    m2 = margin_m * margin_m
    for s in shells:
        if str(s.get('id')) not in id_set:
            continue
        ring = s['outline']
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        polys.append((ring, min(xs) - margin_m, min(ys) - margin_m, max(xs) + margin_m, max(ys) + margin_m))

    def _hit(cx_m, cy_m):
        for ring, x0, y0, x1, y1 in polys:
            if cx_m < x0 or cx_m > x1 or cy_m < y0 or cy_m > y1:
                continue
            if _pt_in_poly(cx_m, cy_m, ring):
                return True
            for idx in range(len(ring) - 1):
                ax, ay = ring[idx]
                bx, by = ring[idx + 1]
                if _pt_seg_dist_sq(cx_m, cy_m, ax, ay, bx, by) <= m2:
                    return True
        return False

    def trim_mesh(d):
        if not polys or not d.get('t'):
            return None, 0
        vs = d['v']
        ts = d['t']
        uvs = d.get('uv')
        kept = []
        for t in ts:
            i0, i1, i2 = t
            cx_m = (vs[i0][0] + vs[i1][0] + vs[i2][0]) / 300.0
            cy_m = (vs[i0][1] + vs[i1][1] + vs[i2][1]) / 300.0
            if not _hit(cx_m, cy_m):
                kept.append(t)
        removed = len(ts) - len(kept)
        if removed == 0:
            return None, 0
        remap = {}
        out_v = []
        out_uv = [] if uvs else None
        out_t = []
        for i0, i1, i2 in kept:
            nt = []
            for idx in (i0, i1, i2):
                ni = remap.get(idx)
                if ni is None:
                    ni = len(out_v)
                    remap[idx] = ni
                    out_v.append(vs[idx])
                    if uvs:
                        out_uv.append(uvs[idx])
                nt.append(ni)
            out_t.append(nt)
        res = {'v': out_v, 't': out_t}
        if out_uv is not None:
            res['uv'] = out_uv
        return res, removed

    u.log(f'DRIVE11 overlap trimmer ready: {len(polys)} shells (margin={margin_m}m)')
    return trim_mesh


def _strip_near_components(d, centers_m, radius_m=1.2):
    """Remove connected mesh components having any vertex within radius_m XY of centers_m."""
    from collections import defaultdict, deque

    vs = d['v']
    ts = d['t']
    uvs = d.get('uv')
    v2t = defaultdict(list)
    for ti, (a, b, c) in enumerate(ts):
        v2t[a].append(ti)
        v2t[b].append(ti)
        v2t[c].append(ti)
    seen = [False] * len(ts)
    drop_tri = [False] * len(ts)
    r2 = radius_m * radius_m
    dropped_comps = 0
    for ti in range(len(ts)):
        if seen[ti]:
            continue
        q = deque([ti])
        seen[ti] = True
        comp = []
        hit = False
        while q:
            cur = q.popleft()
            comp.append(cur)
            for vi in ts[cur]:
                if not hit:
                    vx = vs[vi][0] / 100.0
                    vy = vs[vi][1] / 100.0
                    for px, py in centers_m:
                        if (vx - px) ** 2 + (vy - py) ** 2 <= r2:
                            hit = True
                            break
                for nb in v2t[vi]:
                    if not seen[nb]:
                        seen[nb] = True
                        q.append(nb)
        if hit:
            dropped_comps += 1
            for cur in comp:
                drop_tri[cur] = True
    kept = [t for ti, t in enumerate(ts) if not drop_tri[ti]]
    removed = len(ts) - len(kept)
    if removed == 0:
        return d, 0, 0
    remap = {}
    out_v = []
    out_uv = [] if uvs else None
    out_t = []
    for i0, i1, i2 in kept:
        nt = []
        for idx in (i0, i1, i2):
            ni = remap.get(idx)
            if ni is None:
                ni = len(out_v)
                remap[idx] = ni
                out_v.append(vs[idx])
                if uvs:
                    out_uv.append(uvs[idx])
            nt.append(ni)
        out_t.append(nt)
    res = {'v': out_v, 't': out_t}
    if out_uv is not None:
        res['uv'] = out_uv
    return res, removed, dropped_comps


trim_landmarks = None
if drive11:
    import import_landmarks11

    lm_info = import_landmarks11.install(root, output, build_mesh_asset, spawn, material, skip_bridges=drive31)
    trim_landmarks = _build_overlap_trimmer(root, lm_info.get('overlap_shell_ids', []), margin_m=2.5)

if fronts:
    import build_fronts

    if drive11:
        build_fronts.ensure_parallax_materials(root, front_folder, output, fronts_pbr=drive36)
    overrides = {}
    if pilot:
        import import_mainland

        overrides = import_mainland.install(root, output, build_mesh_asset, spawn, material)
    corridor_trim = None
    if drive34:
        import import_corridors

        c_paths = [root / 'Tools/Downtown/corridors34.json']
        if drive35:
            c_paths.append(root / 'Tools/Downtown/corridors35.json')
        if drive37:
            c_paths.append(root / 'Tools/Downtown/corridors37.json')
        if drive38:
            c_paths.append(root / 'Tools/Downtown/corridors38.json')
        if drive39:
            c_paths.append(root / 'Tools/Downtown/corridors39.json')
        corridor_trim = import_corridors.build_trim_mesh_fn(c_paths)
    build_fronts.install(
        root, front_folder, build_mesh_asset, spawn, overrides, output,
        parallax=drive11,
        trim_fn=trim_landmarks,
        corridor_trim_fn=corridor_trim,
        balcony_draw_dist=float(globals().get('BALCONY_DRAW_DIST', 38000.0 if drive12 else 52000.0)),
        rooms_draw_dist=float(globals().get('ROOMS_DRAW_DIST', 46000.0 if drive12 else 59000.0)),
        shop_draw_dist=float(globals().get('SHOP_DRAW_DIST', 34000.0 if drive12 else 48000.0)),
        merge_balconies=drive12,
        fronts_pbr=drive36,
    )

# District + Hero Facades + Helmcken Plaza meshes
for k, d in data['meshes'].items():
    if not d['t']:
        continue
    if drive11 and k == 'TreeCanopy':
        u.log('DRIVE11 skipping blocky TreeCanopy (replaced by FoliageCard_*)')
        continue
    u.log('FirstDrive creating ' + k)
    if drive11 and k == 'Road':
        mat = pbr_shaders.build_wet_road_material(
            'M_Road', output, imported_tex['asphalt'],
            tint_rgb=(0.24, 0.25, 0.28), rough_mul=0.52,
            puddle_scale=0.0016, puddle_rough=0.03, ripple_strength=0.14,
            specular=0.78, used_with_ism=False, used_with_nanite=False,
            weather_mpc=weather_mpc,
        )
    else:
        mat = material(k)
    has_col = k not in no_collision_keys
    mesh_dir = base_map if expanded and k in ('Road', 'Pavement') else folder
    if drive11 and k == 'Pole':
        d, rem_t, rem_c = _strip_near_components(d, BLOCKING_POLES_M, radius_m=1.2)
        mesh_dir = output
        u.log(f'DRIVE11 stripped blocking perimeter poles: {rem_c} components ({rem_t} tris)')
    elif drive11 and k == 'LampHead':
        d, rem_t, rem_c = _strip_near_components(d, ORPHAN_LAMPS_M, radius_m=2.5)
        if rem_t:
            mesh_dir = output
            u.log(f'DRIVE11 stripped orphaned lamp globes: {rem_c} components ({rem_t} tris)')
    sm = build_mesh_asset(mesh_dir + '/SM_' + k, k, d, has_col)
    a = spawn(u.StaticMeshActor, k)
    c = a.static_mesh_component
    c.set_static_mesh(sm)
    c.set_material(0, mat)
    c.set_collision_profile_name('BlockAll' if has_col else 'NoCollision')
    c.set_editor_property('cast_shadow', k not in no_shadow_keys)

for k, d in data.get('extension', {}).items():
    has_col = k not in no_collision_keys
    ext_dir = base_map
    if drive11 and trim_landmarks is not None and k in ('Stone', 'Slate'):
        trimmed, rem_t = trim_landmarks(d)
        if trimmed is not None:
            d = trimmed
            ext_dir = output
            u.log(f'DRIVE11 trimmed City_{k} landmark overlaps: {rem_t} tris')
    sm = build_mesh_asset(ext_dir + '/SM_City_' + k, k, d, has_col)
    a = spawn(u.StaticMeshActor, 'City_' + k)
    c = a.static_mesh_component
    c.set_static_mesh(sm)
    c.set_material(0, material(k))
    c.set_collision_profile_name('BlockAll' if has_col else 'NoCollision')
    c.set_editor_property('cast_shadow', False)

if drive11:
    sd_payload = json.loads((root / 'Tools/Downtown/street_detail11.json').read_text(encoding='utf8'))
    sd_meshes = sd_payload['meshes']
    if drive12:
        # In Drive12, MistHalo12 from street_ground12 replaces oversized MistHalo orbs, and 480 m chunks merge 2x2 -> 960 m super-chunks
        sd_filtered = {k: v for k, v in sd_meshes.items() if not k.startswith('MistHalo_')}
        sd_meshes = build_fronts._merge_chunks_2x2(sd_filtered)
    sd_mats = {
        'MistHalo': pbr_shaders.build_mist_halo_material(tools, edit, lib, output),
        'BikeLaneGreen': pbr_shaders.build_bike_lane_material(tools, edit, lib, output),
        'TrolleyWire': pbr_shaders.build_trolley_wire_material(tools, edit, lib, output),
        'FoliageCard': (
            pbr_shaders.build_opaque_foliage_material(tools, edit, lib, output, 'M_FoliageOpaque')
            if drive12 else pbr_shaders.build_foliage_card_material(tools, edit, lib, output)
        ),
        'RoadMarkings': material('Paint'),
    }
    sd_draw = {
        'MistHalo': float(globals().get('MIST_DRAW_DIST', 30000.0 if drive12 else 42000.0)),
        'TrolleyWire': float(globals().get('WIRE_DRAW_DIST', 24000.0 if drive12 else 38000.0)),
        'BikeLaneGreen': 36000.0 if drive12 else 45000.0,
        'RoadMarkings': 36000.0 if drive12 else 45000.0,
        'FoliageCard': float(globals().get('FOLIAGE_DRAW_DIST', 26000.0 if drive12 else 35000.0)),
    }
    sd_spawned = 0
    for sd_key, sd_d in sd_meshes.items():
        if not sd_d.get('t'):
            continue
        sd_role = sd_key.split('_')[0]
        sm = build_mesh_asset(output + '/SM_SD_' + sd_key, sd_key, sd_d, False)
        a = spawn(u.StaticMeshActor, 'StreetDetail_' + sd_key)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, sd_mats[sd_role])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        c.set_editor_property('ld_max_draw_distance', sd_draw[sd_role])
        sd_spawned += 1
    u.log(f'STREET_DETAIL11_OK chunks={sd_spawned} merged={drive12} counts={sd_payload.get("counts", {})}')

if drive12:
    sg_payload = json.loads((root / 'Tools/Downtown/street_ground12.json').read_text(encoding='utf8'))
    m_halo12 = pbr_shaders.build_mist_halo_material(tools, edit, lib, output, 'M_MistHalo12', glow_rgb=(0.42, 0.30, 0.16), falloff_exp=2.8)
    m_fol_op = pbr_shaders.build_opaque_foliage_material(tools, edit, lib, output, 'M_FoliageOpaque', base_rgb=(0.014, 0.044, 0.019))
    sg_mats = {
        'OuterPole': material('Pole'),
        'OuterLampHead': material('LampHead'),
        'MistHalo12': m_halo12,
        'OuterSignalPole': material('Pole'),
        'OuterSignalGlow': material('SignalGreen'),
        'OuterSidewalk': material('Pavement'),
        'SeawallRail': material('Pole'),
        'SeawallGlobe': material('PendantGlow'),
        'WaterfrontTrunk': material('TreeTrunk'),
        'WaterfrontFoliage': m_fol_op,
        'BridgePier': material('Stone'),
    }
    sg_draw = {
        'OuterPole': 36000.0,
        'OuterLampHead': 38000.0,
        'MistHalo12': 30000.0,
        'OuterSignalPole': 36000.0,
        'OuterSignalGlow': 38000.0,
        'OuterSidewalk': 36000.0,
        'SeawallRail': 36000.0,
        'SeawallGlobe': 42000.0,
        'WaterfrontTrunk': 32000.0,
        'WaterfrontFoliage': 34000.0,
        'BridgePier': 110000.0,
    }
    sg_spawned = 0
    for sg_key, sg_d in sg_payload['meshes'].items():
        if not sg_d.get('t'):
            continue
        sg_role = sg_key.split('_')[0]
        if drive31 and sg_role == 'BridgePier':
            continue
        if drive43 and sg_role in ('WaterfrontFoliage', 'WaterfrontTrunk'):
            continue
        is_cam_rail = (drive41 and sg_role == 'SeawallRail')
        sm = build_mesh_asset(output + '/SM_SG12_' + sg_key, sg_key, sg_d, is_cam_rail)
        a = spawn(u.StaticMeshActor, 'StreetGround12_' + sg_key)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, sg_mats[sg_role])
        if is_cam_rail:
            # Camera-only blocker: vehicle physics completely ignore SeawallRail while ChaseCam lifts smoothly above it!
            c.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
            c.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
            c.set_collision_response_to_channel(u.CollisionChannel.ECC_CAMERA, u.CollisionResponseType.ECR_BLOCK)
        else:
            c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        c.set_editor_property('ld_max_draw_distance', sg_draw[sg_role])
        sg_spawned += 1
    u.log(f'STREET_GROUND12_OK chunks={sg_spawned} stats={sg_payload.get("stats", {})}')

    # Softened glassy rain streak material + subtle additive headlight mist cone material in output folder
    rain12_path = output + '/M_RainStreak'
    if not lib.does_asset_exist(rain12_path):
        rmat12 = tools.create_asset('M_RainStreak', output, u.Material, u.MaterialFactoryNew())
        set_opt(rmat12, 'blend_mode', u.BlendMode.BLEND_ADDITIVE)
        set_opt(rmat12, 'shading_model', u.MaterialShadingModel.MSM_UNLIT)
        set_opt(rmat12, 'used_with_instanced_static_meshes', True)
        remis12 = edit.create_material_expression(rmat12, u.MaterialExpressionConstant3Vector, -360, 0)
        remis12.set_editor_property('constant', u.LinearColor(0.052, 0.070, 0.105, 1.0))
        edit.connect_material_property(remis12, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert lib.save_loaded_asset(rmat12, False)
    pbr_shaders.build_headlight_cone_material(tools, edit, lib, output, 'M_HeadlightCone')

if drive13:
    d13_src = root / 'Tools/Downtown'
    d13_payload = json.loads((d13_src / 'districts13.json').read_text(encoding='utf8'))
    if not lib.does_asset_exist(output + '/T_District13'):
        t13 = u.AssetImportTask()
        t13.filename = str(d13_src / 'T_District13.png')
        t13.destination_path = output
        t13.destination_name = 'T_District13'
        t13.automated = True
        t13.save = True
        tools.import_asset_tasks([t13])
    tex13 = u.load_asset(output + '/T_District13')
    assert tex13
    tex13.set_editor_property('never_stream', True)
    assert lib.save_loaded_asset(tex13, False)

    def _make_d13_const_mat(mname, base_rgb, rough, metal=0.0, emis_rgb=None, two_sided=False):
        if lib.does_asset_exist(output + '/' + mname):
            return u.load_asset(output + '/' + mname)
        m = tools.create_asset(mname, output, u.Material, u.MaterialFactoryNew())
        if two_sided:
            set_opt(m, 'two_sided', True)
        bc = edit.create_material_expression(m, u.MaterialExpressionConstant3Vector, -420, -100)
        bc.set_editor_property('constant', u.LinearColor(*base_rgb, 1.0))
        edit.connect_material_property(bc, '', u.MaterialProperty.MP_BASE_COLOR)
        rc = edit.create_material_expression(m, u.MaterialExpressionConstant, -420, 40)
        rc.set_editor_property('r', rough)
        edit.connect_material_property(rc, '', u.MaterialProperty.MP_ROUGHNESS)
        if metal > 0.0:
            mc = edit.create_material_expression(m, u.MaterialExpressionConstant, -420, 140)
            mc.set_editor_property('r', metal)
            edit.connect_material_property(mc, '', u.MaterialProperty.MP_METALLIC)
        if emis_rgb:
            ec = edit.create_material_expression(m, u.MaterialExpressionConstant3Vector, -420, 260)
            ec.set_editor_property('constant', u.LinearColor(*emis_rgb, 1.0))
            if drive42 and weather_mpc is not None and mname in ('M_WestCoastGlow', 'M_LionsGateGlow'):
                ec = pbr_shaders.scale_emissive_by_night(m, ec, weather_mpc, day_floor=0.06, x=-120, y=260)
            edit.connect_material_property(ec, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert lib.save_loaded_asset(m, False)
        return m

    # Illuminated marquee/clock/transit ad shader on T_District13
    m_marq_path = output + '/M_MarqueeSign'
    if lib.does_asset_exist(m_marq_path):
        m_marq = u.load_asset(m_marq_path)
    else:
        m_marq = tools.create_asset('M_MarqueeSign', output, u.Material, u.MaterialFactoryNew())
        set_opt(m_marq, 'two_sided', True)
        ts = edit.create_material_expression(m_marq, u.MaterialExpressionTextureSample, -520, -120)
        ts.set_editor_property('texture', tex13)
        edit.connect_material_property(ts, '', u.MaterialProperty.MP_BASE_COLOR)
        em = pbr_shaders._binary(m_marq, u.MaterialExpressionMultiply, ts, pbr_shaders._const(m_marq, 1.45, -480, 120), -200, 80)
        edit.connect_material_property(em, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        edit.connect_material_property(pbr_shaders._const(m_marq, 0.22, -200, 220), '', u.MaterialProperty.MP_ROUGHNESS)
        assert lib.save_loaded_asset(m_marq, False)

    m_gt_brick = pbr_shaders.build_pbr_material(
        'M_GastownBrickRoad', output, imported_tex['brick'],
        tint_rgb=(0.46, 0.24, 0.19), rough_mul=0.38,
        metallic=0.0, specular=0.78, puddle_cfg=(0.0028, 0.05),
        uv_scale=1.25, used_with_ism=False, used_with_nanite=False,
        weather_mpc=weather_mpc,
    )
    m_steam = pbr_shaders.build_steam_plume_material(tools, edit, lib, output, 'M_SteamPlume')
    m_fol13 = pbr_shaders.build_opaque_foliage_material(tools, edit, lib, output, 'M_FoliageOpaque', base_rgb=(0.014, 0.044, 0.019))

    d13_mats = {
        'MarqueeFrame':    _make_d13_const_mat('M_MarqueeFrame', (0.04, 0.045, 0.055), 0.28, metal=0.65),
        'MarqueeSign':     m_marq,
        'NeonRed':         _make_d13_const_mat('M_NeonRed', (1.0, 0.12, 0.16), 0.10, emis_rgb=(8.5, 0.55, 0.75), two_sided=True),
        'NeonCyan':        _make_d13_const_mat('M_NeonCyan', (0.10, 0.92, 1.0), 0.10, emis_rgb=(0.45, 7.0, 9.0), two_sided=True),
        'NeonMagenta':     _make_d13_const_mat('M_NeonMagenta', (1.0, 0.16, 0.72), 0.10, emis_rgb=(7.8, 0.55, 5.0), two_sided=True),
        'NeonGold':        _make_d13_const_mat('M_NeonGold', (1.0, 0.74, 0.22), 0.10, emis_rgb=(8.2, 4.8, 1.1), two_sided=True),
        'RobsonGlow':      _make_d13_const_mat('M_RobsonGlow', (1.0, 0.94, 0.84), 0.12, emis_rgb=(4.2, 3.8, 3.0), two_sided=True),
        'GastownBrickRoad': m_gt_brick,
        'GastownIron':     _make_d13_const_mat('M_GastownIron', (0.025, 0.030, 0.032), 0.34, metal=0.72),
        'GastownGlobe':    _make_d13_const_mat('M_GastownGlobe', (1.0, 0.82, 0.44), 0.12, emis_rgb=(7.5, 4.6, 1.4)),
        'SteamClockBrass': _make_d13_const_mat('M_SteamClockBrass', (0.72, 0.50, 0.18), 0.26, metal=0.85),
        'SteamPlume':      m_steam,
        'WestEndTrunk':    material('TreeTrunk'),
        'WestEndFoliage':  m_fol13,
    }
    d13_draw = {
        'MarqueeFrame': 42000.0, 'MarqueeSign': 46000.0, 'NeonRed': 54000.0, 'NeonCyan': 54000.0,
        'NeonMagenta': 54000.0, 'NeonGold': 54000.0, 'RobsonGlow': 38000.0,
        'GastownBrickRoad': 42000.0, 'GastownIron': 36000.0, 'GastownGlobe': 44000.0,
        'SteamClockBrass': 38000.0, 'SteamPlume': 42000.0, 'WestEndTrunk': 32000.0, 'WestEndFoliage': 34000.0,
    }
    d13_spawned = 0
    for dk, dd in d13_payload['meshes'].items():
        if not dd.get('t'):
            continue
        drole = dk.split('_')[0]
        sm = build_mesh_asset(output + '/SM_D13_' + dk, dk, dd, False)
        a = spawn(u.StaticMeshActor, 'District13_' + dk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, d13_mats[drole])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        c.set_editor_property('ld_max_draw_distance', d13_draw[drole])
        d13_spawned += 1

    # 3 budgeted non-shadowed hero district accent lights (Vogue, Orpheum/Commodore, Gastown Steam Clock)
    sc_xy = d13_payload['counts']['steam_clock_xy']
    for lname, lpos, lcol, lint in [
        ('GranvilleNeonLight_Vogue', (440.0, -60780.0, 2400.0), u.Color(255, 110, 125, 255), 11000.0),
        ('GranvilleNeonLight_Orpheum', (13000.0, -66300.0, 2400.0), u.Color(255, 198, 110, 255), 11000.0),
        ('GastownSteamClockLight', (sc_xy[0] * 100.0, sc_xy[1] * 100.0, 1150.0), u.Color(255, 204, 128, 255), 9500.0),
    ]:
        pl = spawn(u.PointLight, lname, lpos)
        lc = pl.point_light_component
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        set_opt(lc, 'intensity_units', u.LightUnits.LUMENS)
        set_opt(lc, 'intensity', lint)
        set_opt(lc, 'attenuation_radius', 2600.0)
        set_opt(lc, 'light_color', lcol)
        set_opt(lc, 'cast_shadows', False)
    u.log(f'DISTRICTS13_OK chunks={d13_spawned} counts={d13_payload.get("counts", {})}')

if drive14:
    p14_payload = json.loads((root / 'Tools/Downtown/parked14.json').read_text(encoding='utf8'))
    p14_mats = {
        'CurbGrate':       material('Pole'),
        'BikeRack':        material('Pole'),
        'PatioUmbrella':   material('BannerRed'),
        'PatioHeaterGlow': material('PatioHeater'),
    }
    p14_draw = {'CurbGrate': 22000.0, 'BikeRack': 28000.0, 'PatioUmbrella': 32000.0, 'PatioHeaterGlow': 34000.0}
    p14_spawned = 0
    for pk, pd in p14_payload['meshes'].items():
        if not pd.get('t'):
            continue
        prole = pk.split('_')[0]
        sm = build_mesh_asset(output + '/SM_P14_' + pk, pk, pd, False)
        a = spawn(u.StaticMeshActor, 'CurbDetail14_' + pk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, p14_mats[prole])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        c.set_editor_property('ld_max_draw_distance', p14_draw[prole])
        p14_spawned += 1
    u.log(f'PARKED_CURB14_OK chunks={p14_spawned} counts={p14_payload.get("counts", {})}')

if drive15:
    s15_payload = json.loads((root / 'Tools/Downtown/skyline15.json').read_text(encoding='utf8'))

    def _make_s15_mat(mname, base_rgb, rough, metal=0.0, emis_rgb=None, two_sided=False):
        if lib.does_asset_exist(output + '/' + mname):
            return u.load_asset(output + '/' + mname)
        m = tools.create_asset(mname, output, u.Material, u.MaterialFactoryNew())
        if two_sided:
            set_opt(m, 'two_sided', True)
        bc = edit.create_material_expression(m, u.MaterialExpressionConstant3Vector, -420, -100)
        bc.set_editor_property('constant', u.LinearColor(*base_rgb, 1.0))
        edit.connect_material_property(bc, '', u.MaterialProperty.MP_BASE_COLOR)
        rc = edit.create_material_expression(m, u.MaterialExpressionConstant, -420, 40)
        rc.set_editor_property('r', rough)
        edit.connect_material_property(rc, '', u.MaterialProperty.MP_ROUGHNESS)
        if metal > 0.0:
            mc = edit.create_material_expression(m, u.MaterialExpressionConstant, -420, 140)
            mc.set_editor_property('r', metal)
            edit.connect_material_property(mc, '', u.MaterialProperty.MP_METALLIC)
        if emis_rgb:
            ec = edit.create_material_expression(m, u.MaterialExpressionConstant3Vector, -420, 260)
            ec.set_editor_property('constant', u.LinearColor(*emis_rgb, 1.0))
            if drive42 and weather_mpc is not None and mname in ('M_WestCoastGlow', 'M_LionsGateGlow'):
                ec = pbr_shaders.scale_emissive_by_night(m, ec, weather_mpc, day_floor=0.06, x=-120, y=260)
            edit.connect_material_property(ec, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert lib.save_loaded_asset(m, False)
        return m

    s15_mats = {
        'CanadaPlace_Pier':    _make_s15_mat('M_CanadaPlacePier', (0.14, 0.15, 0.17), 0.65),
        'CanadaPlace_Sails':   _make_s15_mat('M_CanadaPlaceSail', (0.92, 0.96, 1.0), 0.25, emis_rgb=(1.45, 1.75, 2.25), two_sided=True),
        'CanadaPlace_Glass':   _make_s15_mat('M_CanadaPlaceGlass', (0.14, 0.28, 0.38), 0.12, metal=0.45, emis_rgb=(0.45, 0.62, 0.78)),
        'HarbourCentre_Body':  _make_s15_mat('M_HarbourBody', (0.12, 0.13, 0.15), 0.58),
        'HarbourCentre_Glass': _make_s15_mat('M_HarbourGlass', (0.08, 0.16, 0.24), 0.14, metal=0.40, emis_rgb=(0.24, 0.34, 0.48)),
        'HarbourCentre_Glow':  _make_s15_mat('M_HarbourGlow', (1.0, 0.84, 0.54), 0.12, emis_rgb=(5.8, 4.1, 1.9)),
        'NorthShore_Near':     pbr_shaders.build_mountain_material('M_NorthShoreNear', output, imported_tex.get('rock_cliff'), imported_tex.get('snow'), is_far=False) if drive42 else (pbr_shaders.build_pbr_material('M_NorthShoreNear', output, imported_tex['rock_cliff'], tint_rgb=(0.06, 0.085, 0.115), rough_mul=0.92, specular=0.35, uv_scale=0.12, emissive_rgb=(0.014, 0.022, 0.036), two_sided=True) if (drive33 and 'rock_cliff' in imported_tex) else _make_s15_mat('M_NorthShoreNear', (0.018, 0.032, 0.052), 0.92, emis_rgb=(0.008, 0.015, 0.028), two_sided=True)),
        'NorthShore_Far':      pbr_shaders.build_mountain_material('M_NorthShoreFar', output, imported_tex.get('rock_cliff'), imported_tex.get('snow'), is_far=True) if drive42 else (pbr_shaders.build_pbr_material('M_NorthShoreFar', output, imported_tex['rock_cliff'], tint_rgb=(0.09, 0.12, 0.16), rough_mul=0.95, specular=0.30, uv_scale=0.09, emissive_rgb=(0.022, 0.034, 0.056), two_sided=True) if (drive33 and 'rock_cliff' in imported_tex) else _make_s15_mat('M_NorthShoreFar', (0.030, 0.050, 0.082), 0.95, emis_rgb=(0.016, 0.028, 0.052), two_sided=True)),
    }
    s15_spawned = 0
    for sk, sd in s15_payload['meshes'].items():
        if not sd.get('t'):
            continue
        if drive42 and sk in ('NorthShore_Near', 'NorthShore_Far'):
            mpath = output + '/SM_S15_' + sk
            if lib.does_asset_exist(mpath):
                sm = u.load_asset(mpath)
            else:
                mbuf = u.GeometryScriptSimpleMeshBuffers()
                mbuf.vertices = [u.Vector(*v) for v in sd['v']]
                mbuf.triangles = [u.IntVector(*t) for t in sd['t']]
                mbuf.uv0 = [u.Vector2D(*uv) for uv in sd['uv']]
                mdm = u.DynamicMesh()
                u.GeometryScript_MeshEdits.append_buffers_to_mesh(mdm, mbuf)
                try:
                    u.GeometryScript_Normals.recompute_normals(mdm, u.GeometryScriptCalculateNormalsOptions())
                except Exception:
                    u.GeometryScript_Normals.set_per_face_normals(mdm)
                mopts = u.GeometryScriptCreateNewStaticMeshAssetOptions()
                mopts.enable_collision = False
                mopts.enable_nanite = False
                sm, _ = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mdm, mpath, mopts)
                assert lib.save_loaded_asset(sm, False)
        else:
            sm = build_mesh_asset(output + '/SM_S15_' + sk, sk, sd, False)
        a = spawn(u.StaticMeshActor, 'Skyline15_' + sk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, s15_mats[sk])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        s15_spawned += 1
    u.log(f'SKYLINE15_OK actors={s15_spawned} stats={s15_payload.get("stats", {})}')

if drive16:
    wc_payload = json.loads((root / 'Tools/Downtown/westcoast16.json').read_text(encoding='utf8'))

    def _make_wc16_mat(mname, base_rgb, rough, metal=0.0, emis_rgb=None, two_sided=False):
        if lib.does_asset_exist(output + '/' + mname):
            return u.load_asset(output + '/' + mname)
        m = tools.create_asset(mname, output, u.Material, u.MaterialFactoryNew())
        if two_sided:
            set_opt(m, 'two_sided', True)
        bc = edit.create_material_expression(m, u.MaterialExpressionConstant3Vector, -420, -100)
        bc.set_editor_property('constant', u.LinearColor(*base_rgb, 1.0))
        edit.connect_material_property(bc, '', u.MaterialProperty.MP_BASE_COLOR)
        rc = edit.create_material_expression(m, u.MaterialExpressionConstant, -420, 40)
        rc.set_editor_property('r', rough)
        edit.connect_material_property(rc, '', u.MaterialProperty.MP_ROUGHNESS)
        if metal > 0.0:
            mc = edit.create_material_expression(m, u.MaterialExpressionConstant, -420, 140)
            mc.set_editor_property('r', metal)
            edit.connect_material_property(mc, '', u.MaterialProperty.MP_METALLIC)
        if emis_rgb:
            ec = edit.create_material_expression(m, u.MaterialExpressionConstant3Vector, -420, 260)
            ec.set_editor_property('constant', u.LinearColor(*emis_rgb, 1.0))
            if drive42 and weather_mpc is not None and mname in ('M_WestCoastGlow', 'M_LionsGateGlow'):
                ec = pbr_shaders.scale_emissive_by_night(m, ec, weather_mpc, day_floor=0.06, x=-120, y=260)
            edit.connect_material_property(ec, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert lib.save_loaded_asset(m, False)
        return m

    m_bay_water = pbr_shaders.build_bay_water_material(tools, edit, lib, output, 'M_BayWater') if drive33 else _make_wc16_mat('M_BayWater', (0.012, 0.024, 0.044), 0.14, metal=0.10, emis_rgb=(0.004, 0.009, 0.018))
    wc_mats = {
        'Inukshuk_Stone':   pbr_shaders.build_pbr_material('M_InukshukStone', output, imported_tex['ashlar_stone'], tint_rgb=(0.44, 0.42, 0.39), rough_mul=0.72, specular=0.52, uv_scale=0.65) if (drive33 and 'ashlar_stone' in imported_tex) else _make_wc16_mat('M_InukshukStone', (0.28, 0.27, 0.25), 0.72),
        'WestCoast_Metal':  material('Pole'),
        'WestCoast_Glow':   _make_wc16_mat('M_WestCoastGlow', (1.0, 0.88, 0.62), 0.10, emis_rgb=(8.0, 5.8, 2.6)),
        'WestCoast_Sand':   pbr_shaders.build_pbr_material('M_EnglishBaySand', output, imported_tex['beach_sand'], tint_rgb=(0.34, 0.29, 0.23), rough_mul=0.78, specular=0.58, uv_scale=0.45) if (drive33 and 'beach_sand' in imported_tex) else _make_wc16_mat('M_EnglishBaySand', (0.14, 0.12, 0.095), 0.85),
        'Freighter_Hull':   _make_wc16_mat('M_FreighterHull', (0.14, 0.035, 0.03), 0.55, metal=0.35),
        'Freighter_White':  _make_wc16_mat('M_FreighterWhite', (0.72, 0.74, 0.78), 0.45, emis_rgb=(0.06, 0.07, 0.09)),
        'Stanley_Trunk':    material('TreeTrunk'),
        'Stanley_Conifer':  pbr_shaders.build_pbr_material('M_StanleyConifer', output, imported_tex['forest_floor'], tint_rgb=(0.055, 0.135, 0.068), rough_mul=0.65, specular=0.42, uv_scale=1.2, two_sided=True) if (drive33 and 'forest_floor' in imported_tex) else _make_wc16_mat('M_StanleyConifer', (0.012, 0.038, 0.020), 0.48, two_sided=True),
        'Stanley_Ground':   pbr_shaders.build_pbr_material('M_StanleyGround', output, imported_tex['forest_floor'], tint_rgb=(0.068, 0.105, 0.062) if drive43 else (0.14, 0.20, 0.12), rough_mul=0.90 if drive43 else 0.84, specular=0.38 if drive43 else 0.42, uv_scale=0.32) if (drive33 and 'forest_floor' in imported_tex) else _make_wc16_mat('M_StanleyGround', (0.014, 0.030, 0.018), 0.88),
        'LionsGate_Green':  pbr_shaders.build_pbr_material('M_LionsGateGreen', output, imported_tex['painted_steel'], tint_rgb=(0.14, 0.36, 0.28), rough_mul=0.46, metallic=0.58, specular=0.68, uv_scale=0.85, emissive_rgb=(0.04, 0.11, 0.085), two_sided=True) if (drive33 and 'painted_steel' in imported_tex) else _make_wc16_mat('M_LionsGateGreen', (0.09, 0.26, 0.20), 0.42, metal=0.55, emis_rgb=(0.03, 0.09, 0.07), two_sided=True),
        'LionsGate_Deck':   _make_wc16_mat('M_LionsGateDeck', (0.12, 0.14, 0.15), 0.62),
        'LionsGate_Glow':   _make_wc16_mat('M_LionsGateGlow', (1.0, 0.96, 0.88), 0.08, emis_rgb=(16.0, 14.5, 11.5)),
        'Water_EnglishBay': m_bay_water,
        'Water_LostLagoon': m_bay_water,
    }
    wc_draw = {
        'Inukshuk_Stone': 140000.0, 'WestCoast_Metal': 140000.0, 'WestCoast_Glow': 220000.0,
        'WestCoast_Sand': 140000.0, 'Stanley_Trunk': 160000.0, 'Stanley_Conifer': 260000.0,
        'Stanley_Ground': 260000.0, 'Water_LostLagoon': 150000.0, 'Water_EnglishBay': 220000.0,
        'Freighter_Hull': 450000.0, 'Freighter_White': 450000.0,
        'LionsGate_Green': 550000.0, 'LionsGate_Deck': 550000.0, 'LionsGate_Glow': 550000.0,
    }
    wc_spawned = 0
    for wk, wd in wc_payload['meshes'].items():
        if not wd.get('t'):
            continue
        if drive22 and wk in ('Stanley_Trunk', 'Stanley_Conifer', 'Stanley_Ground'):
            continue
        sm = build_mesh_asset(output + '/SM_WC16_' + wk, wk, wd, False)
        a = spawn(u.StaticMeshActor, 'WestCoast16_' + wk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, wc_mats[wk])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        c.set_editor_property('ld_max_draw_distance', wc_draw.get(wk, 220000.0))
        wc_spawned += 1
    u.log(f'WESTCOAST16_OK actors={wc_spawned} stats={wc_payload.get("stats", {})}')

if drive17:
    sc17_payload = json.loads((root / 'Tools/Downtown/skyline_crowns17.json').read_text(encoding='utf8'))

    def _make_sc17_mat(mname, base_rgb, rough, metal=0.0, emis_rgb=None, two_sided=False):
        if lib.does_asset_exist(output + '/' + mname):
            return u.load_asset(output + '/' + mname)
        m = tools.create_asset(mname, output, u.Material, u.MaterialFactoryNew())
        if two_sided:
            set_opt(m, 'two_sided', True)
        bc = edit.create_material_expression(m, u.MaterialExpressionConstant3Vector, -420, -100)
        bc.set_editor_property('constant', u.LinearColor(*base_rgb, 1.0))
        edit.connect_material_property(bc, '', u.MaterialProperty.MP_BASE_COLOR)
        rc = edit.create_material_expression(m, u.MaterialExpressionConstant, -420, 40)
        rc.set_editor_property('r', rough)
        edit.connect_material_property(rc, '', u.MaterialProperty.MP_ROUGHNESS)
        if metal > 0.0:
            mc = edit.create_material_expression(m, u.MaterialExpressionConstant, -420, 140)
            mc.set_editor_property('r', metal)
            edit.connect_material_property(mc, '', u.MaterialProperty.MP_METALLIC)
        if emis_rgb:
            ec = edit.create_material_expression(m, u.MaterialExpressionConstant3Vector, -420, 260)
            ec.set_editor_property('constant', u.LinearColor(*emis_rgb, 1.0))
            if drive42 and weather_mpc is not None and mname in ('M_WestCoastGlow', 'M_LionsGateGlow'):
                ec = pbr_shaders.scale_emissive_by_night(m, ec, weather_mpc, day_floor=0.06, x=-120, y=260)
            edit.connect_material_property(ec, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert lib.save_loaded_asset(m, False)
        return m

    sc17_mats = {
        'CrownStone':        _make_sc17_mat('M_CrownStone', (0.14, 0.145, 0.16), 0.65),
        'CrownGlass':        _make_sc17_mat('M_CrownGlass', (0.09, 0.18, 0.28), 0.10, metal=0.45, emis_rgb=(0.24, 0.42, 0.62)),
        'CrownMetal':        _make_sc17_mat('M_CrownMetal', (0.04, 0.045, 0.055), 0.34, metal=0.72),
        'CrownGlow':         _make_sc17_mat('M_CrownGlow', (0.94, 0.92, 0.86), 0.10, emis_rgb=(4.6, 4.2, 3.4)),
        'AviationRed':       _make_sc17_mat('M_AviationRed', (1.0, 0.06, 0.05), 0.10, emis_rgb=(16.0, 0.6, 0.4)),
        'HeroCrown_Stone':   _make_sc17_mat('M_HeroCrownStone', (0.34, 0.24, 0.18), 0.58, emis_rgb=(0.08, 0.05, 0.03)),
        'HeroCrown_Glass':   _make_sc17_mat('M_HeroCrownGlass', (0.10, 0.24, 0.36), 0.08, metal=0.48, emis_rgb=(0.42, 0.64, 0.88)),
        'HeroCrown_Gold':    _make_sc17_mat('M_HeroCrownGold', (1.0, 0.84, 0.44), 0.16, metal=0.40, emis_rgb=(4.2, 3.0, 1.1)),
        'HeroCrown_Dark':    _make_sc17_mat('M_HeroCrownDark', (0.025, 0.028, 0.034), 0.26, metal=0.65),
        'HeroCrown_Emerald': _make_sc17_mat('M_HeroCrownEmerald', (0.08, 0.92, 0.38), 0.10, emis_rgb=(0.4, 7.5, 2.4)),
        'HeroCrown_Red':     _make_sc17_mat('M_AviationRed', (1.0, 0.06, 0.05), 0.10, emis_rgb=(16.0, 0.6, 0.4)),
        'Marina_Pier':       material('Dock'),
        'Marina_YachtHull':  _make_sc17_mat('M_YachtHull', (0.86, 0.88, 0.92), 0.24, emis_rgb=(0.06, 0.07, 0.09)),
        'Marina_YachtMast':  material('Pole'),
        'Marina_YachtGlow':  _make_sc17_mat('M_YachtGlow', (1.0, 0.84, 0.52), 0.10, emis_rgb=(6.5, 4.4, 1.6)),
    }
    sc17_spawned = 0
    for sk, sd in sc17_payload['meshes'].items():
        if not sd.get('t'):
            continue
        srole = sk if sk in sc17_mats else sk.split('_')[0]
        sm = build_mesh_asset(output + '/SM_SC17_' + sk, sk, sd, False)
        a = spawn(u.StaticMeshActor, 'SkylineCrown17_' + sk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, sc17_mats[srole])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        if sk.startswith('Marina_'):
            c.set_editor_property('ld_max_draw_distance', 130000.0)
        elif '_' in sk and not sk.startswith('HeroCrown_'):
            c.set_editor_property('ld_max_draw_distance', 160000.0)
        sc17_spawned += 1
    u.log(f'SKYLINE_CROWNS17_OK actors={sc17_spawned} counts={sc17_payload.get("counts", {})}')

if drive18:
    rm18_payload = json.loads((root / 'Tools/Downtown/road_markings18.json').read_text(encoding='utf8'))
    m_yellow = pbr_shaders.build_bike_lane_material(
        tools, edit, lib, output, 'M_YellowPaint',
        base_rgb=(0.76, 0.52, 0.05), asphalt_rgb=(0.14, 0.11, 0.03),
        rough_val=0.22, wear_scale=0.018, wear_strength=0.35,
    )
    rm18_mats = {'YellowLine': m_yellow, 'WhiteDash': material('Paint')}
    rm18_spawned = 0
    for rk, rd in rm18_payload['meshes'].items():
        if not rd.get('t'):
            continue
        rrole = rk.split('_')[0]
        sm = build_mesh_asset(output + '/SM_RM18_' + rk, rk, rd, False)
        a = spawn(u.StaticMeshActor, 'RoadMark18_' + rk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, rm18_mats[rrole])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        c.set_editor_property('ld_max_draw_distance', 34000.0)
        rm18_spawned += 1
    u.log(f'ROAD_MARKINGS18_OK chunks={rm18_spawned} counts={rm18_payload.get("counts", {})}')

if drive22:
    sp22_payload = json.loads((root / 'Tools/Downtown/stanley22.json').read_text(encoding='utf8'))
    m_lh_red = _make_wc16_mat('M_LighthouseRed', (0.76, 0.08, 0.06), 0.34, emis_rgb=(0.06, 0.01, 0.008))
    m_road_sp = u.load_asset(output + '/M_Road') or material('Road')
    m_yellow_sp = u.load_asset(output + '/M_YellowPaint') or material('Paint')
    sp22_mats = {
        'Stanley_Road':      m_road_sp,
        'Stanley_Terrain':   wc_mats['Stanley_Ground'],
        'Stanley_Rail':      wc_mats['Inukshuk_Stone'],
        'Stanley_Yellow':    m_yellow_sp,
        'Stanley_White':     material('Paint'),
        'Stanley_LampMetal': material('Pole'),
        'Stanley_LampGlow':  wc_mats['WestCoast_Glow'],
        'Stanley_Stone':     wc_mats['Inukshuk_Stone'],
        'Stanley_Timber':    material('Dock'),
        'Lighthouse_White':  wc_mats['Freighter_White'],
        'Lighthouse_Red':    m_lh_red,
    }
    for q in range(4):
        sp22_mats[f'Stanley_Trunk_Q{q}'] = material('TreeTrunk')
        sp22_mats[f'Stanley_Conifer_Q{q}'] = wc_mats['Stanley_Conifer']
    sp22_spawned = 0
    for spk, spd in sp22_payload['meshes'].items():
        if not spd.get('t'):
            continue
        if drive43 and (spk.startswith('Stanley_Trunk_Q') or spk.startswith('Stanley_Conifer_Q')):
            continue
        is_road = (spk == 'Stanley_Road')
        has_col = is_road or (spk == 'Stanley_Terrain')
        sm = build_mesh_asset(output + '/SM_SP22_' + spk, 'Road' if is_road else spk, spd, has_col)
        a = spawn(u.StaticMeshActor, 'Stanley22_' + spk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, sp22_mats[spk])
        c.set_collision_profile_name('BlockAll' if has_col else 'NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        if not is_road:
            dd = 140000.0 if spk.startswith('Stanley_Lamp') else (180000.0 if spk in ('Stanley_Yellow', 'Stanley_White', 'Stanley_Rail') else 260000.0)
            c.set_editor_property('ld_max_draw_distance', dd)
        sp22_spawned += 1
    u.log(f'STANLEY22_OK actors={sp22_spawned} stats={sp22_payload.get("stats", {})}')

if drive23:
    br23_payload = json.loads((root / 'Tools/Downtown/bridges23.json').read_text(encoding='utf8'))
    m_road_br = u.load_asset(output + '/M_Road') or material('Road')
    m_yellow_br = u.load_asset(output + '/M_YellowPaint') or material('Paint')
    br23_mats = {
        'Bridge23_Road':         m_road_br,
        'Bridge23_Concrete':     material('BridgeConcrete') if drive33 else material('Stone'),
        'Bridge23_ArtDecoStone': wc_mats['Inukshuk_Stone'],
        'Bridge23_Yellow':       m_yellow_br,
        'Bridge23_White':        material('Paint'),
        'Bridge23_Metal':        material('Pole'),
        'Bridge23_Glow':         wc_mats['WestCoast_Glow'],
    }
    br23_spawned = 0
    for brk, brd in br23_payload['meshes'].items():
        if not brd.get('t'):
            continue
        is_road = (brk == 'Bridge23_Road')
        has_col = brk in ('Bridge23_Road', 'Bridge23_Concrete')
        sm = build_mesh_asset(output + '/SM_BR23_' + brk, 'Road' if is_road else brk, brd, has_col)
        a = spawn(u.StaticMeshActor, 'Bridge23_' + brk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, br23_mats[brk])
        c.set_collision_profile_name('BlockAll' if has_col else 'NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        if not has_col:
            c.set_editor_property('ld_max_draw_distance', 320000.0 if brk == 'Bridge23_ArtDecoStone' else 180000.0)
        br23_spawned += 1
    u.log(f'BRIDGES23_OK actors={br23_spawned} stats={br23_payload.get("stats", {})}')

if drive24:
    cs24_payload = json.loads((root / 'Tools/Downtown/civic_skytrain24.json').read_text(encoding='utf8'))
    cs24_mats = {
        'SkyTrain_Guideway': material('BridgeConcrete') if drive33 else material('Stone'),
        'SkyTrain_Rail':     material('Pole'),
        'Civic_Glass':       sc17_mats['HeroCrown_Glass'],
        'Civic_Sandstone':   pbr_shaders.build_pbr_material('M_CivicSandstone', output, imported_tex['ashlar_stone'], tint_rgb=(0.68, 0.54, 0.42), rough_mul=0.68, specular=0.52, uv_scale=0.65, emissive_rgb=(0.07, 0.05, 0.03)) if (drive33 and 'ashlar_stone' in imported_tex) else _make_wc16_mat('M_CivicSandstone', (0.56, 0.44, 0.34), 0.68, emis_rgb=(0.06, 0.042, 0.025)),
        'Civic_Limestone':   pbr_shaders.build_pbr_material('M_CivicLimestone', output, imported_tex['ashlar_stone'], tint_rgb=(0.78, 0.76, 0.70), rough_mul=0.62, specular=0.54, uv_scale=0.70, emissive_rgb=(0.08, 0.075, 0.065)) if (drive33 and 'ashlar_stone' in imported_tex) else _make_wc16_mat('M_CivicLimestone', (0.68, 0.66, 0.60), 0.62, emis_rgb=(0.07, 0.066, 0.056)),
        'Civic_Copper':      _make_wc16_mat('M_CivicCopper', (0.14, 0.42, 0.36), 0.38, metal=0.45, emis_rgb=(0.025, 0.08, 0.068)),
        'Chinatown_Red':     _make_wc16_mat('M_ChinatownRed', (0.74, 0.055, 0.045), 0.28, emis_rgb=(0.42, 0.035, 0.025)),
        'Chinatown_Gold':    sc17_mats['HeroCrown_Gold'],
        'Civic_Dark':        material('Pole'),
        'Civic_Glow':        wc_mats['WestCoast_Glow'],
    }
    cs24_spawned = 0
    for csk, csd in cs24_payload['meshes'].items():
        if not csd.get('t'):
            continue
        sm = build_mesh_asset(output + '/SM_CS24_' + csk, csk, csd, False)
        a = spawn(u.StaticMeshActor, 'Civic24_' + csk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, cs24_mats[csk])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        c.set_editor_property('ld_max_draw_distance', 220000.0)
        cs24_spawned += 1
    u.log(f'CIVIC_SKYTRAIN24_OK actors={cs24_spawned} stats={cs24_payload.get("stats", {})}')

    # Build TransLink Mark III SkyTrain car meshes into /Game/Yaletown/Vehicle/SM_SkyTrain_*
    st_json = root / 'Tools/FirstDrive/skytrain24.json'
    if st_json.exists():
        st_data = json.loads(st_json.read_text(encoding='utf8'))
        veh_dir = '/Game/Yaletown/Vehicle'
        st_body_mat_path = f'{veh_dir}/M_SkyTrain_Body'
        if not lib.does_asset_exist(st_body_mat_path):
            stm = tools.create_asset('M_SkyTrain_Body', veh_dir, u.Material, u.MaterialFactoryNew())
            bc = edit.create_material_expression(stm, u.MaterialExpressionConstant3Vector, -420, -100)
            bc.set_editor_property('constant', u.LinearColor(0.68, 0.72, 0.76, 1.0))
            edit.connect_material_property(bc, '', u.MaterialProperty.MP_BASE_COLOR)
            rc = edit.create_material_expression(stm, u.MaterialExpressionConstant, -420, 60)
            rc.set_editor_property('r', 0.22)
            edit.connect_material_property(rc, '', u.MaterialProperty.MP_ROUGHNESS)
            mc = edit.create_material_expression(stm, u.MaterialExpressionConstant, -420, 180)
            mc.set_editor_property('r', 0.78)
            edit.connect_material_property(mc, '', u.MaterialProperty.MP_METALLIC)
            set_opt(stm, 'used_with_instanced_static_meshes', True)
            set_opt(stm, 'used_with_nanite', True)
            assert lib.save_loaded_asset(stm, False)
        for stk, std in st_data.items():
            st_sm = build_mesh_asset(f'{veh_dir}/SM_SkyTrain_{stk}', stk, std, False)
            st_mat = u.load_asset(st_body_mat_path if stk == 'Body' else f'{veh_dir}/M_Bus_{stk}')
            if st_sm and st_mat:
                st_sm.set_material(0, st_mat)
                assert lib.save_loaded_asset(st_sm, False)

if drive25:
    # Subtle additive coastal mist ribbons hovering above False Creek, English Bay & Coal Harbour
    mist_mat_path = output + '/M_HarborMist'
    if not lib.does_asset_exist(mist_mat_path):
        mm = tools.create_asset('M_HarborMist', output, u.Material, u.MaterialFactoryNew())
        set_opt(mm, 'blend_mode', u.BlendMode.BLEND_ADDITIVE)
        set_opt(mm, 'shading_model', u.MaterialShadingModel.MSM_UNLIT)
        set_opt(mm, 'two_sided', True)
        me = edit.create_material_expression(mm, u.MaterialExpressionConstant3Vector, -360, 0)
        me.set_editor_property('constant', u.LinearColor(0.028, 0.042, 0.068, 1.0))
        edit.connect_material_property(me, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert lib.save_loaded_asset(mm, False)
    m_mist = u.load_asset(mist_mat_path)
    plane_sm = u.load_asset('/Engine/BasicShapes/Plane')
    if plane_sm and m_mist:
        for mi, (mx, my, mz, msx, msy, myaw) in enumerate([
            (-165000, -145000, -350, 950.0, 520.0, 20.0),   # English Bay coastal mist bank
            (45000,   -185000, -320, 820.0, 360.0, -12.0),  # Coal Harbour inlet mist
            (-65000,   25000,  -380, 620.0, 240.0, 15.0),   # False Creek / Burrard Bridge mist
        ]):
            ma = spawn(u.StaticMeshActor, f'HarborMist25_{mi}', (mx, my, mz), myaw)
            mc = ma.static_mesh_component
            mc.set_static_mesh(plane_sm)
            mc.set_material(0, m_mist)
            mc.set_relative_scale3d(u.Vector(msx, msy, 1.0))
            mc.set_collision_profile_name('NoCollision')
            mc.set_editor_property('cast_shadow', False)
            mc.set_editor_property('affect_distance_field_lighting', False)
            mc.set_editor_property('visible_in_ray_tracing', False)
            mc.set_editor_property('ld_max_draw_distance', 210000.0)
    u.log('HARBOR_MIST25_OK banks=3')

if drive27:
    g27_json = root / ('Tools/FirstDrive/garage31.json' if drive31 else 'Tools/FirstDrive/garage27.json')
    if g27_json.exists():
        g27_data = json.loads(g27_json.read_text(encoding='utf8'))
        veh_dir = '/Game/Yaletown/Vehicle'
        for gk, gd in g27_data.items():
            gpath = f'{veh_dir}/SM_Garage_{gk}'
            if lib.does_asset_exist(gpath):
                lib.delete_asset(gpath)
            if drive31 and (gk.endswith('_Body') or gk.endswith('_Glass')):
                gbuf = u.GeometryScriptSimpleMeshBuffers()
                gbuf.vertices = [u.Vector(*v) for v in gd['v']]
                gbuf.triangles = [u.IntVector(*t) for t in gd['t']]
                gbuf.uv0 = [u.Vector2D(x / 200.0, (y + z) / 200.0) for x, y, z in gd['v']]
                gdm = u.DynamicMesh()
                u.GeometryScript_MeshEdits.append_buffers_to_mesh(gdm, gbuf)
                try:
                    u.GeometryScript_Normals.recompute_normals(gdm, u.GeometryScriptCalculateNormalsOptions())
                except Exception:
                    u.GeometryScript_Normals.set_per_face_normals(gdm)
                gopts = u.GeometryScriptCreateNewStaticMeshAssetOptions()
                gopts.enable_collision = False
                gopts.enable_nanite = False
                gsm, _ = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(gdm, gpath, gopts)
            else:
                gsm = build_mesh_asset(gpath, gk, gd, False)
            mat_name = 'M_Sedan_Body' if gk.endswith('_Body') else ('M_Sedan_Glass' if gk.endswith('_Glass') else 'M_Sedan_Trim')
            gmat = u.load_asset(f'{veh_dir}/{mat_name}')
            if gsm and gmat:
                gsm.set_material(0, gmat)
                assert lib.save_loaded_asset(gsm, False)
        u.log(f'GARAGE27_OK parts={len(g27_data)} sculpted={drive31}')

if drive28:
    lg28_payload = json.loads((root / 'Tools/Downtown/lionsgate28.json').read_text(encoding='utf8'))
    m_road_lg = u.load_asset(output + '/M_Road') or material('Road')
    m_yellow_lg = u.load_asset(output + '/M_YellowPaint') or material('Paint')
    lg28_mats = {
        'LionsGate28_Road':     m_road_lg,
        'LionsGate28_Concrete': material('BridgeConcrete') if drive33 else material('Stone'),
        'LionsGate28_Yellow':   m_yellow_lg,
        'LionsGate28_White':    material('Paint'),
        'LionsGate28_Metal':    material('Pole'),
        'LionsGate28_Glow':     wc_mats['WestCoast_Glow'],
        'LionsGate28_Wood':     material('Dock'),
        'LionsGate28_Accent':   cs24_mats['Chinatown_Red'],
    }
    lg28_spawned = 0
    for lgk, lgd in lg28_payload['meshes'].items():
        if not lgd.get('t'):
            continue
        is_road = (lgk == 'LionsGate28_Road')
        has_col = lgk in ('LionsGate28_Road', 'LionsGate28_Concrete')
        sm = build_mesh_asset(output + '/SM_LG28_' + lgk, 'Road' if is_road else lgk, lgd, has_col)
        a = spawn(u.StaticMeshActor, 'LionsGate28_' + lgk)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, lg28_mats[lgk])
        c.set_collision_profile_name('BlockAll' if has_col else 'NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        if not has_col:
            c.set_editor_property('ld_max_draw_distance', 180000.0)
        lg28_spawned += 1
    u.log(f'LIONSGATE28_OK actors={lg28_spawned} stats={lg28_payload.get("stats", {})}')

if drive29:
    gi29_payload = json.loads((root / 'Tools/Downtown/granville_island29.json').read_text(encoding='utf8'))
    m_road_gi = u.load_asset(output + '/M_Road') or material('Road')
    m_yellow_gi = u.load_asset(output + '/M_YellowPaint') or material('Paint')
    m_mkt_y = pbr_shaders.build_pbr_material('M_MarketYellow', output, imported_tex['corrugated'], tint_rgb=(0.94, 0.70, 0.14), rough_mul=0.44, metallic=0.45, specular=0.68, uv_scale=1.1, emissive_rgb=(0.09, 0.068, 0.012)) if (drive33 and 'corrugated' in imported_tex) else _make_wc16_mat('M_MarketYellow', (0.86, 0.64, 0.10), 0.42, emis_rgb=(0.08, 0.06, 0.01))
    m_mkt_r = pbr_shaders.build_pbr_material('M_MarketRed', output, imported_tex['corrugated'], tint_rgb=(0.78, 0.14, 0.10), rough_mul=0.46, metallic=0.42, specular=0.65, uv_scale=1.1, emissive_rgb=(0.08, 0.016, 0.012)) if (drive33 and 'corrugated' in imported_tex) else _make_wc16_mat('M_MarketRed', (0.68, 0.11, 0.08), 0.44, emis_rgb=(0.07, 0.015, 0.01))
    gi29_mats = {
        'GI29_Road':         m_road_gi,
        'GI29_Concrete':     material('BridgeConcrete') if drive33 else material('Stone'),
        'GI29_Yellow':       m_yellow_gi,
        'GI29_White':        material('Paint'),
        'GI29_Metal':        material('Pole'),
        'GI29_Glow':         wc_mats['WestCoast_Glow'],
        'GI29_Wood':         material('Dock'),
        'GI29_MarketYellow': m_mkt_y,
        'GI29_MarketRed':    m_mkt_r,
    }
    gi29_spawned = 0
    for gik, gid in gi29_payload['meshes'].items():
        if not gid.get('t'):
            continue
        is_road = (gik == 'GI29_Road')
        has_col = gik in ('GI29_Road', 'GI29_Concrete')
        sm = build_mesh_asset(output + '/SM_GI29_' + gik, 'Road' if is_road else gik, gid, has_col)
        a = spawn(u.StaticMeshActor, 'GranvilleIsland29_' + gik)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, gi29_mats[gik])
        c.set_collision_profile_name('BlockAll' if has_col else 'NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        if not has_col:
            c.set_editor_property('ld_max_draw_distance', 150000.0)
        gi29_spawned += 1
    u.log(f'GRANVILLE_ISLAND29_OK actors={gi29_spawned} stats={gi29_payload.get("stats", {})}')

if drive30:
    # 1. Snow-capped North Shore Mountain peaks (retired in Drive42 in favor of unified welded Coast Mountain snowline shader!)
    sn30_p = root / 'Tools/Downtown/snowcaps30.json'
    if sn30_p.exists() and not drive42:
        sn30 = json.loads(sn30_p.read_text(encoding='utf8'))
        m_snow = pbr_shaders.build_pbr_material('M_MountainSnow', output, imported_tex['snow'], tint_rgb=(0.90, 0.94, 0.99), rough_mul=0.58, specular=0.62, uv_scale=0.14, emissive_rgb=(0.042, 0.052, 0.072), two_sided=True) if (drive33 and 'snow' in imported_tex) else _make_wc16_mat('M_MountainSnow', (0.86, 0.90, 0.96), 0.62, emis_rgb=(0.032, 0.040, 0.056), two_sided=True)
        for snk, snd in sn30['meshes'].items():
            if snd.get('t'):
                sm = build_mesh_asset(output + '/SM_SN30_' + snk, snk, snd, False)
                a = spawn(u.StaticMeshActor, 'SnowCaps30_' + snk)
                c = a.static_mesh_component
                c.set_static_mesh(sm)
                c.set_material(0, m_snow)
                c.set_collision_profile_name('NoCollision')
                c.set_editor_property('cast_shadow', False)
                c.set_editor_property('affect_distance_field_lighting', False)
                c.set_editor_property('visible_in_ray_tracing', False)
    # 2. Living Harbor meshes: TransLink SeaBus, Harbour Air Floatplane, False Creek Aquabus
    hb_p = root / 'Tools/FirstDrive/harbor30.json'
    if hb_p.exists():
        hb_data = json.loads(hb_p.read_text(encoding='utf8'))
        veh_dir = '/Game/Yaletown/Vehicle'
        hb_mat_map = {
            'SeaBus_Body': 'M_Bus_Body',
            'SeaBus_Glass': 'M_Bus_Glass',
            'SeaBus_Glow': 'M_Bus_Lights',
            'Floatplane_Body': 'M_Taxi_Body',
            'Floatplane_Trim': 'M_Bus_Stripe',
            'Aquabus_Body': 'M_Taxi_Body',
            'Aquabus_Glass': 'M_Bus_Glass',
        }
        for hk, hd in hb_data.items():
            hsm = build_mesh_asset(f'{veh_dir}/SM_Harbor_{hk}', hk, hd, False)
            hmat = u.load_asset(f'{veh_dir}/{hb_mat_map[hk]}')
            if hsm and hmat:
                hsm.set_material(0, hmat)
                assert lib.save_loaded_asset(hsm, False)
        u.log(f'HARBOR30_OK parts={len(hb_data)}')

# Distant Downtown Skyline & BC Place Stadium Backdrop (strictly NoCollision & cast_shadow=False)
for k, d in data.get('landmark_meshes', {}).items():
    if not d['t']:
        continue
    u.log('FirstDrive creating Landmark_' + k)
    mat = material(k)
    sm = build_mesh_asset(folder + '/SM_Landmark_' + k, k, d, False)
    a = spawn(u.StaticMeshActor, 'Landmark_' + k)
    c = a.static_mesh_component
    c.set_static_mesh(sm)
    c.set_material(0, mat)
    c.set_collision_profile_name('NoCollision')
    c.set_editor_property('cast_shadow', False)

# Spawn crisp warm Yaletown restaurant 3D fascia signage (unobstructed outside awnings)
if drive34:
    import import_corridors

    import_corridors.install(root, output, build_mesh_asset, spawn, material, 'corridors34.json', tag='Corridor34', draw_dist=52000.0, weather_mpc=weather_mpc)
if drive35:
    import import_corridors

    import_corridors.install(root, output, build_mesh_asset, spawn, material, 'corridors35.json', tag='Corridor35', draw_dist=52000.0, weather_mpc=weather_mpc)
if drive37:
    import import_corridors

    import_corridors.install(root, output, build_mesh_asset, spawn, material, 'corridors37.json', tag='Corridor37', draw_dist=46000.0, weather_mpc=weather_mpc)
if drive38:
    import import_corridors

    import_corridors.install(root, output, build_mesh_asset, spawn, material, 'corridors38.json', tag='Corridor38', draw_dist=42000.0, weather_mpc=weather_mpc)
if drive39:
    import import_corridors

    import_corridors.install(root, output, build_mesh_asset, spawn, material, 'corridors39.json', tag='Corridor39', draw_dist=36000.0, weather_mpc=weather_mpc)

# Phase 3B (Drive43): 1,361 Instanced Pacific Northwest Botanical Trees (Urban Maple/Oak & Stanley Park Douglas Fir/Red Cedar)
if drive43:
    f43_path = root / 'Tools/Downtown/foliage43.json'
    if f43_path.exists():
        f43 = json.loads(f43_path.read_text(encoding='utf8'))
        # Import 1024x1024 RGBA botanical leaf & conifer frond atlases
        for tname, fname in (('T_PNW_LeafCluster', 'T_PNW_LeafCluster.png'), ('T_PNW_ConiferFrond', 'T_PNW_ConiferFrond.png')):
            tpath = f'/Game/Yaletown/Textures/{tname}'
            if not lib.does_asset_exist(tpath):
                tt = u.AssetImportTask()
                tt.filename = str(root / 'Tools/Downtown' / fname)
                tt.destination_path = '/Game/Yaletown/Textures'
                tt.destination_name = tname
                tt.replace_existing = True
                tt.automated = True
                tt.save = True
                tools.import_asset_tasks([tt])
        tex_leaf = u.load_asset('/Game/Yaletown/Textures/T_PNW_LeafCluster')
        tex_frond = u.load_asset('/Game/Yaletown/Textures/T_PNW_ConiferFrond')
        m_leaf = pbr_shaders.build_botanical_foliage_material('M_PNW_LeafCluster', output, tex_leaf, tint_rgb=(0.76, 0.86, 0.72), roughness=0.44, clip_value=0.35, used_with_ism=False)
        m_frond = pbr_shaders.build_botanical_foliage_material('M_PNW_ConiferFrond', output, tex_frond, tint_rgb=(0.68, 0.78, 0.68), roughness=0.52, clip_value=0.35, used_with_ism=False)
        m_trunk = pbr_shaders.build_pbr_material('M_PNW_TreeTrunk', output, imported_tex['bark'], tint_rgb=(0.24, 0.19, 0.15), rough_mul=0.72, specular=0.42, uv_scale=1.2, used_with_ism=False)
        f43_mats = {
            'UrbanTrunk': m_trunk,
            'ConiferTrunk': m_trunk,
            'UrbanLeaf': m_leaf,
            'ConiferFrond': m_frond,
        }
        f43_spawned = 0
        for fk, fd in f43['meshes'].items():
            if not fd.get('t'):
                continue
            frole = fk.split('_')[0]
            dd_cm = 165000.0 if frole.startswith('Conifer') else 58000.0
            sm_f = build_mesh_asset(f'{output}/SM_F43_{fk}', fk, fd, False)
            fa = spawn(u.StaticMeshActor, f'PNW_Tree43_{fk}')
            fc = fa.static_mesh_component
            fc.set_static_mesh(sm_f)
            fc.set_material(0, f43_mats[frole])
            fc.set_collision_profile_name('NoCollision')
            fc.set_editor_property('cast_shadow', False)
            fc.set_editor_property('affect_distance_field_lighting', False)
            fc.set_editor_property('visible_in_ray_tracing', False)
            fc.set_editor_property('ld_max_draw_distance', dd_cm)
            f43_spawned += 1
        u.log(f'FOLIAGE43_OK chunks={f43_spawned} counts={f43["counts"]} tris={f43["tris"]}')

    # Phase 4A (Drive43): Assign sleek gunmetal satin alloy material to slot 3 of Hero*_Wheel & register CookRefs for all 9 CC-BY 4.0 car meshes
    alloy_path = '/Game/Yaletown/CustomProps/Vehicles/M_HeroAlloy'
    if not lib.does_asset_exist(alloy_path):
        amat = tools.create_asset('M_HeroAlloy', '/Game/Yaletown/CustomProps/Vehicles', u.Material, u.MaterialFactoryNew())
        abc = edit.create_material_expression(amat, u.MaterialExpressionConstant3Vector, -420, -100)
        abc.set_editor_property('constant', u.LinearColor(0.14, 0.15, 0.17, 1.0))
        edit.connect_material_property(abc, '', u.MaterialProperty.MP_BASE_COLOR)
        amc = edit.create_material_expression(amat, u.MaterialExpressionConstant, -420, 40)
        amc.set_editor_property('r', 0.88)
        edit.connect_material_property(amc, '', u.MaterialProperty.MP_METALLIC)
        arc = edit.create_material_expression(amat, u.MaterialExpressionConstant, -420, 160)
        arc.set_editor_property('r', 0.22)
        edit.connect_material_property(arc, '', u.MaterialProperty.MP_ROUGHNESS)
        assert lib.save_loaded_asset(amat, False)
    m_alloy = u.load_asset(alloy_path)
    for tag in ('HeroSedan', 'HeroCoupe', 'HeroSuv'):
        wpath = f'/Game/Yaletown/CustomProps/Vehicles/{tag}Merged/{tag}_Wheel/StaticMeshes/{tag}_Wheel'
        wsm = u.load_asset(wpath)
        if wsm and m_alloy:
            smats = list(wsm.get_editor_property('static_materials'))
            if len(smats) >= 4:
                smats[3].material_interface = m_alloy
                wsm.set_editor_property('static_materials', smats)
                lib.save_loaded_asset(wsm, False)

# Optional custom photo-to-3D prop placements (kept separate in /Game/Yaletown/CustomProps/)
if (root / 'Tools/PhotoAsset/placements.json').exists():
    pa_dir = str(root / 'Tools/PhotoAsset')
    if pa_dir not in sys.path:
        sys.path.insert(0, pa_dir)
    import import_photo_props

    import_photo_props.install_placements(root, spawn)

for idx, rs in enumerate(data.get('restaurant_signs', [])):
    ta = spawn(u.TextRenderActor, f'Sign_{idx:02d}_{rs["text"][:14]}', rs['pos'], rs['yaw'])
    tc = ta.text_render
    tc.set_text(rs['text'])
    set_opt(tc, 'horizontal_alignment', u.HorizTextAligment.EHTA_CENTER)
    set_opt(tc, 'vertical_alignment', u.VerticalTextAligment.EVRTA_TEXT_CENTER)
    set_opt(tc, 'world_size', 42.0)
    set_opt(tc, 'text_render_color', u.Color(255, 224, 152, 255))

# Spawn Vancouver green street-name intersection signs
for idx, ss in enumerate(data.get('street_signs', [])):
    ta = spawn(u.TextRenderActor, f'StreetSign_{idx:02d}', ss['pos'], ss['yaw'])
    tc = ta.text_render
    tc.set_text(ss['text'])
    set_opt(tc, 'horizontal_alignment', u.HorizTextAligment.EHTA_CENTER)
    set_opt(tc, 'vertical_alignment', u.VerticalTextAligment.EVRTA_TEXT_CENTER)
    set_opt(tc, 'world_size', 24.0)
    set_opt(tc, 'text_render_color', u.Color(240, 248, 244, 255))

# Spawn on Mainland 1100-block looking SW down the restaurant strip toward Davie
s = data['spawn']
spawn(u.PlayerStart, 'Start Mainland 1100 Block', (*[v * 100 for v in s['xy']], s['ground'] * 100 + 50), s['yaw_deg'])

# Night SkyAtmosphere (sun pitched below horizon -> midnight sky)
sun_below = spawn(u.DirectionalLight, 'NightHorizonSun', (0, 0, 14000), 115.0, 14.0)
sun_below.light_component.set_mobility(u.ComponentMobility.MOVABLE)
sun_below.light_component.set_editor_property('intensity', 0.02)
sun_below.light_component.set_editor_property('atmosphere_sun_light', True)
sun_below.light_component.set_editor_property('cast_shadows', False)
spawn(u.SkyAtmosphere, 'Sky')

# Subtle cool Pacific Northwest moonlight
moon = spawn(u.DirectionalLight, 'Moonlight', (0, 0, 15000), 125.0, -48.0)
moon.light_component.set_mobility(u.ComponentMobility.MOVABLE)
moon.light_component.set_editor_property('intensity', 1.05 if expanded else 0.36)
moon.light_component.set_editor_property('atmosphere_sun_light', False)
moon.light_component.set_editor_property('light_color', u.Color(140, 174, 240, 255))
moon.light_component.set_editor_property('cast_shadows', True)

# Cool rainy-night SkyLight
sky = spawn(u.SkyLight, 'Skylight', (0, 0, 12000))
sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
sky.light_component.set_editor_property('real_time_capture', True)
sky.light_component.set_editor_property('intensity', 1.45 if expanded else 0.62)
sky.light_component.set_editor_property('light_color', u.Color(118, 152, 215, 255))

# Rainy Vancouver mist with subtle indigo horizon glow so towers & BC Place silhouette cleanly
fog = spawn(u.ExponentialHeightFog, 'RainHaze', (0, 0, -500))
set_opt(fog.component, 'fog_density', 0.021 if expanded else 0.014)
set_opt(fog.component, 'start_distance', 1000.0)
set_opt(fog.component, 'fog_inscattering_luminance', u.LinearColor(0.032, 0.048, 0.082, 1.0))

# PostProcessVolume for balanced night exposure & wet specular bloom
ppv = spawn(u.PostProcessVolume, 'NightPostProcess', (0, 0, 0))
set_opt(ppv, 'unbound', True)
pps = ppv.get_editor_property('settings')
for k_p, v_p in [
    ('override_auto_exposure_min_brightness', True),
    ('auto_exposure_min_brightness', 0.20),
    ('override_auto_exposure_max_brightness', True),
    ('auto_exposure_max_brightness', 2.2),
    ('override_auto_exposure_bias', True),
    ('auto_exposure_bias', 0.18 if expanded else 0.45),
    ('override_bloom_intensity', True),
    ('bloom_intensity', 0.31 if expanded else 0.48),
]:
    set_opt(pps, k_p, v_p)
if expanded:
    for key,val in [('color_contrast',u.Vector4(1,1,1,.92)),('color_gain_highlights',u.Vector4(1,1,1,.81)),('vignette_intensity',.22)]:
        set_opt(pps,'override_'+key,True)
        set_opt(pps,key,val)
if drive42:
    set_opt(pps, 'override_motion_blur_amount', True)
    set_opt(pps, 'motion_blur_amount', 0.22)
    set_opt(pps, 'override_motion_blur_max', True)
    set_opt(pps, 'motion_blur_max', 2.4)
ppv.set_editor_property('settings', pps)

# Streetlamp SpotLights along the loop corridor
for idx, pos in enumerate(data.get('street_lights', [])):
    sl = spawn(u.SpotLight, f'StreetLight_{idx:02d}', pos, 0.0, -90.0)
    lc = sl.spot_light_component
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    set_opt(lc, 'intensity_units', u.LightUnits.LUMENS)
    set_opt(lc, 'intensity', 9500.0)
    set_opt(lc, 'attenuation_radius', 2500.0)
    set_opt(lc, 'inner_cone_angle', 30.0)
    set_opt(lc, 'outer_cone_angle', 74.0)
    set_opt(lc, 'light_color', u.Color(255, 224, 178, 255))
    set_opt(lc, 'cast_shadows', False)

# Warm restaurant PointLights spilling onto wet docks & asphalt
for idx, pos in enumerate(data.get('storefront_lights', [])):
    pl = spawn(u.PointLight, f'RestaurantGlow_{idx:02d}', pos)
    lc = pl.point_light_component
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    set_opt(lc, 'intensity_units', u.LightUnits.LUMENS)
    set_opt(lc, 'intensity', 4800.0)
    set_opt(lc, 'attenuation_radius', 1700.0)
    set_opt(lc, 'light_color', u.Color(255, 158, 72, 255))
    set_opt(lc, 'cast_shadows', False)

# Warm festoon PointLights along Helmcken Neighbourhood Plaza (budgeted <= 4)
for idx, pos in enumerate(data.get('plaza_lights', [])):
    pl = spawn(u.PointLight, f'PlazaGlow_{idx:02d}', pos)
    lc = pl.point_light_component
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    set_opt(lc, 'intensity_units', u.LightUnits.LUMENS)
    set_opt(lc, 'intensity', 4200.0)
    set_opt(lc, 'attenuation_radius', 1800.0)
    set_opt(lc, 'light_color', u.Color(255, 194, 112, 255))
    set_opt(lc, 'cast_shadows', False)

# Spawn YaletownWorldManager (traffic & pedestrians default paused at 0%; delegates to VehicleRig, AudioSys, AutopilotHud)
mgr_cls = u.load_class(None, '/Script/Granville.YaletownWorldManager')
assert mgr_cls, 'YaletownWorldManager C++ class not found'
spawn(mgr_cls, 'YaletownWorldManager', (0, 0, 0))

# Hidden cook references so ALL dynamically loaded ISM, Sedan, and MetaSound assets cook cleanly into the pak
cook_refs = [
    ('_CookRef_Sports', '/Game/Vehicles/SportsCar/SM_SportsCar', folder + '/M_Slate'),
    ('_CookRef_Offroad', '/Game/Vehicles/OffroadCar/SM_Offroad_Body', folder + '/M_Awning'),
    ('_CookRef_Wheel', '/Game/Vehicles/SportsCar/SM_SportsCar_Wheel', folder + '/M_Awning'),
    ('_CookRef_Rain', '/Engine/BasicShapes/Cube', folder + '/M_RainStreak'),
    ('_CookRef_PedBody', '/Engine/BasicShapes/Cylinder', folder + '/M_Awning'),
    ('_CookRef_PedUmb', '/Engine/BasicShapes/Cone', folder + '/M_Slate'),
    ('_CookRef_SigG', '/Engine/BasicShapes/Sphere', folder + '/M_SignalGreen'),
    ('_CookRef_SigA', '/Engine/BasicShapes/Sphere', folder + '/M_SignalAmber'),
    ('_CookRef_SigR', '/Engine/BasicShapes/Sphere', folder + '/M_SignalRed'),
    ('_CookRef_SedanBody', '/Game/Yaletown/Vehicle/SM_GermanSedan_Body', '/Game/Yaletown/Vehicle/M_Sedan_Body'),
    ('_CookRef_SedanGlass', '/Game/Yaletown/Vehicle/SM_GermanSedan_Glass', '/Game/Yaletown/Vehicle/M_Sedan_Glass'),
    ('_CookRef_SedanTrim', '/Game/Yaletown/Vehicle/SM_GermanSedan_Trim', '/Game/Yaletown/Vehicle/M_Sedan_Trim'),
    ('_CookRef_SedanHead', '/Game/Yaletown/Vehicle/SM_GermanSedan_HeadLights', '/Game/Yaletown/Vehicle/M_Sedan_HeadLights'),
    ('_CookRef_SedanTail', '/Game/Yaletown/Vehicle/SM_GermanSedan_TailLights', '/Game/Yaletown/Vehicle/M_Sedan_TailLights'),
    ('_CookRef_SedanBrake', '/Game/Yaletown/Vehicle/SM_GermanSedan_BrakeLights', '/Game/Yaletown/Vehicle/M_Sedan_BrakeLights'),
    ('_CookRef_SedanRev', '/Game/Yaletown/Vehicle/SM_GermanSedan_ReverseLights', '/Game/Yaletown/Vehicle/M_Sedan_ReverseLights'),
    ('_CookRef_SedanTurnL', '/Game/Yaletown/Vehicle/SM_GermanSedan_TurnL', '/Game/Yaletown/Vehicle/M_Sedan_TurnL'),
    ('_CookRef_SedanTurnR', '/Game/Yaletown/Vehicle/SM_GermanSedan_TurnR', '/Game/Yaletown/Vehicle/M_Sedan_TurnR'),
]
if drive12:
    cook_refs.append(('_CookRef_Rain12', '/Engine/BasicShapes/Cube', output + '/M_RainStreak'))
    cook_refs.append(('_CookRef_HeadlightCone', '/Engine/BasicShapes/Cone', output + '/M_HeadlightCone'))
if drive19:
    cook_refs.append(('_CookRef_SedanSteer', '/Game/Yaletown/Vehicle/SM_GermanSedan_SteerWheel', '/Game/Yaletown/Vehicle/M_Sedan_SteerWheel'))
    cook_refs.append(('_CookRef_SedanDash', '/Game/Yaletown/Vehicle/SM_GermanSedan_DashGlow', '/Game/Yaletown/Vehicle/M_Sedan_DashGlow'))
    cook_refs.append(('_CookRef_SedanBrakeGlow', '/Game/Yaletown/Vehicle/SM_GermanSedan_BrakeGlow', '/Game/Yaletown/Vehicle/M_Sedan_BrakeGlow'))
    for pi in range(6):
        cook_refs.append((f'_CookRef_Paint{pi}', '/Game/Yaletown/Vehicle/SM_GermanSedan_Body', f'/Game/Yaletown/Vehicle/M_Sedan_Paint_{pi}'))
    for pi in range(4):
        cook_refs.append((f'_CookRef_ParkedPaint{pi}', '/Game/Yaletown/Vehicle/SM_GermanSedan_Body', f'/Game/Yaletown/Vehicle/M_Parked_Paint_{pi}'))
if drive21:
    cook_refs.append(('_CookRef_TaxiBody', '/Game/Yaletown/Vehicle/SM_GermanSedan_Body', '/Game/Yaletown/Vehicle/M_Taxi_Body'))
    for bk in ('Body', 'Stripe', 'Glass', 'Lights', 'TailLights'):
        cook_refs.append((f'_CookRef_Bus_{bk}', f'/Game/Yaletown/Vehicle/SM_TransLinkBus_{bk}', f'/Game/Yaletown/Vehicle/M_Bus_{bk}'))
if drive24:
    for stk in ('Body', 'Stripe', 'Glass', 'Lights', 'TailLights'):
        cook_refs.append((f'_CookRef_SkyTrain_{stk}', f'/Game/Yaletown/Vehicle/SM_SkyTrain_{stk}', f'/Game/Yaletown/Vehicle/{"M_SkyTrain_Body" if stk == "Body" else "M_Bus_" + stk}'))
if drive27:
    for gk in ('Coupe_Body', 'Coupe_Glass', 'Coupe_Trim', 'Suv_Body', 'Suv_Glass', 'Suv_Trim', 'Wiper_Blade'):
        mname = 'M_Sedan_Body' if gk.endswith('_Body') else ('M_Sedan_Glass' if gk.endswith('_Glass') else 'M_Sedan_Trim')
        cook_refs.append((f'_CookRef_Garage_{gk}', f'/Game/Yaletown/Vehicle/SM_Garage_{gk}', f'/Game/Yaletown/Vehicle/{mname}'))
if drive30:
    for hk, hm in (('SeaBus_Body','M_Bus_Body'),('SeaBus_Glass','M_Bus_Glass'),('SeaBus_Glow','M_Bus_Lights'),('Floatplane_Body','M_Taxi_Body'),('Floatplane_Trim','M_Bus_Stripe'),('Aquabus_Body','M_Taxi_Body'),('Aquabus_Glass','M_Bus_Glass')):
        cook_refs.append((f'_CookRef_Harbor_{hk}', f'/Game/Yaletown/Vehicle/SM_Harbor_{hk}', f'/Game/Yaletown/Vehicle/{hm}'))
if drive43:
    for htag in ('HeroSedan', 'HeroCoupe', 'HeroSuv'):
        for hpart in ('Body', 'Wheel', 'Steer'):
            cook_refs.append((f'_CookRef_{htag}_{hpart}', f'/Game/Yaletown/CustomProps/Vehicles/{htag}Merged/{htag}_{hpart}/StaticMeshes/{htag}_{hpart}', None))
for r_name, r_mesh, r_mat in cook_refs:
    sm_ref = u.load_asset(r_mesh)
    mat_ref = u.load_asset(r_mat) if r_mat else None
    if sm_ref:
        ra = spawn(u.StaticMeshActor, r_name, (0, 0, -50000))
        rc = ra.static_mesh_component
        rc.set_static_mesh(sm_ref)
        if mat_ref:
            rc.set_material(0, mat_ref)
        rc.set_collision_profile_name('NoCollision')
        rc.set_editor_property('cast_shadow', False)
        ra.set_actor_hidden_in_game(True)
    else:
        u.log_warning(f'CookRef missing mesh: {r_mesh}')

# Hidden MetaSound cook reference so MS_GermanSedanEngine cooks reliably
ms_ref = u.load_asset('/Game/Yaletown/Audio/MS_GermanSedanEngine')
if ms_ref:
    aa = spawn(u.AmbientSound, '_CookRef_MetaEngine', (0, 0, -50000))
    ac = aa.audio_component
    ac.set_sound(ms_ref)
    set_opt(ac, 'auto_activate', False)
    aa.set_actor_hidden_in_game(True)
    u.log('CookRef attached: MS_GermanSedanEngine')
else:
    u.log_warning('CookRef missing MetaSound: /Game/Yaletown/Audio/MS_GermanSedanEngine')

assert u.EditorLoadingAndSavingUtils.save_map(world, level)
u.log('FIRSTDRIVE_OK ' + level)





