"""UE 5.9 importer for Drive11 Surveyed Vancouver Landmarks & Waterfront.

Exposes:
    install(root, folder, mesh, spawn, material) -> dict

Reads Tools/Downtown/landmarks11.json, creates UE 5.9-safe procedural materials
(M_BCPlaceRing, M_ScienceWorldDome, M_WaterFront, M_LandmarkGlass,
M_LandmarkConcrete, M_LandmarkMast, plus M_BCPlaceMembrane and M_LandmarkWarmGlow),
and spawns SM_Landmark11_* decorative StaticMeshActors with NoCollision,
cast_shadow=False, affect_distance_field_lighting=False, visible_in_ray_tracing=False.

All UE 5.9 MaterialExpression classes, properties, and pin connections match
Tools/FirstDrive/pbr_shaders.py and Tools/FirstDrive/import_mainland.py.
"""
from __future__ import annotations

import json
from pathlib import Path

try:
    import unreal as u
except ImportError:  # Allows py_compile & offline inspection outside Unreal Editor
    u = None

from pbr_shaders import (
    _binary,
    _clamp,
    _connect_prop,
    _const,
    _const3,
    _lerp,
    _mask,
    _unary,
)


def _require_unreal() -> None:
    if u is None:
        raise RuntimeError("import_landmarks11.py must be executed inside Unreal Engine Python.")


def _get_or_create_material(name: str, folder: str):
    lib = u.EditorAssetLibrary
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        return u.load_asset(path), True
    tools = u.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    assert mat, f"Failed to create material {path}"
    return mat, False


def _save_material(mat):
    assert u.EditorAssetLibrary.save_loaded_asset(mat, False)
    return mat


def _build_bcplace_ring_material(folder: str):
    """M_BCPlaceRing: Glowing multi-tone Northern Lights LED roof ring (white/cyan/violet bands)."""
    mat, exists = _get_or_create_material("M_BCPlaceRing", folder)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    mat.set_editor_property("two_sided", True)

    uv = edit.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1480, 0)
    u_ch = _mask(mat, uv, True, False, False, False, -1300, -80)
    v_ch = _mask(mat, uv, False, True, False, False, -1300, 120)
    t_node = edit.create_material_expression(mat, u.MaterialExpressionTime, -1480, 260)

    # Primary aurora wave around stadium perimeter: Cyan <-> Violet
    u_band1 = _binary(mat, u.MaterialExpressionMultiply, u_ch, _const(mat, 3.0, -1140, -140), -1000, -80)
    t_drift1 = _binary(mat, u.MaterialExpressionMultiply, t_node, _const(mat, 0.045, -1140, 240), -1000, 220)
    s1 = _unary(mat, u.MaterialExpressionSine, _binary(mat, u.MaterialExpressionAdd, u_band1, t_drift1, -840, -40), -700, -40)
    a1 = _clamp(
        mat,
        _binary(
            mat,
            u.MaterialExpressionAdd,
            _binary(mat, u.MaterialExpressionMultiply, s1, _const(mat, 0.5, -560, 40), -440, -40),
            _const(mat, 0.5, -440, 60),
            -300,
            -40,
        ),
        -160,
        -40,
    )

    cyan = _const3(mat, (0.08, 0.86, 1.00), -440, -280)
    violet = _const3(mat, (0.58, 0.18, 1.00), -440, -180)
    aurora_cv = _lerp(mat, cyan, violet, a1, -10, -200)

    # Secondary crown white-ice crest band modulated by U + V + slow reverse drift
    u_band2 = _binary(mat, u.MaterialExpressionMultiply, u_ch, _const(mat, 5.0, -1140, 40), -1000, 40)
    v_band = _binary(mat, u.MaterialExpressionMultiply, v_ch, _const(mat, 1.6, -1140, 140), -1000, 130)
    uv_mix = _binary(mat, u.MaterialExpressionAdd, u_band2, v_band, -840, 100)
    t_drift2 = _binary(mat, u.MaterialExpressionMultiply, t_node, _const(mat, -0.065, -1140, 340), -1000, 340)
    s2 = _unary(mat, u.MaterialExpressionSine, _binary(mat, u.MaterialExpressionAdd, uv_mix, t_drift2, -700, 140), -560, 140)
    a2 = _clamp(
        mat,
        _binary(
            mat,
            u.MaterialExpressionMultiply,
            _binary(mat, u.MaterialExpressionSubtract, s2, _const(mat, 0.15, -440, 220), -320, 160),
            _const(mat, 0.85, -320, 240),
            -180,
            160,
        ),
        -40,
        160,
        0.0,
        0.72,
    )

    white_ice = _const3(mat, (0.94, 0.98, 1.00), -180, -340)
    final_col = _lerp(mat, aurora_cv, white_ice, a2, 160, -120)

    _connect_prop(final_col, "", u.MaterialProperty.MP_BASE_COLOR)
    emis = _binary(mat, u.MaterialExpressionMultiply, final_col, _const(mat, 4.6, 160, 80), 340, 40)
    _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    _connect_prop(_const(mat, 0.14, 160, 200), "", u.MaterialProperty.MP_ROUGHNESS)
    return _save_material(mat)


