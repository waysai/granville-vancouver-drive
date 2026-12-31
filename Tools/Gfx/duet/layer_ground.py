# Run by layer_duet.py when DUET_USE has "ground". Closes the holes in the city's ground with solid land and gives every open lot one clear surface.
# The road mesh and its collision stay as they are; near the driving lanes the old picture is used unchanged.
C2 = u.TextureCompressionSettings; kindt = K.texture('T_GroundKind61', 'mask', True); lawnt, gravt = K.texture('T_Lawn61'), K.texture('T_Gravel61'); olds = {}
def ground_material(src):
    n = src.get_name() + 'B'; G2 = K.lib.duplicate_asset(src.get_path_name().split('.')[0], f'{K.OUT}/{n}'); assert G2, n; Pm = u.MaterialProperty; ty = u.MaterialSamplerType
    mk = next(x for x in (u.load_asset(p) for p in ('/Game/Yaletown/Generated45/T_GroundMask45',)) if x); noise2 = u.load_asset('/Game/Yaletown/FX49/T_SkyNoise49'); T_ = lambda t, s: K.node(G2, u.MaterialExpressionTextureObject, texture=t, sampler_type=s)
    wp, cam = K.node(G2, u.MaterialExpressionWorldPosition), K.node(G2, u.MaterialExpressionCameraPositionWS); wet = K.param(G2, 'Wetness'); prev = lambda q: (K.M.get_material_property_input_node(G2, q), K.M.get_material_property_input_node_output_name(G2, q)); base, rough = prev(Pm.MP_BASE_COLOR), prev(Pm.MP_ROUGHNESS); assert base[0]
    head = 'float2 q = (P.xy - float2(-178000, -230000)) / 340000; float road = smoothstep(.485, .515, Texture2DSampleLevel(Mk, MkSampler, q, 0).r); float3 k = Texture2DSampleLevel(Kd, KdSampler, q, 0).rgb; float2 s = (k.rg * 2 - 1) * 400; float w = max(length(fwidth(P.xy)), 1.5);\n'
    c = K.custom(G2, head + '''if (road > .999) return B;
float n = Texture2DSampleLevel(Nz, NzSampler, P.xy * .0011, 0).r; float d = length(P - C); float far = saturate(d / 6000);
float2 j = abs(frac(P.xy / 300) - .5) * 300; float joint = lerp(saturate((min(150 - j.x, 150 - j.y) - 1) / 1.5), 1, far);
float3 c = float3(.205, .200, .190) * (.86 + .28 * n) * lerp(.72, 1, joint);
float2 r = float2(P.x * .8 - P.y * .6, P.x * .6 + P.y * .8); float2 dx = ddx(P.xy), dy = ddy(P.xy); float big = Texture2DSampleLevel(Nz, NzSampler, P.yx * .00037, 0).r;
float3 g = Texture2DSampleGrad(Lw, LwSampler, P.xy / 330, dx / 330, dy / 330).rgb * .6 + Texture2DSampleGrad(Lw, LwSampler, r / 1270, dx / 1270, dy / 1270).rgb * .5; g *= (.82 + .36 * big);
float3 v = Texture2DSampleGrad(Gv, GvSampler, P.xy / 260, dx / 260, dy / 260).rgb; v = lerp(v, float3(.215, .195, .165), saturate((d - 1200) / 5000)) * (.80 + .4 * big) * .62;
float a = smoothstep(-w, w, s.x), b = smoothstep(-w, w, s.y); c = lerp(lerp(c, g, a), v, b);
float e = min(abs(s.x), abs(s.y)); float curb = 1 - smoothstep(9 - .5 * w, 9 + .5 * w, e); float cap = 1 - smoothstep(55 - w, 55 + w, k.b * 800);
c = lerp(c, float3(.30, .295, .28) * (.9 + .2 * n), max(curb * saturate(18 / w), cap)); return lerp(c * lerp(1, lerp(.42, .62, max(a, b)), W), B, road);''', 3, P=wp, C=cam, W=wet, B=base, Mk=T_(mk, ty.SAMPLERTYPE_MASKS), Kd=T_(kindt, ty.SAMPLERTYPE_LINEAR_COLOR), Nz=T_(noise2, ty.SAMPLERTYPE_MASKS), Lw=T_(lawnt, ty.SAMPLERTYPE_COLOR), Gv=T_(gravt, ty.SAMPLERTYPE_COLOR)); K.out(c, Pm.MP_BASE_COLOR)
    if rough[0]: K.out(K.custom(G2, head + 'float soft = max(smoothstep(-w, w, s.x), smoothstep(-w, w, s.y)); return lerp(lerp(lerp(.85, .42, W), .92, soft), R, road);', 1, P=wp, W=wet, R=rough, Mk=T_(mk, ty.SAMPLERTYPE_MASKS), Kd=T_(kindt, ty.SAMPLERTYPE_LINEAR_COLOR)), Pm.MP_ROUGHNESS)
    K.save(G2); return G2
swaps = 0
for a in K.actors.get_all_level_actors():
    for c in a.get_components_by_class(u.StaticMeshComponent):
        for i in range(c.get_num_materials()):
            m = c.get_material(i)
            if m and m.get_name().startswith('M_Ground'):
                if m.get_path_name() not in olds: olds[m.get_path_name()] = ground_material(m)
                c.set_material(i, olds[m.get_path_name()]); swaps += 1; say('ground material on', a.get_actor_label(), m.get_path_name())
assert swaps and len(olds) == 1, olds; new = next(iter(olds.values())); gd = json.load(open(R + 'Saved/Gfx/duet/ground.json')); wall = next(u.load_asset(p.split('.')[0]) for p in K.lib.list_assets('/Game/Yaletown', True) if p.endswith('.M_BridgeConcrete'))
for key, d in gd.items():
    b = u.GeometryScriptSimpleMeshBuffers(); b.vertices = [u.Vector(*v) for v in d['v']]; b.triangles = [u.IntVector(*t) for t in d['t']]; b.uv0 = [u.Vector2D(v[0] / 400, v[1] / 400) for v in d['v']] if key == 'fill' else [u.Vector2D((v[0] + v[1]) / 400, v[2] / 400) for v in d['v']]
    if key == 'fill': b.normals = [u.Vector(0, 0, 1)] * len(d['v'])
    dm = u.DynamicMesh(); u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, b); assert dm.get_triangle_count() == len(d['t']), (key, dm.get_triangle_count(), len(d['t'])); o = u.GeometryScriptCreateNewStaticMeshAssetOptions(); o.enable_collision = True; o.collision_mode = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE; o.enable_nanite = False; o.enable_recompute_normals = key != 'fill'
    sm, st = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, f'{K.OUT}/SM_Ground61_{key}', o); assert sm, st; K.save(sm); a = K.actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector()); a.set_actor_label('Ground61_' + key); c = a.static_mesh_component
    c.set_static_mesh(sm); c.set_material(0, new if key == 'fill' else wall); c.set_collision_profile_name('BlockAll'); [c.set_editor_property(p, v) for p, v in dict(cast_shadow=False, affect_distance_field_lighting=False, visible_in_ray_tracing=False).items()]; say('ground', key, len(d['t']))
