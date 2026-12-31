"""Drive52 map: Generated46 with every generated building re-skinned from its identity. Shapes and collision stay: the old boxes are hidden but still solid.
Run make_walls47.py, identities.py and geo_skin.py first, then: Tools/FirstDrive/Editor.ps1 -Script <full path>/layer47.py   (GFX_REBUILD=1 rebuilds Generated47 only)"""
import sys, unreal as u
sys.path.insert(0, u.Paths.project_dir() + 'Tools/Gfx/variety'); import kit as K
world = K.start('/Game/Yaletown/Generated46', '/Game/Yaletown/Generated47'); g = K.read('geo_skin.json'); B = K.building()
rooms = None; limits = {}; mats = {}; gone = 0; hidden = 0
for a in K.actors.get_all_level_actors():
    n = a.get_actor_label()
    if n in ('City_Stone', 'City_Slate'):
        c = a.static_mesh_component; c.set_editor_property('hidden_in_game', True); c.set_visibility(False); c.set_editor_property('cast_shadow', False); c.set_editor_property('affect_distance_field_lighting', False); hidden += 1
    k = 'Rooms' if n.startswith('Front_Rooms_') else 'Facade' if n.startswith('Gfx45_Facade_') else 'FarFacade' if n.startswith('Gfx45_FarFacade_') else ''
    if k: c = a.static_mesh_component; limits[k] = (c.get_editor_property('ld_max_draw_distance'), c.get_editor_property('min_draw_distance')); mats[k] = c.get_material(0); K.actors.destroy_actor(a); gone += 1
assert hidden == 2 and len(mats) == 3
for k, d in g['meshes'].items(): K.place('Gfx47_' + k, K.mesh(k, d), B, shadow=True, field=True)
for k, d in g['keep'].items(): r = k.split('_')[0]; K.place(('Front_' if r == 'Rooms' else 'Gfx45_') + k, K.mesh('Keep_' + k, d), mats[r], *limits[r])
K.finish(world, f'layer47 skins={len(g["meshes"])} kept={len(g["keep"])} removed={gone}')
