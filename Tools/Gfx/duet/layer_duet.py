"""City map with all static Duet assets: Generated55 plus the people, plants and waterfront pieces chosen by place_people.py, place_plants.py and place_water.py. Older maps are never written to.
Editor.ps1 -Script <full path>/layer_duet.py with GFX_REBUILD=1 -> Generated56. Nothing the car can hit is added, changed or removed. DUET_OUT and DUET_USE=people,plants,water choose the target and the parts."""
import json, os, sys, time, unreal as u
R = u.Paths.convert_relative_path_to_full(u.Paths.project_dir()); sys.path.insert(0, R + 'Tools/Gfx/variety'); import kit as K
OUT = os.environ.get('DUET_OUT') or 'Generated56'; USE = (os.environ.get('DUET_USE') or 'people,plants,water').split(','); world = K.start('/Game/Yaletown/Generated55', f'/Game/Yaletown/{OUT}'); T0 = time.time(); D = '/Game/Yaletown/Duet/'
G, OK = u.GeometryScript_AssetUtils, u.GeometryScriptOutcomePins.SUCCESS; say = lambda *a: u.log(f'LAYER {time.time() - T0:.0f}s ' + ' '.join(map(str, a)))
data = {k: json.load(open(f'{R}Saved/Gfx/duet/{k}.json')) for k in USE if k != 'ground'}
# ---- how far each kind is seen (cm) and whether it casts a shadow
FAR = json.load(open(R + 'Tools/Gfx/duet/far.json'))
def far(n): return next((v for k, v in FAR.items() if n[3:].startswith(k)), None) or (_ for _ in ()).throw(KeyError(n))
# ---- old things whose look is fully replaced
def inside(p, boxes): return any(b[0] * 100 <= p.x <= b[2] * 100 and b[1] * 100 <= p.y <= b[3] * 100 for b in boxes)
def cut(a, boxes):
    """Keeps only what stands inside the protected boxes."""
    c = a.static_mesh_component; assert a.get_actor_location().length() < 1, a.get_actor_label(); sm = c.static_mesh; dm, vol = u.DynamicMesh(), u.DynamicMesh(); q = u.GeometryScriptMeshReadLOD(); q.lod_type = u.GeometryScriptLODType.SOURCE_MODEL; q.lod_index = 0
    _, res = G.copy_mesh_from_static_mesh_v2(sm, dm, u.GeometryScriptCopyMeshFromAssetOptions(), q); assert res == OK
    for x0, y0, x1, y1 in boxes: u.GeometryScript_Primitives.append_box(vol, u.GeometryScriptPrimitiveOptions(), u.Transform(u.Vector((x0 + x1) * 50, (y0 + y1) * 50, -10000)), (x1 - x0) * 100, (y1 - y0) * 100, 40000)
    n = dm.get_triangle_count(); r = u.GeometryScript_MeshSelection.select_mesh_elements_inside_mesh(dm, vol, u.Transform(), u.GeometryScriptMeshSelectionType.TRIANGLES, True, 0., .5, 1); s = r[-1] if isinstance(r, tuple) else r; u.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, s); left = dm.get_triangle_count()
    if not left: K.actors.destroy_actor(a); return n, 0
    new = u.EditorAssetLibrary.duplicate_asset(sm.get_path_name().split('.')[0], f'{K.OUT}/SM_Keep_{a.get_actor_label()}'.replace(' ', '_')); assert new; w = u.GeometryScriptMeshWriteLOD(); w.lod_index = 0; o = u.GeometryScriptCopyMeshToAssetOptions(); o.enable_recompute_normals = o.enable_recompute_tangents = False; o.replace_materials = False
    _, res = G.copy_mesh_to_static_mesh(dm, new, o, w); assert res == OK; mats = [c.get_material(i) for i in range(c.get_num_materials())]; K.lib.save_loaded_asset(new, False); c.set_static_mesh(new); [c.set_material(i, m) for i, m in enumerate(mats)]; return n, left
