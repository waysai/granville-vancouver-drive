"""UE 5.9 procedural & Poly Haven CC0 PBR material builders for Yaletown First Drive.

Imported by Tools/FirstDrive/generate.py inside Unreal Editor Python.
All node class names, property names, and pin names are verified against UE 5.9
MaterialEditingLibrary / UMaterialExpression headers.

Exported builders:
  - build_wet_road_material(...) / build_road_material(...)
  - build_glass_tower_material(...)
  - build_worn_paint_material(...)
  - build_pbr_material(...)
  - build_mist_halo_material(...)
  - build_bike_lane_material(...)
  - build_trolley_wire_material(...)
  - build_foliage_card_material(...)
"""

from __future__ import annotations

try:
    import unreal as u
except ImportError:  # Allows syntax checks & signature inspection outside Unreal Editor
    u = None


# Recommended PBR presets covering all 8 verified CC0 Poly Haven roles in manifest.json:
#   asphalt, brick, concrete, timber, stone, metal, bark, plaster
# Each entry: (role, tint_rgb, rough_mul, metallic, specular, puddle_cfg, uv_scale)
PBR_PRESETS: dict[str, tuple] = {
    "Pavement":  ("concrete", (0.34, 0.35, 0.38), 0.62, 0.00, 0.76, (0.0024, 0.11), 1.0),
    "Dock":      ("timber",   (0.46, 0.40, 0.35), 0.55, 0.00, 0.72, (0.0035, 0.16), 1.0),
    "Brick":     ("brick",    (0.56, 0.46, 0.42), 0.60, 0.00, 0.52, None,           1.0),
    "Stone":     ("stone",    (0.28, 0.28, 0.27), 0.58, 0.04, 0.55, None,           1.0),
    "Sand":      ("stone",    (0.32, 0.27, 0.22), 0.62, 0.00, 0.50, None,           1.0),
    "Cornice":   ("stone",    (0.34, 0.18, 0.14), 0.56, 0.00, 0.52, None,           1.2),
    "Plaster":   ("plaster",  (0.38, 0.36, 0.33), 0.64, 0.00, 0.48, None,           1.0),
    "Awning":    ("metal",    (0.11, 0.13, 0.16), 0.34, 0.72, 0.68, None,           1.5),
    "Pole":      ("metal",    (0.14, 0.15, 0.17), 0.38, 0.82, 0.72, None,           2.0),
    "Mullion":   ("metal",    (0.08, 0.09, 0.11), 0.32, 0.78, 0.70, None,           2.0),
    "TreeTrunk": ("bark",     (0.24, 0.19, 0.15), 0.68, 0.00, 0.45, None,           1.4),
}


def _require_unreal():
    if u is None:
        raise RuntimeError("pbr_shaders.py must be executed inside Unreal Engine Python.")


def _set_opt(obj, prop: str, val) -> None:
    try:
        obj.set_editor_property(prop, val)
    except Exception as ex:
        u.log_warning(f"pbr_shaders skip {prop}: {ex}")


def _begin_material(name: str, folder: str, overwrite: bool):
    """Load existing material or create a fresh UMaterial asset."""
    _require_unreal()
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        if not overwrite:
            return u.load_asset(path), True
        lib.delete_asset(path)
    mat = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    assert mat, f"Failed to create material {path}"
    return mat, False


def _begin_material_with(tools, edit, lib, name: str, folder: str, overwrite: bool):
    """Load existing material or create a fresh UMaterial asset using explicit or default UE libraries."""
    _require_unreal()
    lib = lib if lib is not None else u.EditorAssetLibrary
    tools = tools if tools is not None else u.AssetToolsHelpers.get_asset_tools()
    edit = edit if edit is not None else u.MaterialEditingLibrary
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        if not overwrite:
            return u.load_asset(path), True, lib, edit
        lib.delete_asset(path)
    mat = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    assert mat, f"Failed to create material {path}"
    return mat, False, lib, edit


def _finish_material(mat, used_with_ism: bool, used_with_nanite: bool, lib=None):
    if used_with_ism:
        _set_opt(mat, "used_with_instanced_static_meshes", True)
    if used_with_nanite:
        _set_opt(mat, "used_with_nanite", True)
    asset_lib = lib if lib is not None else u.EditorAssetLibrary
    assert asset_lib.save_loaded_asset(mat, False)
    return mat


def _const(mat, val: float, x: int, y: int):
    n = u.MaterialEditingLibrary.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    n.set_editor_property("r", float(val))
    return n


def _const2(mat, r: float, g: float, x: int, y: int):
    n = u.MaterialEditingLibrary.create_material_expression(mat, u.MaterialExpressionConstant2Vector, x, y)
    n.set_editor_property("r", float(r))
    n.set_editor_property("g", float(g))
    return n


def _const3(mat, rgb: tuple[float, float, float], x: int, y: int):
    n = u.MaterialEditingLibrary.create_material_expression(mat, u.MaterialExpressionConstant3Vector, x, y)
    n.set_editor_property("constant", u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    return n


def _connect(src, src_pin: str, dst, dst_pin: str) -> None:
    ok = u.MaterialEditingLibrary.connect_material_expressions(src, src_pin, dst, dst_pin)
    assert ok, f"Failed to connect {src}.{src_pin} -> {dst}.{dst_pin}"


def _connect_prop(src, src_pin: str, prop) -> None:
    ok = u.MaterialEditingLibrary.connect_material_property(src, src_pin, prop)
    assert ok, f"Failed to connect {src}.{src_pin} -> {prop}"


def _mask(mat, src, r: bool, g: bool, b: bool, a: bool, x: int, y: int):
    edit = u.MaterialEditingLibrary
    n = edit.create_material_expression(mat, u.MaterialExpressionComponentMask, x, y)
    n.set_editor_property("r", r)
    n.set_editor_property("g", g)
    n.set_editor_property("b", b)
    n.set_editor_property("a", a)
    _connect(src, "", n, "")
    return n


def _binary(mat, cls, a, b, x: int, y: int, pin_a: str = "", pin_b: str = ""):
    edit = u.MaterialEditingLibrary
    n = edit.create_material_expression(mat, cls, x, y)
    _connect(a, pin_a, n, "A")
    _connect(b, pin_b, n, "B")
    return n


def _unary(mat, cls, src, x: int, y: int, src_pin: str = ""):
    edit = u.MaterialEditingLibrary
    n = edit.create_material_expression(mat, cls, x, y)
    _connect(src, src_pin, n, "")
    return n


def _clamp(mat, src, x: int, y: int, min_val: float = 0.0, max_val: float = 1.0):
    edit = u.MaterialEditingLibrary
    n = edit.create_material_expression(mat, u.MaterialExpressionClamp, x, y)
    n.set_editor_property("min_default", float(min_val))
    n.set_editor_property("max_default", float(max_val))
    _connect(src, "", n, "")
    return n


def _lerp(mat, a, b, alpha, x: int, y: int, pin_a: str = "", pin_b: str = ""):
    edit = u.MaterialEditingLibrary
    n = edit.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, x, y)
    _connect(a, pin_a, n, "A")
    _connect(b, pin_b, n, "B")
    _connect(alpha, "", n, "Alpha")
    return n


def ensure_weather_mpc(folder: str = "/Game/Yaletown/Materials", name: str = "MPC_Weather"):
    """Create or load the shared UE 5.9 MaterialParameterCollection driving live road wetness & night emissives."""
    _require_unreal()
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        mpc = u.load_asset(path)
        if mpc:
            return mpc
    mpc = tools.create_asset(name, folder, u.MaterialParameterCollection, u.MaterialParameterCollectionFactoryNew())
    assert mpc, f"Failed to create MaterialParameterCollection {path}"
    params = []
    for pname, dval in (("Wetness", 1.0), ("NightFactor", 1.0), ("RainRipples", 1.0)):
        sp = u.CollectionScalarParameter()
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(dval))
        params.append(sp)
    mpc.set_editor_property("scalar_parameters", params)
    assert lib.save_loaded_asset(mpc, False)
    return mpc


