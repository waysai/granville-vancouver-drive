"""Reusable Unreal Editor importer for Parametric Hero Corridor kits (`corridors34.json`, `corridors35.json`, Round 2+)."""

import json
import math
import unreal as u
from pbr_shaders import _binary, _const, scale_emissive_by_night


def _set_opt(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
    except Exception:
        pass


def _ensure_tex(root, folder, name, filename):
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    path = f"{folder}/{name}"
    if not lib.does_asset_exist(path):
        task = u.AssetImportTask()
        task.filename = str(root / "Tools/Downtown" / filename)
        task.destination_path = folder
        task.destination_name = name
        task.replace_existing = True
        task.automated = True
        task.save = True
        tools.import_asset_tasks([task])
    tex = u.load_asset(path)
    assert tex, f"Failed to import {path}"
    _set_opt(tex, "never_stream", True)
    assert lib.save_loaded_asset(tex, False)
    return tex


def _ensure_solid_mat(folder, name, rgb, rough=0.35, metal=0.0, emis=None, two_sided=False, weather_mpc=None, day_floor=0.07):
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    edit = u.MaterialEditingLibrary
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        return u.load_asset(path)
    mat = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if two_sided:
        _set_opt(mat, "two_sided", True)
    c = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, -120)
    c.set_editor_property("constant", u.LinearColor(*rgb, 1.0))
    edit.connect_material_property(c, "", u.MaterialProperty.MP_BASE_COLOR)
    r = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 40)
    r.set_editor_property("r", float(rough))
    edit.connect_material_property(r, "", u.MaterialProperty.MP_ROUGHNESS)
    if metal > 0.0:
        m = edit.create_material_expression(mat, u.MaterialExpressionConstant, -420, 140)
        m.set_editor_property("r", float(metal))
        edit.connect_material_property(m, "", u.MaterialProperty.MP_METALLIC)
    if emis is not None:
        e = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 260)
        e.set_editor_property("constant", u.LinearColor(*emis, 1.0))
        e_out = scale_emissive_by_night(mat, e, weather_mpc, day_floor=day_floor, x=-120, y=260)
        edit.connect_material_property(e_out, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert lib.save_loaded_asset(mat, False)
    return mat


def _ensure_atlas_mat(folder, name, tex, emis_scale=1.15, rough=0.22, weather_mpc=None, day_floor=0.08):
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    edit = u.MaterialEditingLibrary
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        return u.load_asset(path)
    mat = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    samp = edit.create_material_expression(mat, u.MaterialExpressionTextureSample, -560, -120)
    samp.set_editor_property("texture", tex)
    edit.connect_material_property(samp, "", u.MaterialProperty.MP_BASE_COLOR)
    em = _binary(mat, u.MaterialExpressionMultiply, samp, _const(mat, float(emis_scale), -560, 140), -260, 100)
    em_out = scale_emissive_by_night(mat, em, weather_mpc, day_floor=day_floor, x=-60, y=100)
    edit.connect_material_property(em_out, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    edit.connect_material_property(_const(mat, float(rough), -260, 260), "", u.MaterialProperty.MP_ROUGHNESS)
    edit.connect_material_property(_const(mat, 0.72, -260, 360), "", u.MaterialProperty.MP_SPECULAR)
    assert lib.save_loaded_asset(mat, False)
    return mat


def build_trim_wall_filter(json_paths):
    """Build fast filter(cx_m, cy_m) -> bool stripping old flat fronts09 Shop/Trim on Hero Corridor walls."""
    walls = []
    for jp in json_paths:
        if not jp.exists():
            continue
        data = json.loads(jp.read_text(encoding="utf8"))
        for w in data.get("trim_walls", []):
            # [mx, my, ux, uy, half_len, nx, ny]
            walls.append(w)
    if not walls:
        return None

    # Spatial 128 m bucket grid for O(1) lookup
    grid = {}
    for w in walls:
        mx, my, ux, uy, hl, nx, ny = w
        rad = hl + 2.5
        gx0, gx1 = math.floor((mx - rad) / 128.0), math.floor((mx + rad) / 128.0)
        gy0, gy1 = math.floor((my - rad) / 128.0), math.floor((my + rad) / 128.0)
        for gx in range(gx0, gx1 + 1):
            for gy in range(gy0, gy1 + 1):
                grid.setdefault((gx, gy), []).append(w)

    def _hit(cx_m, cy_m):
        cands = grid.get((math.floor(cx_m / 128.0), math.floor(cy_m / 128.0)))
        if not cands:
            return False
        for mx, my, ux, uy, hl, nx, ny in cands:
            dx, dy = cx_m - mx, cy_m - my
            along = abs(dx * ux + dy * uy)
            perp = abs(dx * nx + dy * ny)
            if along <= hl and perp <= 1.85:
                return True
        return False

    return _hit


def build_trim_mesh_fn(json_paths):
    """Wrap build_trim_wall_filter into a build_fronts.py-compatible trim_mesh(d) -> (res, removed)."""
    hit_fn = build_trim_wall_filter(json_paths)
    if hit_fn is None:
        return None

    def trim_mesh(d):
        if not d.get("t"):
            return None, 0
        vs = d["v"]
        ts = d["t"]
        uvs = d.get("uv")
        kept = []
        for t in ts:
            i0, i1, i2 = t
            cx_m = (vs[i0][0] + vs[i1][0] + vs[i2][0]) / 300.0
            cy_m = (vs[i0][1] + vs[i1][1] + vs[i2][1]) / 300.0
            if not hit_fn(cx_m, cy_m):
                kept.append(t)
        removed = len(ts) - len(kept)
        if removed == 0:
            return None, 0
        remap = {}
        out_v = []
        out_uv = [] if uvs else None
        out_t = []
        for i0, i1, i2 in kept:
            nt = []
            for idx in (i0, i1, i2):
                ni = remap.get(idx)
                if ni is None:
                    ni = len(out_v)
                    remap[idx] = ni
                    out_v.append(vs[idx])
                    if uvs:
                        out_uv.append(uvs[idx])
                nt.append(ni)
            out_t.append(nt)
        res = {"v": out_v, "t": out_t}
        if out_uv is not None:
            res["uv"] = out_uv
        return res, removed

    return trim_mesh


def install(root, output, build_mesh_asset, spawn, material_fn, json_filename, tag="Corridor", draw_dist=52000.0, weather_mpc=None):
    """Import and spawn a Hero Corridor kit JSON into the current UE level."""
    jp = root / "Tools/Downtown" / json_filename
    if not jp.exists():
        u.log_warning(f"Corridor JSON missing: {jp}")
        return {"actors": 0, "tris": 0}

    payload = json.loads(jp.read_text(encoding="utf8"))
    tex_folder = "/Game/Yaletown/Textures"
    t_int = _ensure_tex(root, tex_folder, "T_CorridorInterior", "T_CorridorInterior.png")
    t_sgn = _ensure_tex(root, tex_folder, "T_CorridorSigns", "T_CorridorSigns.png")
    t_int_r2 = _ensure_tex(root, tex_folder, "T_CorridorInteriorR2", "T_CorridorInteriorR2.png") if (root / "Tools/Downtown/T_CorridorInteriorR2.png").exists() else t_int
    t_sgn_r2 = _ensure_tex(root, tex_folder, "T_CorridorSignsR2", "T_CorridorSignsR2.png") if (root / "Tools/Downtown/T_CorridorSignsR2.png").exists() else t_sgn
    t_int_r3 = _ensure_tex(root, tex_folder, "T_CorridorInteriorR3", "T_CorridorInteriorR3.png") if (root / "Tools/Downtown/T_CorridorInteriorR3.png").exists() else t_int
    t_sgn_r3 = _ensure_tex(root, tex_folder, "T_CorridorSignsR3", "T_CorridorSignsR3.png") if (root / "Tools/Downtown/T_CorridorSignsR3.png").exists() else t_sgn
    t_int_r4 = _ensure_tex(root, tex_folder, "T_CorridorInteriorR4", "T_CorridorInteriorR4.png") if (root / "Tools/Downtown/T_CorridorInteriorR4.png").exists() else t_int
    t_sgn_r4 = _ensure_tex(root, tex_folder, "T_CorridorSignsR4", "T_CorridorSignsR4.png") if (root / "Tools/Downtown/T_CorridorSignsR4.png").exists() else t_sgn

    lib = u.EditorAssetLibrary

    def _load_or_fallback(asset_name, fallback_fn):
        p = f"{output}/{asset_name}"
        if lib.does_asset_exist(p):
            return u.load_asset(p)
        return fallback_fn()

    role_mats = {
        "Brick4K":          material_fn("Brick"),
        "BridgeConcrete":   material_fn("BridgeConcrete"),
        "Sandstone":        _load_or_fallback("M_CivicSandstone", lambda: material_fn("Stone")),
        "Limestone":        _load_or_fallback("M_CivicLimestone", lambda: material_fn("Sand")),
        "Shrub":            _load_or_fallback("M_FoliageOpaque", lambda: material_fn("TreeCanopy")),
        "HeaterGlow":       material_fn("PatioHeater"),
        "Interior":         _ensure_atlas_mat(output, "M_Corridor_Interior", t_int, emis_scale=1.18, rough=0.18, weather_mpc=weather_mpc, day_floor=0.05),
        "Signs":            _ensure_atlas_mat(output, "M_Corridor_Signs", t_sgn, emis_scale=1.45, rough=0.20, weather_mpc=weather_mpc, day_floor=0.14),
        "InteriorR2":       _ensure_atlas_mat(output, "M_CorridorR2_Interior", t_int_r2, emis_scale=1.22, rough=0.16, weather_mpc=weather_mpc, day_floor=0.05),
        "SignsR2":          _ensure_atlas_mat(output, "M_CorridorR2_Signs", t_sgn_r2, emis_scale=1.48, rough=0.18, weather_mpc=weather_mpc, day_floor=0.14),
        "InteriorR3":       _ensure_atlas_mat(output, "M_CorridorR3_Interior", t_int_r3, emis_scale=1.20, rough=0.17, weather_mpc=weather_mpc, day_floor=0.05),
        "SignsR3":          _ensure_atlas_mat(output, "M_CorridorR3_Signs", t_sgn_r3, emis_scale=1.46, rough=0.19, weather_mpc=weather_mpc, day_floor=0.14),
        "InteriorR4":       _ensure_atlas_mat(output, "M_CorridorR4_Interior", t_int_r4, emis_scale=1.12, rough=0.18, weather_mpc=weather_mpc, day_floor=0.05),
        "SignsR4":          _ensure_atlas_mat(output, "M_CorridorR4_Signs", t_sgn_r4, emis_scale=1.42, rough=0.19, weather_mpc=weather_mpc, day_floor=0.14),
        "MidCenturyTeal":   _ensure_solid_mat(output, "M_Corridor_MidCenturyTeal", (0.10, 0.36, 0.38), rough=0.32, metal=0.15),
        "TerrazzoCream":    _ensure_solid_mat(output, "M_Corridor_TerrazzoCream", (0.64, 0.60, 0.54), rough=0.28, metal=0.05),
        "PorchGlow":        _ensure_solid_mat(output, "M_Corridor_PorchGlow", (1.0, 0.82, 0.50), rough=0.12, emis=(4.8, 3.1, 1.25), weather_mpc=weather_mpc, day_floor=0.05),
        "CopperPatina":     _ensure_solid_mat(output, "M_Corridor_CopperPatina", (0.14, 0.38, 0.30), rough=0.34, metal=0.62),
        "CanopySage":       _ensure_solid_mat(output, "M_Corridor_CanopySage", (0.12, 0.24, 0.16), rough=0.46, metal=0.0, two_sided=True),
        "CanopyTerracotta": _ensure_solid_mat(output, "M_Corridor_CanopyTerracotta", (0.44, 0.14, 0.08), rough=0.48, metal=0.0, two_sided=True),
        "StadiumTealGlow":  _ensure_solid_mat(output, "M_Corridor_StadiumTeal", (0.18, 0.86, 0.92), rough=0.12, emis=(0.95, 5.2, 6.2), weather_mpc=weather_mpc, day_floor=0.06),
        "MidtownAmberGlow": _ensure_solid_mat(output, "M_Corridor_MidtownAmber", (1.0, 0.74, 0.32), rough=0.12, emis=(5.8, 3.6, 1.15), weather_mpc=weather_mpc, day_floor=0.05),
        "BloomCrimson":     _ensure_solid_mat(output, "M_Corridor_BloomCrimson", (0.72, 0.09, 0.16), rough=0.45, emis=(0.14, 0.02, 0.03)),
        "BloomGold":        _ensure_solid_mat(output, "M_Corridor_BloomGold", (0.88, 0.66, 0.10), rough=0.45, emis=(0.18, 0.12, 0.02)),
        "BloomLavender":    _ensure_solid_mat(output, "M_Corridor_BloomLavender", (0.46, 0.26, 0.68), rough=0.45, emis=(0.12, 0.06, 0.18)),
        "CastIron":         _ensure_solid_mat(output, "M_Corridor_CastIron", (0.035, 0.038, 0.042), rough=0.34, metal=0.72),
        "BrushedSteel":     _ensure_solid_mat(output, "M_Corridor_BrushedSteel", (0.28, 0.30, 0.33), rough=0.28, metal=0.82),
        "ChampagneBrass":   _ensure_solid_mat(output, "M_Corridor_ChampagneBrass", (0.76, 0.62, 0.36), rough=0.22, metal=0.88),
        "ArtDecoBronze":    _ensure_solid_mat(output, "M_Corridor_ArtDecoBronze", (0.24, 0.17, 0.10), rough=0.28, metal=0.84),
        "GraniteDark":      _ensure_solid_mat(output, "M_Corridor_GraniteDark", (0.055, 0.058, 0.064), rough=0.14, metal=0.18),
        "CedarTimber":      material_fn("Dock"),
        "ChinatownEmerald": _ensure_solid_mat(output, "M_Corridor_Emerald", (0.025, 0.22, 0.14), rough=0.32, metal=0.25),
        "CanopyWine":       _ensure_solid_mat(output, "M_Corridor_CanopyWine", (0.24, 0.032, 0.038), rough=0.48, metal=0.0, two_sided=True),
        "CanopyDarkSteel":  _ensure_solid_mat(output, "M_Corridor_CanopyDark", (0.04, 0.042, 0.055), rough=0.32, metal=0.65, two_sided=True),
        "CanopyGlass":      _ensure_solid_mat(output, "M_Corridor_CanopyGlass", (0.08, 0.14, 0.18), rough=0.10, metal=0.35, two_sided=True),
        "CanopyTeal":       _ensure_solid_mat(output, "M_Corridor_CanopyTeal", (0.03, 0.18, 0.18), rough=0.45, metal=0.0, two_sided=True),
        "CanopyCrimson":    _ensure_solid_mat(output, "M_Corridor_CanopyCrimson", (0.46, 0.04, 0.045), rough=0.38, metal=0.10, two_sided=True),
        "CanopyChampagne":  _ensure_solid_mat(output, "M_Corridor_CanopyChampagne", (0.14, 0.12, 0.09), rough=0.26, metal=0.55, two_sided=True),
        "CanopyCedar":      _ensure_solid_mat(output, "M_Corridor_CanopyCedar", (0.22, 0.11, 0.05), rough=0.44, metal=0.0, two_sided=True),
        "WarmGlow":         _ensure_solid_mat(output, "M_Corridor_WarmGlow", (1.0, 0.80, 0.45), rough=0.12, emis=(6.5, 3.8, 1.35), weather_mpc=weather_mpc, day_floor=0.05),
        "ChampagneGlow":    _ensure_solid_mat(output, "M_Corridor_ChampagneGlow", (1.0, 0.88, 0.62), rough=0.12, emis=(5.6, 4.3, 2.2), weather_mpc=weather_mpc, day_floor=0.05),
        "CoastalAmber":     _ensure_solid_mat(output, "M_Corridor_CoastalAmber", (1.0, 0.76, 0.42), rough=0.12, emis=(5.8, 3.6, 1.4), weather_mpc=weather_mpc, day_floor=0.05),
        "NeonMagenta":      _ensure_solid_mat(output, "M_Corridor_NeonMagenta", (1.0, 0.25, 0.72), rough=0.12, emis=(7.5, 1.1, 4.8), weather_mpc=weather_mpc, day_floor=0.12),
        "NeonCyan":         _ensure_solid_mat(output, "M_Corridor_NeonCyan", (0.20, 0.88, 1.0), rough=0.12, emis=(0.9, 5.8, 7.8), weather_mpc=weather_mpc, day_floor=0.12),
        "RetailWhite":      _ensure_solid_mat(output, "M_Corridor_RetailWhite", (0.98, 0.96, 0.92), rough=0.12, emis=(4.2, 4.0, 3.6), weather_mpc=weather_mpc, day_floor=0.04),
        "LanternRed":       _ensure_solid_mat(output, "M_Corridor_LanternRed", (1.0, 0.22, 0.12), rough=0.15, emis=(7.2, 1.4, 0.45), weather_mpc=weather_mpc, day_floor=0.10),
        "RainbowR":         _ensure_solid_mat(output, "M_Corridor_RainbowR", (0.85, 0.10, 0.12), rough=0.22, emis=(0.30, 0.03, 0.03)),
        "RainbowO":         _ensure_solid_mat(output, "M_Corridor_RainbowO", (0.92, 0.42, 0.06), rough=0.22, emis=(0.32, 0.14, 0.02)),
        "RainbowY":         _ensure_solid_mat(output, "M_Corridor_RainbowY", (0.95, 0.80, 0.08), rough=0.22, emis=(0.32, 0.26, 0.02)),
        "RainbowG":         _ensure_solid_mat(output, "M_Corridor_RainbowG", (0.08, 0.62, 0.22), rough=0.22, emis=(0.02, 0.22, 0.06)),
        "RainbowB":         _ensure_solid_mat(output, "M_Corridor_RainbowB", (0.10, 0.34, 0.88), rough=0.22, emis=(0.03, 0.10, 0.30)),
        "RainbowP":         _ensure_solid_mat(output, "M_Corridor_RainbowP", (0.52, 0.14, 0.72), rough=0.22, emis=(0.18, 0.04, 0.26)),
        "MarketUmbrella":   _ensure_solid_mat(output, "M_Corridor_Umbrella", (0.86, 0.56, 0.10), rough=0.46, two_sided=True),
        "MarketTimber":     material_fn("Dock"),
    }

    actors_spawned = 0
    tris_total = 0
    for key, d in payload.get("meshes", {}).items():
        if not d.get("t"):
            continue
        role = key.split("_")[0]
        mat = role_mats.get(role) or material_fn("Stone")
        sm = build_mesh_asset(f"{output}/SM_{tag}_{key}", f"{tag}_{key}", d, False)
        a = spawn(u.StaticMeshActor, f"{tag}_{key}")
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_material(0, mat)
        c.set_collision_profile_name("NoCollision")
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("affect_distance_field_lighting", False)
        c.set_editor_property("ld_max_draw_distance", float(draw_dist))
        actors_spawned += 1
        tris_total += len(d["t"])

    u.log(f"{tag} installed: {actors_spawned} chunk actors, {tris_total} tris from {json_filename}")
    return {"actors": actors_spawned, "tris": tris_total, "lights": payload.get("lights", [])}
