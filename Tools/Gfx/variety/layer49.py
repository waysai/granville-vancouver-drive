"""Drive54 map: Generated48 plus twelve one-of-a-kind buildings, murals, painted signs, ivy, scaffolds, cranes and rooftop signs.
Run round3.py, then with VAR_R3=1: geo_skin.py, geo_roofs.py, geo_depth.py. Then Editor.ps1 -Script <full path>/layer49.py   (GFX_REBUILD=1 rebuilds Generated49 only)"""
import sys, json, os, unreal as u
sys.path.insert(0, u.Paths.project_dir() + 'Tools/Gfx/variety'); import kit as K
world = K.start('/Game/Yaletown/Generated48', '/Game/Yaletown/Generated49'); B, T, MU = K.building(), K.trim(), K.mural(); S = K.street()
A, SD = u.Paths.project_dir() + 'Saved/Gfx/variety/street49/', u.Paths.project_dir() + 'Saved/Gfx/variety/street/'; index = json.load(open(SD + '_index.json')); part = lambda k: json.load(open(f'{A}{k}.json')); have = {f[:-5] for f in os.listdir(A)}
act = {a.get_actor_label(): a for a in K.actors.get_all_level_actors()}; gone = 0; OLD = tuple('Gfx48_' + r + '_' for r in ('Skin', 'Bld', 'TrimFar', 'TrimNear', 'BalcSlab', 'BalcGlass', 'StreetNew'))
for n, a in act.items():
    if n.startswith(OLD): K.actors.destroy_actor(a); gone += 1
owner = {**{k: n for n, k in index['swap'].items()}, **{k: 'Gfx48_' + k for k in index['add']}}; new = {}; cut = 0; groups = {}
src = lambda k: part(k) if k in have else json.load(open(f'{SD}{k}.json'))
for k in sorted(have):
    if k.startswith('StreetNew'): new[k] = part(k); continue
    if k.startswith('Other_'): d = part(k); a = act[k[6:]]; a.static_mesh_component.set_static_mesh(K.mesh(k, d)) if d['t'] else K.actors.destroy_actor(a); continue
    cut += 1
    if index['info'][k]['tint'] and k in index['swap'].values(): continue
    d = part(k); a = act[owner[k]]
    if d['t']: a.static_mesh_component.set_static_mesh(K.mesh('St_' + k, d))
    else: K.actors.destroy_actor(a)
# shopfront pieces that share the tinted material are joined per map square, so the graphics chip gets far fewer separate jobs
for n, k in index['swap'].items():
    if not index['info'][k]['tint'] or n not in act: continue
    a = act[n]; c = a.static_mesh_component; assert c.get_collision_profile_name() == 'NoCollision', n; assert a.get_actor_location().length() < 1, n
    groups.setdefault((tuple(n.split('_')[-2:]), *(c.get_editor_property(f) for f in ('ld_max_draw_distance', 'cast_shadow', 'affect_distance_field_lighting'))), []).append((n, k))
joined = 0
for q, ((c, far, shadow, field), L) in enumerate(sorted(groups.items(), key=str)):
    d = K.merge([x for x in (src(k) for _, k in L) if x['t']]); [K.actors.destroy_actor(act[n]) for n, _ in L]; joined += len(L)
    if d: K.place(f'Gfx49_Street_{c[0]}_{c[1]}_{q}', K.mesh(f'Street_{q}', d), S, far=far, shadow=shadow, field=field)
u.log(f'STREET joined {joined} into {len(groups)}')
skin = K.read('geo_skin49.json')['meshes']
for k, d in skin.items(): K.place('Gfx49_' + k, K.mesh(k, d), B, shadow=True, field=True)
extra = K.read('geo_extras.json')['meshes']; paint = {k: d for k, d in extra.items() if k.startswith('Mural')}
for k, d in paint.items(): K.place('Gfx49_' + k, K.mesh(k, d), MU, far=90000)
made = K.detail([K.read(f)['meshes'] for f in ('geo_roofs49.json', 'geo_depth49.json', 'geo_crowns.json', 'geo_unique.json')] + [{k: d for k, d in extra.items() if k not in paint}, new], 'Gfx49_', B, T, S)
K.finish(world, f'layer49 removed={gone} cut={cut} new={made} murals={len(paint)} skins={len(skin)}')