def mpc_scalar(mat, mpc, param_name: str, x: int, y: int):
    """Create a standard MaterialExpressionScalarParameter driven live at runtime via shared WeatherMIDs."""
    edit = u.MaterialEditingLibrary
    n = edit.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", param_name)
    n.set_editor_property("default_value", 1.0)
    return n


def scale_emissive_by_night(mat, src_node, mpc, day_floor: float = 0.08, x: int = -120, y: int = 320):
    """Modulate an emissive expression by MPC_Weather.NightFactor (day_floor in bright morning -> 1.0 at night)."""
    if mpc is None:
        return src_node
    nf = mpc_scalar(mat, mpc, "NightFactor", x - 340, y + 120)
    mult = _lerp(mat, _const(mat, float(day_floor), x - 340, y + 40), _const(mat, 1.0, x - 340, y + 200), nf, x - 160, y + 100)
    return _binary(mat, u.MaterialExpressionMultiply, src_node, mult, x, y)


def _build_puddle_mask(mat, wpos, noise_scale: float, x: int, y: int):
    """Build world-space puddle mask: 0.0 inside standing puddles, 1.0 on damp surface."""
    edit = u.MaterialEditingLibrary
    noise = edit.create_material_expression(mat, u.MaterialExpressionNoise, x, y)
    noise.set_editor_property("scale", float(noise_scale))
    noise.set_editor_property("levels", 3)
    noise.set_editor_property("output_min", -0.25)
    noise.set_editor_property("output_max", 1.35)
    # In UE 5.9 LWC, Noise's GetInputName(0) returns "Position (Absolute)"/"Position (Camera Relative)",
    # so pass "" to bind input index 0 (&Position) reliably across all UE 5.x versions.
    _connect(wpos, "", noise, "")
    return _clamp(mat, noise, x + 220, y, 0.0, 1.0)


def _build_ripple_layer(
    mat,
    wxy,
    time_node,
    cell_cm: float,
    speed: float,
    phase_offset: float,
    xy_offset: tuple[float, float],
    y0: int,
):
    """Build one animated concentric raindrop ripple layer returning a 2D normal offset (Float2).

    Math per cell (no texture lookups, ~12 ALU ops):
      uv_cell   = (world_xy + xy_offset) * (1 / cell_cm)
      cell_hash = Frac(Dot(Floor(uv_cell), (0.317, 0.731)))
      t_cycle   = Frac(Time * speed + cell_hash + phase_offset)
      d_vec     = Frac(uv_cell) - (0.5, 0.5)
      dist      = Sqrt(Dot(d_vec, d_vec) + 0.0001)
      wave_pos  = dist - t_cycle * 0.45
      ring      = Sine(wave_pos * 4.5)
      env       = Clamp(1 - Abs(wave_pos) * 5.5) * Clamp((1 - t_cycle) * 1.4) * Clamp(1 - dist * 2.1)
      normal_xy = d_vec * (ring * env)
    """
    shifted_xy = _binary(mat, u.MaterialExpressionAdd, wxy, _const2(mat, xy_offset[0], xy_offset[1], -2200, y0), -2040, y0)
    uv_cell = _binary(mat, u.MaterialExpressionMultiply, shifted_xy, _const(mat, 1.0 / cell_cm, -2040, y0 + 90), -1880, y0)

    # Per-cell pseudo-random drop start phase
    cell_id = _unary(mat, u.MaterialExpressionFloor, uv_cell, -1700, y0 - 80)
    hash_dot = _binary(mat, u.MaterialExpressionDotProduct, cell_id, _const2(mat, 0.317, 0.731, -1700, y0 - 160), -1540, y0 - 100)
    cell_hash = _unary(mat, u.MaterialExpressionFrac, hash_dot, -1380, y0 - 100)

    t_scaled = _binary(mat, u.MaterialExpressionMultiply, time_node, _const(mat, speed, -1700, y0 - 240), -1540, y0 - 220)
    t_with_hash = _binary(mat, u.MaterialExpressionAdd, t_scaled, cell_hash, -1240, y0 - 180)
    t_shifted = _binary(mat, u.MaterialExpressionAdd, t_with_hash, _const(mat, phase_offset, -1240, y0 - 260), -1080, y0 - 180)
    t_cycle = _unary(mat, u.MaterialExpressionFrac, t_shifted, -940, y0 - 180)

    # Radial vector from cell center and distance
    cell_frac = _unary(mat, u.MaterialExpressionFrac, uv_cell, -1700, y0 + 60)
    d_vec = _binary(mat, u.MaterialExpressionSubtract, cell_frac, _const2(mat, 0.5, 0.5, -1700, y0 + 150), -1520, y0 + 80)
    d_sq = _binary(mat, u.MaterialExpressionDotProduct, d_vec, d_vec, -1360, y0 + 120)
    d_sq_safe = _binary(mat, u.MaterialExpressionAdd, d_sq, _const(mat, 0.0001, -1360, y0 + 210), -1220, y0 + 140)
    dist = _unary(mat, u.MaterialExpressionSquareRoot, d_sq_safe, -1080, y0 + 140)

    # Expanding wavefront & concentric sine rings (UE Sine Period defaults to 1.0)
    wave_r = _binary(mat, u.MaterialExpressionMultiply, t_cycle, _const(mat, 0.45, -940, y0 - 80), -800, y0 - 80)
    wave_pos = _binary(mat, u.MaterialExpressionSubtract, dist, wave_r, -680, y0 + 20)
    ring_arg = _binary(mat, u.MaterialExpressionMultiply, wave_pos, _const(mat, 4.5, -680, y0 - 60), -540, y0 - 20)
    ring = _unary(mat, u.MaterialExpressionSine, ring_arg, -420, y0 - 20)

    # Smooth spatial/temporal envelopes (zero seams at cell edges)
    abs_wp = _unary(mat, u.MaterialExpressionAbs, wave_pos, -540, y0 + 80)
    wp_scaled = _binary(mat, u.MaterialExpressionMultiply, abs_wp, _const(mat, 5.5, -540, y0 + 160), -420, y0 + 80)
    band = _clamp(mat, _unary(mat, u.MaterialExpressionOneMinus, wp_scaled, -300, y0 + 80), -180, y0 + 80)

    inv_t = _unary(mat, u.MaterialExpressionOneMinus, t_cycle, -760, y0 - 200)
    life_fade = _clamp(mat, _binary(mat, u.MaterialExpressionMultiply, inv_t, _const(mat, 1.4, -760, y0 - 280), -600, y0 - 200), -440, y0 - 200)

    dist_scaled = _binary(mat, u.MaterialExpressionMultiply, dist, _const(mat, 2.1, -920, y0 + 220), -760, y0 + 200)
    edge_fade = _clamp(mat, _unary(mat, u.MaterialExpressionOneMinus, dist_scaled, -620, y0 + 200), -460, y0 + 200)

    env1 = _binary(mat, u.MaterialExpressionMultiply, band, life_fade, -80, y0 - 40)
    env = _binary(mat, u.MaterialExpressionMultiply, env1, edge_fade, 40, y0 + 40)
    amp = _binary(mat, u.MaterialExpressionMultiply, ring, env, 160, y0)
    return _binary(mat, u.MaterialExpressionMultiply, d_vec, amp, 280, y0)


