"""Unreal import for the shared storefront sheet, parallax interiors, and Vancouverism balcony chunks."""
import json
import unreal as u
from pbr_shaders import _binary, _const


def _ensure_frontage_tex(root, folder):
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    src = root / 'Tools/Downtown'
    if not lib.does_asset_exist(folder + '/T_Frontage'):
        task = u.AssetImportTask()
        task.filename = str(src / 'T_Frontage.png')
        task.destination_path = folder
        task.destination_name = 'T_Frontage'
        task.automated = True
        task.save = True
        tools.import_asset_tasks([task])
    tex = u.load_asset(folder + '/T_Frontage')
    assert tex
    tex.set_editor_property('never_stream', True)
    assert lib.save_loaded_asset(tex, False)
    return tex


def _ensure_frontage_pbr_tex(root, folder):
    """Import synthesized DirectX Normal & Roughness maps for T_Frontage (Drive36 Phase 3)."""
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    src = root / 'Tools/Downtown'
    out = {}
    for kind, fname in (('normal', 'T_Frontage_N.png'), ('rough', 'T_Frontage_R.png')):
        tname = 'T_Frontage_N' if kind == 'normal' else 'T_Frontage_R'
        tpath = folder + '/' + tname
        if not lib.does_asset_exist(tpath):
            task = u.AssetImportTask()
            task.filename = str(src / fname)
            task.destination_path = folder
            task.destination_name = tname
            task.replace_existing = True
            task.automated = True
            task.save = False
            tools.import_asset_tasks([task])
        t = u.load_asset(tpath)
        assert t, f'Failed to import {tpath}'
        if kind == 'normal':
            t.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property('srgb', False)
            t.set_editor_property('flip_green_channel', False)
        else:
            t.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_DEFAULT)
            t.set_editor_property('srgb', False)
        t.set_editor_property('never_stream', True)
        assert lib.save_loaded_asset(t, False)
        out[kind] = t
    return out


def ensure_parallax_materials(root, folder, output, fronts_pbr=False):
    """Build M_Rooms_Parallax and M_Dining_Parallax in output on T_Frontage (8x4), optionally with Normal & Roughness PBR."""
    import parallax_shaders

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    edit = u.MaterialEditingLibrary
    tex = _ensure_frontage_tex(root, folder)
    pbr = _ensure_frontage_pbr_tex(root, '/Game/Yaletown/Textures') if fronts_pbr else {}
    m_rooms = parallax_shaders.build_parallax_interior_material(
        tools, edit, lib, output, 'M_Rooms_Parallax', tex,
        emissive_scale=0.64, roughness=0.22, depth_scale=0.18,
        cells_u=8.0, cells_v=4.0,
        normal_tex=pbr.get('normal'), rough_tex=pbr.get('rough'),
    )
    m_dining = parallax_shaders.build_parallax_interior_material(
        tools, edit, lib, output, 'M_Dining_Parallax', tex,
        emissive_scale=1.08, roughness=0.20, depth_scale=0.16,
        cells_u=8.0, cells_v=4.0,
        normal_tex=pbr.get('normal'), rough_tex=pbr.get('rough'),
    )
    return {'Rooms': m_rooms, 'Dining': m_dining}


def _merge_chunks_2x2(meshes_dict):
    """Merge adjacent 480 m spatial chunks (`Role_gx_gy`) into 960 m super-chunks (`Role_sx_sy`) to cut actor/draw-call overhead."""
    merged = {}
    for key, d in meshes_dict.items():
        if not d.get('t'):
            continue
        parts = key.split('_')
        if len(parts) == 3:
            try:
                gx, gy = int(parts[1]), int(parts[2])
                mkey = f'{parts[0]}_{gx // 2}_{gy // 2}'
            except ValueError:
                mkey = key
        else:
            mkey = key
        dst = merged.setdefault(mkey, {'v': [], 't': [], 'uv': [] if d.get('uv') else None})
        base = len(dst['v'])
        dst['v'].extend(d['v'])
        if dst['uv'] is not None and d.get('uv'):
            dst['uv'].extend(d['uv'])
        for i0, i1, i2 in d['t']:
            dst['t'].append([base + i0, base + i1, base + i2])
    for m in merged.values():
        if m['uv'] is None:
            m.pop('uv', None)
    return merged