rules = [r for d in data.values() for r in d.get('remove', [])]; hit = {i: 0 for i in range(len(rules))}
for a in list(K.actors.get_all_level_actors()):
    n = a.get_actor_label(); i = next((i for i, r in enumerate(rules) if n == r['actor']), next((i for i, r in enumerate(rules) if n.startswith(r['actor'])), None))
    if i is None: continue
    hit[i] += 1; keep = rules[i].get('keep_boxes_m')
    for c in a.get_components_by_class(u.PrimitiveComponent): assert c.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION or c.get_collision_profile_name() == 'NoCollision', (n, 'can be hit')
    if not keep: K.actors.destroy_actor(a); continue
    many = a.get_components_by_class(u.InstancedStaticMeshComponent)
    if many:
        for c in many: gone = [j for j in range(c.get_instance_count()) if not inside(c.get_instance_transform(j, True).translation, keep)]; total = c.get_instance_count(); c.remove_instances(gone); say('kept', n, total - len(gone), 'of', total)
    else: say('kept', n, *cut(a, keep))
for i, r in enumerate(rules): say('replaced', r['actor'], hit[i]); assert hit[i], r
# ---- the new things: one set of copies per kind and 200 m square
SQ = 20000.; sds = u.get_engine_subsystem(u.SubobjectDataSubsystem); BF = u.SubobjectDataBlueprintFunctionLibrary; holders = {}; copies = comps = 0
def add(k):
    if k not in holders: holders[k] = K.actors.spawn_actor_from_class(u.Actor, u.Vector()); holders[k].set_actor_label(f'Duet_{k[0]}_{k[1]}')
    h = sds.k2_gather_subobject_data_for_instance(holders[k])[0]; s, why = sds.add_new_subobject(u.AddNewSubobjectParams(parent_handle=h, new_class=u.HierarchicalInstancedStaticMeshComponent, blueprint_context=None)); c = BF.get_object(BF.get_data(s)); assert c, why; return c
for part, d in data.items():
    m = 0
    pieces = {n: list(v) for n, v in d['pieces'].items()}
    for n, v in d.get('tilted', {}).items(): pieces.setdefault(n, []).extend(v)   # a 14th number is the pitch
    for n, rows in sorted(pieces.items()):
        sm = u.load_asset(D + n); assert sm, n; dist, shadow = far(n); sq = {}
        for r in rows: assert len(r) in (13, 14), (n, r); sq.setdefault((int(r[0] // SQ), int(r[1] // SQ)), []).append(r)
        for k, L in sq.items():
            c = add(k); c.set_static_mesh(sm); c.set_collision_profile_name('NoCollision'); c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            for p, v in dict(mobility=u.ComponentMobility.STATIC, cast_shadow=shadow, affect_distance_field_lighting=False, visible_in_ray_tracing=False, num_custom_data_floats=8, instance_start_cull_distance=int(dist * .92), instance_end_cull_distance=dist).items(): c.set_editor_property(p, v)
            c.add_instances([u.Transform(u.Vector(*r[:3]), u.Rotator(yaw=r[3], pitch=r[13] if len(r) > 13 else 0), u.Vector(r[4], r[4], r[4])) for r in L], False, True, False); c.set_editor_property('per_instance_sm_custom_data', [float(v) for r in L for v in r[5:13]]); assert c.get_instance_count() == len(L); comps += 1; m += len(L)
    say(part, m); copies += m
if 'ground' in USE: exec(open(R + 'Tools/Gfx/duet/layer_ground.py', encoding='utf-8').read())
K.finish(world, f'layer_duet copies={copies} sets={comps} squares={len(holders)}')
u.EditorLoadingAndSavingUtils.load_map(K.OUT + '/FirstDrive'); c2 = [c for a in K.actors.get_all_level_actors() if a.get_actor_label().startswith('Duet_') for c in a.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent)]
got = sum(c.get_instance_count() for c in c2); n = sum(len(c.get_editor_property('per_instance_sm_custom_data')) for c in c2); u.log(f'LAYER read back copies={got} of {copies}'); assert got == copies and n == copies * 8, (got, n)