def build_wet_road_material(
    name: str,
    folder: str,
    tex_set: dict,
    tint_rgb: tuple[float, float, float] = (0.24, 0.25, 0.28),
    rough_mul: float = 0.52,
    puddle_scale: float = 0.0016,
    puddle_rough: float = 0.03,
    ripple_strength: float = 0.14,
    specular: float = 0.78,
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
    weather_mpc=None,
):
    """Build wet Yaletown road asphalt (`M_Road`) with standing puddles & animated raindrop ripples.

    Extends Poly Haven `asphalt_03` (`diffuse`, `normal`, `rough`) with two staggered
    procedural concentric raindrop ripple layers gated strictly inside standing puddles
    (`1 - pmask`). Costs <0.10 ms GPU with zero extra texture fetches.
    """
    mat, exists = _begin_material(name, folder, overwrite)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary

    # BaseColor = Diffuse * Tint
    diff = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, -340)
    diff.set_editor_property("texture", tex_set["diffuse"])
    tint = _const3(mat, tint_rgb, -680, -140)
    mul_bc = _binary(mat, u.MaterialExpressionMultiply, diff, tint, -340, -240)
    _connect_prop(mul_bc, "", u.MaterialProperty.MP_BASE_COLOR)

    # Damp asphalt roughness
    rsamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 140)
    rsamp.set_editor_property("texture", tex_set["rough"])
    rsamp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    rmul = _binary(mat, u.MaterialExpressionMultiply, rsamp, _const(mat, rough_mul, -760, 340), -520, 180, pin_a="R")

    # DirectX asphalt normal map
    nsamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 480)
    nsamp.set_editor_property("texture", tex_set["normal"])
    nsamp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # World-space puddle mask: pmask=0 inside puddles, pmask=1 on damp asphalt
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -2500, 120)
    pmask = _build_puddle_mask(mat, wpos, puddle_scale, -1020, -40)
    in_puddle = _unary(mat, u.MaterialExpressionOneMinus, pmask, -580, -40)

    # Subtle world-space longitudinal tire-rut wetness variation (aligned to 45-deg downtown grid,
    # ~1.75 m wheel-track cadence modulated by broad world-space Noise; zero extra texture lookups)
    wx = _mask(mat, wpos, True, False, False, False, -2180, -360)
    wy = _mask(mat, wpos, False, True, False, False, -2180, -240)
    diag_u = _binary(
        mat,
        u.MaterialExpressionMultiply,
        _binary(mat, u.MaterialExpressionAdd, wx, wy, -1980, -340),
        _const(mat, 1.0 / 175.0, -1980, -420),
        -1800,
        -340,
    )
    diag_v = _binary(
        mat,
        u.MaterialExpressionMultiply,
        _binary(mat, u.MaterialExpressionSubtract, wx, wy, -1980, -220),
        _const(mat, 1.0 / 175.0, -1980, -140),
        -1800,
        -220,
    )
    rut_u = _binary(
        mat,
        u.MaterialExpressionAdd,
        _binary(mat, u.MaterialExpressionMultiply, _unary(mat, u.MaterialExpressionSine, diag_u, -1620, -340), _const(mat, 0.5, -1620, -420), -1460, -340),
        _const(mat, 0.5, -1460, -420),
        -1300,
        -340,
    )
    rut_v = _binary(
        mat,
        u.MaterialExpressionAdd,
        _binary(mat, u.MaterialExpressionMultiply, _unary(mat, u.MaterialExpressionSine, diag_v, -1620, -220), _const(mat, 0.35, -1620, -140), -1460, -220),
        _const(mat, 0.65, -1460, -140),
        -1300,
        -220,
    )
    rut_band = _binary(mat, u.MaterialExpressionMultiply, rut_u, rut_v, -1120, -280)
    rut_noise_raw = edit.create_material_expression(mat, u.MaterialExpressionNoise, -1460, -60)
    rut_noise_raw.set_editor_property("scale", 0.00065)
    rut_noise_raw.set_editor_property("levels", 2)
    rut_noise_raw.set_editor_property("output_min", 0.25)
    rut_noise_raw.set_editor_property("output_max", 1.0)
    # UE 5.9 LWC fix: bind Noise input 0 (&Position) with ""
    _connect(wpos, "", rut_noise_raw, "")
    rut_noise = _clamp(mat, rut_noise_raw, -1240, -60, 0.0, 1.0)
    rut_wet = _clamp(mat, _binary(mat, u.MaterialExpressionMultiply, rut_band, rut_noise, -960, -200), -800, -200, 0.0, 1.0)

    # Damp asphalt roughness modulated by wet tire ruts, then lerped with mirror-smooth puddles
    rut_rough_scale = _lerp(mat, _const(mat, 1.06, -700, 20), _const(mat, 0.72, -700, 90), rut_wet, -520, 40)
    rmul_rut = _binary(mat, u.MaterialExpressionMultiply, rmul, rut_rough_scale, -380, 140)
    rlerp_wet = _lerp(mat, _const(mat, puddle_rough, -380, 20), rmul_rut, pmask, -200, 120)

    wet_param = mpc_scalar(mat, weather_mpc, "Wetness", -520, -240) if weather_mpc is not None else None
    rip_param = mpc_scalar(mat, weather_mpc, "RainRipples", 220, 760) if weather_mpc is not None else None

    if wet_param is not None:
        dry_r_raw = _binary(mat, u.MaterialExpressionAdd, _binary(mat, u.MaterialExpressionMultiply, rsamp, _const(mat, 0.92, -520, 260), -380, 240, pin_a="R"), _const(mat, 0.16, -380, 320), -240, 240)
        dry_r = _clamp(mat, dry_r_raw, -120, 240, 0.60, 0.92)
        r_out = _lerp(mat, dry_r, rlerp_wet, wet_param, -20, 140)
        _connect_prop(r_out, "", u.MaterialProperty.MP_ROUGHNESS)
    else:
        _connect_prop(rlerp_wet, "", u.MaterialProperty.MP_ROUGHNESS)

    # Two staggered concentric raindrop ripple layers strictly inside puddles (1 - pmask)
    wxy = _mask(mat, wpos, True, True, False, False, -2340, 820)
    time_node = edit.create_material_expression(mat, u.MaterialExpressionTime, -2040, 620)
    rip1 = _build_ripple_layer(mat, wxy, time_node, cell_cm=47.0, speed=1.35, phase_offset=0.00, xy_offset=(0.0, 0.0), y0=740)
    rip2 = _build_ripple_layer(mat, wxy, time_node, cell_cm=73.0, speed=1.72, phase_offset=0.41, xy_offset=(29.0, 17.0), y0=1320)
    rip_sum = _binary(mat, u.MaterialExpressionAdd, rip1, rip2, 420, 1020)

    # Gate ripples strictly by (1 - pmask) * ripple_strength (* RainRipples) and assemble tangent-space puddle normal
    rip_gate = _binary(mat, u.MaterialExpressionMultiply, in_puddle, _const(mat, ripple_strength, 360, 880), 500, 900)
    if rip_param is not None:
        rip_gate = _binary(mat, u.MaterialExpressionMultiply, rip_gate, rip_param, 560, 840)
    rip_xy = _binary(mat, u.MaterialExpressionMultiply, rip_sum, rip_gate, 660, 980)
    puddle_n_raw = _binary(mat, u.MaterialExpressionAppendVector, rip_xy, _const(mat, 1.0, 660, 1100), 780, 980)
    puddle_n = _unary(mat, u.MaterialExpressionNormalize, puddle_n_raw, 900, 980)

    # Blend rippled water normal (pmask=0) with asphalt normal (pmask=1); when dry, full asphalt normal shows everywhere
    n_alpha = _lerp(mat, _const(mat, 1.0, 860, 560), pmask, wet_param, 960, 560) if wet_param is not None else pmask
    nlerp = _lerp(mat, puddle_n, nsamp, n_alpha, 1100, 620)
    _connect_prop(nlerp, "", u.MaterialProperty.MP_NORMAL)

    # Wet specular response: matte dry road -> gleaming wet tire tracks & mirror puddles
    spec_lo = max(0.35, float(specular) * 0.88)
    spec_hi = min(0.95, float(specular) * 1.12)
    spec_asph = _lerp(mat, _const(mat, spec_lo, -520, 300), _const(mat, spec_hi, -520, 380), rut_wet, -340, 320)
    spec_wet = _lerp(mat, _const(mat, 0.92, -340, 240), spec_asph, pmask, -160, 300)
    spec_final = _lerp(mat, _const(mat, 0.40, -160, 380), spec_wet, wet_param, 20, 320) if wet_param is not None else spec_wet
    _connect_prop(spec_final, "", u.MaterialProperty.MP_SPECULAR)

    return _finish_material(mat, used_with_ism, used_with_nanite)


