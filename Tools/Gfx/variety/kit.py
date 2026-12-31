"""Shared Unreal helpers and the building materials for the variety maps (Generated47 onwards). Imported by layer47.py, layer48.py and layer49.py."""
import json, os
from pathlib import Path
import unreal as u
root = Path(u.Paths.project_dir()).resolve(); lib, tools, M, P = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools(), u.MaterialEditingLibrary, u.MaterialProperty
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
OUT = ''
save = lambda m: lib.save_loaded_asset(m, False) or (_ for _ in ()).throw(RuntimeError('save'))


def start(src, out):
    """Copies the previous map into a new folder. Older maps are never written to."""
    global OUT
    OUT = out
    if lib.does_asset_exist(out + '/FirstDrive'):
        if not os.environ.get('GFX_REBUILD'): raise RuntimeError(out + ' exists. Set GFX_REBUILD=1 to rebuild it.')
        lib.delete_directory(out)
    L = u.EditorLoadingAndSavingUtils; world = L.load_map(src + '/FirstDrive'); assert L.save_map(world, out + '/FirstDrive'); return L.load_map(out + '/FirstDrive')


def finish(world, text): assert u.EditorLoadingAndSavingUtils.save_map(world, OUT + '/FirstDrive'); u.log('FIRSTDRIVE_OK ' + text)
def read(name): return json.loads((root / 'Tools/Gfx/variety' / name).read_text())


def texture(name, kind='color', clamp=False):
    t = u.AssetImportTask(); t.filename = str(root / f'Tools/Gfx/Textures/{name}.png'); t.destination_path = OUT; t.destination_name = name; t.automated = t.replace_existing = True; tools.import_asset_tasks([t]); x = u.load_asset(f'{OUT}/{name}'); assert x, name
    C = u.TextureCompressionSettings
    if kind == 'mask': x.set_editor_property('srgb', False); x.set_editor_property('compression_settings', C.TC_BC7)
    if kind == 'data':
        for k, v in dict(srgb=False, compression_settings=C.TC_VECTOR_DISPLACEMENTMAP, filter=u.TextureFilter.TF_NEAREST, mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS, never_stream=True, power_of_two_mode=getattr(u.TexturePowerOfTwoSetting, 'NONE', u.TexturePowerOfTwoSetting.cast(0))).items(): x.set_editor_property(k, v)
    if clamp: x.set_editor_property('address_x', u.TextureAddress.TA_CLAMP); x.set_editor_property('address_y', u.TextureAddress.TA_CLAMP)
    save(x); return x


def array(name, files, kind):
    if os.environ.get('GFX_MATS') and lib.does_asset_exist(f'{OUT}/{name}'): return u.load_asset(f'{OUT}/{name}')
    a = tools.create_asset(name, OUT, u.Texture2DArray, u.Texture2DArrayFactory()); assert a, name
    src = [texture(f, kind) for f in files]; a.set_editor_property('source_textures', src)
    if kind == 'mask': a.set_editor_property('srgb', False)
    a.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_BC7); a.set_editor_property('address_x', u.TextureAddress.TA_WRAP); a.set_editor_property('address_y', u.TextureAddress.TA_WRAP)
    save(a); u.log(f'ARRAY {name} {len(a.get_editor_property("source_textures"))}'); return a


def material(name, **props):
    m = u.load_asset(f'{OUT}/{name}') if lib.does_asset_exist(f'{OUT}/{name}') else None
    if m: M.delete_all_material_expressions(m)
    else: m = tools.create_asset(name, OUT, u.Material, u.MaterialFactoryNew())
    [m.set_editor_property(k, v) for k, v in props.items()]; return m


def node(m, cls, **props):
    n = M.create_material_expression(m, cls, -600, 0)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n, ''


def wire(a, b, pin): assert M.connect_material_expressions(a[0], a[1], b[0], pin), pin
def out(a, prop): assert M.connect_material_property(a[0], a[1], prop), prop
def const(m, v): return node(m, u.MaterialExpressionConstant, r=v)
def param(m, name, v=1.0): return node(m, u.MaterialExpressionScalarParameter, parameter_name=name, default_value=v)
def uv(m, i=0): return node(m, u.MaterialExpressionTextureCoordinate, coordinate_index=i)
S = u.MaterialSamplerType
def tex(m, t, kind='color'): return node(m, u.MaterialExpressionTextureObject, texture=t, sampler_type={'color': S.SAMPLERTYPE_COLOR, 'mask': S.SAMPLERTYPE_LINEAR_COLOR, 'data': S.SAMPLERTYPE_LINEAR_COLOR}[kind])


