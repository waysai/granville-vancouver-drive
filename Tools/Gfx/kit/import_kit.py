"""Imports the Vancouver Building Kit pieces (Claude Duet) into /Game/Yaletown/BuildingKit. Editor.ps1 -Script <full path>/import_kit.py
KIT_SET unset: the first 40 (Incoming/BuildingKit_Full) and Saved/Gfx/kit_import.json. KIT_SET=bonus: the 26 bonus pieces (Incoming/VBK_Bonus1-3) and Saved/Gfx/kit_import_bonus.json. Then run check_import.py."""
import csv, json, os, unreal as u
BONUS = os.environ.get('KIT_SET') == 'bonus'
R = u.Paths.convert_relative_path_to_full(u.Paths.project_dir()); DIRS = [f'{R}Tools/PhotoAsset/Incoming/{x}/VancouverBuildingKit/' for x in (('VBK_Bonus1', 'VBK_Bonus2', 'VBK_Bonus3') if BONUS else ('BuildingKit_Full',))]; O = '/Game/Yaletown/BuildingKit'
lib, tools = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools(); AU = u.GeometryScript_AssetUtils; OK = u.GeometryScriptOutcomePins.SUCCESS
def load(f, name, opt=None):
    t = u.AssetImportTask(); t.filename = f; t.destination_path = O; t.destination_name = name; t.automated = t.replace_existing = True; t.save = False
    if opt: t.options = opt
    tools.import_asset_tasks([t]); a = u.load_asset(f'{O}/{name}'); assert a, name; return a
for s in ('SignsRooms',) if BONUS else ('Masonry', 'PaintedWood', 'MetalConcrete', 'GlassInterior'):
    for k in ('BC', 'N', 'ORM') + (('E',) if s in ('GlassInterior', 'SignsRooms') else ()):
        x = load(f'{DIRS[0]}Textures/T_VBK_{s}_{k}.png', f'T_VBK_{s}_{k}'); C = u.TextureCompressionSettings
        x.set_editor_property('srgb', k in ('BC', 'E')); x.set_editor_property('compression_settings', C.TC_NORMALMAP if k == 'N' else C.TC_MASKS if k == 'ORM' else C.TC_DEFAULT)
        if k == 'N': x.set_editor_property('flip_green_channel', False)
        lib.save_loaded_asset(x, False)
def options(col=False):
    o = u.FbxImportUI(); o.import_mesh = True; o.import_materials = o.import_textures = o.import_as_skeletal = False; o.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH; o.automated_import_should_detect_type = False
    m = o.static_mesh_import_data
    for k, v in dict(combine_meshes=True, auto_generate_collision=col, generate_lightmap_u_vs=False, build_nanite=False, normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS, convert_scene=True, convert_scene_unit=True).items():
        try: m.set_editor_property(k, v)
        except Exception as e: u.log_warning(f'option {k} {e}')
    return o
rep = {}
for D, r in [(d, r) for d in DIRS for r in csv.DictReader(open(d + 'manifest.csv', encoding='utf-8'))]:
    n = r['name']; sm = load(f'{D}FBX/{n}.fbx', n, options('box' in r['collision'])); has = r['tris_lod1'] != ''
    lod = None
    if has:   # the far version is a second file: read it, then write it into detail level 1 of the same piece
        far = load(f'{D}FBX/{n}_LOD1.fbx', n + '_LOD1', options()); names = lambda m: [str(x.material_slot_name) for x in m.static_materials]; A, F = names(sm), names(far); dm = u.DynamicMesh()
        q = u.GeometryScriptMeshReadLOD(); q.lod_type = u.GeometryScriptLODType.SOURCE_MODEL; q.lod_index = 0
        _, res = AU.copy_mesh_from_static_mesh_v2(far, dm, u.GeometryScriptCopyMeshFromAssetOptions(), q); assert res == OK, (n, res)
        ids = {i: A.index(x) for i, x in enumerate(F)}
        for i in ids: u.GeometryScript_Materials.remap_material_i_ds(dm, i, 100 + ids[i])
        for i in range(len(A)): u.GeometryScript_Materials.remap_material_i_ds(dm, 100 + i, i)
        w = u.GeometryScriptMeshWriteLOD(); w.lod_index = 1; o = u.GeometryScriptCopyMeshToAssetOptions(); o.enable_recompute_normals = o.enable_recompute_tangents = False; o.replace_materials = False
        _, res = AU.copy_mesh_to_static_mesh(dm, sm, o, w); assert res == OK, (n, res); lod = [A, F]; lib.delete_asset(f'{O}/{n}_LOD1')
    b = sm.get_bounding_box(); lib.save_loaded_asset(sm, False)
    rep[n] = dict(min=[round(v, 1) for v in b.min.to_tuple()], max=[round(v, 1) for v in b.max.to_tuple()], tris=[sm.get_num_triangles(i) for i in range(sm.get_num_lods())], slots=[str(m.material_slot_name) for m in sm.static_materials], boxes=u.GeometryScript_Collision.get_simple_collision_shape_count(u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)), convex=0, want=dict(r), lod=lod)
json.dump(rep, open(R + f'Saved/Gfx/kit_import{"_bonus" * BONUS}.json', 'w'), indent=1); u.log(f'FIRSTDRIVE_OK import_kit {len(rep)}')
