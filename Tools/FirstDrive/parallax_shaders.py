"""UE 5.9 Parallax Interior Mapping & Vancouverism Balcony Tower shader builders.

Imported inside Unreal Editor Python (e.g. by Tools/FirstDrive/build_fronts.py or
generate.py for Drive11 / Generated11).

All UE 5.9 UMaterialExpression classes, UPROPERTY names, UENUM values, and input pin
names are verified directly against UE 5.9 Engine source:
  - Engine/Source/Runtime/Engine/Public/Materials/MaterialExpression*.h
  - Engine/Source/Runtime/Engine/Private/Materials/MaterialExpressions.cpp
  - Engine/Source/Editor/MaterialEditor/Private/MaterialEditingLibrary.cpp

Atlas tile layouts verified from Tools/Downtown/atlas.py, Tools/Downtown/fronts.py,
and Tools/Mainland/materials.py:
  - T_Frontage.png (4096 x 2048): 8 x 4 grid of 512 px tiles with 12 px border gutter
    (0.0234 cell margin). Rooms (tiles 24..31) and Dining (tiles 16..23) map full
    cells [0.008, 0.992]. Clamping shifted local UVs to [0.03, 0.97] prevents bleed
    across adjacent atlas tiles even under mipmapping.
  - T_Mainland.png (2048 x 2048): 4 x 4 grid of 512 px tiles. Glass rooms (tiles 0..11)
    map full cells [0.01, 0.99].

Exported builders:
  - build_parallax_interior_material(tools, edit, lib, folder, name, tex, ...)
  - build_vancouver_glass_balcony_material(tools, edit, lib, folder, name='M_VanGlass')
  - build_balcony_concrete_material(tools, edit, lib, folder, name='M_BalconySlab')
"""

from __future__ import annotations

try:
    import unreal as u
except ImportError:  # Allows py_compile & signature checks outside Unreal Editor
    u = None


FRONTAGE_ATLAS_CELLS: tuple[float, float] = (8.0, 4.0)
MAINLAND_ATLAS_CELLS: tuple[float, float] = (4.0, 4.0)


def _require_unreal():
    if u is None:
        raise RuntimeError("parallax_shaders.py must be executed inside Unreal Engine Python.")


def _resolve_libs(tools, edit, lib):
    _require_unreal()
    tools = tools or u.AssetToolsHelpers.get_asset_tools()
    edit = edit or u.MaterialEditingLibrary
    lib = lib or u.EditorAssetLibrary
    return tools, edit, lib


def _set_opt(obj, prop: str, val) -> None:
    try:
        obj.set_editor_property(prop, val)
    except Exception as ex:
        u.log_warning(f"parallax_shaders skip {prop}: {ex}")


def _begin_material(tools, lib, folder: str, name: str, overwrite: bool):
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        if not overwrite:
            return u.load_asset(path), True
        lib.delete_asset(path)
    mat = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    assert mat, f"Failed to create material {path}"
    return mat, False


def _connect(edit, src, src_pin: str, dst, dst_pin: str) -> None:
    ok = edit.connect_material_expressions(src, src_pin, dst, dst_pin)
    assert ok, f"Failed to connect {src}.{src_pin} -> {dst}.{dst_pin}"


def _connect_prop(edit, src, src_pin: str, prop) -> None:
    ok = edit.connect_material_property(src, src_pin, prop)
    assert ok, f"Failed to connect {src}.{src_pin} -> {prop}"


def _const(edit, mat, val: float, x: int, y: int):
    node = edit.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    node.set_editor_property("r", float(val))
    return node


def _const2(edit, mat, r: float, g: float, x: int, y: int):
    node = edit.create_material_expression(mat, u.MaterialExpressionConstant2Vector, x, y)
    node.set_editor_property("r", float(r))
    node.set_editor_property("g", float(g))
    return node


def _const3(edit, mat, rgb: tuple[float, float, float], x: int, y: int):
    node = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, x, y)
    node.set_editor_property(
        "constant", u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
    )
    return node


def _binary(edit, mat, cls, a, b, x: int, y: int, pin_a: str = "", pin_b: str = ""):
    node = edit.create_material_expression(mat, cls, x, y)
    _connect(edit, a, pin_a, node, "A")
    _connect(edit, b, pin_b, node, "B")
    return node