def custom(m, code, size, outs=(), **inputs):
    T = u.CustomMaterialOutputType; n = node(m, u.MaterialExpressionCustom, code=code, output_type=getattr(T, f'CMOT_FLOAT{size}')); arr = []
    for k in inputs: i = u.CustomInput(); i.set_editor_property('input_name', k); arr.append(i)
    n[0].set_editor_property('inputs', arr)
    if outs:
        L = []
        for k, s in outs: o = u.CustomOutput(); o.set_editor_property('output_name', k); o.set_editor_property('output_type', getattr(T, f'CMOT_FLOAT{s}')); L.append(o)
        n[0].set_editor_property('additional_outputs', L)
    for k, s in inputs.items(): wire(s, n, k)
    return n


def mesh(key, d, collide=False):
    # Metres are stored at half precision: at most 6 cm off at the far end of the longest wall, so not visible.
    b = u.GeometryScriptSimpleMeshBuffers(); b.vertices = [u.Vector(*v) for v in d['v']]; b.triangles = [u.IntVector(*t) for t in d['t']]; b.uv0 = [u.Vector2D(*x) for x in d['uv']]
    if 'n' in d: b.normals = [u.Vector(*v) for v in d['n']]
    for i in range(1, 6):
        if f'uv{i}' in d: setattr(b, f'uv{i}', [u.Vector2D(*x) for x in d[f'uv{i}']])
    if 'col' in d: b.vertex_colors = [u.LinearColor(*(c if len(c) == 4 else (*c, 1))) for c in d['col']]
    dm = u.DynamicMesh(); u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, b); o = u.GeometryScriptCreateNewStaticMeshAssetOptions(); o.enable_collision = collide; o.collision_mode = u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE; o.enable_nanite = False; o.enable_recompute_normals = 'n' not in d
    sm, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, f'{OUT}/SM_{key}', o); assert sm, status
    lib.save_loaded_asset(sm, False); return sm


def place(label, sm, mat, far=0, near=0, shadow=False, field=False, collide=False):
    a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector()); a.set_actor_label(label); c = a.static_mesh_component; c.set_static_mesh(sm); c.set_material(0, mat); c.set_collision_profile_name('BlockAll' if collide else 'NoCollision')
    for k, v in dict(cast_shadow=shadow, affect_distance_field_lighting=field, visible_in_ray_tracing=False, ld_max_draw_distance=far, min_draw_distance=near).items(): c.set_editor_property(k, v)
    return a