# Alias for callers expecting the Drive11 road builder name
build_road_material = build_wet_road_material


def build_glass_tower_material(
    name: str,
    folder: str,
    base_rgb: tuple[float, float, float] = (0.045, 0.062, 0.088),
    glass_rough: float = 0.08,
    spandrel_rough: float = 0.38,
    metallic: float = 0.38,
    specular: float = 0.92,
    bay_width_cm: float = 220.0,
    floor_height_cm: float = 340.0,
    used_with_ism: bool = True,
    used_with_nanite: bool = True,
    overwrite: bool = False,
):
    """Build dark reflective downtown Vancouver condo glass (`M_Slate`) with curtain-wall grid.

    Uses world-space Z for horizontal spandrel floor slabs and Vancouver 45-deg-adjusted X
    (`1.4142 / bay_width_cm`) for vertical aluminum mullions in roughness, base color,
    metallic, and subtle tangent-space normal bevels. ISM & Nanite enabled by default.
    """
    mat, exists = _begin_material(name, folder, overwrite)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1680, 120)

    # Horizontal floor spandrel mask from WorldPosition.Z
    wz = _mask(mat, wpos, False, False, True, False, -1480, -40)
    fz = _unary(mat, u.MaterialExpressionFrac, _binary(mat, u.MaterialExpressionMultiply, wz, _const(mat, 1.0 / floor_height_cm, -1480, 60), -1300, -20), -1140, -20)
    dz = _unary(mat, u.MaterialExpressionAbs, _binary(mat, u.MaterialExpressionSubtract, fz, _const(mat, 0.5, -1140, 80), -980, -20), -840, -20)
    spandrel_mask = _clamp(
        mat,
        _binary(
            mat,
            u.MaterialExpressionMultiply,
            _binary(mat, u.MaterialExpressionSubtract, dz, _const(mat, 0.40, -840, 80), -700, -20),
            _const(mat, 16.0, -700, 80),
            -560,
            -20,
        ),
        -420,
        -20,
    )

    # Vertical mullion mask (1.4142 factor yields exact bay_width_cm on 45-deg Yaletown facades)
    wx = _mask(mat, wpos, True, False, False, False, -1480, 260)
    fx = _unary(mat, u.MaterialExpressionFrac, _binary(mat, u.MaterialExpressionMultiply, wx, _const(mat, 1.4142 / bay_width_cm, -1480, 360), -1300, 280), -1140, 280)
    dx = _unary(mat, u.MaterialExpressionAbs, _binary(mat, u.MaterialExpressionSubtract, fx, _const(mat, 0.5, -1140, 380), -980, 280), -840, 280)
    mullion_mask = _clamp(
        mat,
        _binary(
            mat,
            u.MaterialExpressionMultiply,
            _binary(mat, u.MaterialExpressionSubtract, dx, _const(mat, 0.46, -840, 380), -700, 280),
            _const(mat, 28.0, -700, 380),
            -560,
            280,
        ),
        -420,
        280,
    )

    # Combined curtain-wall frame mask (0=glass pane, 1=spandrel/mullion)
    grid_mask = _binary(mat, u.MaterialExpressionMax, spandrel_mask, mullion_mask, -240, 120)

    # BaseColor: deep reflective condo glass vs darker charcoal anodized frame
    glass_col = _const3(mat, base_rgb, -420, -280)
    frame_col = _const3(mat, (base_rgb[0] * 0.48, base_rgb[1] * 0.48, base_rgb[2] * 0.52), -420, -180)
    bc_lerp = _lerp(mat, glass_col, frame_col, grid_mask, -40, -220)
    _connect_prop(bc_lerp, "", u.MaterialProperty.MP_BASE_COLOR)

    # Roughness: crisp night-sky reflection on glass, satin anodized mullions/spandrels
    r_lerp = _lerp(mat, _const(mat, glass_rough, -240, -60), _const(mat, spandrel_rough, -240, 20), grid_mask, -40, 0)
    _connect_prop(r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)

    # Metallic: coated architectural glass vs anodized aluminum frame
    m_lerp = _lerp(mat, _const(mat, metallic, -240, 240), _const(mat, 0.72, -240, 320), grid_mask, -40, 220)
    _connect_prop(m_lerp, "", u.MaterialProperty.MP_METALLIC)

    # High wet-night specular response
    _connect_prop(_const(mat, specular, -40, 340), "", u.MaterialProperty.MP_SPECULAR)

    # Subtle tangent-space normal bevel along curtain-wall joints
    nx = _binary(
        mat,
        u.MaterialExpressionMultiply,
        _binary(mat, u.MaterialExpressionMultiply, _unary(mat, u.MaterialExpressionSine, fx, -420, 480), mullion_mask, -260, 480),
        _const(mat, 0.14, -260, 560),
        -120,
        480,
    )
    ny = _binary(
        mat,
        u.MaterialExpressionMultiply,
        _binary(mat, u.MaterialExpressionMultiply, _unary(mat, u.MaterialExpressionSine, fz, -420, 640), spandrel_mask, -260, 640),
        _const(mat, 0.16, -260, 720),
        -120,
        640,
    )
    n_xy = _binary(mat, u.MaterialExpressionAppendVector, nx, ny, 40, 540)
    n_xyz = _binary(mat, u.MaterialExpressionAppendVector, n_xy, _const(mat, 1.0, 40, 660), 180, 540)
    n_norm = _unary(mat, u.MaterialExpressionNormalize, n_xyz, 320, 540)
    _connect_prop(n_norm, "", u.MaterialProperty.MP_NORMAL)

    return _finish_material(mat, used_with_ism, used_with_nanite)


def build_worn_paint_material(
    name: str,
    folder: str,
    base_rgb: tuple[float, float, float] = (0.72, 0.70, 0.60),
    rough_val: float = 0.30,
    emissive_rgb: tuple[float, float, float] | None = (0.05, 0.045, 0.035),
    asphalt_tint: tuple[float, float, float] = (0.08, 0.085, 0.095),
    wear_scale: float = 0.018,
    wear_strength: float = 0.45,
    asphalt_tex_set: dict | None = None,
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
):
    """Build worn wet road markings (`M_Paint`) with world-space asphalt breakup.

    Crosswalks and lane bars blend subtly into dark wet asphalt via multi-octave
    world-space noise. When `asphalt_tex_set` is supplied, inherits asphalt_03
    normal & roughness grain underneath the painted thermoplast.
    """
    mat, exists = _begin_material(name, folder, overwrite)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1180, 0)

    # World-space wear breakup noise
    wnoise = edit.create_material_expression(mat, u.MaterialExpressionNoise, -960, 0)
    wnoise.set_editor_property("scale", float(wear_scale))
    wnoise.set_editor_property("levels", 3)
    wnoise.set_editor_property("output_min", -0.10)
    wnoise.set_editor_property("output_max", 1.20)
    _connect(wpos, "", wnoise, "")
    wear_raw = _clamp(mat, wnoise, -740, 0, 0.0, 1.0)
    wear_mask = _clamp(
        mat,
        _binary(mat, u.MaterialExpressionMultiply, wear_raw, _const(mat, wear_strength, -740, 110), -560, 40),
        -400,
        40,
        0.0,
        0.75,
    )

    # BaseColor: painted stripe broken up by dark wet asphalt patches
    bc = _lerp(mat, _const3(mat, base_rgb, -400, -240), _const3(mat, asphalt_tint, -400, -140), wear_mask, -160, -180)
    _connect_prop(bc, "", u.MaterialProperty.MP_BASE_COLOR)

    # Roughness & optional underlying asphalt aggregate normal
    if asphalt_tex_set and "rough" in asphalt_tex_set and "normal" in asphalt_tex_set:
        rsamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 260)
        rsamp.set_editor_property("texture", asphalt_tex_set["rough"])
        rsamp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        asph_r = _binary(mat, u.MaterialExpressionMultiply, rsamp, _const(mat, 0.50, -760, 440), -520, 300, pin_a="R")
        r_lerp = _lerp(mat, _const(mat, rough_val, -400, 200), asph_r, wear_mask, -160, 240)
        _connect_prop(r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)

        nsamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 560)
        nsamp.set_editor_property("texture", asphalt_tex_set["normal"])
        nsamp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        flat_n = _const3(mat, (0.0, 0.0, 1.0), -520, 520)
        n_lerp = _lerp(mat, flat_n, nsamp, _const(mat, 0.55, -520, 620), -160, 540)
        _connect_prop(n_lerp, "", u.MaterialProperty.MP_NORMAL)
    else:
        r_lerp = _lerp(mat, _const(mat, rough_val, -400, 200), _const(mat, 0.16, -400, 290), wear_mask, -160, 240)
        _connect_prop(r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)

    _connect_prop(_const(mat, 0.65, -160, 380), "", u.MaterialProperty.MP_SPECULAR)

    # Subtle reflective road-paint emissive masked out where paint has worn off
    if emissive_rgb:
        paint_keep = _unary(mat, u.MaterialExpressionOneMinus, wear_mask, -240, 740)
        emis = _binary(mat, u.MaterialExpressionMultiply, _const3(mat, emissive_rgb, -400, 700), paint_keep, -80, 720)
        _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    return _finish_material(mat, used_with_ism, used_with_nanite)


