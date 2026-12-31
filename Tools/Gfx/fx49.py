"""Sky and driving-effect materials in /Game/Yaletown/FX49. Run: Tools/FirstDrive/Editor.ps1 -Script ../Gfx/fx49.py"""
from pathlib import Path
import unreal as u
root = Path(u.Paths.project_dir()).resolve(); OUT = '/Game/Yaletown/FX49'
lib, tools, M, P = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools(), u.MaterialEditingLibrary, u.MaterialProperty


def texture(name):
    t = u.AssetImportTask(); t.filename = str(root / f'Tools/Gfx/Textures/{name}.png'); t.destination_path = OUT; t.destination_name = name; t.automated = t.replace_existing = True
    tools.import_asset_tasks([t]); x = u.load_asset(f'{OUT}/{name}'); x.set_editor_property('srgb', False); x.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_MASKS)
    lib.save_loaded_asset(x, False); return x


def material(name, **props):
    p = f'{OUT}/{name}'
    if lib.does_asset_exist(p): m = u.load_asset(p); M.delete_all_material_expressions(m)
    else: m = tools.create_asset(name, OUT, u.Material, u.MaterialFactoryNew())
    for k, v in props.items(): m.set_editor_property(k, v)
    return m


def node(m, cls, **props):
    n = M.create_material_expression(m, cls, -600, 0)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n


def wire(a, out, b, pin): assert M.connect_material_expressions(a, out, b, pin), (a, out, b, pin)


def custom(m, code, size, inputs):
    """HLSL node. inputs: name -> (node, output pin)"""
    n = node(m, u.MaterialExpressionCustom, code=code, output_type=getattr(u.CustomMaterialOutputType, f'CMOT_FLOAT{size}')); arr = []
    for k in inputs: i = u.CustomInput(); i.set_editor_property('input_name', k); arr.append(i)
    n.set_editor_property('inputs', arr)
    for k, (s, pin) in inputs.items(): wire(s, pin, n, k)
    return n


def scalar(m, name, v): return node(m, u.MaterialExpressionScalarParameter, parameter_name=name, default_value=v), ''
def vector(m, name, *v): return node(m, u.MaterialExpressionVectorParameter, parameter_name=name, default_value=u.LinearColor(*v, 1)), ''
def data(m, i): return node(m, u.MaterialExpressionPerInstanceCustomData, data_index=i), ''
def texobj(m, t): return node(m, u.MaterialExpressionTextureObject, texture=t, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS), ''
def out(n, prop): assert M.connect_material_property(n, '', prop)


noise, puff = texture('T_SkyNoise49'), texture('T_Puff49')

# Sky dome. Two noise reads per pixel; the atmosphere stays physical and clouds sit in front of it.
m = material('M_Sky49', shading_model=u.MaterialShadingModel.MSM_UNLIT, two_sided=True, is_sky=True)
sky = custom(m, '''
float3 d = -normalize(View); float up = max(d.z, 0);
float2 uv = d.xy / (up + .16);
float a = Texture2DSampleLevel(Tex, TexSampler, uv * .055 + T * float2(.00042, .00023), 0).r;
float b = Texture2DSampleLevel(Tex, TexSampler, uv * .21 + T * float2(.0009, -.0004), 0).g;
float n = a * .72 + b * .28;
float dens = smoothstep(1 - Cover, 1 - Cover + Soft, n);
float body = smoothstep(1 - Cover, 1 - Cover + Soft * 2.6, n);
float hz = smoothstep(.015, .16, d.z);
float sunside = pow(saturate(dot(d, SunDir)), 5);
float3 cloud = lerp(Lit * (1 + sunside * 1.6), Shade, body * .85);
float s = Texture2DSampleLevel(Tex, TexSampler, uv * .9, 0).b;
float3 star = pow(s, 2.2) * Stars * hz;
float3 c = lerp(Atmos * AtmosMix + Zenith * (.35 + .65 * smoothstep(0, .55, up)) + star, cloud, dens * hz * Opac);
c += Glow * exp(-up * 5.5);
return lerp(Haze * HazeMix + c * (1 - HazeMix), c, smoothstep(-.01, .10, d.z));''', 3, {
    'View': (node(m, u.MaterialExpressionCameraVectorWS), ''), 'Tex': texobj(m, noise), 'T': (node(m, u.MaterialExpressionTime), ''),
    'Cover': scalar(m, 'Cover', .5), 'Soft': scalar(m, 'Soft', .3), 'Opac': scalar(m, 'Opacity', .9), 'Stars': scalar(m, 'Stars', 0), 'AtmosMix': scalar(m, 'AtmosMix', 1), 'Zenith': vector(m, 'Zenith', 0, 0, 0), 'HazeMix': scalar(m, 'HazeMix', .5),
    'Lit': vector(m, 'Lit', 8, 8, 8), 'Shade': vector(m, 'Shade', 3, 3.3, 3.8), 'Glow': vector(m, 'Glow', 0, 0, 0), 'Haze': vector(m, 'Haze', 3, 3, 3), 'SunDir': vector(m, 'SunDir', 0, 0, 1),
    'Atmos': (node(m, u.MaterialExpressionSkyAtmosphereViewLuminance), '')})