# ------------------------------------------------------------------ the shared building material
BUILDING = r'''
float2 m = UV; float wi = round(A.x), wr = A.y, fh = max(F.x, 2.2), bw = max(F.y, .5), seed = G.x, H = G.y, gh = max(I.x, 2.4); int bi = (int)round(I.y);
float3 trim = pow(abs(Data.Load(int3(bi, 1, 0)).rgb), 2.2), glassT = pow(abs(Data.Load(int3(bi, 2, 0)).rgb), 2.2), tint = pow(abs(VC.rgb), 2.2); float4 info = Data.Load(int3(bi, 3, 0));
float3 rel = P - C; float dist = length(rel); float3 V = rel / dist; bool roof = VA < .5; bool flat_ = abs(N.z) > .7;
float3 Tn = flat_ ? float3(1, 0, 0) : normalize(float3(-N.y, N.x, 0)), Bn = flat_ ? float3(0, 1, 0) : float3(0, 0, 1);
const float SZ[16] = {SIZES};
float sz = SZ[(int)clamp(wi, 0, 15)]; float2 tu = m / sz + frac(seed * float2(17.3, 5.1)); tu.y = -tu.y; float bias = View.MaterialTextureMipBias;
float3 c = Col.SampleBias(ColSampler, float3(tu, wi), bias).rgb; float4 nt = Nrm.SampleBias(NrmSampler, float3(tu, wi), bias);
float4 g1 = Texture2DSampleBias(Grime, GrimeSampler, m / float2(9, 14) + seed * 3.7, bias), g2 = Texture2DSampleBias(Grime, GrimeSampler, m / 41 + seed * 1.9, bias);
float mk = wi < 1.5 ? 1 : (wi < 2.5 || wi > 3.5 && wi < 4.5) ? .5 : 0; float3 base = c * lerp(tint, lerp(float3(.34, .31, .27), tint, saturate((nt.a - .25) * 2)), mk) * 1.62; float rough = lerp(.35, 1, nt.b) * .95, metal = (wi > 11.5 && wi < 13.5) ? .15 : 0; float2 nxy = (nt.rg * 2 - 1) * (roof ? .5 : 1);
if (roof) { base = lerp(base, base * .62, g2.a) * lerp(1, .8, g1.g); rough = lerp(.92, .22, saturate(W * (g2.a * 1.5 - .1))); base *= lerp(1, .62, W); }
else { float age = (wi < 11.5 ? 1 : .35) * lerp(.5, 1.3, frac(seed * 11.7)); base *= 1 - age * (.34 * g1.r * smoothstep(.2, .9, g2.g + .3) + .16 * g2.a); base *= lerp(1, lerp(.62, 1, saturate(m.y / 2.2)), age * (.5 + .5 * g1.b)); base = lerp(base, dot(base, .333).xxx * 1.08, .16 * g2.g * age); base *= lerp(1, .80, W); rough = lerp(rough, rough * .72, W); }
float3 nrm = normalize(Tn * nxy.x + Bn * nxy.y + N * sqrt(saturate(1 - dot(nxy, nxy)))); float3 emi = 0; float spec = .4;
bool farOnly = wr < -1.5, kitWin = wr < -19.5; float ws = kitWin ? -wr - 22 : farOnly ? -wr - 2 : wr; float show = ws < -.5 || roof || flat_ ? 0 : (kitWin ? smoothstep(12500, 15500, dist) : farOnly ? smoothstep(26000, 34000, dist) : 1);
bool gf = m.y < gh; bool brick = wi < 6.5 || wi > 10.5 && wi < 11.5;
if (!roof && !flat_ && m.y > 0) { float b0 = smoothstep(gh - .42, gh - .38, m.y) * (1 - smoothstep(gh - .06, gh - .02, m.y)); base = lerp(base, trim * .8, b0 * (brick ? .85 : .3)); }
if (show > 0 && m.y > .05 && m.y < H - .25) {
  float2 cell = float2(bw, gf ? gh : fh), q0 = float2(m.x, gf ? m.y : m.y - gh), id = floor(q0 / cell); float2 p = q0 - id * cell; if (gf) id.y = -1; float2 px = max(fwidth(m), .0004); bool whole = gf || (id.y + 1) * fh + gh < H - .1;
  float4 r = float4(.14, .86, .20, .86); float2 pane = float2(2, 1); float rec = .28, fw = .06, arch = 0;
  if (ws < .5) { arch = .30; pane = float2(2, 2); } else if (ws < 1.5) { r = float4(.27, .73, .20, .86); pane = float2(1, 2); } else if (ws < 2.5) { r = float4(.09, .91, .18, .86); pane = float2(4, 4); fw = .035; }
  else if (ws < 3.5) { r = float4(.24, .76, .30, .82); rec = .18; } else if (ws < 4.5) { r = float4(0, 1, .33, .80); pane = float2(3, 1); rec = .10; fw = .05; } else if (ws < 5.5) { r = float4(.10, .90, .26, .82); pane = float2(3, 1); rec = .12; }
  else if (ws < 6.5) { r = float4(.10, .90, .03, .84); rec = .22; } else if (ws < 7.5) { r = float4(.09, .91, .13, .87); pane = float2(1, 1); rec = .55; fw = .05; } else if (ws < 8.5) { r = float4(.0, 1, .25, 1); rec = .04; fw = .035; }
  else if (ws < 9.5) { r = float4(.33, .67, .05, .95); pane = float2(1, 1); rec = .30; } else if (ws < 10.5) { r = float4(.27, .73, .28, .80); pane = float2(2, 3); rec = .10; fw = .07; } else { r = float4(.03, .97, .34, .84); pane = float2(1, 1); rec = .6; fw = 0; }
  if (gf && ws < 10.5) { r.zw = float2(.20, .80); r.xy = lerp(r.xy, float2(.12, .88), .6); arch *= .6; }
  float jit = frac(seed * 23.1) - .5; if (r.x > .05) r.xy += float2(-jit, jit) * .06; r.w += (ws < 7.5 ? jit * .05 : 0);
  float4 o = r * cell.xxyy; float hw = (o.y - o.x) * .5, cx = (o.x + o.y) * .5;
  float ap = arch * hw * pow(saturate(abs(p.x - cx) / hw), 2); float top = o.w - ap;
  float2 e0 = saturate((p - o.xz) / px + .5), e1 = saturate((float2(o.y, top) - p) / px + .5); if (r.x < .01) { e0.x = 1; e1.x = 1; } float open = e0.x * e0.y * e1.x * e1.y * (whole ? 1 : 0) * show;
  float cover = (r.y - r.x) * (r.w - r.z); float2 ww = px / cell; float det = saturate(1.7 - 2.6 * max(ww.x, ww.y)); open = lerp(cover * show * (whole ? 1 : 0), open, det);
  float3 vd = float3(dot(V, Tn), V.z, max(-dot(V, N), .12)); float near_ = saturate(1.4 - dist / 16000); float2 q = p + vd.xy / vd.z * rec * near_; float apq = arch * hw * pow(saturate(abs(q.x - cx) / hw), 2);
  bool in_ = (r.x < .01 || q.x > o.x && q.x < o.y) && q.y > o.z && q.y < o.w - apq; float2 s = float2((q.x - o.x) / (o.y - o.x), (q.y - o.z) / (o.w - o.z));
  float3 h3 = frac(float3(id.x + 7, id.y + 3, bi) * float3(.1031, .1130, .0973)); h3 += dot(h3, h3.yzx + 33.33); float h1 = frac((h3.x + h3.y) * h3.z), h2 = frac((h3.x + h3.z) * h3.y), hf = frac(sin(id.y * 12.9 + bi * 4.1) * 4375.5);
  // sill, head and surround
  if (brick || ws > 2.5 && ws < 3.5) { float2 a = saturate((p - float2(o.x - .12, o.z - .16)) / px + .5) * saturate((float2(o.y + .12, o.z) - p) / px + .5); float2 a2 = saturate((p - float2(o.x - .10, o.w - .02)) / px + .5) * saturate((float2(o.y + .10, o.w + .20) - p) / px + .5); float k = max(a.x * a.y, wi > 10.5 ? 1 * a2.x * a2.y : a2.x * a2.y * (arch > 0 ? 0 : 1)); base = lerp(base, lerp(trim, tint, .35) * .85, k * det * show * (whole ? 1 : 0)); }
  if (ws > 3.5 && ws < 4.5) base = lerp(base, trim * .75, step(p.y, .16) * det * show);
  float3 gc, ge = 0; float gr = .12;
  if (ws > 10.5) { gc = float3(.02, .021, .023) * lerp(.7, 2, h1); ge = float3(.8, .9, 1) * .10 * saturate(K); gr = .9; }
  else {
    // a simple room behind the glass: walls, floor, ceiling light and blinds, one per window bay
    float2 rp = float2(clamp(q.x, .02, cell.x - .02), clamp(q.y, .02, cell.y - .02)); float D = lerp(2.6, 5, h2); float tx = (vd.x > 0 ? cell.x - rp.x : rp.x) / max(abs(vd.x), 1e-3), ty = (vd.y > 0 ? cell.y - rp.y : rp.y) / max(abs(vd.y), 1e-3), tz = D / vd.z; float t = min(tz, min(tx, ty)); float3 hit = float3(rp, 0) + vd * t;
    float3 paint = lerp(float3(.62, .56, .48), float3(.46, .54, .58), h2) * lerp(.55, 1.1, h1); float3 room = paint * lerp(1, .45, saturate(hit.z / 6)); bool ceil_ = ty < min(tx, tz) && vd.y > 0; if (ty < min(tx, tz) && vd.y < 0) room *= .45; if (ceil_) room = lerp(room, 2.4, step(abs(frac(hit.z * .55) - .5), .13) * step(abs(hit.x / cell.x - .5), .28)); if (tz < min(tx, ty)) { float2 pic = abs(float2(hit.x / cell.x - .3 - .4 * h2, hit.y / cell.y - .55)); if (all(pic < float2(.13, .12))) room *= lerp(.35, 1.6, h1); if (hit.y < 1.0 * h2 + .3) room *= .5; }
    float bl = h1 > .55 ? (h1 - .55) * 1.7 : 0; float blind = step(1 - bl, s.y); room = lerp(room, float3(.80, .77, .70) * (.75 + .25 * step(.35, frac(q.y * 9))), blind * .9 * saturate(1 - px.y * 5));
    room = lerp(paint * .6, room, near_ > 0 ? det : 0);
    float lit = info.b, off = info.g; float on = lerp(step(h1, lit), step(hf, lit * 1.3) * step(.18, h2), off); on = lerp(lit * .8, on, saturate(det * 1.5)); float3 lc = lerp(float3(.72, .87, 1), float3(1, .64, .34), saturate(info.a + (h2 - .5) * .35)); 
    gc = room * .17 + glassT * .10; ge = room * lc * on * lerp(1, .55, off) * (pow(saturate(K), .6) * .95 + .02) * lerp(.55, 1.4, h2); gc = lerp(gc, glassT * .10, ws > 7.5 && ws < 8.5 ? .7 : .25);
    // frame and glazing bars
    float2 pw = (float2(o.y, o.w) - o.xz) / pane; float2 fr = frac(s * pane); float2 dd = min(fr, 1 - fr) * pw; float bar = 1 - min(saturate((dd.x - fw * .5) / px.x + .5), saturate((dd.y - fw * .5) / px.y + .5)); float2 ed = min(q - o.xz, float2(o.y, o.w - apq) - q); if (r.x < .01) ed.x = 9; bar = max(bar, 1 - saturate((min(ed.x, ed.y) - fw * 1.2) / max(px.x, px.y) + .5)); bar *= saturate(1.3 - 18 * max(px.x, px.y));
    gc = lerp(gc, trim * .7, bar); ge *= 1 - bar; gr = lerp(gr, .5, bar); if (!in_) { gc = tint * (q.y < o.z ? .75 : q.y > o.w - apq ? .22 : .42) * .8; ge = 0; gr = .8; }
  }
  base = lerp(base, gc, open); emi += ge * open; rough = lerp(rough, gr, open); metal *= 1 - open; spec = lerp(spec, .75, open); nrm = normalize(lerp(nrm, N, open)); nrm = normalize(nrm + (Tn * (h1 - .5) + Bn * (h2 - .5)) * .018 * open);
}
Nw = nrm; Ro = clamp(rough, .08, 1); Em = emi; Me = metal; Sp = spec;
return saturate(base);'''


