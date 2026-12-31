"""Drive50 map: Generated44 plus one water, windows on blank walls, better trees, park planting and a ground that is not all asphalt.
Run geo45.py first, then: Tools/FirstDrive/Editor.ps1 -Script ../Gfx/layer45.py   (GFX_REBUILD=1 rebuilds Generated45 only)
The driving surface keeps its mesh and collision. Only its material changes."""
import json, os, sys
from pathlib import Path
import unreal as u
SRC, OUT = '/Game/Yaletown/Generated44', '/Game/Yaletown/Generated45'
root = Path(u.Paths.project_dir()).resolve(); lib, tools, M, P = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools(), u.MaterialEditingLibrary, u.MaterialProperty
if lib.does_asset_exist(OUT + '/FirstDrive'):
    if not os.environ.get('GFX_REBUILD'): raise RuntimeError('Generated45 exists. Set GFX_REBUILD=1 to rebuild it.')
    lib.delete_directory(OUT)
geo = json.loads((root / 'Tools/Gfx/geo45.json').read_text())
world = u.EditorLoadingAndSavingUtils.load_map(SRC + '/FirstDrive'); assert u.EditorLoadingAndSavingUtils.save_map(world, OUT + '/FirstDrive')
world = u.EditorLoadingAndSavingUtils.load_map(OUT + '/FirstDrive')
actors = u.get_editor_subsystem(u.EditorActorSubsystem)


def texture(name):
    t = u.AssetImportTask(); t.filename = str(root / f'Tools/Gfx/Textures/{name}.png'); t.destination_path = OUT; t.destination_name = name; t.automated = t.replace_existing = True
    tools.import_asset_tasks([t]); x = u.load_asset(f'{OUT}/{name}'); x.set_editor_property('srgb', False); x.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_MASKS)
    x.set_editor_property('address_x', u.TextureAddress.TA_CLAMP); x.set_editor_property('address_y', u.TextureAddress.TA_CLAMP); lib.save_loaded_asset(x, False); return x


def material(name, **props):
    m = tools.create_asset(name, OUT, u.Material, u.MaterialFactoryNew())
    for k, v in props.items(): m.set_editor_property(k, v)
    return m


def node(m, cls, **props):
    n = M.create_material_expression(m, cls, -600, 0)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n, ''