def _build_bcplace_membrane_material(folder: str):
    """M_BCPlaceMembrane: Frosted glowing translucent-look tensioned roof fabric."""
    mat, exists = _get_or_create_material("M_BCPlaceMembrane", folder)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    mat.set_editor_property("two_sided", True)

    uv = edit.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, 0)
    v_ch = _mask(mat, uv, False, True, False, False, -740, 0)
    outer_col = _const3(mat, (0.52, 0.64, 0.86), -740, -180)
    crown_col = _const3(mat, (0.86, 0.90, 0.96), -740, -80)
    col = _lerp(mat, outer_col, crown_col, _clamp(mat, v_ch, -560, 0), -360, -120)

    _connect_prop(col, "", u.MaterialProperty.MP_BASE_COLOR)
    emis = _binary(mat, u.MaterialExpressionMultiply, col, _const(mat, 0.68, -360, 100), -140, 40)
    _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    _connect_prop(_const(mat, 0.34, -140, 180), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.55, -140, 260), "", u.MaterialProperty.MP_SPECULAR)
    return _save_material(mat)


def _build_science_world_dome_material(folder: str):
    """M_ScienceWorldDome: Illuminated faceted geodesic dome shimmering across False Creek."""
    mat, exists = _get_or_create_material("M_ScienceWorldDome", folder)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1280, 0)
    wz = _mask(mat, wpos, False, False, True, False, -1080, -40)
    t_node = edit.create_material_expression(mat, u.MaterialExpressionTime, -1280, 180)

    z_band = _binary(mat, u.MaterialExpressionMultiply, wz, _const(mat, 0.00055, -920, -100), -780, -40)
    t_slow = _binary(mat, u.MaterialExpressionMultiply, t_node, _const(mat, 0.04, -920, 160), -780, 140)
    wave = _unary(mat, u.MaterialExpressionSine, _binary(mat, u.MaterialExpressionAdd, z_band, t_slow, -620, 20), -480, 20)
    alpha = _clamp(
        mat,
        _binary(
            mat,
            u.MaterialExpressionAdd,
            _binary(mat, u.MaterialExpressionMultiply, wave, _const(mat, 0.5, -360, 100), -240, 20),
            _const(mat, 0.5, -240, 110),
            -120,
            20,
        ),
        20,
        20,
    )

    warm_white = _const3(mat, (1.00, 0.94, 0.80), -240, -240)
    cool_cyan = _const3(mat, (0.34, 0.80, 1.00), -240, -140)
    glow_col = _lerp(mat, warm_white, cool_cyan, alpha, 180, -140)

    _connect_prop(_const3(mat, (0.76, 0.82, 0.90), 180, -280), "", u.MaterialProperty.MP_BASE_COLOR)
    emis = _binary(mat, u.MaterialExpressionMultiply, glow_col, _const(mat, 3.1, 180, 40), 360, 0)
    _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    _connect_prop(_const(mat, 0.42, 180, 160), "", u.MaterialProperty.MP_METALLIC)
    _connect_prop(_const(mat, 0.18, 180, 240), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.88, 180, 320), "", u.MaterialProperty.MP_SPECULAR)
    return _save_material(mat)


