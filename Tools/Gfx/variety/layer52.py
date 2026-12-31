"""Drive55 map: Generated49 without the two solid blocks across the Burrard Bridge road (shells 187 and 852).
They are the real bridge's stone tower pairs, which the City's outlines draw as one building each, so build.py filled in the archway. The hand-made gateways (Bridge23_*) stay.
Every mesh in the map is searched: triangles wholly inside a block's outline (plus 2.2 m) are cut, for looks and for collision. Editor.ps1 -Script <full path>/layer52.py   (GFX_REBUILD=1 rebuilds Generated52 only)"""
import sys, json, math, unreal as u
sys.path.insert(0, u.Paths.project_dir() + 'Tools/Gfx/variety'); import kit as K
world = K.start('/Game/Yaletown/Generated49', '/Game/Yaletown/Generated52'); G, OK = u.GeometryScript_AssetUtils, u.GeometryScriptOutcomePins.SUCCESS
KEEP = ('Bridge23_', 'City_Water', 'City_Road'); PAD = 220.; Z0, Z1 = -2000., 6500.
BOX = {187: [(-1003.0858, -121.6127), (-1016.4609, -149.1842), (-1023.7336, -145.6562), (-1010.3585, -118.0846)], 852: [(-1114.756, -100.8502), (-1101.4637, -73.7269), (-1094.1428, -77.3146), (-1107.4351, -104.438)]}
def prism(P):      # the block's outline rectangle grown by PAD on every side, as a closed box for the "inside" test
    c = [sum(p[i] for p in P) * 25 for i in (0, 1)]; e = [(P[1][0] - P[0][0], P[1][1] - P[0][1]), (P[2][0] - P[1][0], P[2][1] - P[1][1])]; L = [math.hypot(*x) for x in e]; d = [(x[0] / l, x[1] / l) for x, l in zip(e, L)]; h = [l * 50 + PAD for l in L]
    m = u.DynamicMesh(); t = u.Transform(u.Vector(c[0], c[1], Z0), u.Rotator(yaw=math.degrees(math.atan2(d[0][1], d[0][0]))), u.Vector(1, 1, 1)); u.GeometryScript_Primitives.append_box(m, u.GeometryScriptPrimitiveOptions(), t, h[0] * 2, h[1] * 2, Z1 - Z0); r = math.hypot(*h); return m, (c[0] - r, c[1] - r, c[0] + r, c[1] + r)
Q = {b: prism(P) for b, P in BOX.items()}; log = []; seen = []
for a in K.actors.get_all_level_actors():
    n = a.get_actor_label()
    for c in a.get_components_by_class(u.StaticMeshComponent):
        o, x, _ = u.SystemLibrary.get_component_bounds(c); near = [b for b, (_, r) in Q.items() if o.x - x.x < r[2] and o.x + x.x > r[0] and o.y - x.y < r[3] and o.y + x.y > r[1]]
        if not near or not c.static_mesh: continue
        if isinstance(c, u.InstancedStaticMeshComponent):
            hit = [i for i in range(c.get_instance_count()) for p in (c.get_instance_transform(i, True)[1].translation if isinstance(c.get_instance_transform(i, True), tuple) else c.get_instance_transform(i, True).translation,) for b in near if (p.x - (Q[b][1][0] + Q[b][1][2]) / 2) ** 2 + (p.y - (Q[b][1][1] + Q[b][1][3]) / 2) ** 2 < 1700 ** 2]
            seen.append((n, 'instances', len(hit))); continue
        if n.startswith(KEEP): seen.append((n, 'kept')); continue
        if a.get_actor_location().length() > 1: seen.append((n, 'moved actor', c.get_collision_profile_name())); continue
        sm = c.static_mesh; dm = u.DynamicMesh(); q = u.GeometryScriptMeshReadLOD(); q.lod_type = u.GeometryScriptLODType.SOURCE_MODEL; q.lod_index = 0; opt = u.GeometryScriptCopyMeshFromAssetOptions(); _, res = G.copy_mesh_from_static_mesh_v2(sm, dm, opt, q); assert res == OK, n
        total = dm.get_triangle_count(); cut = {}
        for b in near:
            r = u.GeometryScript_MeshSelection.select_mesh_elements_inside_mesh(dm, Q[b][0], u.Transform(), u.GeometryScriptMeshSelectionType.TRIANGLES, False, 0., .5, 3); s = r[-1] if isinstance(r, tuple) else r
            r = u.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, s); k = r[-1] if isinstance(r, tuple) else r
            if k: cut[b] = k
        if not cut: continue
        old = (c.get_collision_profile_name(), c.get_editor_property('hidden_in_game'), [c.get_material(i) for i in range(c.get_num_materials())]); name = f'SM_Open_{n}'.replace(' ', '_')
        if total == sum(cut.values()): K.actors.destroy_actor(a); log.append((n, total, cut, 'removed')); break
        body = sm.get_editor_property('body_setup').get_editor_property('collision_trace_flag'); new = u.EditorAssetLibrary.duplicate_asset(sm.get_path_name().split('.')[0], f'{K.OUT}/{name}'); assert new, n
        w = u.GeometryScriptMeshWriteLOD(); w.lod_index = 0; o2 = u.GeometryScriptCopyMeshToAssetOptions(); o2.enable_recompute_normals = o2.enable_recompute_tangents = False; o2.replace_materials = False
        _, res = G.copy_mesh_to_static_mesh(dm, new, o2, w); assert res == OK, n; K.lib.save_loaded_asset(new, False); c.set_static_mesh(new)
        assert new.get_num_triangles(0) == total - sum(cut.values()), (n, new.get_num_triangles(0), total, cut); assert new.get_editor_property('body_setup').get_editor_property('collision_trace_flag') == body, n
        assert old == (c.get_collision_profile_name(), c.get_editor_property('hidden_in_game'), [c.get_material(i) for i in range(c.get_num_materials())]), n; log.append((n, total, cut, str(old[0]), str(body)))
for x in log: u.log(f'CUT {x}')
u.log(f'SEEN {seen}'); K.finish(world, f'layer52 meshes cut={len(log)}')