def wire(a, b, pin): assert M.connect_material_expressions(a[0], a[1], b[0], pin), pin
def out(a, prop): assert M.connect_material_property(a[0], a[1], prop)
def const(m, *v): return node(m, u.MaterialExpressionConstant, r=v[0]) if len(v) == 1 else node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(*v, 1))
def param(m, name, v=1.0): return node(m, u.MaterialExpressionScalarParameter, parameter_name=name, default_value=v)
def tex(m, t): return node(m, u.MaterialExpressionTextureObject, texture=t, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
def uv(m, i=0): return node(m, u.MaterialExpressionTextureCoordinate, coordinate_index=i)


def custom(m, code, size, **inputs):
    n = node(m, u.MaterialExpressionCustom, code=code, output_type=getattr(u.CustomMaterialOutputType, f'CMOT_FLOAT{size}')); arr = []
    for k in inputs: i = u.CustomInput(); i.set_editor_property('input_name', k); arr.append(i)
    n[0].set_editor_property('inputs', arr)
    for k, s in inputs.items(): wire(s, n, k)
    return n


noise = u.load_asset('/Game/Yaletown/FX49/T_SkyNoise49'); mask = texture('T_GroundMask45')
save = lambda m: lib.save_loaded_asset(m, False) or (_ for _ in ()).throw(RuntimeError('save'))

# ---- water: two moving ripple layers that calm with distance, so far water reads as a smooth sheet
W = material('M_Water45', tangent_space_normal=False)
wp, cam, tm = node(W, u.MaterialExpressionWorldPosition), node(W, u.MaterialExpressionCameraPositionWS), node(W, u.MaterialExpressionTime)
nrm = custom(W, '''float d = length(P - C); float k = saturate(1 - d / 90000); float2 q = P.xy; float e = 60;
float2 a = q * .00021 + T * float2(.006, .0035), b = q * .00083 - T * float2(.011, -.007);
#define H(o) (Texture2DSampleBias(Tex, TexSampler, a + (o) * .00021, 0).g * 1.0 + Texture2DSampleBias(Tex, TexSampler, b + (o) * .00083, 0).g * .45)
float h = H(float2(0, 0)); float2 g = float2(H(float2(e, 0)) - h, H(float2(0, e)) - h);
return normalize(float3(-g * lerp(.10, 1.15, k * k), 1));''', 3, P=wp, C=cam, T=tm, Tex=tex(W, noise)); out(nrm, P.MP_NORMAL)
out(const(W, .010, .026, .033), P.MP_BASE_COLOR); out(const(W, .5), P.MP_SPECULAR)
out(custom(W, 'return lerp(.09, .24, saturate(length(P - C) / 60000));', 1, P=wp, C=cam), P.MP_ROUGHNESS); save(W)

# ---- windows for blank walls: only the glass is drawn, the wall behind stays as it is
F = material('M_Facade45', blend_mode=u.BlendMode.BLEND_MASKED)
win = custom(F, '''float st = S.x; float2 Q = UV * float2(st > 1.5 ? 2 : 1, 1); float2 f = frac(Q), id = floor(Q), w = max(fwidth(Q), .0005);
float4 r = st < .5 ? float4(.20, .80, .26, .82) : st < 1.5 ? float4(.10, .90, .30, .80) : st < 2.5 ? float4(.035, .965, .16, .97) : float4(-.1, 1.1, .32, .80);
float2 lo = smoothstep(r.xz - w, r.xz + w, f), hi = 1 - smoothstep(r.yw - w, r.yw + w, f); float m = lo.x * lo.y * hi.x * hi.y;
float bar = st < .5 ? 0 : st < 1.5 ? 1 - smoothstep(.012, .012 + w.x, abs(f.x - .5)) : 0; m *= 1 - bar * saturate(1 - w.x * 8);
float3 p = frac(float3(id, S.y) * float3(.1031, .1130, .0973)); p += dot(p, p.yzx + 33.33); float h = frac((p.x + p.y) * p.z), g = frac((p.x + p.z) * p.y);
return float4(m, h, g, f.y);''', 4, UV=uv(F), S=uv(F, 1))
out(custom(F, 'return W.x;', 1, W=win), P.MP_OPACITY_MASK)
out(custom(F, 'float b = W.z > .62 ? smoothstep(W.z * .9, W.z * .9 + .02, W.w) : 0; return lerp(float3(.018, .024, .030) * lerp(.7, 2.2, W.y), float3(.20, .19, .17), b * .55);', 3, W=win), P.MP_BASE_COLOR)
out(custom(F, 'float on = step(1 - .30, W.y); float3 c = W.z < .7 ? float3(1, .62, .30) : float3(.70, .84, 1); return c * on * (.16 + .5 * W.z) * lerp(.25, 1, W.w * W.w) * saturate(N) * E;', 3, W=win, N=param(F, 'NightFactor'), E=param(F, 'Glow', .55)), P.MP_EMISSIVE_COLOR)
out(const(F, .16), P.MP_ROUGHNESS); out(const(F, .8), P.MP_SPECULAR); save(F)


# ---- leaves: shaded as a round crown instead of flat cards, natural greens, light wind
def leaves(name, texname, tint, bend):
    m = material(name, blend_mode=u.BlendMode.BLEND_MASKED, two_sided=True, tangent_space_normal=False, opacity_mask_clip_value=.35, shading_model=u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    t = node(m, u.MaterialExpressionTextureSample, texture=u.load_asset('/Game/Yaletown/Textures/' + texname)); w = node(m, u.MaterialExpressionWorldPosition)
    out(custom(m, '''float v = frac(sin(dot(floor(W.xy / 900), float2(12.99, 78.23))) * 43758.5); float g = dot(C, float3(.3, .59, .11));
return lerp(C, g.xxx, .48) * T * lerp(float3(.86, .94, .80), float3(1.16, 1.06, .92), v);''', 3, C=(t[0], 'RGB'), T=const(m, *tint), W=w), P.MP_BASE_COLOR)
    out((t[0], 'A'), P.MP_OPACITY_MASK); out(const(m, .95), P.MP_ROUGHNESS); out(const(m, .03), P.MP_SPECULAR)   # no shine against a low sun
    out(custom(m, 'return normalize(N);', 3, N=node(m, u.MaterialExpressionVertexNormalWS)), P.MP_NORMAL)   # the crown is round, so back faces keep its direction
    out(custom(m, 'return lerp(C, dot(C, float3(.3, .59, .11)).xxx, .35) * T * float3(.50, .56, .26);', 3, C=(t[0], 'RGB'), T=const(m, *tint)), P.MP_SUBSURFACE_COLOR)
    out(custom(m, 'float a = sin(T * 1.25 + W.x * .0021 + W.y * .0017) + .45 * sin(T * 3.1 + W.y * .011 + W.z * .013); return float3(a, a * .55, .25 * a) * B;', 3, T=node(m, u.MaterialExpressionTime), W=w, B=const(m, bend)), P.MP_WORLD_POSITION_OFFSET); save(m); return m


leaf = leaves('M_Leaf45', 'T_PNW_LeafCluster', (.86, .90, .74), 3.5); frond = leaves('M_Frond45', 'T_PNW_ConiferFrond', (.74, .84, .72), 5.0); under = leaves('M_Under45', 'T_PNW_LeafCluster', (.58, .70, .50), 1.0)
trunk = next(u.load_asset(p) for p in (SRC + '/M_PNW_TreeTrunk', '/Game/Yaletown/Generated43/M_PNW_TreeTrunk') if lib.does_asset_exist(p))

# ---- ground: asphalt only where cars drive; paving and planting elsewhere
G = lib.duplicate_asset(SRC + '/M_Road', OUT + '/M_Ground45'); x0, y0, size = geo['mask']
gw = node(G, u.MaterialExpressionWorldPosition)
gm = custom(G, f'''float2 q = (P.xy - float2({x0}, {y0})) / {size}; float2 k = Texture2DSampleLevel(Mk, MkSampler, q, 0).rg; float n = Texture2DSampleLevel(Tex, TexSampler, P.xy * .0011, 0).r;
float road = smoothstep(.485, .515, k.r); float grass = smoothstep(.35, .65, k.g * .8 + (n - .5) * .7);
float2 j = abs(frac(P.xy / 300) - .5) * 300; float joint = saturate((min(150 - j.x, 150 - j.y) - 1) / 1.5); float far = saturate(length(P - C) / 6000); joint = lerp(joint, 1, far);
return float4(road, grass, joint, n);''', 4, P=gw, C=node(G, u.MaterialExpressionCameraPositionWS), Mk=tex(G, mask), Tex=tex(G, noise)); wet = param(G, 'Wetness')
prev = lambda prop: (M.get_material_property_input_node(G, prop), M.get_material_property_input_node_output_name(G, prop))
base = prev(P.MP_BASE_COLOR); rough = prev(P.MP_ROUGHNESS)
out(custom(G, '''float3 pave = float3(.205, .200, .190) * (.86 + .28 * K.w) * lerp(.72, 1, K.z); float3 green = float3(.050, .078, .026) * (.7 + .6 * K.w);
return lerp(lerp(pave, green, K.y) * lerp(1, .42, W), B, K.x);''', 3, K=gm, W=wet, B=base), P.MP_BASE_COLOR)
if rough[0]: out(custom(G, 'return lerp(lerp(lerp(.85, .42, W), .9, K.y), R, K.x);', 1, K=gm, W=wet, R=rough), P.MP_ROUGHNESS)
save(G)

# ---- forest floor: no shine against a low sun, a little greener
gp = next(p for p in (f'{SRC}/M_StanleyGround', '/Game/Yaletown/Generated43/M_StanleyGround') if lib.does_asset_exist(p)); FF = lib.duplicate_asset(gp, OUT + '/M_StanleyGround')
# The old mapping stretched the picture into streaks on banks. World position at two scales keeps it even.
floor_tex = u.load_asset('/Game/Yaletown/Textures/T_forest_floor_diffuse'); fw = node(FF, u.MaterialExpressionWorldPosition); st = u.MaterialSamplerType.SAMPLERTYPE_COLOR
fa, fb2 = (node(FF, u.MaterialExpressionTextureSample, texture=floor_tex, sampler_type=st) for _ in range(2))
wire(custom(FF, 'return P.xy / 420;', 2, P=fw), fa, 'UVs'); wire(custom(FF, 'return float2(P.y, -P.x) / 1730;', 2, P=fw), fb2, 'UVs')
out(custom(FF, 'float3 c = A * lerp(.55, 1.5, dot(B, float3(.33, .33, .33)) * 2); return c * float3(.082, .160, .058) * 1.05;', 3, A=(fa[0], 'RGB'), B=(fb2[0], 'RGB')), P.MP_BASE_COLOR); out(const(FF, .97), P.MP_ROUGHNESS); out(const(FF, .02), P.MP_SPECULAR); save(FF)

# ---- repeated shopfronts: each window gets its own light, each fascia its own paint. The random pair sits in uv1
shops = {}


def shop_material(path):
    if path in shops: return shops[path]
    name = path.split('/')[-1]; m = lib.duplicate_asset(path, f'{OUT}/{name}'); assert isinstance(m, u.Material), path; h = uv(m, 1); paint = 'RetailWhite' in name; dining = 'Dining' in name
    if paint: tint = 'float3 p[6] = {float3(.92,.90,.84), float3(.10,.16,.24), float3(.34,.09,.08), float3(.12,.24,.17), float3(.58,.40,.17), float3(.16,.15,.15)}; float3 T = p[min(5, int(H.x * 6))] * lerp(.85, 1.1, H.y);'
    elif dining: tint = 'float3 T = lerp(float3(.90, .97, 1.06), float3(1.08, .96, .82), H.x) * lerp(.62, 1.18, H.y);'
    else: tint = 'float3 T = lerp(float3(.80, .95, 1.15), float3(1.15, .92, .66), H.x) * lerp(.60, 1.20, H.y);'
    for prop in (P.MP_BASE_COLOR, P.MP_EMISSIVE_COLOR):
        b = (M.get_material_property_input_node(m, prop), M.get_material_property_input_node_output_name(m, prop))
        if b[0]: out(custom(m, tint + ' return B * T;', 3, B=b, H=h), prop)
    save(m); shops[path] = m; return m


# ---- meshes
kinds = {'Land': (FF, 400000), 'Facade': (F, 250000), 'FarFacade': (F, 250000), 'Leaf': (leaf, 90000), 'Frond': (frond, 200000), 'WestLeaf': (leaf, 90000), 'WestTrunk': (trunk, 60000), 'ParkFrond': (frond, 200000), 'ParkLeaf': (leaf, 120000), 'ParkTrunk': (trunk, 90000), 'Under': (under, 16000)}
# Modelled windows stop drawing at this distance. The far panels start 340 m later (half their square), so the two never overlap.
hide = max(a.static_mesh_component.get_editor_property('ld_max_draw_distance') for a in actors.get_all_level_actors() if a.get_actor_label().startswith('Front_Rooms_')); u.log(f'window detail hides at {hide}'); assert hide > 0
replaced = set(); shop_mesh = {}; swapped = 0
for key, d in geo['meshes'].items():
    b = u.GeometryScriptSimpleMeshBuffers(); b.vertices = [u.Vector(*v) for v in d['v']]; b.normals = [u.Vector(*v) for v in d['n']]; b.triangles = [u.IntVector(*t) for t in d['t']]; b.uv0 = [u.Vector2D(*x) for x in d['uv']]
    if 'uv1' in d: b.uv1 = [u.Vector2D(*x) for x in d['uv1']]
    dm = u.DynamicMesh(); u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, b); o = u.GeometryScriptCreateNewStaticMeshAssetOptions(); o.enable_collision = key.startswith('Land'); o.collision_mode = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE; o.enable_nanite = False; o.enable_recompute_normals = False
    sm, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, f'{OUT}/SM_{key}', o); assert sm, status; lib.save_loaded_asset(sm, False)
    if key.startswith('Shop_'): shop_mesh[key[5:]] = sm; continue
    mat, far = kinds[key.split('_')[0]]; a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector()); a.set_actor_label('Gfx45_' + key); c = a.static_mesh_component
    c.set_static_mesh(sm); c.set_material(0, mat); c.set_collision_profile_name('BlockAll' if key.startswith('Land') else 'NoCollision')     # park land is solid: a car that leaves the road stays on it
    for k, v in dict(cast_shadow=False, affect_distance_field_lighting=False, visible_in_ray_tracing=False, ld_max_draw_distance=far, world_position_offset_disable_distance=9000).items(): c.set_editor_property(k, v)
    if key.startswith('FarFacade'): c.set_editor_property('min_draw_distance', hide + 34500)
    if 'old' in d: replaced.add(d['old'])