def building(name='M_Bld47'):
    size = sizes()
    ca = array('TA_Wall47_C', [f'T_Wall47_{i:02d}_C' for i in range(16)], 'color'); na = array('TA_Wall47_N', [f'T_Wall47_{i:02d}_N' for i in range(16)], 'mask'); m = material(name, tangent_space_normal=False); vc = node(m, u.MaterialExpressionVertexColor)
    n = custom(m, BUILDING.replace("SIZES", size), 3, (('Nw', 3), ('Ro', 1), ('Em', 3), ('Me', 1), ('Sp', 1)), UV=uv(m), A=uv(m, 1), F=uv(m, 2), G=uv(m, 3), I=uv(m, 4), VC=vc, VA=(vc[0], 'A'), P=node(m, u.MaterialExpressionWorldPosition), C=node(m, u.MaterialExpressionCameraPositionWS), N=node(m, u.MaterialExpressionVertexNormalWS), Col=tex(m, ca), Nrm=tex(m, na, 'mask'), Grime=tex(m, texture('T_Grime47', 'mask'), 'mask'), Data=tex(m, texture('T_Bld47', 'data', True), 'data'), W=param(m, 'Wetness'), K=param(m, 'NightFactor'))
    out((n[0], 'return'), P.MP_BASE_COLOR)
    for k, p in (('Nw', P.MP_NORMAL), ('Ro', P.MP_ROUGHNESS), ('Em', P.MP_EMISSIVE_COLOR), ('Me', P.MP_METALLIC), ('Sp', P.MP_SPECULAR)): out((n[0], k), p)
    save(m); return m