disk = node(m, u.MaterialExpressionSkyAtmosphereLightDiskLuminance)
add = node(m, u.MaterialExpressionAdd); wire(sky, '', add, 'A'); wire(disk, '', add, 'B'); out(add, P.MP_EMISSIVE_COLOR)
assert lib.save_loaded_asset(m, False)

# Lit soft sprites: smoke and spray pick up daylight, street lamps and headlights by themselves.
FX = dict(blend_mode=u.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL, two_sided=True, used_with_instanced_static_meshes=True)
for name, ch, rgb in (('M_Smoke49', 't.r', (.62, .62, .64)), ('M_Spray49', 't.r * .6 + t.g', (.55, .60, .66))):
    m = material(name, **FX)
    op = custom(m, f'float3 t = Texture2DSample(Tex, TexSampler, UV).rgb; return ({ch}) * A;', 1, {'Tex': texobj(m, puff), 'UV': (node(m, u.MaterialExpressionTextureCoordinate), ''), 'A': data(m, 0)})
    fade = node(m, u.MaterialExpressionDepthFade, fade_distance_default=35.0); wire(op, '', fade, 'Opacity'); out(fade, P.MP_OPACITY)
    out(node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(*rgb, 1)), P.MP_BASE_COLOR); out(node(m, u.MaterialExpressionConstant, r=1.0), P.MP_ROUGHNESS)
    assert lib.save_loaded_asset(m, False)

# Skid marks: instance data 0 = strength, 1 = time laid. The material fades them, so old marks cost no game time.
m = material('M_Skid49', blend_mode=u.BlendMode.BLEND_TRANSLUCENT, shading_model=u.MaterialShadingModel.MSM_UNLIT, used_with_instanced_static_meshes=True)
op = custom(m, '''float x = abs(UV.y * 2 - 1); float edge = 1 - smoothstep(.72, 1, x);
float grain = .72 + .28 * Texture2DSample(Tex, TexSampler, W.xy * .011).g; float rib = .86 + .14 * cos(UV.y * 31.4);
return A * edge * grain * rib * saturate((26 - (T - T0)) / 8);''', 1, {'UV': (node(m, u.MaterialExpressionTextureCoordinate), ''), 'Tex': texobj(m, noise), 'W': (node(m, u.MaterialExpressionWorldPosition), ''),
    'A': data(m, 0), 'T0': data(m, 1), 'T': (node(m, u.MaterialExpressionTime), '')})
out(op, P.MP_OPACITY); out(node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(.004, .004, .0045, 1)), P.MP_EMISSIVE_COLOR)
assert lib.save_loaded_asset(m, False)

m = material('M_Rain49', **FX)
out(node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(.85, .9, 1, 1)), P.MP_BASE_COLOR)
out(node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(.016, .021, .031, 1)), P.MP_EMISSIVE_COLOR)
out(node(m, u.MaterialExpressionConstant, r=.20), P.MP_OPACITY); assert lib.save_loaded_asset(m, False)
m = material('M_CarGlass49', blend_mode=u.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING, two_sided=False)
fr = node(m, u.MaterialExpressionFresnel, exponent=3.0, base_reflect_fraction=.0)
op = node(m, u.MaterialExpressionLinearInterpolate, const_b=.96); wire(scalar(m, 'Tint', .62)[0], '', op, 'A'); wire(fr, '', op, 'Alpha'); out(op, P.MP_OPACITY)
out(node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(.006, .008, .010, 1)), P.MP_BASE_COLOR)
out(node(m, u.MaterialExpressionConstant, r=.06), P.MP_ROUGHNESS); out(node(m, u.MaterialExpressionConstant, r=1.0), P.MP_SPECULAR)
assert lib.save_loaded_asset(m, False)
u.log('FIRSTDRIVE_OK fx49')