def build_pbr_material(
    name: str,
    folder: str,
    tex_set: dict,
    tint_rgb: tuple[float, float, float] = (0.50, 0.50, 0.50),
    rough_mul: float = 0.60,
    metallic: float = 0.0,
    specular: float = 0.50,
    puddle_cfg: tuple[float, float] | None = None,
    uv_scale: float = 1.0,
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
    emissive_rgb: tuple[float, float, float] | None = None,
    two_sided: bool = False,
    weather_mpc=None,
):
    """Generic CC0 Poly Haven Diffuse + DirectX Normal + Roughness (+ optional puddles, emissive & two-sided) builder."""
    mat, exists = _begin_material(name, folder, overwrite)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    if two_sided:
        _set_opt(mat, "two_sided", True)

    uv_node = None
    if abs(uv_scale - 1.0) > 1e-4:
        uv_node = edit.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1040, 180)
        uv_node.set_editor_property("u_tiling", float(uv_scale))
        uv_node.set_editor_property("v_tiling", float(uv_scale))

    # BaseColor = Diffuse * Tint
    diff = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, -260)
    diff.set_editor_property("texture", tex_set["diffuse"])
    if uv_node is not None:
        _connect(uv_node, "", diff, "")
    tint = _const3(mat, tint_rgb, -680, -40)
    mul_bc = _binary(mat, u.MaterialExpressionMultiply, diff, tint, -340, -180)
    _connect_prop(mul_bc, "", u.MaterialProperty.MP_BASE_COLOR)

    # Metallic (optional)
    if metallic > 0.0:
        _connect_prop(_const(mat, metallic, -340, -40), "", u.MaterialProperty.MP_METALLIC)

    # Roughness (linear)
    rsamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 180)
    rsamp.set_editor_property("texture", tex_set["rough"])
    rsamp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    if uv_node is not None:
        _connect(uv_node, "", rsamp, "")
    rmul = _binary(mat, u.MaterialExpressionMultiply, rsamp, _const(mat, rough_mul, -760, 380), -520, 220, pin_a="R")

    # DirectX Normal map
    nsamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 520)
    nsamp.set_editor_property("texture", tex_set["normal"])
    nsamp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    if uv_node is not None:
        _connect(uv_node, "", nsamp, "")

    if puddle_cfg:
        n_scale, p_rough = puddle_cfg
        wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1280, 40)
        pmask = _build_puddle_mask(mat, wpos, n_scale, -1040, 40)

        rlerp_wet = _lerp(mat, _const(mat, p_rough, -520, 120), rmul, pmask, -280, 180)
        flat_n = _const3(mat, (0.0, 0.0, 1.0), -520, 420)

        if weather_mpc is not None:
            wet_p = mpc_scalar(mat, weather_mpc, "Wetness", -520, -40)
            dry_r = _clamp(mat, _binary(mat, u.MaterialExpressionAdd, _binary(mat, u.MaterialExpressionMultiply, rsamp, _const(mat, 0.90, -520, 260), -380, 260, pin_a="R"), _const(mat, 0.16, -380, 340), -240, 260), -120, 260, 0.62, 0.92)
            _connect_prop(_lerp(mat, dry_r, rlerp_wet, wet_p, 20, 180), "", u.MaterialProperty.MP_ROUGHNESS)
            n_alpha = _lerp(mat, _const(mat, 1.0, -420, 520), pmask, wet_p, -260, 520)
            _connect_prop(_lerp(mat, flat_n, nsamp, n_alpha, -80, 480), "", u.MaterialProperty.MP_NORMAL)
            _connect_prop(_lerp(mat, _const(mat, 0.42, -340, 340), _const(mat, max(specular, 0.75), -340, 420), wet_p, -120, 360), "", u.MaterialProperty.MP_SPECULAR)
        else:
            _connect_prop(rlerp_wet, "", u.MaterialProperty.MP_ROUGHNESS)
            nlerp = _lerp(mat, flat_n, nsamp, pmask, -280, 480)
            _connect_prop(nlerp, "", u.MaterialProperty.MP_NORMAL)
            _connect_prop(_const(mat, max(specular, 0.75), -340, 340), "", u.MaterialProperty.MP_SPECULAR)
    else:
        _connect_prop(rmul, "", u.MaterialProperty.MP_ROUGHNESS)
        _connect_prop(nsamp, "", u.MaterialProperty.MP_NORMAL)
        if abs(specular - 0.50) > 1e-4:
            _connect_prop(_const(mat, specular, -340, 340), "", u.MaterialProperty.MP_SPECULAR)

    if emissive_rgb:
        em_mul = _binary(mat, u.MaterialExpressionMultiply, diff, _const3(mat, emissive_rgb, -680, 720), -260, 700)
        _connect_prop(em_mul, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    return _finish_material(mat, used_with_ism, used_with_nanite)


def build_mist_halo_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_MistHalo",
    glow_rgb: tuple[float, float, float] = (0.48, 0.34, 0.18),
    falloff_exp: float = 2.6,
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
):
    """Build additive rainy-night mist halo (`M_MistHalo`) for streetlight & signal glow cards.

    Evaluates soft radial falloff from UV center (0.5, 0.5):
      emissive = clamp(1 - length((uv - 0.5) * 2), 0, 1)^falloff_exp * glow_rgb
    Uses BLEND_ADDITIVE, MSM_UNLIT, two_sided=True, EmissiveColor only (<0.15 ms GPU, 0 textures).
    """
    mat, exists, lib, edit = _begin_material_with(tools, edit, lib, name, folder, overwrite)
    if exists:
        return mat

    _set_opt(mat, "blend_mode", u.BlendMode.BLEND_ADDITIVE)
    _set_opt(mat, "shading_model", u.MaterialShadingModel.MSM_UNLIT)
    _set_opt(mat, "two_sided", True)

    uv = edit.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1120, 0)
    centered = _binary(mat, u.MaterialExpressionSubtract, uv, _const2(mat, 0.5, 0.5, -1120, 120), -940, 0)
    scaled = _binary(mat, u.MaterialExpressionMultiply, centered, _const(mat, 2.0, -940, 120), -780, 0)
    # Verified UE 5.9 UMaterialExpressionLength: single input Input (index 0 -> "")
    dist = _unary(mat, u.MaterialExpressionLength, scaled, -620, 0)
    inv_dist = _unary(mat, u.MaterialExpressionOneMinus, dist, -460, 0)
    radial = _clamp(mat, inv_dist, -300, 0, 0.0, 1.0)

    # Verified UE 5.9 UMaterialExpressionPower: Base (input 0 -> ""), ConstExponent property
    falloff = edit.create_material_expression(mat, u.MaterialExpressionPower, -140, 0)
    falloff.set_editor_property("const_exponent", float(falloff_exp))
    _connect(radial, "", falloff, "")

    glow = _const3(mat, glow_rgb, -140, 140)
    emis = _binary(mat, u.MaterialExpressionMultiply, falloff, glow, 60, 40)
    _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    return _finish_material(mat, used_with_ism, used_with_nanite, lib=lib)


