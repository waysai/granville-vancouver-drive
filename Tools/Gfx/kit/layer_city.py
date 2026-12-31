"""City maps with the Vancouver Building Kit on the real buildings: Generated52 plus the pieces kit_city.py chose. Older maps are never written to.
Run kit_city.py, then geo_skin.py and geo_depth.py with VAR_R3=K<round>. Then Editor.ps1 -Script <full path>/layer_city.py with KIT_ROUND=1, 2 or 3 and GFX_REBUILD=1 -> Generated53, 54 or 55.
Old shopfront parts are cut only where a kit front stands (zones). Nothing with collision is touched, and the kit pieces have none, so everything the car can hit stays the same."""
import os, sys, json, math, time, unreal as u
R = u.Paths.convert_relative_path_to_full(u.Paths.project_dir()); sys.path.insert(0, R + 'Tools/Gfx/variety'); import kit as K
from unreal import MaterialProperty as P
RND = int(os.environ.get('KIT_ROUND', '1')); KEY = f'K{RND}'; SRC = '/Game/Yaletown/BuildingKit'; world = K.start('/Game/Yaletown/Generated52', f'/Game/Yaletown/Generated{52 + RND}'); S = u.MaterialSamplerType; T0 = time.time(); G, OK = u.GeometryScript_AssetUtils, u.GeometryScriptOutcomePins.SUCCESS
D = json.load(open(f'{R}Saved/Gfx/kit_city{KEY}.json')); want = {n: r['want']['slots'] for f in ('', '_bonus') for n, r in json.load(open(f'{R}Saved/Gfx/kit_import{f}.json')).items()}; say = lambda *a: u.log(f'CITY {time.time() - T0:.0f}s ' + ' '.join(map(str, a)))
# ---- walls, roofs and depth details, rebuilt with the kit walls left free
OLD = tuple('Gfx49_' + r + '_' for r in ('Skin', 'Bld', 'TrimFar', 'TrimNear', 'BalcSlab', 'BalcGlass', 'UBld', 'UTrim', 'UTrimNear')); gone = 0
for a in K.actors.get_all_level_actors():
    if a.get_actor_label().startswith(OLD): K.actors.destroy_actor(a); gone += 1
B, T = K.building(), K.trim(); skin = K.read(f'geo_skin{KEY}.json')['meshes']
for k, d in skin.items(): K.place('Kit53_' + k, K.mesh(k, d), B, shadow=True, field=True)
extra = {k: d for k, d in K.read('geo_extras.json')['meshes'].items() if not k.startswith('Mural')}
made = K.detail([K.read(f)['meshes'] for f in (f'geo_roofs{KEY}.json', f'geo_depth{KEY}.json', 'geo_crowns.json', 'geo_unique.json')] + [extra], 'Kit53_', B, T, None); say('removed', gone, 'skins', len(skin), 'details', made)
# ---- clear the old shopfronts out of the zones
CUT = ('Corridor3', 'Gfx48_StreetKeep', 'Gfx49_Street', 'Gfx46_ShopRoom', 'Gfx46_ShopSign', 'Gfx46_Valance', 'Gfx46_Prop', 'Gfx46_Marquee', 'District13_Marquee', 'District13_Neon', 'District13_RobsonGlow'); DEEP, SIDE = 230., 12.; cut = {}; Z = []
for ax, ay, ux, uy, nx, ny, L, z0, z1 in D['zones']:
    c = [ax + ux * L / 2 + nx * (DEEP - 60) / 2, ay + uy * L / 2 + ny * (DEEP - 60) / 2]; r = L / 2 + DEEP; Z.append((c, L + 2 * SIDE, DEEP + 60, z0, z1, math.degrees(math.atan2(uy, ux)), r))
