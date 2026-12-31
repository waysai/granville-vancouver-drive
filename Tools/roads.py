"""Granville greybox. Geometry uses east/south metres until editor placement."""
from pathlib import Path
import json
import math
from typing import NamedTuple

ROWS = "ROBSON SMITHE NELSON HELMCKEN DAVIE DRAKE".split()
COLS = "HOWE GRANVILLE SEYMOUR".split()
MAP = "/Game/Maps/GranvilleBlockout"
TAG = "GranvilleGeneratedV2"


class Box(NamedTuple):
    label: str
    center: complex
    yaw: float
    size: tuple
    bottom: float


def load_grid():
    data = json.loads(Path(__file__).with_name("grid.json").read_text())
    return {k: complex(*v) for k, v in data["east_south_m"].items()}, data["edges"]


def unit(v):
    return v / abs(v)


def angle(v):
    return math.degrees(math.atan2(v.imag, v.real))


def layout(p):
    # Local X runs along Robson toward Seymour, local Y down Granville.
    axis = unit(p["ROBSON SEYMOUR"] - p["ROBSON HOWE"])
    local = [v / axis for v in p.values()]
    xs, ys = [v.real for v in local], [v.imag for v in local]
    center = complex(min(xs)+max(xs), min(ys)+max(ys))*axis/2
    yield Box("Road deck", center, angle(axis),
              (max(xs)-min(xs)+24, max(ys)-min(ys)+24, .5), -.5)
    for i, (top, bottom) in enumerate(zip(ROWS, ROWS[1:])):
        for j, (left, right) in enumerate(zip(COLS, COLS[1:])):
            a, b, c, d = [p[r+" "+s] for r in (top, bottom) for s in (left, right)]
            axis = unit(b-a+d-c)
            center = (a+b+c+d)/4
            # Inscribe in the narrowest measured span with 9m road half-width.
            corners = [(v-center)/axis for v in (a,b,c,d)]
            w = 2*min(abs(v.real) for v in corners)-18
            h = 2*min(abs(v.imag) for v in corners)-18
            name = top+" "+left
            yield Box("Sidewalk "+name, center, angle(axis), (w,h,.15), 0)
            # Two frontages, three volumes per side, 6m central alley.
            width, depth = (w-14)/2, (h-8)/3
            for side in (-1,1):
                for k in range(3):
                    offset = complex(side*(3+width/2), (k-1)*depth)
                    height = 4*(2+(i*3+j*2+side+k*2)%6)
                    yield Box(f"Building {name} {side} {k}", center+axis*offset,
                              angle(axis), (width,depth-.4,height), .15)


def start(p):
    origin = p["ROBSON GRANVILLE"]
    forward = unit(p["SMITHE GRANVILLE"]-origin)
    return origin+forward*(18+3j), angle(forward)


def build():
    import unreal as ue
    levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    if ue.EditorAssetLibrary.does_asset_exist(MAP):
        raise RuntimeError(f"Refusing to overwrite {MAP}. Move it in the editor before rebuilding.")
    cube = ue.load_asset("/Engine/BasicShapes/Cube.Cube")
    if not cube or not levels.new_level(MAP):
        raise RuntimeError("Cannot load engine cube or create level")
    p, edges = load_grid()

    def spawn(kind, label, xy, z, yaw=0, pitch=0):
        pos = ue.Vector(xy.real*100, xy.imag*100, z*100)
        rot = ue.Rotator(pitch=pitch, yaw=yaw)
        actor = actors.spawn_actor_from_object(kind, pos, rot) if kind == cube else actors.spawn_actor_from_class(kind, pos, rot)
        if not actor:
            raise RuntimeError("Spawn failed for "+label)
        actor.set_actor_label(label)
        actor.set_folder_path("Granville/Generated/"+label.split()[0])
        actor.set_editor_property("tags", [ue.Name(TAG)])
        return actor

    for box in layout(p):
        actor = spawn(cube, box.label, box.center, box.bottom+box.size[2]/2, box.yaw)
        actor.set_actor_scale3d(ue.Vector(*box.size))
        actor.static_mesh_component.set_collision_profile_name("BlockAll")
    xy, yaw = start(p)
    spawn(ue.PlayerStart, "Start Granville", xy, 1.2, yaw)
    sun = spawn(ue.DirectionalLight, "Light Sun", 0j, 60, 35, -52)
    sun.light_component.set_mobility(ue.ComponentMobility.MOVABLE)
    spawn(ue.SkyAtmosphere, "Sky Atmosphere", 0j, 0)
    sky = spawn(ue.SkyLight, "Light Sky", 0j, 40)
    sky.light_component.set_mobility(ue.ComponentMobility.MOVABLE)
    ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(ue.Vector(4000,-4000,5000), ue.Rotator(yaw=yaw,pitch=-35))
    if not levels.save_current_level():
        raise RuntimeError("Map save failed")
    ue.log("GRANVILLE_MAP_SAVED "+MAP)


if __name__ == "__main__":
    build()