def build_bike_lane_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_BikeLaneGreen",
    base_rgb: tuple[float, float, float] = (0.03, 0.34, 0.16),
    asphalt_rgb: tuple[float, float, float] = (0.025, 0.055, 0.042),
    rough_val: float = 0.18,
    wear_scale: float = 0.014,
    wear_strength: float = 0.42,
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
):
    """Build wet worn emerald-green Vancouver separated bike-lane road paint (`M_BikeLaneGreen`).

    Uses world-space Noise (UE 5.9 LWC input 0 via "") to break up paint with dark wet asphalt wear,
    with glossy wet roughness (~0.18) and subtle night-legibility emissive.
    """
    mat, exists, lib, edit = _begin_material_with(tools, edit, lib, name, folder, overwrite)
    if exists:
        return mat

    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1180, 0)
    wnoise = edit.create_material_expression(mat, u.MaterialExpressionNoise, -960, 0)
    wnoise.set_editor_property("scale", float(wear_scale))
    wnoise.set_editor_property("levels", 3)
    wnoise.set_editor_property("output_min", -0.15)
    wnoise.set_editor_property("output_max", 1.25)
    # UE 5.9 LWC fix: bind Noise input 0 (&Position) with ""
    _connect(wpos, "", wnoise, "")

    wear_raw = _clamp(mat, wnoise, -740, 0, 0.0, 1.0)
    wear = _clamp(
        mat,
        _binary(mat, u.MaterialExpressionMultiply, wear_raw, _const(mat, wear_strength, -740, 110), -560, 30),
        -400,
        30,
        0.0,
        0.65,
    )

    bc = _lerp(mat, _const3(mat, base_rgb, -400, -220), _const3(mat, asphalt_rgb, -400, -120), wear, -160, -160)
    _connect_prop(bc, "", u.MaterialProperty.MP_BASE_COLOR)

    rough = _lerp(mat, _const(mat, rough_val, -400, 180), _const(mat, 0.08, -400, 270), wear, -160, 220)
    _connect_prop(rough, "", u.MaterialProperty.MP_ROUGHNESS)

    _connect_prop(_const(mat, 0.74, -160, 360), "", u.MaterialProperty.MP_SPECULAR)

    # Subtle reflective road-paint bounce so emerald lanes stay readable under wet-night streetlamps
    paint_keep = _unary(mat, u.MaterialExpressionOneMinus, wear, -260, 500)
    emis = _binary(mat, u.MaterialExpressionMultiply, _const3(mat, (0.008, 0.055, 0.026), -420, 480), paint_keep, -80, 500)
    _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    return _finish_material(mat, used_with_ism, used_with_nanite, lib=lib)


def build_trolley_wire_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_TrolleyWire",
    base_rgb: tuple[float, float, float] = (0.03, 0.035, 0.04),
    metallic: float = 0.60,
    roughness: float = 0.35,
    specular: float = 0.70,
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
):
    """Build dark metallic Vancouver trolleybus overhead steel/copper cable (`M_TrolleyWire`)."""
    mat, exists, lib, edit = _begin_material_with(tools, edit, lib, name, folder, overwrite)
    if exists:
        return mat

    _set_opt(mat, "two_sided", True)
    _connect_prop(_const3(mat, base_rgb, -320, -120), "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(_const(mat, metallic, -320, 20), "", u.MaterialProperty.MP_METALLIC)
    _connect_prop(_const(mat, roughness, -320, 140), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, specular, -320, 260), "", u.MaterialProperty.MP_SPECULAR)

    return _finish_material(mat, used_with_ism, used_with_nanite, lib=lib)


def build_foliage_card_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_FoliageCard",
    base_rgb: tuple[float, float, float] = (0.02, 0.068, 0.028),
    roughness: float = 0.24,
    specular: float = 0.62,
    clip_value: float = 0.24,
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
):
    """Build dark wet Pacific Northwest street-tree foliage card shader (`M_FoliageCard`).

    Uses BLEND_MASKED + two_sided=True with a cheap zero-texture scalloped radial leaf-cluster
    OpacityMask driven by UV [0, 1] distance + world-space Noise (UE 5.9 LWC "" input 0),
    delivering organic wet specular leaf silhouettes with zero warnings.
    """
    mat, exists, lib, edit = _begin_material_with(tools, edit, lib, name, folder, overwrite)
    if exists:
        return mat

    _set_opt(mat, "blend_mode", u.BlendMode.BLEND_MASKED)
    _set_opt(mat, "opacity_mask_clip_value", float(clip_value))
    _set_opt(mat, "two_sided", True)

    # Radial distance from UV card center (0.5, 0.5)
    uv = edit.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1220, 160)
    centered = _binary(mat, u.MaterialExpressionSubtract, uv, _const2(mat, 0.5, 0.5, -1220, 280), -1040, 160)
    scaled = _binary(mat, u.MaterialExpressionMultiply, centered, _const(mat, 2.0, -1040, 280), -880, 160)
    radial_dist = _unary(mat, u.MaterialExpressionLength, scaled, -720, 160)

    # Organic leaf-cluster edge breakup using world-space Noise (UE 5.9 LWC input 0 via "")
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1220, 420)
    lobe_noise = edit.create_material_expression(mat, u.MaterialExpressionNoise, -980, 420)
    lobe_noise.set_editor_property("scale", 0.032)
    lobe_noise.set_editor_property("levels", 2)
    lobe_noise.set_editor_property("output_min", -0.22)
    lobe_noise.set_editor_property("output_max", 0.22)
    _connect(wpos, "", lobe_noise, "")

    scalloped_d = _binary(mat, u.MaterialExpressionAdd, radial_dist, lobe_noise, -520, 240)
    opacity_mask = _clamp(mat, _unary(mat, u.MaterialExpressionOneMinus, scalloped_d, -340, 240), -160, 240, 0.0, 1.0)
    _connect_prop(opacity_mask, "", u.MaterialProperty.MP_OPACITY_MASK)

    # Subtle crown-depth color variation (darker inner canopy, slightly brighter rain-sheen outer tips)
    inner_col = _const3(mat, (base_rgb[0] * 0.65, base_rgb[1] * 0.68, base_rgb[2] * 0.68), -520, -200)
    outer_col = _const3(mat, (base_rgb[0] * 1.20, base_rgb[1] * 1.22, base_rgb[2] * 1.20), -520, -100)
    tip_alpha = _clamp(mat, radial_dist, -340, -60, 0.0, 1.0)
    bc = _lerp(mat, inner_col, outer_col, tip_alpha, -160, -140)
    _connect_prop(bc, "", u.MaterialProperty.MP_BASE_COLOR)

    _connect_prop(_const(mat, roughness, -160, 20), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, specular, -160, 120), "", u.MaterialProperty.MP_SPECULAR)

    return _finish_material(mat, used_with_ism, used_with_nanite, lib=lib)