def install(root, folder, mesh, spawn, overrides, output, parallax=False, trim_fn=None, corridor_trim_fn=None, balcony_draw_dist=52000.0, rooms_draw_dist=59000.0, shop_draw_dist=48000.0, merge_balconies=False, fronts_pbr=False):
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    edit = u.MaterialEditingLibrary
    src = root / 'Tools/Downtown'
    payload = json.loads((src / 'fronts09.json').read_text())
    tex = _ensure_frontage_tex(root, folder)
    colors = {'Wine': (.25, .025, .031), 'Pine': (.016, .093, .075), 'Navy': (.02, .045, .094), 'Ochre': (.32, .14, .034), 'Trim': (.048, .054, .058), 'Line': (1, .61, .22)}

    def create(key):
        name = 'M_' + key
        if lib.does_asset_exist(folder + '/' + name):
            return u.load_asset(folder + '/' + name)
        mat = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())

        def plug(node, prop):
            assert edit.connect_material_property(node, '', getattr(u.MaterialProperty, 'MP_' + prop))

        if key in colors:
            mat.set_editor_property('two_sided', True)
            rgb = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -540, -140)
            rgb.set_editor_property('constant', u.LinearColor(*colors[key], 1))
            power = 1.55 if key == 'Line' else .08
        else:
            rgb = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -540, -140)
            rgb.set_editor_property('texture', tex)
            power = {'Rooms': .64, 'Dining': 1.08, 'Shop': 1.14}[key]
        plug(rgb, 'BASE_COLOR')
        plug(_binary(mat, u.MaterialExpressionMultiply, rgb, _const(mat, power, -520, 160), -205, 120), 'EMISSIVE_COLOR')
        plug(_const(mat, .24 if key in ('Rooms', 'Shop') else .53, -210, 280), 'ROUGHNESS')
        assert lib.save_loaded_asset(mat, False)
        return mat

    mats = {}
    if parallax:
        mats.update(ensure_parallax_materials(root, folder, output, fronts_pbr=fronts_pbr))
    if fronts_pbr:
        pbr = _ensure_frontage_pbr_tex(root, '/Game/Yaletown/Textures')
        sname = 'M_Shop_PBR'
        spath = output + '/' + sname
        if lib.does_asset_exist(spath):
            mats['Shop'] = u.load_asset(spath)
        else:
            smat = tools.create_asset(sname, output, u.Material, u.MaterialFactoryNew())
            rgb = edit.create_material_expression(smat, u.MaterialExpressionTextureSample, -560, -160)
            rgb.set_editor_property('texture', tex)
            edit.connect_material_property(rgb, '', u.MaterialProperty.MP_BASE_COLOR)
            em = _binary(smat, u.MaterialExpressionMultiply, rgb, _const(smat, 1.14, -560, 60), -220, 40)
            edit.connect_material_property(em, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
            rs = edit.create_material_expression(smat, u.MaterialExpressionTextureSample, -560, 220)
            rs.set_editor_property('texture', pbr['rough'])
            rs.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            edit.connect_material_property(rs, 'R', u.MaterialProperty.MP_ROUGHNESS)
            ns = edit.create_material_expression(smat, u.MaterialExpressionTextureSample, -560, 420)
            ns.set_editor_property('texture', pbr['normal'])
            ns.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            edit.connect_material_property(ns, '', u.MaterialProperty.MP_NORMAL)
            edit.connect_material_property(_const(smat, 0.84, -220, 320), '', u.MaterialProperty.MP_SPECULAR)
            assert lib.save_loaded_asset(smat, False)
            mats['Shop'] = smat

    trimmed_total = 0
    for key, d in payload['meshes'].items():
        role = key.split('_')[0]
        if role not in mats:
            mats[role] = create(role)
        source = folder if key == 'Dining' else '/Game/Yaletown/Generated09'
        if key in overrides:
            source, d = output, overrides[key]
        if trim_fn is not None:
            trimmed, n_rem = trim_fn(d)
            if trimmed is not None:
                source, d = output, trimmed
                trimmed_total += n_rem
        if corridor_trim_fn is not None and role in ('Shop', 'Trim', 'Wine', 'Pine', 'Navy', 'Ochre', 'Line'):
            trimmed_c, n_rem_c = corridor_trim_fn(d)
            if trimmed_c is not None:
                source, d = output, trimmed_c
                trimmed_total += n_rem_c
        if not d.get('t'):
            continue
        sm = mesh(source + '/SM_' + key, key, d, False)
        a = spawn(u.StaticMeshActor, 'Front_' + key)
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, mats[role])
        c.set_collision_profile_name('NoCollision')
        c.set_editor_property('cast_shadow', False)
        c.set_editor_property('affect_distance_field_lighting', False)
        c.set_editor_property('visible_in_ray_tracing', False)
        if '_' in key:
            c.set_editor_property('ld_max_draw_distance', float(rooms_draw_dist) if role == 'Rooms' else float(shop_draw_dist))
    u.log(f'FRONTAGE_OK {payload["counts"]} landmark_trimmed_tris={trimmed_total}')

    if parallax:
        import parallax_shaders

        balconies_path = src / 'balconies11.json'
        balconies = json.loads(balconies_path.read_text(encoding='utf8'))
        b_meshes = _merge_chunks_2x2(balconies['meshes']) if merge_balconies else balconies['meshes']
        bmats = {
            'BalconySlab': parallax_shaders.build_balcony_concrete_material(tools, edit, lib, output, 'M_BalconySlab'),
            'BalconyGlass': parallax_shaders.build_vancouver_glass_balcony_material(tools, edit, lib, output, 'M_VanGlass'),
        }
        b_spawned = 0
        for bkey, bd in b_meshes.items():
            if not bd.get('t'):
                continue
            brole = bkey.split('_')[0]
            sm = mesh(output + '/SM_' + bkey, bkey, bd, False)
            a = spawn(u.StaticMeshActor, bkey)
            c = a.static_mesh_component
            c.set_static_mesh(sm)
            c.set_material(0, bmats[brole])
            c.set_collision_profile_name('NoCollision')
            c.set_editor_property('cast_shadow', False)
            c.set_editor_property('affect_distance_field_lighting', False)
            c.set_editor_property('visible_in_ray_tracing', False)
            c.set_editor_property('ld_max_draw_distance', float(balcony_draw_dist))
            b_spawned += 1
        u.log(f'BALCONIES11_OK chunks={b_spawned} merged={merge_balconies} counts={balconies.get("counts", {})}')