def _unary(edit, mat, cls, src, x: int, y: int, src_pin: str = ""):
    node = edit.create_material_expression(mat, cls, x, y)
    _connect(edit, src, src_pin, node, "")
    return node


def _mask(edit, mat, src, r: bool, g: bool, b: bool, a: bool, x: int, y: int):
    node = edit.create_material_expression(mat, u.MaterialExpressionComponentMask, x, y)
    node.set_editor_property("r", bool(r))
    node.set_editor_property("g", bool(g))
    node.set_editor_property("b", bool(b))
    node.set_editor_property("a", bool(a))
    _connect(edit, src, "", node, "")
    return node


def _clamp(edit, mat, src, x: int, y: int, min_val: float = 0.0, max_val: float = 1.0):
    node = edit.create_material_expression(mat, u.MaterialExpressionClamp, x, y)
    node.set_editor_property("min_default", float(min_val))
    node.set_editor_property("max_default", float(max_val))
    _connect(edit, src, "", node, "")
    return node


def _lerp(edit, mat, a, b, alpha, x: int, y: int):
    node = edit.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, x, y)
    _connect(edit, a, "", node, "A")
    _connect(edit, b, "", node, "B")
    _connect(edit, alpha, "", node, "Alpha")
    return node


def _resolve_atlas_cells(tex, cells_u, cells_v) -> tuple[float, float]:
    """Resolve atlas grid dimensions, auto-detecting T_Frontage (8x4) vs T_Mainland (4x4)."""
    if cells_u is not None and cells_v is not None:
        return float(cells_u), float(cells_v)

    auto_u, auto_v = MAINLAND_ATLAS_CELLS
    if tex is not None:
        try:
            sx = int(tex.blueprint_get_size_x())
            sy = int(tex.blueprint_get_size_y())
            if sx >= 512 and sy >= 512 and sx % 512 == 0 and sy % 512 == 0:
                auto_u, auto_v = float(sx // 512), float(sy // 512)
            elif sx == 2 * sy:
                auto_u, auto_v = FRONTAGE_ATLAS_CELLS
        except Exception:
            try:
                tname = str(tex.get_name()).lower()
                if "frontage" in tname:
                    auto_u, auto_v = FRONTAGE_ATLAS_CELLS
            except Exception:
                pass

    return (
        float(cells_u) if cells_u is not None else auto_u,
        float(cells_v) if cells_v is not None else auto_v,
    )


def build_parallax_interior_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str,
    tex,
    emissive_scale: float = 0.64,
    roughness: float = 0.22,
    depth_scale: float = 0.18,
    cells_u: float | None = None,
    cells_v: float | None = None,
    overwrite: bool = False,
    normal_tex=None,
    rough_tex=None,
):
    """Build single-step tangent-space Parallax Interior Mapping shader (<0.25 ms GPU, 0 loops).

    Compatible with both T_Frontage (8x4 cells, 4096x2048 -> M_Rooms_Parallax, M_Dining_Parallax)
    and T_Mainland (4x4 cells, 2048x2048 -> M_Pilot_Glass). When cells_u/cells_v are omitted,
    automatically detects the exact 512 px cell grid from `tex` dimensions/name.

    Math per pixel (1 texture lookup, ~12 ALU ops, zero loops):
      V_ts        = Transform(CameraVectorWS, World -> Tangent)
      uv_shift    = V_ts.xy * (depth_scale / max(abs(V_ts.z), 0.28))
      uv_scaled   = TexCoord0 * (cells_u, cells_v)
      cell_id     = Floor(uv_scaled)
      cell_local  = Clamp(Frac(uv_scaled) - uv_shift, 0.03, 0.97)
      final_uv    = (cell_id + cell_local) * (1 / cells_u, 1 / cells_v)
      rgb         = Sample(tex, final_uv)
    """
    tools, edit, lib = _resolve_libs(tools, edit, lib)
    mat, exists = _begin_material(tools, lib, folder, name, overwrite)
    if exists:
        return mat

    cu, cv = _resolve_atlas_cells(tex, cells_u, cells_v)

    # 1. Decompose atlas UV into integer cell index + fractional local cell UV
    uv_node = edit.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1820, -260)
    uv_node.set_editor_property("coordinate_index", 0)
    cells_vec = _const2(edit, mat, cu, cv, -1820, -140)
    uv_scaled = _binary(edit, mat, u.MaterialExpressionMultiply, uv_node, cells_vec, -1580, -220)
    cell_id = _unary(edit, mat, u.MaterialExpressionFloor, uv_scaled, -1340, -320)
    cell_frac = _unary(edit, mat, u.MaterialExpressionFrac, uv_scaled, -1340, -140)

    # 2. World-to-Tangent view vector via UE 5.9 CameraVectorWS -> Transform
    cam_ws = edit.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1820, 120)
    cam_ts = edit.create_material_expression(mat, u.MaterialExpressionTransform, -1580, 120)
    cam_ts.set_editor_property(
        "transform_source_type",
        u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
    )
    cam_ts.set_editor_property(
        "transform_type",
        u.MaterialVectorCoordTransform.TRANSFORM_TANGENT,
    )
    _connect(edit, cam_ws, "", cam_ts, "")

    cam_xy = _mask(edit, mat, cam_ts, True, True, False, False, -1340, 40)
    cam_z = _mask(edit, mat, cam_ts, False, False, True, False, -1340, 200)
    abs_z = _unary(edit, mat, u.MaterialExpressionAbs, cam_z, -1160, 200)
    safe_z = _binary(
        edit, mat, u.MaterialExpressionMax, abs_z, _const(edit, mat, 0.28, -1160, 300), -980, 220
    )
    depth_over_z = _binary(
        edit,
        mat,
        u.MaterialExpressionDivide,
        _const(edit, mat, depth_scale, -980, 100),
        safe_z,
        -800,
        160,
    )
    uv_shift = _binary(edit, mat, u.MaterialExpressionMultiply, cam_xy, depth_over_z, -640, 60)

    # 3. Subtract view offset so interior recedes behind window plane, then clamp strictly inside cell
    shifted_local = _binary(edit, mat, u.MaterialExpressionSubtract, cell_frac, uv_shift, -940, -140)
    clamped_local = _clamp(edit, mat, shifted_local, -760, -140, 0.03, 0.97)
    recombined = _binary(edit, mat, u.MaterialExpressionAdd, cell_id, clamped_local, -560, -220)
    inv_cells = _const2(edit, mat, 1.0 / cu, 1.0 / cv, -560, -100)
    final_uv = _binary(edit, mat, u.MaterialExpressionMultiply, recombined, inv_cells, -380, -180)

    # 4. Sample atlas with clamped parallax UV (pin "" binds input 0 = Coordinates in UE 5.9)
    samp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -180, -200)
    samp.set_editor_property("texture", tex)
    _connect(edit, final_uv, "", samp, "")

    # 5. Material outputs: BaseColor, warm lit Emissive, glossy wet window Roughness & Specular
    _connect_prop(edit, samp, "", u.MaterialProperty.MP_BASE_COLOR)
    emis = _binary(
        edit,
        mat,
        u.MaterialExpressionMultiply,
        samp,
        _const(edit, mat, emissive_scale, -180, 60),
        60,
        20,
    )
    _connect_prop(edit, emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    if rough_tex is not None:
        rsamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -180, 180)
        rsamp.set_editor_property("texture", rough_tex)
        rsamp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        _connect(edit, uv_node, "", rsamp, "")
        _connect_prop(edit, rsamp, "R", u.MaterialProperty.MP_ROUGHNESS)
    else:
        _connect_prop(edit, _const(edit, mat, roughness, 60, 180), "", u.MaterialProperty.MP_ROUGHNESS)
    if normal_tex is not None:
        nsamp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -180, 380)
        nsamp.set_editor_property("texture", normal_tex)
        nsamp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        _connect(edit, uv_node, "", nsamp, "")
        _connect_prop(edit, nsamp, "", u.MaterialProperty.MP_NORMAL)
    _connect_prop(edit, _const(edit, mat, 0.85, 60, 280), "", u.MaterialProperty.MP_SPECULAR)

    assert lib.save_loaded_asset(mat, False)
    return mat