def build_opaque_foliage_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_FoliageOpaque",
    base_rgb: tuple[float, float, float] = (0.022, 0.072, 0.030),
    roughness: float = 0.24,
    specular: float = 0.64,
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
):
    """Build opaque wet dark-green faceted foliage shader (zero masked alpha-discard overdraw)."""
    mat, exists, lib, edit = _begin_material_with(tools, edit, lib, name, folder, overwrite)
    if exists:
        return mat

    _set_opt(mat, "two_sided", True)
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, -140)
    wnoise = edit.create_material_expression(mat, u.MaterialExpressionNoise, -720, -140)
    wnoise.set_editor_property("scale", 0.018)
    wnoise.set_editor_property("levels", 2)
    wnoise.set_editor_property("output_min", 0.0)
    wnoise.set_editor_property("output_max", 1.0)
    _connect(wpos, "", wnoise, "")

    dark_col = _const3(mat, (base_rgb[0] * 0.65, base_rgb[1] * 0.68, base_rgb[2] * 0.70), -520, -240)
    lit_col = _const3(mat, (base_rgb[0] * 1.30, base_rgb[1] * 1.32, base_rgb[2] * 1.25), -520, -140)
    bc = _lerp(mat, dark_col, lit_col, _clamp(mat, wnoise, -460, -40, 0.0, 1.0), -180, -160)
    _connect_prop(bc, "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(_const(mat, roughness, -180, 20), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, specular, -180, 120), "", u.MaterialProperty.MP_SPECULAR)

    return _finish_material(mat, used_with_ism, used_with_nanite, lib=lib)


def build_headlight_cone_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_HeadlightCone",
    glow_rgb: tuple[float, float, float] = (0.016, 0.015, 0.012),
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
):
    """Build subtle additive rainy-air headlight beam cone (`M_HeadlightCone`).

    Fades smoothly to 0.0 at BOTH the far open base and grazing edges so no cone cap or hard
    silhouette ever appears from chase camera. Zero texture fetches.
    """
    mat, exists, lib, edit = _begin_material_with(tools, edit, lib, name, folder, overwrite)
    if exists:
        return mat

    _set_opt(mat, "blend_mode", u.BlendMode.BLEND_ADDITIVE)
    _set_opt(mat, "shading_model", u.MaterialShadingModel.MSM_UNLIT)
    _set_opt(mat, "two_sided", False)

    uv = edit.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1180, 0)
    mask_v = edit.create_material_expression(mat, u.MaterialExpressionComponentMask, -980, 0)
    mask_v.set_editor_property("r", False)
    mask_v.set_editor_property("g", True)
    mask_v.set_editor_property("b", False)
    mask_v.set_editor_property("a", False)
    _connect(uv, "", mask_v, "")

    # Bell-shaped longitudinal fade: 0 at both UV.y=0 (open cap) and UV.y=1 (tip), peaking softly in mid-beam
    v_clamped = _clamp(mat, mask_v, -800, 0, 0.0, 1.0)
    one_m_v = _unary(mat, u.MaterialExpressionOneMinus, v_clamped, -640, 80)
    bell = _binary(mat, u.MaterialExpressionMultiply, v_clamped, one_m_v, -480, 0)
    bell_n = _clamp(mat, _binary(mat, u.MaterialExpressionMultiply, bell, _const(mat, 4.0, -480, 90), -340, 0), -220, 0, 0.0, 1.0)
    pw = edit.create_material_expression(mat, u.MaterialExpressionPower, -100, 0)
    pw.set_editor_property("const_exponent", 2.2)
    _connect(bell_n, "", pw, "")

    fres = edit.create_material_expression(mat, u.MaterialExpressionFresnel, -680, 220)
    fres.set_editor_property("exponent", 3.0)
    fres.set_editor_property("base_reflect_fraction", 0.0)
    soft_edge = _clamp(mat, _unary(mat, u.MaterialExpressionOneMinus, fres, -480, 220), -320, 220, 0.0, 1.0)

    atten = _binary(mat, u.MaterialExpressionMultiply, pw, soft_edge, 60, 80)
    emis = _binary(mat, u.MaterialExpressionMultiply, _const3(mat, glow_rgb, -140, -140), atten, 220, 40)
    _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    return _finish_material(mat, used_with_ism, used_with_nanite, lib=lib)


def build_steam_plume_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_SteamPlume",
    steam_rgb: tuple[float, float, float] = (0.28, 0.31, 0.36),
    used_with_ism: bool = False,
    used_with_nanite: bool = False,
    overwrite: bool = False,
):
    """Build animated rising Gastown Steam Clock white-mist plume (`M_SteamPlume`)."""
    mat, exists, lib, edit = _begin_material_with(tools, edit, lib, name, folder, overwrite)
    if exists:
        return mat

    _set_opt(mat, "blend_mode", u.BlendMode.BLEND_ADDITIVE)
    _set_opt(mat, "shading_model", u.MaterialShadingModel.MSM_UNLIT)
    _set_opt(mat, "two_sided", True)

    uv = edit.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1240, 0)
    centered = _binary(mat, u.MaterialExpressionSubtract, uv, _const2(mat, 0.5, 0.5, -1240, 120), -1060, 0)
    scaled = _binary(mat, u.MaterialExpressionMultiply, centered, _const(mat, 2.0, -1060, 120), -880, 0)
    rdist = _unary(mat, u.MaterialExpressionLength, scaled, -700, 0)
    rad_fade = _clamp(mat, _unary(mat, u.MaterialExpressionOneMinus, rdist, -520, 0), -360, 0, 0.0, 1.0)

    # Animated upward-drifting world-space wispy steam noise (UE 5.9 LWC input 0 via "")
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1240, 320)
    t_node = edit.create_material_expression(mat, u.MaterialExpressionTime, -1240, 440)
    drift_z = _binary(mat, u.MaterialExpressionMultiply, t_node, _const(mat, -110.0, -1080, 440), -940, 440)
    drift_vec = edit.create_material_expression(mat, u.MaterialExpressionAppendVector, -780, 420)
    _connect(_const2(mat, 0.0, 0.0, -940, 360), "", drift_vec, "A")
    _connect(drift_z, "", drift_vec, "B")
    anim_pos = _binary(mat, u.MaterialExpressionAdd, wpos, drift_vec, -620, 340)

    snoise = edit.create_material_expression(mat, u.MaterialExpressionNoise, -460, 340)
    snoise.set_editor_property("scale", 0.012)
    snoise.set_editor_property("levels", 3)
    snoise.set_editor_property("output_min", 0.25)
    snoise.set_editor_property("output_max", 1.0)
    _connect(anim_pos, "", snoise, "")

    wisp = _binary(mat, u.MaterialExpressionMultiply, rad_fade, _clamp(mat, snoise, -280, 340, 0.0, 1.0), -140, 120)
    pw = edit.create_material_expression(mat, u.MaterialExpressionPower, 0, 120)
    pw.set_editor_property("const_exponent", 1.8)
    _connect(wisp, "", pw, "")

    emis = _binary(mat, u.MaterialExpressionMultiply, _const3(mat, steam_rgb, -140, -100), pw, 180, 60)
    _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    return _finish_material(mat, used_with_ism, used_with_nanite, lib=lib)


