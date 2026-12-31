"""Phase 3 (Drive30): Gleaming Snow-Capped North Shore Mountain Peaks (Cypress, The Lions, Grouse, Crown, Seymour)
riding cleanly atop the skyline15.py North Shore mountain ridge for daytime sun-glint and sunset alpenglow!

Run from project root:
    uv run --no-project python Tools/Downtown/snowcaps30.py
"""
from __future__ import annotations
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from skyline15 import SimpleMesh


def main():
    s15 = json.loads((HERE / "skyline15.json").read_text(encoding="utf8"))
    m_snow = SimpleMesh()
    # Extract upper alpine snowline triangles (Z > 640 m -> 64,000 cm) from NorthShore_Near & NorthShore_Far, offset +35 m south toward camera!
    for key in ("NorthShore_Near", "NorthShore_Far"):
        d = s15["meshes"].get(key)
        if not d:
            continue
        vs = d["v"]
        for i0, i1, i2 in d["t"]:
            p0, p1, p2 = vs[i0], vs[i1], vs[i2]
            if max(p0[2], p1[2], p2[2]) < 56000.0:
                continue
            # Build alpine snowcap cap covering top ~34% of high peaks
            def lift(p):
                z_m = p[2] / 100.0
                return (p[0] / 100.0, p[1] / 100.0 + 38.0, max(540.0, z_m) + 12.0)
            a, b, c = lift(p0), lift(p1), lift(p2)
            m_snow.add_tri(a, b, c, want_normal=(0.0, 1.0, 0.25))

    out = HERE / "snowcaps30.json"
    out.write_text(json.dumps({"meshes": {"NorthShore_Snow": m_snow.to_dict()}, "tris": len(m_snow.t)}), encoding="utf8")
    print(f"Wrote {out} ({len(m_snow.t)} snowcap tris)")


if __name__ == "__main__":
    main()
