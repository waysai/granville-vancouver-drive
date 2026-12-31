"""Compares everything solid in Generated55 and Generated58: same meshes, places and collision settings. Saves nothing. Editor.ps1 -Script <full path>/check_solid.py"""
import unreal as u
def solid(m):
    u.EditorLoadingAndSavingUtils.load_map(f'/Game/Yaletown/{m}/FirstDrive'); o = []
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        for c in a.get_components_by_class(u.PrimitiveComponent):
            if c.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION: continue
            s = c.static_mesh if isinstance(c, u.StaticMeshComponent) else None; o.append((a.get_actor_label(), c.get_class().get_name(), s.get_path_name() if s else '', str(c.get_collision_profile_name()), tuple(round(v, 3) for q in (c.get_world_location(), c.get_world_rotation(), c.get_world_scale()) for v in q.to_tuple())))
    return sorted(o)
import collections
A, B = solid('Generated55'), solid('Generated58'); sa, sb = set(A), set(B)
for n, d in (('ONLY BEFORE', sa - sb), ('ONLY AFTER', sb - sa)):
    u.log(f'SOLID {n} {len(d)}: ' + str(collections.Counter((x[2].split('/')[-1], x[3]) for x in d).most_common(25)))
    for x in sorted(d)[:12]: u.log(f'SOLID {n} {x}')
u.log(f'SOLID {len(A)} and {len(B)}'); u.log('FIRSTDRIVE_OK compared')
