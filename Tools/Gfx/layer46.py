"""Drive51 map: Generated45 plus 16 new shops, their signs, food trucks, a flower kiosk, light arches and string lights.
Run make_shops46.py and geo46.py first, then: Tools/FirstDrive/Editor.ps1 -Script <full path>/layer46.py   (GFX_REBUILD=1 rebuilds Generated46 only)"""
import json, os
from pathlib import Path
import unreal as u
SRC, OUT = '/Game/Yaletown/Generated45', '/Game/Yaletown/Generated46'
root = Path(u.Paths.project_dir()).resolve(); lib, tools, M, P = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools(), u.MaterialEditingLibrary, u.MaterialProperty
if lib.does_asset_exist(OUT + '/FirstDrive'):
    if not os.environ.get('GFX_REBUILD'): raise RuntimeError('Generated46 exists. Set GFX_REBUILD=1 to rebuild it.')
    lib.delete_directory(OUT)
geo = json.loads((root / 'Tools/Gfx/geo46.json').read_text())
world = u.EditorLoadingAndSavingUtils.load_map(SRC + '/FirstDrive'); assert u.EditorLoadingAndSavingUtils.save_map(world, OUT + '/FirstDrive')
world = u.EditorLoadingAndSavingUtils.load_map(OUT + '/FirstDrive'); actors = u.get_editor_subsystem(u.EditorActorSubsystem)


