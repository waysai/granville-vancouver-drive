"""Rebuild Generated43/M_Road and Generated43/M_GastownBrickRoad with ScalarParameter Wetness/RainRipples
for live WeatherMIDs dry Morning vs. wet Rainy Night transitions."""
import sys
from pathlib import Path
import unreal as u

script_dir = Path(__file__).resolve().parent
if str(script_dir) not in sys.path:
    sys.path.insert(0, str(script_dir))

import pbr_shaders

lib = u.EditorAssetLibrary
output = '/Game/Yaletown/Generated43'
mpc = pbr_shaders.ensure_weather_mpc()

asphalt_tex = {
    'diffuse': u.load_asset('/Game/Yaletown/Textures4K/T_asphalt_diffuse'),
    'normal':  u.load_asset('/Game/Yaletown/Textures4K/T_asphalt_normal'),
    'rough':   u.load_asset('/Game/Yaletown/Textures4K/T_asphalt_rough'),
}
brick_tex = {
    'diffuse': u.load_asset('/Game/Yaletown/Textures4K/T_brick_diffuse'),
    'normal':  u.load_asset('/Game/Yaletown/Textures4K/T_brick_normal'),
    'rough':   u.load_asset('/Game/Yaletown/Textures4K/T_brick_rough'),
}
assert all(asphalt_tex.values()), f'Missing asphalt tex: {asphalt_tex}'
assert all(brick_tex.values()), f'Missing brick tex: {brick_tex}'

pbr_shaders.build_wet_road_material(
    'M_Road', output, asphalt_tex,
    tint_rgb=(0.24, 0.25, 0.28), rough_mul=0.52,
    puddle_scale=0.0016, puddle_rough=0.03, ripple_strength=0.14,
    specular=0.78, used_with_ism=False, used_with_nanite=False,
    overwrite=True, weather_mpc=mpc,
)
pbr_shaders.build_pbr_material(
    'M_GastownBrickRoad', output, brick_tex,
    tint_rgb=(0.46, 0.24, 0.19), rough_mul=0.38,
    metallic=0.0, specular=0.78, puddle_cfg=(0.0028, 0.05),
    uv_scale=1.25, used_with_ism=False, used_with_nanite=False,
    overwrite=True, weather_mpc=mpc,
)
u.log('FIRSTDRIVE_OK patch_road_wetness43')