plane = u.load_asset('/Engine/BasicShapes/Plane')
for i, (x, y, sx, sy) in enumerate(((-600000, -1150000, 26000, 15000), (-1100000, 50000, 14000, 9000))):   # Burrard Inlet to the north, open strait to the west
    a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(x, y, -905)); a.set_actor_label(f'Gfx45_Inlet_{i}'); a.set_actor_scale3d(u.Vector(sx, sy, 1)); c = a.static_mesh_component
    c.set_static_mesh(plane); c.set_material(0, W); c.set_collision_profile_name('NoCollision'); c.set_editor_property('cast_shadow', False); c.set_editor_property('affect_distance_field_lighting', False)
removed = 0
for a in actors.get_all_level_actors():
    label = a.get_actor_label()
    if label in replaced or label.startswith(('District13_WestEndTrunk', 'District13_WestEndFoliage')): actors.destroy_actor(a); removed += 1; continue
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if not c.get_editor_property('static_mesh'): continue
        if label in shop_mesh:
            old = c.get_material(0).get_path_name().split('.')[0]; c.set_static_mesh(shop_mesh[label]); c.set_material(0, shop_material(old)); swapped += 1; continue
        for i in range(c.get_num_materials()):
            n = c.get_material(i).get_name() if c.get_material(i) else ''
            if n in ('M_Water', 'M_WaterFront', 'M_BayWater'): c.set_material(i, W)
            elif n == 'M_StanleyGround': c.set_material(i, FF)
            elif n == 'M_Road' and label == 'Road': c.set_material(i, G)
assert u.EditorLoadingAndSavingUtils.save_map(world, OUT + '/FirstDrive')
u.log(f'FIRSTDRIVE_OK layer45 meshes={len(geo["meshes"])} replaced={removed} shops={swapped}/{len(shop_mesh)}')