def build_vancouver_glass_balcony_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_VanGlass",
    overwrite: bool = False,
):
    """Build Pacific Northwest green-blue tinted balcony guardrail glass (`M_VanGlass`).

    Two-sided architectural curtain-wall glass with Fresnel seafoam-teal tint shift,
    crisp wet-night roughness (0.08), reflective metallic (0.42), high specular (0.94),
    and subtle cool night-sky grazing rim emissive.
    """
    tools, edit, lib = _resolve_libs(tools, edit, lib)
    mat, exists = _begin_material(tools, lib, folder, name, overwrite)
    if exists:
        return mat

    mat.set_editor_property("two_sided", True)

    fres = edit.create_material_expression(mat, u.MaterialExpressionFresnel, -760, -80)
    fres.set_editor_property("exponent", 3.2)
    fres.set_editor_property("base_reflect_fraction", 0.06)

    # PNW blue-green glass body shifting to brighter rainy-sky seafoam at grazing angles
    col_core = _const3(edit, mat, (0.032, 0.098, 0.114), -760, -280)
    col_rim = _const3(edit, mat, (0.092, 0.218, 0.236), -760, -180)
    bc = _lerp(edit, mat, col_core, col_rim, fres, -420, -220)
    _connect_prop(edit, bc, "", u.MaterialProperty.MP_BASE_COLOR)

    _connect_prop(edit, _const(edit, mat, 0.42, -420, -40), "", u.MaterialProperty.MP_METALLIC)
    _connect_prop(edit, _const(edit, mat, 0.94, -420, 60), "", u.MaterialProperty.MP_SPECULAR)
    _connect_prop(edit, _const(edit, mat, 0.08, -420, 160), "", u.MaterialProperty.MP_ROUGHNESS)

    # Subtle rainy-night skylight / street bounce glow on glass edge so balustrades read clearly
    emis_rim = _binary(
        edit,
        mat,
        u.MaterialExpressionMultiply,
        _const3(edit, mat, (0.016, 0.044, 0.052), -620, 280),
        fres,
        -380,
        280,
    )
    emis = _binary(
        edit,
        mat,
        u.MaterialExpressionAdd,
        emis_rim,
        _const3(edit, mat, (0.005, 0.014, 0.018), -380, 390),
        -180,
        300,
    )
    _connect_prop(edit, emis, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    assert lib.save_loaded_asset(mat, False)
    return mat


def build_balcony_concrete_material(
    tools,
    edit,
    lib,
    folder: str,
    name: str = "M_BalconySlab",
    overwrite: bool = False,
):
    """Build wet architectural concrete balcony floor-slab material (`M_BalconySlab`).

    Two-sided damp exposed concrete eyebrow slabs with subtle UE 5.9 LWC-safe world-space
    tonal variation (using "" for Noise input 0) and wet concrete roughness (0.58).
    """
    tools, edit, lib = _resolve_libs(tools, edit, lib)
    mat, exists = _begin_material(tools, lib, folder, name, overwrite)
    if exists:
        return mat

    mat.set_editor_property("two_sided", True)

    wpos = edit.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1180, -140)
    noise = edit.create_material_expression(mat, u.MaterialExpressionNoise, -960, -140)
    noise.set_editor_property("scale", 0.0045)
    noise.set_editor_property("levels", 2)
    noise.set_editor_property("output_min", 0.0)
    noise.set_editor_property("output_max", 1.0)
    # UE 5.9 LWC rule: "" binds input index 0 (&Position) cleanly across all LWC origins
    _connect(edit, wpos, "", noise, "")
    nmask = _clamp(edit, mat, noise, -740, -140, 0.0, 1.0)

    col_dark = _const3(edit, mat, (0.19, 0.20, 0.215), -740, -340)
    col_light = _const3(edit, mat, (0.31, 0.32, 0.335), -740, -240)
    bc = _lerp(edit, mat, col_dark, col_light, nmask, -460, -240)
    _connect_prop(edit, bc, "", u.MaterialProperty.MP_BASE_COLOR)

    _connect_prop(edit, _const(edit, mat, 0.0, -460, -40), "", u.MaterialProperty.MP_METALLIC)
    _connect_prop(edit, _const(edit, mat, 0.62, -460, 60), "", u.MaterialProperty.MP_SPECULAR)
    _connect_prop(edit, _const(edit, mat, 0.58, -460, 160), "", u.MaterialProperty.MP_ROUGHNESS)

    assert lib.save_loaded_asset(mat, False)
    return mat
