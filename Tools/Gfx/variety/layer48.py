"""Drive53 map: Generated47 plus roofs, tower tops, wall depth, varied balconies and shopfronts that belong to their building.
Run geo_roofs.py, geo_depth.py, geo_street.py, geo_skin.py first, then Editor.ps1 -Script <full path>/layer48.py   (GFX_REBUILD=1 rebuilds Generated48 only)"""
import sys, json, unreal as u
sys.path.insert(0, u.Paths.project_dir() + 'Tools/Gfx/variety'); import kit as K
world = K.start('/Game/Yaletown/Generated47', '/Game/Yaletown/Generated48'); B, T = K.building(), K.trim(); S = K.street()
SD = u.Paths.project_dir() + 'Saved/Gfx/variety/street/'; part = lambda k: json.load(open(f'{SD}{k}.json')); st = part('_index'); skin = K.read('geo_skin.json'); roofs, depth = K.read('geo_roofs.json')['meshes'], K.read('geo_depth.json')['meshes']; act = {a.get_actor_label(): a for a in K.actors.get_all_level_actors()}
OLD = ('Gfx47_Skin_', 'BalconySlab_', 'BalconyGlass_', 'SkylineCrown17_CrownStone', 'SkylineCrown17_CrownGlass', 'SkylineCrown17_CrownGlow', 'SkylineCrown17_CrownMetal', 'SkylineCrown17_AviationRed', 'HeroCrown_', 'SkylineCrown17_HeroCrown'); gone = 0
for n, a in act.items():
    if n.startswith(OLD) or n in st['drop']: K.actors.destroy_actor(a); gone += 1
miss = [n for n in list(st['swap']) + list(st['drop']) if n not in act]; assert not miss, miss[:6]
for k, d in skin['meshes'].items(): K.place('Gfx48_' + k, K.mesh(k, d), B, shadow=True, field=True)
keep = {}   # parts that must not change keep the material and draw distance of the piece they were cut from
for k, a in st['add'].items():
    if a['like']: c = act[a['like']].static_mesh_component; keep[k] = (c.get_material(0), c.get_editor_property('ld_max_draw_distance'))
for label, key in st['swap'].items():
    if not st['info'][key]['t']: K.actors.destroy_actor(act[label]); continue
    c = act[label].static_mesh_component; c.set_static_mesh(K.mesh('St_' + key, part(key)))
    if st['info'][key]['tint']: c.set_material(0, S)
for k, (mat, far) in keep.items(): K.place('Gfx48_' + k, K.mesh(k, part(k)), mat, far=far)
new = {k: part(k) for k, a in st['add'].items() if not a['like']}
made = K.detail((roofs, depth, K.read('geo_crowns.json')['meshes'], new), 'Gfx48_', B, T, S)
K.finish(world, f'layer48 removed={gone} swapped={len(st["swap"])} new={made} skins={len(skin["meshes"])}')
