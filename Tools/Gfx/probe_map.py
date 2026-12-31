"""List every material and shadow setting in a map. Run: Tools/FirstDrive/Editor.ps1 -Script ../Gfx/probe_map.py"""
import json
from pathlib import Path
import unreal as u
MAP = '/Game/Yaletown/Generated43/FirstDrive'
root = Path(u.Paths.project_dir()).resolve(); M = u.MaterialEditingLibrary
u.EditorLoadingAndSavingUtils.load_map(MAP)
mats, actors = {}, []
for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
    for c in a.get_components_by_class(u.StaticMeshComponent):
        sm = c.get_editor_property('static_mesh')
        if not sm: continue
        tris = sm.get_num_triangles(0); names = []
        for i in range(c.get_num_materials()):
            m = c.get_material(i)
            if not m: continue
            p = m.get_path_name().split('.')[0]; names.append(p)
            e = mats.setdefault(p, {'cls': type(m).__name__, 'actors': 0, 'tris': 0, 'ism': 0})
            e['actors'] += 1; e['tris'] += tris; e['ism'] += isinstance(c, u.InstancedStaticMeshComponent)
        b = sm.get_bounding_box()
        actors.append({'a': a.get_actor_label(), 'c': type(c).__name__, 'mesh': sm.get_path_name().split('.')[0], 'tris': tris, 'shadow': c.get_editor_property('cast_shadow'),
                       'n': c.get_instance_count() if isinstance(c, u.InstancedStaticMeshComponent) else 1, 'max': c.get_editor_property('ld_max_draw_distance'), 'hidden': a.get_editor_property('hidden'), 'mats': names,
                       'z': [round(b.min.z), round(b.max.z)], 'size': [round(b.max.x - b.min.x), round(b.max.y - b.min.y)]})
for p, e in mats.items():
    m = u.load_asset(p)
    if isinstance(m, u.Material):
        e['scalars'] = [str(n) for n in M.get_scalar_parameter_names(m)]
        n = M.get_material_property_input_node(m, u.MaterialProperty.MP_EMISSIVE_COLOR); e['emissive'] = type(n).__name__ if n else None
        if isinstance(n, u.MaterialExpressionConstant3Vector): c = n.get_editor_property('constant'); e['ergb'] = [round(c.r, 3), round(c.g, 3), round(c.b, 3)]
        n = M.get_material_property_input_node(m, u.MaterialProperty.MP_BASE_COLOR); e['base'] = type(n).__name__ if n else None
        if isinstance(n, u.MaterialExpressionConstant3Vector): c = n.get_editor_property('constant'); e['rgb'] = [round(c.r, 3), round(c.g, 3), round(c.b, 3)]
        e['blend'] = str(m.get_editor_property('blend_mode')).split('.')[-1].split(':')[0]; e['shading'] = str(m.get_editor_property('shading_model')).split('.')[-1].split(':')[0]
(root / 'Saved/Gfx/map43.json').write_text(json.dumps({'mats': mats, 'actors': actors}))
u.log('FIRSTDRIVE_OK probe_map')
