"""Drive34 Phase 1: Generate Gastown & Granville Entertainment Hero Corridors via corridor_kit.py.

Run from project root:
    uv run --no-project --with scipy --with numpy --with pillow python Tools/Downtown/corridors34.py
"""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import corridor_kit as ck


def main() -> None:
    res = ck.generate_corridors(
        archetype_keys=["gastown", "granville"],
        out_json=HERE / "corridors34.json",
        interior_atlas_png=HERE / "T_CorridorInterior.png",
        sign_atlas_png=HERE / "T_CorridorSigns.png",
        seed=3401,
    )
    print(
        f"CORRIDORS34_OK walls={res['wall_counts']} chunks={res['total_chunks']} "
        f"tris={res['total_tris']} lights={len(res['lights'])} trim_walls={len(res['trim_walls'])}"
    )


if __name__ == "__main__":
    main()