def texture(name, point=False):
    t = u.AssetImportTask(); t.filename = str(root / f'Tools/Gfx/Textures/{name}.png'); t.destination_path = OUT; t.destination_name = name; t.automated = t.replace_existing = True; tools.import_asset_tasks([t]); x = u.load_asset(f'{OUT}/{name}')
    if point: x.set_editor_property('filter', u.TextureFilter.TF_NEAREST); x.set_editor_property('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS); x.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON)
    lib.save_loaded_asset(x, False); return x


def node(m, cls, **props):
    n = M.create_material_expression(m, cls, -600, 0)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n, ''


def wire(a, b, pin): assert M.connect_material_expressions(a[0], a[1], b[0], pin), pin
def out(a, prop): assert M.connect_material_property(a[0], a[1], prop)
def const(m, v): return node(m, u.MaterialExpressionConstant, r=v)
def night(m): return node(m, u.MaterialExpressionScalarParameter, parameter_name='NightFactor', default_value=1.0)
def tex(m, t): return node(m, u.MaterialExpressionTextureObject, texture=t, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
def uv(m, i=0): return node(m, u.MaterialExpressionTextureCoordinate, coordinate_index=i)
def material(name, **props):
    m = tools.create_asset(name, OUT, u.Material, u.MaterialFactoryNew()); [m.set_editor_property(k, v) for k, v in props.items()]; return m


def custom(m, code, size, **inputs):
    n = node(m, u.MaterialExpressionCustom, code=code, output_type=getattr(u.CustomMaterialOutputType, f'CMOT_FLOAT{size}')); arr = []
    for k in inputs: i = u.CustomInput(); i.set_editor_property('input_name', k); arr.append(i)
    n[0].set_editor_property('inputs', arr)
    for k, s in inputs.items(): wire(s, n, k)
    return n


save = lambda m: lib.save_loaded_asset(m, False) or (_ for _ in ()).throw(RuntimeError('save'))
# ---- a real room behind the glass: goods 35 cm in, back wall 2.6 m in, so the view shifts as the car passes
R = material('M_ShopRoom46')
room = custom(R, '''float2 S = float2(A.y, B.x); float cell = floor(A.x); float2 org = float2(fmod(cell, 4), floor(cell / 4)) * .25; float3 V = normalize(P - C); float3 r = cross(float3(0, 0, 1), -N);
float3 d = float3(dot(V, r), -V.z, max(dot(V, -N), .06)); float2 p = UV * S; float2 gx = ddx(UV) * .25, gy = ddy(UV) * .25; float D = 2.6;
float2 q = p + d.xy / d.z * .35; float2 f = q / S; float4 a = 0; if (all(f > .004) && all(f < .996)) a = Front.SampleGrad(FrontSampler, org + f * .25, gx, gy);
float tx = (d.x > 0 ? S.x - p.x : p.x) / max(abs(d.x), 1e-4), ty = (d.y > 0 ? S.y - p.y : p.y) / max(abs(d.y), 1e-4), tz = D / d.z; float t = min(tz, min(tx, ty)); float3 h = float3(p, 0) + d * t;
float2 b = clamp(h.xy / S, .012, .988); float side = t < tz ? 1 : 0; if (side > 0) { if (tx < ty) b.x = d.x > 0 ? .985 : .015; else b.x = lerp(.03, .97, b.x); }
float3 w = Back.SampleGrad(BackSampler, org + b * .25, gx * (1 + 2 * side), gy * (1 + 2 * side)).rgb; w *= lerp(1, lerp(.46, .86, saturate(h.z / D)), side) * .92;
return lerp(w, a.rgb, a.a);''', 3, UV=uv(R), A=uv(R, 1), B=uv(R, 2), P=node(R, u.MaterialExpressionWorldPosition), C=node(R, u.MaterialExpressionCameraPositionWS), N=node(R, u.MaterialExpressionVertexNormalWS), Front=tex(R, texture('T_ShopFront46')), Back=tex(R, texture('T_ShopBack46')))
out(custom(R, 'return X * .62;', 3, X=room), P.MP_BASE_COLOR); out(custom(R, 'float3 t = lerp(float3(.90, .97, 1.08), float3(1.10, .97, .80), frac(B.y * 7)); return X * t * lerp(.30, .72 + .40 * B.y, saturate(K));', 3, X=room, B=uv(R, 2), K=night(R)), P.MP_EMISSIVE_COLOR); out(const(R, .14), P.MP_ROUGHNESS); out(const(R, .35), P.MP_SPECULAR); save(R)


def signs(name, t):
    m = material(name); s = node(m, u.MaterialExpressionTextureSample, texture=t); out((s[0], 'RGB'), P.MP_BASE_COLOR); out(custom(m, 'return X * U.x * lerp(.10, 1.5, saturate(K));', 3, X=(s[0], 'RGB'), U=uv(m, 1), K=night(m)), P.MP_EMISSIVE_COLOR); out(const(m, .42), P.MP_ROUGHNESS); save(m); return m


sign_m, board_m, hero_m = signs('M_ShopSign46', texture('T_ShopSign46')), signs('M_Marquee46', texture('T_Marquee46')), signs('M_HeroSign46', texture('T_Hero46'))
K = material('M_Kit46'); s = node(K, u.MaterialExpressionTextureSample, texture=texture('T_Palette46', True)); out((s[0], 'RGB'), P.MP_BASE_COLOR); out(custom(K, 'return X * (U.x * U.x) * lerp(.35, 5.5, saturate(N)) + X * step(.001, U.x) * U.x * lerp(.1, .8, saturate(N));', 3, X=(s[0], 'RGB'), U=uv(K, 1), N=night(K)), P.MP_EMISSIVE_COLOR); out(custom(K, 'return max(U.y, .05);', 1, U=uv(K, 1)), P.MP_ROUGHNESS); save(K)
kinds = {'ShopRoom': (R, 60000), 'ShopSign': (sign_m, 26000), 'Marquee': (board_m, 40000), 'HeroSign': (hero_m, 45000), 'Valance': (K, 24000), 'Prop': (K, 9000), 'Hero': (K, 50000), 'Arch': (K, 90000), 'Festoon': (K, 60000)}
swap = {}; made = 0
for key, d in geo['meshes'].items():
    b = u.GeometryScriptSimpleMeshBuffers(); b.vertices = [u.Vector(*v) for v in d['v']]; b.normals = [u.Vector(*v) for v in d['n']]; b.triangles = [u.IntVector(*t) for t in d['t']]; b.uv0 = [u.Vector2D(*x) for x in d['uv']]
    if 'uv1' in d: b.uv1 = [u.Vector2D(*x) for x in d['uv1']]
    if 'uv2' in d: b.uv2 = [u.Vector2D(*x) for x in d['uv2']]
    kind = key.split('_')[0]; solid = kind == 'Hero'; dm = u.DynamicMesh(); u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, b); o = u.GeometryScriptCreateNewStaticMeshAssetOptions(); o.enable_collision = solid; o.collision_mode = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE; o.enable_nanite = False; o.enable_recompute_normals = False
    sm, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, f'{OUT}/SM_{key}', o); assert sm, status; lib.save_loaded_asset(sm, False)
    if kind == 'Swap': swap[key[5:]] = sm; continue
    mat, far = kinds[kind]; a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector()); a.set_actor_label('Gfx46_' + key); c = a.static_mesh_component; c.set_static_mesh(sm); c.set_material(0, mat); c.set_collision_profile_name('BlockAll' if solid else 'NoCollision'); made += 1
    # Chunks are 960 m wide and the distance is measured to the chunk middle, so each limit gets half a diagonal on top.
    for k, v in dict(cast_shadow=kind in ('Hero', 'Arch'), affect_distance_field_lighting=False, visible_in_ray_tracing=False, ld_max_draw_distance=far + 68000).items(): c.set_editor_property(k, v)
drop = set(geo['drop']); hit = set(); gone = 0
for a in actors.get_all_level_actors():
    label = a.get_actor_label()
    if label not in drop: continue
    hit.add(label)
    if label in swap: a.static_mesh_component.set_static_mesh(swap[label])
    else: actors.destroy_actor(a); gone += 1
assert hit == drop, sorted(drop - hit)[:8]
for x, y, z, r, g, b, power, radius in geo['lights']:
    a = actors.spawn_actor_from_class(u.PointLight, u.Vector(x, y, z)); a.set_actor_label('Gfx46_Light'); c = a.point_light_component; c.set_mobility(u.ComponentMobility.MOVABLE); c.set_intensity_units(u.LightUnits.CANDELAS); c.set_intensity(power / 60); c.set_light_color(u.LinearColor(r, g, b, 1)); c.set_attenuation_radius(radius); c.set_cast_shadows(False)
    for k, v in dict(source_radius=30, max_draw_distance=11000, max_distance_fade_range=2500, specular_scale=.35).items(): c.set_editor_property(k, v)
assert u.EditorLoadingAndSavingUtils.save_map(world, OUT + '/FirstDrive'); u.log(f'FIRSTDRIVE_OK layer46 new={made} swapped={len(hit) - gone} removed={gone} lights={len(geo["lights"])}')
