"""Drive48 map: Generated43 plus daylight-ready materials and useful shadows. Never edits older folders.
Run: Tools/FirstDrive/Editor.ps1 -Script ../Gfx/layer44.py   (deletes and rebuilds Generated44 only when REBUILD is set)

1. Dry colour. Road, concrete, brick and stone keep today's exact colour when Wetness = 1 and lighten to realistic values when dry.
2. Glow follows daylight. Every glowing city material gets the NightFactor parameter that the game already drives.
3. Shadows. The flat city-wide ground meshes stop casting (they cost 3.8 ms per frame); buildings start casting.
"""
import json, os
from pathlib import Path
import unreal as u

SRC, OUT = '/Game/Yaletown/Generated43', '/Game/Yaletown/Generated44'
root = Path(u.Paths.project_dir()).resolve()
lib, M = u.EditorAssetLibrary, u.MaterialEditingLibrary
P = u.MaterialProperty
if lib.does_asset_exist(OUT + '/FirstDrive'):
    if not os.environ.get('GFX_REBUILD'): raise RuntimeError('Generated44 exists. Set GFX_REBUILD=1 to rebuild it.')
    lib.delete_directory(OUT)
means = json.loads((root / 'Tools/Gfx/texture_means.json').read_text())

# name: (dry reflectance, how much colour to remove)
DRY = {'M_Road': (.085, .75), 'M_Pavement': (.21, .5), 'M_Dock': (.15, .25), 'M_PlazaBrick': (.17, .1), 'M_GastownBrickRoad': (.13, .15), 'M_Stone': (.26, .45),
       'M_Brick': (.16, 0), 'M_Cornice': (.20, .1), 'M_Plaster': (.36, .2), 'M_Sand': (.32, .1), 'M_EnglishBaySand': (.32, .1), 'M_BridgeConcrete': (.27, .5),
       'M_LandmarkConcrete': (.27, .4), 'M_CivicLimestone': (.36, .3), 'M_CivicSandstone': (.28, .15), 'M_BalconySlab': (.30, .4), 'M_TreeTrunk': (.10, .2),
       'M_PNW_TreeTrunk': (.10, .2), 'M_StanleyGround': (.07, .1), 'M_InukshukStone': (.22, .3)}
KEEP_GLOW = ('Signal', 'Aviation', 'RainStreak', 'HeadlightCone', 'SteamPlume', 'HarborMist', 'Bus_', 'Sedan_', 'SkyTrain', 'BayWater', 'Freighter')
FLOOR = {'M_Rooms_Parallax': .10, 'M_Dining_Parallax': .15, 'M_Shop_PBR': .25, 'M_MistHalo12': 0.0}

world = u.EditorLoadingAndSavingUtils.load_map(SRC + '/FirstDrive')
assert u.EditorLoadingAndSavingUtils.save_map(world, OUT + '/FirstDrive')
world = u.EditorLoadingAndSavingUtils.load_map(OUT + '/FirstDrive')
log = {'dry': {}, 'glow': [], 'skipped': []}


def new(m, cls, **props):
    n = M.create_material_expression(m, cls, 600, 900)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n


def wire(a, out, b, pin): assert M.connect_material_expressions(a, out, b, pin), (a, b, pin)


def param(m, name):
    return new(m, u.MaterialExpressionScalarParameter, parameter_name=name, default_value=1.0)


def lerp(m, a, b, alpha, aout='', bout=''):
    n = new(m, u.MaterialExpressionLinearInterpolate); wire(a, aout, n, 'A'); wire(b, bout, n, 'B'); wire(alpha, '', n, 'Alpha'); return n


def rework(path):
    """Return a Generated44 replacement for this material, or None when it needs no change."""
    name = path.split('/')[-1]; src = u.load_asset(path)
    if not isinstance(src, u.Material) or '/Yaletown/' not in path or '/Vehicle/' in path or '/CustomProps/' in path: return None
    scalars = [str(s) for s in M.get_scalar_parameter_names(src)]
    glow = M.get_material_property_input_node(src, P.MP_EMISSIVE_COLOR) and 'NightFactor' not in scalars and not any(k in name for k in KEEP_GLOW)
    if name not in DRY and not glow: return None
    dst = f'{OUT}/{name}'
    m = u.load_asset(dst) if lib.does_asset_exist(dst) else lib.duplicate_asset(path, dst)
    if name in DRY:
        base = M.get_material_property_input_node(m, P.MP_BASE_COLOR); pin = M.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
        tex = tint = None
        for n in (M.get_inputs_for_material_expression(m, base) if base else []):
            if isinstance(n, u.MaterialExpressionTextureSample): tex = n
            if isinstance(n, u.MaterialExpressionConstant3Vector): tint = n
        if tex and tint:
            role = tex.get_editor_property('texture').get_name()[2:].rsplit('_', 1)[0]; mean = means[role]; c = tint.get_editor_property('constant')
            target, desat = DRY[name]
            # Tinted texture, partly greyed, scaled so its average lands on the dry reflectance.
            avg = [mean[i] * (c.r, c.g, c.b)[i] for i in range(3)]; lum = .3 * avg[0] + .59 * avg[1] + .11 * avg[2]
            grey = new(m, u.MaterialExpressionDesaturation); wire(base, pin, grey, ''); wire(new(m, u.MaterialExpressionConstant, r=desat), '', grey, 'Fraction')
            gain = new(m, u.MaterialExpressionMultiply); wire(grey, '', gain, 'A'); wire(new(m, u.MaterialExpressionConstant, r=target / lum), '', gain, 'B')
            sat = new(m, u.MaterialExpressionSaturate); wire(gain, '', sat, '')
            assert M.connect_material_property(lerp(m, sat, base, param(m, 'Wetness'), '', pin), '', P.MP_BASE_COLOR)
            log['dry'][name] = [round(lum, 4), target]
        else: log['skipped'].append([name, type(base).__name__ if base else None])
    if glow:
        e = M.get_material_property_input_node(m, P.MP_EMISSIVE_COLOR); pin = M.get_material_property_input_node_output_name(m, P.MP_EMISSIVE_COLOR)
        k = lerp(m, new(m, u.MaterialExpressionConstant, r=FLOOR.get(name, .12)), new(m, u.MaterialExpressionConstant, r=1.0), param(m, 'NightFactor'))
        mul = new(m, u.MaterialExpressionMultiply); wire(e, pin, mul, 'A'); wire(k, '', mul, 'B')
        assert M.connect_material_property(mul, '', P.MP_EMISSIVE_COLOR); log['glow'].append(name)
    assert lib.save_loaded_asset(m, False)
    return m


NO_CAST = {'Road', 'Pavement', 'Sand', 'PlazaBrick', 'SignStreet', 'Hydrant'}
CAST = {'City_Stone', 'City_Slate'}
cache = {}
for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
    label = a.get_actor_label()
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if not c.get_editor_property('static_mesh'): continue
        for i in range(c.get_num_materials()):
            old = c.get_material(i)
            if not old: continue
            p = old.get_path_name().split('.')[0]
            if p not in cache: cache[p] = rework(p)
            if cache[p]: c.set_material(i, cache[p])
        if label in NO_CAST: c.set_editor_property('cast_shadow', False)
        if label in CAST: c.set_editor_property('cast_shadow', True); log.setdefault('cast', []).append(label)
assert u.EditorLoadingAndSavingUtils.save_map(world, OUT + '/FirstDrive')
(root / 'Saved/Gfx/layer44.json').write_text(json.dumps(log, indent=1))
u.log('FIRSTDRIVE_OK layer44')