def trim(name='M_Trim47'):
    """Painted parts with their own colour: uv0 metres, uv1 = (roughness, metallic), uv2 = (glow, building)."""
    m = material(name); g = node(m, u.MaterialExpressionTextureSample, texture=u.load_asset(OUT + '/T_Grime47'), sampler_type=S.SAMPLERTYPE_LINEAR_COLOR); wire(custom(m, 'return UV / 5 + B.y * .37;', 2, UV=uv(m), B=uv(m, 2)), g, 'UVs')
    vc, w, k = node(m, u.MaterialExpressionVertexColor), param(m, 'Wetness'), param(m, 'NightFactor'); r = uv(m, 1); e = uv(m, 2)
    out(custom(m, 'float3 c = pow(abs(VC.rgb), 2.2); return c * lerp(.68, 1.05, X.g) * (1 - .25 * X.r) * lerp(1, .82, W);', 3, VC=vc, X=(g[0], 'RGBA'), W=w), P.MP_BASE_COLOR); out(custom(m, 'return clamp(R.x * lerp(.85, 1.1, X.g) * lerp(1, .72, W), .08, 1);', 1, R=r, X=(g[0], 'RGBA'), W=w), P.MP_ROUGHNESS); out(custom(m, 'return R.y;', 1, R=r), P.MP_METALLIC)
    out(custom(m, 'return pow(abs(VC.rgb), 2.2) * E.x * lerp(.12, 3.2, saturate(K));', 3, VC=vc, E=e, K=k), P.MP_EMISSIVE_COLOR); save(m); return m


