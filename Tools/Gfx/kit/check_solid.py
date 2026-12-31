"""Compares everything solid in Generated52 and Generated55: same meshes, places and collision settings. Saves nothing. Editor.ps1 -Script <full path>/check_solid.py"""
import unreal as u
def solid(m):
    u.EditorLoadingAndSavingUtils.load_map(f'/Game/Yaletown/{m}/FirstDrive'); o = []
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        for c in a.get_components_by_class(u.PrimitiveComponent):
            if c.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION: continue
            s = c.static_mesh if isinstance(c, u.StaticMeshComponent) else None; o.append((a.get_actor_label(), c.get_class().get_name(), s.get_path_name() if s else '', str(c.get_collision_profile_name()), tuple(round(v, 3) for q in (c.get_world_location(), c.get_world_rotation(), c.get_world_scale()) for v in q.to_tuple())))
    return sorted(o)
A, B = solid('Generated52'), solid('Generated55'); u.log(f'SOLID {len(A)} and {len(B)}, only before {[x for x in A if x not in B][:5]}, only after {[x for x in B if x not in A][:5]}'); assert A == B; u.log('FIRSTDRIVE_OK solid parts identical')
