"""Single writer for Content/Yaletown/Data/corridor_lights.json (storefront bounce lights).

Always merges every corridor round found on disk. Older round scripts used to overwrite the shared
file with their own subset, which cut the live game from 5,998 lights to 941 in Drive43.
Run directly to rebuild the file: uv run --no-project python Tools/Downtown/corridor_lights.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "Content/Yaletown/Data/corridor_lights.json"
ROUNDS = ("corridors34.json", "corridors35.json", "corridors37.json", "corridors38.json", "corridors39.json")


def write_corridor_lights() -> int:
    lights = []
    for name in ROUNDS:
        path = HERE / name
        if path.exists():
            lights.extend(json.loads(path.read_text(encoding="utf8")).get("lights", []))
    OUT.write_text(json.dumps({"lights": lights}, separators=(",", ":")), encoding="utf8")
    return len(lights)


if __name__ == "__main__":
    print("CORRIDOR_LIGHTS", write_corridor_lights())