def street(name='M_Street47'):
    """Shopfront posts, plinths and frames in their building's own material: uv1 = (roughness, metallic), uv2 = (glow, building), uv3 = (wall or -1 for paint)."""
    m = material(name, tangent_space_normal=False); vc = node(m, u.MaterialExpressionVertexColor); ca, na = (u.load_asset(f'{OUT}/TA_Wall47_{x}') for x in 'CN'); assert ca and na
    n = custom(m, r'''float wi = round(X.x); float3 T = abs(N.z) > .7 ? float3(1, 0, 0) : normalize(float3(-N.y, N.x, 0)), Bn = abs(N.z) > .7 ? float3(0, 1, 0) : float3(0, 0, 1); float2 m = float2(dot(P, T), dot(P, Bn)) * .01; float3 tint = pow(abs(VC.rgb), 2.2); float bias = View.MaterialTextureMipBias;
float4 g = Texture2DSampleBias(Grime, GrimeSampler, m / float2(5, 7) + B.y * .37, bias); float3 base = tint * lerp(.75, 1.05, g.g); float r = R.x; float3 nn = N;
if (wi > -.5) { const float SZ[16] = {SIZES}; float2 tu = m / SZ[(int)clamp(wi, 0, 15)]; tu.y = -tu.y; float3 c = Col.SampleBias(ColSampler, float3(tu, wi), bias).rgb; float4 nt = Nrm.SampleBias(NrmSampler, float3(tu, wi), bias); float mk = wi < 1.5 ? 1 : wi < 2.5 ? .5 : 0; base = c * lerp(tint, lerp(float3(.34, .31, .27), tint, saturate((nt.a - .25) * 2)), mk) * 1.62 * lerp(.8, 1.05, g.g); r = lerp(.35, 1, nt.b) * .95; float2 q = nt.rg * 2 - 1; nn = normalize(T * q.x + Bn * q.y + N * sqrt(saturate(1 - dot(q, q)))); }
Nw = nn; Ro = clamp(r * lerp(1, .72, W), .08, 1); return saturate(base * (1 - .25 * g.r) * lerp(1, .80, W));'''.replace('SIZES', sizes()), 3, (('Nw', 3), ('Ro', 1)), R=uv(m, 1), B=uv(m, 2), X=uv(m, 3), VC=vc, P=node(m, u.MaterialExpressionWorldPosition), N=node(m, u.MaterialExpressionVertexNormalWS), Col=tex(m, ca), Nrm=tex(m, na, 'mask'), Grime=tex(m, u.load_asset(OUT + '/T_Grime47'), 'mask'), W=param(m, 'Wetness'))
    out((n[0], 'return'), P.MP_BASE_COLOR); out((n[0], 'Nw'), P.MP_NORMAL); out((n[0], 'Ro'), P.MP_ROUGHNESS); out(custom(m, 'return R.y;', 1, R=uv(m, 1)), P.MP_METALLIC); save(m); return m