def _build_waterfront_material(folder: str):
    """M_WaterFront: Dark glossy wet-night False Creek & Coal Harbour reflective water
    with gentle animated normal-map ripples.
    """
    mat, exists = _get_or_create_material("M_WaterFront", folder)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    _connect_prop(_const3(mat, (0.008, 0.018, 0.032), -360, -260), "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(_const(mat, 0.14, -360, -140), "", u.MaterialProperty.MP_METALLIC)
    _connect_prop(_const(mat, 0.035, -360, -60), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.95, -360, 20), "", u.MaterialProperty.MP_SPECULAR)

    # Subtle animated dual-wave harbor swell normal (strictly verified UE 5.9 math nodes)
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1460, 340)
    wx = _mask(mat, wpos, True, False, False, False, -1260, 260)
    wy = _mask(mat, wpos, False, True, False, False, -1260, 420)
    t_node = edit.create_material_expression(mat, u.MaterialExpressionTime, -1460, 560)

    # Wave 1 along X + diagonal Y
    w1_arg = _binary(
        mat,
        u.MaterialExpressionAdd,
        _binary(mat, u.MaterialExpressionMultiply, wx, _const(mat, 0.0018, -1100, 200), -940, 240),
        _binary(mat, u.MaterialExpressionMultiply, t_node, _const(mat, 0.18, -1100, 520), -940, 520),
        -760,
        280,
    )
    nx = _binary(mat, u.MaterialExpressionMultiply, _unary(mat, u.MaterialExpressionSine, w1_arg, -600, 280), _const(mat, 0.032, -600, 370), -440, 280)

    # Wave 2 along Y - slower cross-swell
    w2_arg = _binary(
        mat,
        u.MaterialExpressionAdd,
        _binary(mat, u.MaterialExpressionMultiply, wy, _const(mat, 0.0023, -1100, 360), -940, 400),
        _binary(mat, u.MaterialExpressionMultiply, t_node, _const(mat, -0.14, -1100, 620), -940, 620),
        -760,
        440,
    )
    ny = _binary(mat, u.MaterialExpressionMultiply, _unary(mat, u.MaterialExpressionSine, w2_arg, -600, 440), _const(mat, 0.028, -600, 530), -440, 440)

    n_xy = _binary(mat, u.MaterialExpressionAppendVector, nx, ny, -260, 360)
    n_xyz = _binary(mat, u.MaterialExpressionAppendVector, n_xy, _const(mat, 1.0, -260, 480), -100, 360)
    n_norm = _unary(mat, u.MaterialExpressionNormalize, n_xyz, 60, 360)
    _connect_prop(n_norm, "", u.MaterialProperty.MP_NORMAL)
    return _save_material(mat)