for a in K.actors.get_all_level_actors():
    n = a.get_actor_label()
    if not n.startswith(CUT): continue
    c = a.static_mesh_component; o, x, _ = u.SystemLibrary.get_component_bounds(c); near = [z for z in Z if abs(o.x - z[0][0]) < x.x + z[6] and abs(o.y - z[0][1]) < x.y + z[6]]
    if not near: continue
    assert c.get_collision_profile_name() == 'NoCollision', n
    assert a.get_actor_location().length() < 1, n
    box = u.DynamicMesh()
    for q, l, w, z0, z1, yaw, _ in near: u.GeometryScript_Primitives.append_box(box, u.GeometryScriptPrimitiveOptions(), u.Transform(u.Vector(q[0], q[1], z0), u.Rotator(yaw=yaw), u.Vector(1, 1, 1)), l, w, z1 - z0)
    sm = c.static_mesh; dm = u.DynamicMesh(); q = u.GeometryScriptMeshReadLOD(); q.lod_type = u.GeometryScriptLODType.SOURCE_MODEL; q.lod_index = 0; _, res = G.copy_mesh_from_static_mesh_v2(sm, dm, u.GeometryScriptCopyMeshFromAssetOptions(), q); assert res == OK, n
    total = dm.get_triangle_count(); r = u.GeometryScript_MeshSelection.select_mesh_elements_inside_mesh(dm, box, u.Transform(), u.GeometryScriptMeshSelectionType.TRIANGLES, False, 0., .5, 3); s = r[-1] if isinstance(r, tuple) else r; r = u.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, s); k = r[-1] if isinstance(r, tuple) else r
    if not k: continue
    g = n.split('_')[0] + '_' + n.split('_')[1]; cut[g] = cut.get(g, 0) + k
    if k == total: K.actors.destroy_actor(a); continue
    new = u.EditorAssetLibrary.duplicate_asset(sm.get_path_name().split('.')[0], f'{K.OUT}/SM_Cut_{n}'.replace(' ', '_')); assert new, n
    w = u.GeometryScriptMeshWriteLOD(); w.lod_index = 0; o2 = u.GeometryScriptCopyMeshToAssetOptions(); o2.enable_recompute_normals = o2.enable_recompute_tangents = False; o2.replace_materials = False; _, res = G.copy_mesh_to_static_mesh(dm, new, o2, w); assert res == OK, n
    K.lib.save_loaded_asset(new, False); mats = [c.get_material(i) for i in range(c.get_num_materials())]; c.set_static_mesh(new); assert new.get_num_triangles(0) == total - k and mats == [c.get_material(i) for i in range(c.get_num_materials())], n
say('cut triangles', cut)
# ---- materials: one per texture set, colours carried by each copy (0-2 body, 3-5 trim, 6 sign, 7 room, 8 chance)
tx = lambda s, k: u.load_asset(f'{SRC}/T_VBK_{s}_{k}'); ISM = dict(used_with_instanced_static_meshes=True)
def samp(m, t, kind): return K.node(m, u.MaterialExpressionTextureSample, texture=t, sampler_type={'BC': S.SAMPLERTYPE_COLOR, 'E': S.SAMPLERTYPE_COLOR, 'N': S.SAMPLERTYPE_NORMAL, 'ORM': S.SAMPLERTYPE_MASKS}[kind])
def own(m, i, v=0.): return K.node(m, u.MaterialExpressionPerInstanceCustomData, data_index=i, const_default_value=v)
def master(s, at):
    m = K.material(f'M_KC_{s}_{at}', **ISM); c, n, o = (samp(m, tx(s, k), k) for k in ('BC', 'N', 'ORM')); v = K.node(m, u.MaterialExpressionPerInstanceCustomData3Vector, data_index=at, const_default_value=u.LinearColor(1, 1, 1, 1)); w = K.param(m, 'Wetness', 0.)
    K.out(K.custom(m, 'return C * T * lerp(1, .8, W);', 3, C=(c[0], 'RGB'), T=v, W=w), P.MP_BASE_COLOR); K.out((n[0], 'RGB'), P.MP_NORMAL); K.out(K.custom(m, 'return clamp(R * lerp(1, .72, W), .08, 1);', 1, R=(o[0], 'G'), W=w), P.MP_ROUGHNESS); K.out((o[0], 'B'), P.MP_METALLIC); K.out((o[0], 'R'), P.MP_AMBIENT_OCCLUSION); K.save(m); return m