def sizes(): return ', '.join(f'{x["size_m"]:.3f}' for x in read('walls47.json'))


def split(d, size):
    """Cuts a mesh into squares of `size` cm, so small detail can hide close by."""
    parts = {}
    for t in d['t']:
        x = sum(d['v'][i][0] for i in t) / 3; y = sum(d['v'][i][1] for i in t) / 3; parts.setdefault((int(x // size), int(y // size)), []).append(t)
    for k, T in parts.items():
        ids = sorted({i for t in T for i in t}); new = {i: j for j, i in enumerate(ids)}; e = {f: [d[f][i] for i in ids] for f in d if f != 't' and isinstance(d[f], list) and len(d[f]) == len(d['v'])}; e['t'] = [[new[i] for i in t] for t in T]; yield f'{k[0]}_{k[1]}'.replace('-', 'n'), e


def merge(ds):
    """Joins meshes that share a layout."""
    o = {}
    for d in ds:
        n = len(o.get('v', ())); [o.setdefault(f, []).extend(d[f] if f != 't' else [[i + n for i in t] for t in d['t']]) for f in d if isinstance(d[f], list)]
    return o


def detail(srcs, prefix, B, T, St):
    """Joins roof, depth and new street meshes by role and places them. Near detail is cut into 240 m squares; every limit adds half a square so nothing disappears too early."""
    rule = {'Bld': (B, 0, 0, True), 'TrimFar': (T, 0, 0, True), 'TrimNear': (T, 24000, 28000, False), 'BalcSlab': (T, 48000, 90000, True), 'BalcGlass': (T, 48000, 90000, False), 'StreetNew': (St, 48000, 26000, False), 'UBld': (B, 0, 0, True), 'UTrim': (T, 0, 0, True), 'UTrimNear': (T, 24000, 28000, False)}
    groups = {}; made = 0
    for src in srcs:
        for k, d in src.items():
            r = k.split('_')[0]; assert r in rule, k
            if d['t']: groups.setdefault((r, tuple(k.split('_')[-2:]), tuple(sorted(f for f in d if isinstance(d[f], list)))), []).append(d)
    for i, ((r, c, _), ds) in enumerate(groups.items()):
        mat, size, far, shadow = rule[r]; d = merge(ds)
        for s, e in (split(d, size) if size else [('all', d)]): name = f'{r}_{i}_{s}'; place(prefix + name, mesh(name, e), mat, far=far + size * .71 if far else 0, shadow=shadow); made += 1
    return made


def mural(name='M_Mural47'):
    """Painted walls: uv0 atlas, uv1 metres, alpha = how much paint is left."""
    t = texture('T_Mural47'); g = u.load_asset(OUT + '/T_Grime47'); m = material(name, blend_mode=u.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.4); a = node(m, u.MaterialExpressionTextureSample, texture=t, sampler_type=S.SAMPLERTYPE_COLOR)
    x = node(m, u.MaterialExpressionTextureSample, texture=g, sampler_type=S.SAMPLERTYPE_LINEAR_COLOR); wire(custom(m, 'return M / float2(9, 14);', 2, M=uv(m, 1)), x, 'UVs'); w = param(m, 'Wetness')
    out(custom(m, 'return saturate(C.rgb * lerp(.78, 1.05, X.g) * (1 - .22 * X.r) * lerp(1, .8, W));', 3, C=(a[0], 'RGBA'), X=(x[0], 'RGBA'), W=w), P.MP_BASE_COLOR); out(custom(m, 'return C.a + (X.g - .5) * .25;', 1, C=(a[0], 'RGBA'), X=(x[0], 'RGBA')), P.MP_OPACITY_MASK); out(custom(m, 'return lerp(.85, .5, W);', 1, W=w), P.MP_ROUGHNESS); save(m); return m