def _build_landmark_glass_material(folder: str):
    """M_LandmarkGlass: Architectural curtain-wall glass with subtle world-Z floor bands."""
    mat, exists = _get_or_create_material("M_LandmarkGlass", folder)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1240, 0)
    wz = _mask(mat, wpos, False, False, True, False, -1040, 0)
    fz = _unary(
        mat,
        u.MaterialExpressionFrac,
        _binary(mat, u.MaterialExpressionMultiply, wz, _const(mat, 1.0 / 360.0, -900, 90), -760, 0),
        -620,
        0,
    )
    dz = _unary(mat, u.MaterialExpressionAbs, _binary(mat, u.MaterialExpressionSubtract, fz, _const(mat, 0.5, -500, 90), -380, 0), -260, 0)
    spandrel = _clamp(
        mat,
        _binary(
            mat,
            u.MaterialExpressionMultiply,
            _binary(mat, u.MaterialExpressionSubtract, dz, _const(mat, 0.38, -260, 90), -140, 0),
            _const(mat, 14.0, -140, 90),
            -20,
            0,
        ),
        120,
        0,
    )

    pane_col = _const3(mat, (0.048, 0.072, 0.105), -140, -240)
    frame_col = _const3(mat, (0.022, 0.028, 0.036), -140, -140)
    _connect_prop(_lerp(mat, pane_col, frame_col, spandrel, 280, -180), "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(_lerp(mat, _const(mat, 0.09, 120, 120), _const(mat, 0.36, 120, 200), spandrel, 280, 120), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_lerp(mat, _const(mat, 0.36, 120, 300), _const(mat, 0.70, 120, 380), spandrel, 280, 300), "", u.MaterialProperty.MP_METALLIC)
    _connect_prop(_const(mat, 0.90, 280, 420), "", u.MaterialProperty.MP_SPECULAR)

    # Subtle interior dusk/night sheen on glass panes (masked out on spandrels)
    in_pane = _unary(mat, u.MaterialExpressionOneMinus, spandrel, 260, 520)
    emis = _binary(mat, u.MaterialExpressionMultiply, _const3(mat, (0.08, 0.12, 0.18), 120, 520), in_pane, 420, 520)
    _connect_prop(emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    return _save_material(mat)


def _build_landmark_warm_glow_material(folder: str):
    """M_LandmarkWarmGlow: Warm concourse glazing bands (Rogers Arena & Vancouver House terraces)."""
    mat, exists = _get_or_create_material("M_LandmarkWarmGlow", folder)
    if exists:
        return mat

    mat.set_editor_property("two_sided", True)
    _connect_prop(_const3(mat, (0.88, 0.62, 0.32), -360, -140), "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(_const3(mat, (2.15, 1.28, 0.48), -360, -20), "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    _connect_prop(_const(mat, 0.16, -360, 100), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.80, -360, 180), "", u.MaterialProperty.MP_SPECULAR)
    return _save_material(mat)


def _build_landmark_concrete_material(folder: str):
    """M_LandmarkConcrete: Wet-night Vancouver architectural concrete for bowls, decks & piers."""
    mat, exists = _get_or_create_material("M_LandmarkConcrete", folder)
    if exists:
        return mat

    edit = u.MaterialEditingLibrary
    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, 0)
    wz = _mask(mat, wpos, False, False, True, False, -780, 0)
    band = _unary(
        mat,
        u.MaterialExpressionSine,
        _binary(mat, u.MaterialExpressionMultiply, wz, _const(mat, 0.0008, -640, 80), -500, 0),
        -360,
        0,
    )
    alpha = _clamp(
        mat,
        _binary(
            mat,
            u.MaterialExpressionAdd,
            _binary(mat, u.MaterialExpressionMultiply, band, _const(mat, 0.5, -240, 80), -120, 0),
            _const(mat, 0.5, -120, 90),
            0,
            0,
        ),
        140,
        0,
    )
    dark_c = _const3(mat, (0.20, 0.21, 0.23), -120, -220)
    light_c = _const3(mat, (0.31, 0.32, 0.34), -120, -120)
    _connect_prop(_lerp(mat, dark_c, light_c, alpha, 300, -140), "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(_const(mat, 0.56, 300, 40), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.54, 300, 120), "", u.MaterialProperty.MP_SPECULAR)
    return _save_material(mat)


def _build_landmark_mast_material(folder: str):
    """M_LandmarkMast: Brushed light structural steel for BC Place's 36 masts, cables & railings."""
    mat, exists = _get_or_create_material("M_LandmarkMast", folder)
    if exists:
        return mat

    mat.set_editor_property("two_sided", True)
    _connect_prop(_const3(mat, (0.56, 0.60, 0.66), -360, -140), "", u.MaterialProperty.MP_BASE_COLOR)
    _connect_prop(_const(mat, 0.78, -360, -20), "", u.MaterialProperty.MP_METALLIC)
    _connect_prop(_const(mat, 0.24, -360, 60), "", u.MaterialProperty.MP_ROUGHNESS)
    _connect_prop(_const(mat, 0.80, -360, 140), "", u.MaterialProperty.MP_SPECULAR)
    _connect_prop(_const3(mat, (0.06, 0.075, 0.10), -360, 220), "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    return _save_material(mat)


def install(root, folder, mesh, spawn, material, skip_bridges=False):
    """Install Drive11 surveyed Vancouver landmarks & waterfront into the current UE level."""
    _require_unreal()
    src = Path(root) / "Tools/Downtown/landmarks11.json"
    payload = json.loads(src.read_text(encoding="utf8"))

    # Create all UE 5.9-safe landmark materials up front
    mat_map = {
        "M_BCPlaceRing":      _build_bcplace_ring_material(folder),
        "M_BCPlaceMembrane":  _build_bcplace_membrane_material(folder),
        "M_ScienceWorldDome": _build_science_world_dome_material(folder),
        "M_WaterFront":       _build_waterfront_material(folder),
        "M_LandmarkGlass":    _build_landmark_glass_material(folder),
        "M_LandmarkWarmGlow": _build_landmark_warm_glow_material(folder),
        "M_LandmarkConcrete": _build_landmark_concrete_material(folder),
        "M_LandmarkMast":     _build_landmark_mast_material(folder),
    }

    mesh_materials = payload.get("mesh_materials", {})
    spawned = []
    for k, d in payload["meshes"].items():
        if not d.get("t"):
            continue
        if skip_bridges and ("Bridge" in k):
            continue
        mat_key = mesh_materials.get(k, "M_LandmarkConcrete")
        mat = mat_map[mat_key] if mat_key in mat_map else material(mat_key)
        sm = mesh(f"{folder}/SM_Landmark11_{k}", k, d, False)
        actor = spawn(u.StaticMeshActor, f"Landmark11_{k}")
        comp = actor.static_mesh_component
        comp.set_static_mesh(sm)
        comp.set_material(0, mat)
        comp.set_collision_profile_name("NoCollision")
        for tag in ("cast_shadow", "affect_distance_field_lighting", "visible_in_ray_tracing"):
            comp.set_editor_property(tag, False)
        spawned.append(f"Landmark11_{k}")

    u.log("LANDMARKS11_IMPORT_OK " + str(payload["stats"]))
    return {
        "overlap_shell_ids": payload.get("overlap_shell_ids", []),
        "overlap_boxes_m": payload.get("overlap_boxes_m", []),
        "spawned_actors": spawned,
        "stats": payload.get("stats", {}),
    }