def glow(s, name, rooms):
    m = K.material(name, **ISM); more = dict(C2=K.tex(m, K.texture('T_KitSigns2'))) if s == 'SignsRooms' else {}
    code = '''float2 dx = ddx(U), dy = ddy(U), uv = U; float mine = 0, board = 0; Em = 0;
SWAP
float3 c = mine > .5 ? OTHER : C1.SampleGrad(C1Sampler, uv, dx, dy).rgb, e = mine > .5 ? c * .55 : E1.SampleGrad(E1Sampler, uv, dx, dy).rgb;
float lit = LIT; Em = e * lerp(DAY, lit, saturate(N)); return c * BASE;'''
    swap = '''if (U.y < .5 && Sg > -.5) { board = 1; float s = round(Sg); mine = s > 15.5; s -= mine > .5 ? 16 : 0; uv = (float2(fmod(s, 2), floor(s / 2)) + clamp(frac(U * float2(2, 16)), .004, .996)) / float2(2, 16); }
else if (U.y > .5 && U.y < .8125 && Rm > -.5) { float2 t = float2(2, 6.4), q = (U - float2(0, .5)) * t; uv = (float2(fmod(round(Rm), 2), floor(round(Rm) / 2)) + clamp(frac(q), .004, .996)) / t + float2(0, .5); }''' if more else ''
    code = code.replace('SWAP', swap).replace('OTHER', 'C2.SampleGrad(C2Sampler, uv, dx, dy).rgb' if more else 'float3(0, 0, 0)').replace('LIT', '(H < .4 ? .03 : .3 + .8 * H)' if rooms else '1.9').replace('DAY', '.10' if rooms else '.26').replace('BASE', '.18' if rooms else '.45')
    n = K.custom(m, code, 3, (('Em', 3),), U=K.uv(m), C1=K.tex(m, tx(s, 'BC')), E1=K.tex(m, tx(s, 'E')), Sg=own(m, 6, -1.), Rm=own(m, 7, -1.), H=own(m, 8, .7), N=K.param(m, 'NightFactor'), **more); K.out((n[0], 'return'), P.MP_BASE_COLOR); K.out((n[0], 'Em'), P.MP_EMISSIVE_COLOR); K.out(K.const(m, .7), P.MP_ROUGHNESS); K.save(m); return m
def glass():
    m = K.material('M_KC_Glass', blend_mode=u.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING, **ISM); K.out(K.node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(.02, .028, .03, 1)), P.MP_BASE_COLOR); K.out(K.const(m, .06), P.MP_ROUGHNESS); K.out(K.const(m, .9), P.MP_SPECULAR); K.out(K.const(m, .22), P.MP_OPACITY); K.save(m); return m
BASE = {(s, at): master(s, at) for s in ('Masonry', 'PaintedWood', 'MetalConcrete') for at in (0, 3)}; GLOW = {('GlassInterior', False): glow('GlassInterior', 'M_KC_Glow', False), ('GlassInterior', True): glow('GlassInterior', 'M_KC_GlowRooms', True), ('SignsRooms', False): glow('SignsRooms', 'M_KC_GlowSigns', False)}; GLOW['SignsRooms', True] = GLOW['SignsRooms', False]; GLASS = glass(); LEAVES = K.material('M_KC_Leaves', blend_mode=u.BlendMode.BLEND_MASKED, two_sided=True, **ISM); lc = samp(LEAVES, tx('SignsRooms', 'BC'), 'BC'); K.out((lc[0], 'RGB'), P.MP_BASE_COLOR); K.out((lc[0], 'A'), P.MP_OPACITY_MASK); K.out(K.const(LEAVES, .75), P.MP_ROUGHNESS); K.save(LEAVES)
# ---- the pieces: one set of copies per kind and 200 m square
SQ = 20000.; sds = u.get_engine_subsystem(u.SubobjectDataSubsystem); BF = u.SubobjectDataBlueprintFunctionLibrary; SM = u.get_default_object(u.StaticMeshEditorSubsystem); holders = {}; comps = copies = 0
def holder(k):
    if k not in holders: a = K.actors.spawn_actor_from_class(u.Actor, u.Vector()); a.set_actor_label(f'KitCity_{k[0]}_{k[1]}'); holders[k] = a
    return holders[k]
