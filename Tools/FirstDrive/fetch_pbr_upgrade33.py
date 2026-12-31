"""Textures Upgrade (Drive33): Download 8 new verified CC0 1.0 2K Poly Haven PBR texture sets
AND upgrade the 3 hero close-up urban sets (asphalt, brick, concrete) to crisp 4K!

Run from project root:
    uv run --no-project python Tools/FirstDrive/fetch_pbr_upgrade33.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import urllib.request

API_ASSETS_URL = "https://api.polyhaven.com/assets?t=textures"
API_FILES_URL = "https://api.polyhaven.com/files/{asset_id}"
USER_AGENT = "GranvilleYaletown/1.0 (https://polyhaven.com CC0 fetcher)"

# 3 hero surfaces upgraded to 4K + 8 brand-new 2K CC0 architectural/coastal sets
UPGRADE_SETS: list[tuple[str, str, str]] = [
    ("asphalt",         "asphalt_03",             "4k"),
    ("brick",           "red_brick_03",           "4k"),
    ("concrete",        "concrete_pavement",      "4k"),
    ("forest_floor",    "forest_floor",           "2k"),
    ("rock_cliff",      "cliff_side",             "2k"),
    ("corrugated",      "corrugated_iron_02",     "2k"),
    ("ashlar_stone",    "large_sandstone_blocks", "2k"),
    ("beach_sand",      "coast_sand_01",          "2k"),
    ("snow",            "snow_02",                "2k"),
    ("bridge_concrete", "concrete_wall_008",      "2k"),
    ("painted_steel",   "painted_metal_shutter",  "2k"),
]

MAP_KEYS: dict[str, tuple[str, ...]] = {
    "diffuse": ("Diffuse",),
    "normal": ("nor_dx", "Normal"),
    "rough": ("Rough",),
}


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def download_verified(url: str, dest: Path, expected_md5: str | None) -> int:
    if dest.exists() and dest.stat().st_size > 0:
        if not expected_md5 or md5_file(dest).lower() == expected_md5.lower():
            return dest.stat().st_size
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = resp.read()
    tmp.write_bytes(data)
    if expected_md5:
        actual = md5_file(tmp)
        if actual.lower() != expected_md5.lower():
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"MD5 mismatch for {dest.name}: expected {expected_md5}, got {actual}")
    tmp.replace(dest)
    return dest.stat().st_size


def pick_entry(files_meta: dict, candidate_keys: tuple[str, ...], res: str) -> tuple[str, str, str | None, str, str]:
    for r in (res, "2k", "1k"):
        for map_key in candidate_keys:
            map_obj = files_meta.get(map_key)
            if not isinstance(map_obj, dict):
                continue
            res_obj = map_obj.get(r)
            if not isinstance(res_obj, dict):
                continue
            for fmt in ("jpg", "png"):
                entry = res_obj.get(fmt)
                if isinstance(entry, dict) and entry.get("url"):
                    return map_key, entry["url"], entry.get("md5"), fmt, r
    raise RuntimeError(f"No {res}/2k jpg/png map found for keys {candidate_keys}")


def main() -> None:
    tex_dir = Path(__file__).resolve().parent / "Textures"
    tex_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = tex_dir / "manifest.json"
    manifest: dict = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}

    catalog = fetch_json(API_ASSETS_URL)
    print(f"Poly Haven CC0 catalog loaded ({len(catalog)} textures)")

    for role, asset_id, want_res in UPGRADE_SETS:
        assert asset_id in catalog, f"Missing Poly Haven asset: {asset_id}"
        files_meta = fetch_json(API_FILES_URL.format(asset_id=asset_id))
        role_files: dict[str, str] = {}
        got_res = want_res
        for kind, cand_keys in MAP_KEYS.items():
            map_key, url, expected_md5, fmt, actual_res = pick_entry(files_meta, cand_keys, want_res)
            got_res = actual_res
            fname = f"{role}_{kind}_{actual_res}.{fmt}" if actual_res == "4k" else f"{role}_{kind}.{fmt}"
            dest = tex_dir / fname
            size = download_verified(url, dest, expected_md5)
            role_files[kind] = fname
            print(f"  [{role:15s}] {kind:7s} ({actual_res} {fmt}) -> {fname} ({size/1e6:.2f} MB)")

        manifest[role] = {
            "asset_id": asset_id,
            "resolution": got_res,
            "url": f"https://polyhaven.com/a/{asset_id}",
            "license": "CC0 1.0",
            "files": role_files,
        }

    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {manifest_path}: {len(manifest)} total CC0 PBR texture sets!")


if __name__ == "__main__":
    main()