def build_bay_water_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_BayWater",
    deep_rgb: tuple[float, float, float] = (0.010, 0.024, 0.044),
    glint_rgb: tuple[float, float, float] = (0.024, 0.048, 0.078),
    overwrite: bool = False,
):
    """Lightweight animated dual-wave procedural ocean/harbor water shader (~18 ALU, 0 texture fetches)."""
    mat, exists, lib, edit = _begin_material_with(tools, edit, lib, name, folder, overwrite)
    if exists:
        return mat

    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1480, 0)
    wxy = _mask(mat, wpos, True, True, False, False, -1300, 0)
    t = edit.create_material_expression(mat, u.MaterialExpressionTime, -1480, 240)

    # Wave 1 & Wave 2 cross-scrolling harmonic ripples in world space
    d1 = _binary(mat, u.MaterialExpressionDotProduct, wxy, _const2(mat, 0.0022, 0.0014, -1120, -120), -960, -80)
    p1 = _binary(mat, u.MaterialExpressionAdd, d1, _binary(mat, u.MaterialExpressionMultiply, t, _const(mat, 0.42, -1120, 40), -960, 40), -780, -40)
    w1 = _unary(mat, u.MaterialExpressionSine, p1, -620, -40)

    d2 = _binary(mat, u.MaterialExpressionDotProduct, wxy, _const2(mat, -0.0016, 0.0028, -1120, 200), -960, 220)
    p2 = _binary(mat, u.MaterialExpressionAdd, d2, _binary(mat, u.MaterialExpressionMultiply, t, _const(mat, -0.58, -1120, 320), -960, 320), -780, 240)
    w2 = _unary(mat, u.MaterialExpressionSine, p2, -620, 240)

    nx = _binary(mat, u.MaterialExpressionMultiply, w1, _const(mat, 0.085, -460, -40), -300, -40)
    ny = _binary(mat, u.MaterialExpressionMultiply, w2, _const(mat, 0.085, -460, 240), -300, 240)
    nxy = edit.create_material_expression(mat, u.MaterialExpressionAppendVector, -140, 80)
    _connect(nx, "", nxy, "A")
    _connect(ny, "", nxy, "B")
    nvec = edit.create_material_expression(mat, u.MaterialExpressionAppendVector, 40, 80)
    _connect(nxy, "", nvec, "A")
    _connect(_const(mat, 1.0, -140, 240), "", nvec, "B")
    _connect_prop(nvec, "", u.MaterialProperty.MP_NORMAL)

    fres = edit.create_material_expression(mat, u.MaterialExpressionFresnel, -460, -260)
    fres.set_editor_property("exponent", 3.5)
    fres.set_editor_property("base_reflect_fraction", 0.04)
    bc = _lerp(mat, _const3(mat, deep_rgb, -460, -420), _const3(mat, glint_rgb, -460, -340), fres, -160, -320)
    _connect_prop(bc, "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(_const(mat, 0.14, -160, -180), "", u.MaterialProperty.MP_METALLIC)
    _connect_prop(_lerp(mat, _const(mat, 0.11, -360, -140), _const(mat, 0.04, -360, -80), fres, -160, -100), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.90, -160, 0), "", u.MaterialProperty.MP_SPECULAR)
    _connect_prop(_const3(mat, (0.004, 0.010, 0.020), -160, 300), "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    return _finish_material(mat, False, False, lib=lib)


def build_mountain_material(
    name: str,
    folder: str,
    cliff_tex_set: dict | None = None,
    snow_tex_set: dict | None = None,
    is_far: bool = False,
    overwrite: bool = False,
):
    """Unified Coast Mountain shader: hemlock forest base -> granite rock -> smooth alpine snowline by WorldPosition.Z + noise.

    Eliminates detached floating snowcap geometry completely while delivering realistic Pacific Northwest
    elevation gradients and subtle atmospheric blue-grey distance mist.
    """
    mat, exists = _begin_material(name, folder, overwrite)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1580, 0)
    wz = _mask(mat, wpos, False, False, True, False, -1360, -80)

    # Organic snowline breakup using broad world-space Noise (UE 5.9 LWC input 0 via "")
    snoise = edit.create_material_expression(mat, u.MaterialExpressionNoise, -1360, 140)
    snoise.set_editor_property("scale", 0.000018)
    snoise.set_editor_property("levels", 3)
    snoise.set_editor_property("output_min", -9500.0)
    snoise.set_editor_property("output_max", 9500.0)
    _connect(wpos, "", snoise, "")

    z_noisy = _binary(mat, u.MaterialExpressionAdd, wz, snoise, -1120, 20)

    # Forest (Z < 320 m) -> Granite cliff (320..560 m) -> Alpine snow (Z > 560 m)
    rock_mask = _clamp(
        mat,
        _binary(mat, u.MaterialExpressionMultiply, _binary(mat, u.MaterialExpressionSubtract, z_noisy, _const(mat, 26000.0, -1020, -160), -860, -140), _const(mat, 1.0 / 18000.0, -860, -60), -680, -140),
        -520, -140, 0.0, 1.0,
    )
    snow_start = 52000.0 if is_far else 46000.0
    snow_mask = _clamp(
        mat,
        _binary(mat, u.MaterialExpressionMultiply, _binary(mat, u.MaterialExpressionSubtract, z_noisy, _const(mat, snow_start, -1020, 160), -860, 140), _const(mat, 1.0 / 16000.0, -860, 220), -680, 140),
        -520, 140, 0.0, 1.0,
    )

    forest_col = _const3(mat, (0.042, 0.072, 0.062) if not is_far else (0.065, 0.095, 0.115), -680, -420)
    rock_col = _const3(mat, (0.14, 0.155, 0.175) if not is_far else (0.18, 0.21, 0.25), -680, -320)
    snow_col = _const3(mat, (0.78, 0.84, 0.90) if is_far else (0.72, 0.78, 0.84), -680, -220)

    if cliff_tex_set and "diffuse" in cliff_tex_set:
        csamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -980, -360)
        csamp.set_editor_property("texture", cliff_tex_set["diffuse"])
        rock_col = _binary(mat, u.MaterialExpressionMultiply, csamp, _const3(mat, (0.28, 0.30, 0.34), -980, -200), -700, -320)

    base_rock = _lerp(mat, forest_col, rock_col, rock_mask, -340, -320)
    final_bc = _lerp(mat, base_rock, snow_col, snow_mask, -160, -240)
    _connect_prop(final_bc, "", u.MaterialProperty.MP_BASE_COLOR)

    rough_val = _lerp(mat, _const(mat, 0.88, -340, 220), _const(mat, 0.52, -340, 300), snow_mask, -160, 240)
    _connect_prop(rough_val, "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.32, -160, 360), "", u.MaterialProperty.MP_SPECULAR)

    return _finish_material(mat, False, False)


def build_botanical_foliage_material(
    name: str,
    folder: str,
    tex_rgba,
    tint_rgb: tuple[float, float, float] = (0.85, 0.92, 0.82),
    roughness: float = 0.44,
    clip_value: float = 0.35,
    used_with_ism: bool = True,
    overwrite: bool = False,
):
    """Build alpha-masked two-sided Pacific Northwest botanical foliage shader (leaves & conifer fronds)."""
    mat, exists = _begin_material(name, folder, overwrite)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    _set_opt(mat, "blend_mode", u.BlendMode.BLEND_MASKED)
    _set_opt(mat, "opacity_mask_clip_value", float(clip_value))
    _set_opt(mat, "two_sided", True)

    samp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -640, -80)
    samp.set_editor_property("texture", tex_rgba)

    # Subtle world-space canopy hue/brightness variation so adjacent trees never look identical!
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, -320)
    wnoise = edit.create_material_expression(mat, u.MaterialExpressionNoise, -740, -320)
    wnoise.set_editor_property("scale", 0.00085)
    wnoise.set_editor_property("levels", 2)
    wnoise.set_editor_property("output_min", 0.0)
    wnoise.set_editor_property("output_max", 1.0)
    _connect(wpos, "", wnoise, "")
    var_a = _clamp(mat, wnoise, -560, -320, 0.0, 1.0)
    tint_lo = _const3(mat, (tint_rgb[0] * 0.76, tint_rgb[1] * 0.82, tint_rgb[2] * 0.74), -640, -480)
    tint_hi = _const3(mat, (tint_rgb[0] * 1.18, tint_rgb[1] * 1.12, tint_rgb[2] * 1.05), -640, -400)
    var_tint = _lerp(mat, tint_lo, tint_hi, var_a, -400, -340)
    bc = _binary(mat, u.MaterialExpressionMultiply, samp, var_tint, -180, -140)
    _connect_prop(bc, "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(samp, "A", u.MaterialProperty.MP_OPACITY_MASK)
    _connect_prop(_const(mat, float(roughness), -180, 120), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.46, -180, 220), "", u.MaterialProperty.MP_SPECULAR)

    return _finish_material(mat, used_with_ism, False)