def add(k):
    a = holder(k); h = sds.k2_gather_subobject_data_for_instance(a)[0]; s, why = sds.add_new_subobject(u.AddNewSubobjectParams(parent_handle=h, new_class=u.HierarchicalInstancedStaticMeshComponent, blueprint_context=None)); c = BF.get_object(BF.get_data(s)); assert c, why; return c
for n, rows in sorted(D['pieces'].items()):
    name = 'SM_VBK_' + n; sm = u.EditorAssetLibrary.duplicate_asset(f'{SRC}/{name}', f'{K.OUT}/{name}'); assert sm, n
    if sm.get_num_lods() > 1: SM.set_lod_screen_sizes(sm, [1., .30 if n.startswith('Ground') else .22]); say(n, 'lods', [round(float(x), 3) for x in SM.get_lod_screen_sizes(sm)])
    K.lib.save_loaded_asset(sm, False); names = [str(m.material_slot_name) for m in sm.static_materials]; slots = dict(q.split('=') for q in want[name].split(';')); win = n.startswith(('Window', 'Balcony')); mats = []
    for i, (slot, s) in enumerate(slots.items()): mats.append(GLASS if slot == 'Glass' else LEAVES if slot == 'Leaves' else GLOW[s, win] if slot == 'Glow' else BASE[s, 0 if slot == 'Body' else 3])
    assert len(mats) == len(names), (n, names, slots); sq = {}
    for r in rows: sq.setdefault((int(r[0] // SQ), int(r[1] // SQ)), []).append(r)
    far = 60000 if n.startswith('Roof') else 30000 if n.startswith('Ground') else 24000 if n.startswith(('Trim_FabricAwning', 'Balcony')) else 17000
    for k, L in sq.items():
        c = add(k); c.set_static_mesh(sm); [c.set_material(i, m) for i, m in enumerate(mats)]; c.set_collision_profile_name('NoCollision'); c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        for p, v in dict(mobility=u.ComponentMobility.STATIC, cast_shadow=n.startswith(('Trim_FabricAwning', 'Balcony', 'Window_BayWindowMiddle')), affect_distance_field_lighting=False, visible_in_ray_tracing=False, num_custom_data_floats=9, instance_start_cull_distance=int(far * .97), instance_end_cull_distance=far).items(): c.set_editor_property(p, v)
        c.add_instances([u.Transform(u.Vector(r[0], r[1], r[2]), u.Rotator(yaw=r[3]), u.Vector(r[4], r[5], r[6])) for r in L], False, True, False)
        c.set_editor_property('per_instance_sm_custom_data', [float(v) for r in L for v in r[7:16]])
        assert c.get_instance_count() == len(L); comps += 1; copies += len(L)
say('copies', copies, 'sets', comps); K.finish(world, f'layer_city {KEY} copies={copies} sets={comps} squares={len(holders)}')
# ---- read the saved map back: every copy must still be there with its colours
u.EditorLoadingAndSavingUtils.load_map(K.OUT + '/FirstDrive'); c2 = [c for a in K.actors.get_all_level_actors() if a.get_actor_label().startswith('KitCity_') for c in a.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent)]
got = sum(c.get_instance_count() for c in c2); data = sum(len(c.get_editor_property('per_instance_sm_custom_data')) for c in c2); u.log(f'CITY read back copies={got} of {copies}, data={data}'); assert got == copies and data == copies * 9, 'copies lost on save'; q = next(c for c in c2 if 'Restaurant' in c.static_mesh.get_name()); u.log(f'CITY sample {list(q.get_editor_property("per_instance_sm_custom_data"))[:9]}')
