"""Download 4 additional verified CC0 1.0 2K Poly Haven PBR texture sets into Tools/FirstDrive/Textures/.

Merges `stone`, `metal`, `bark`, and `plaster` into Tools/FirstDrive/Textures/manifest.json
without overwriting the existing 4 sets (`asphalt`, `brick`, `concrete`, `timber`).

Run with:
    uv run --no-project python Tools/FirstDrive/fetch_pbr.py
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

API_ASSETS_URL = "https://api.polyhaven.com/assets?t=textures"
API_FILES_URL = "https://api.polyhaven.com/files/{asset_id}"
USER_AGENT = "GranvilleYaletown/1.0 (https://polyhaven.com CC0 fetcher)"

# 4 verified CC0 1.0 Poly Haven 2K architectural / urban texture sets
NEW_SETS: dict[str, str] = {
    "stone": "concrete_wall_004",   # Architectural concrete/limestone for downtown towers (M_Stone, M_Sand, M_Cornice)
    "metal": "metal_plate",         # Dark brushed/weathered steel for canopies, poles, mullions (M_Awning, M_Pole, M_Mullion)
    "bark": "bark_brown_01",        # Grooved Pacific Northwest street tree bark (M_TreeTrunk)
    "plaster": "white_stucco_02",   # Exterior architectural plaster/stucco trim (M_Plaster)
}

# Map local manifest kind -> Poly Haven /files/ key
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
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    tmp.write_bytes(data)

    if expected_md5:
        actual = md5_file(tmp)
        if actual.lower() != expected_md5.lower():
            tmp.unlink(missing_ok=True)
            raise RuntimeError(
                f"MD5 mismatch for {dest.name}: expected {expected_md5}, got {actual}"
            )

    tmp.replace(dest)
    return dest.stat().st_size


def pick_2k_entry(files_meta: dict, candidate_keys: tuple[str, ...]) -> tuple[str, str, str | None, str]:
    for map_key in candidate_keys:
        map_obj = files_meta.get(map_key)
        if not isinstance(map_obj, dict):
            continue
        res_obj = map_obj.get("2k")
        if not isinstance(res_obj, dict):
            continue
        for fmt in ("jpg", "png"):
            entry = res_obj.get(fmt)
            if isinstance(entry, dict) and entry.get("url"):
                return map_key, entry["url"], entry.get("md5"), fmt
    raise RuntimeError(f"No 2k jpg/png map found for keys {candidate_keys}")


def main() -> None:
    tex_dir = Path(__file__).resolve().parent / "Textures"
    tex_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = tex_dir / "manifest.json"

    if manifest_path.exists():
        manifest: dict = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = {}

    print(f"Querying {API_ASSETS_URL} ...")
    catalog = fetch_json(API_ASSETS_URL)
    print(f"Catalog verified: {len(catalog)} CC0 1.0 Poly Haven textures available.")

    for role, asset_id in NEW_SETS.items():
        if asset_id not in catalog:
            raise RuntimeError(f"Asset '{asset_id}' for role '{role}' not found in Poly Haven catalog.")
        meta = catalog[asset_id]
        print(f"\n[{role}] {asset_id} — {meta.get('name', asset_id)} (CC0 1.0)")

        files_meta = fetch_json(API_FILES_URL.format(asset_id=asset_id))
        role_files: dict[str, str] = {}
        for kind, cand_keys in MAP_KEYS.items():
            map_key, url, expected_md5, fmt = pick_2k_entry(files_meta, cand_keys)
            fname = f"{role}_{kind}.{fmt}"
            dest = tex_dir / fname
            size = download_verified(url, dest, expected_md5)
            role_files[kind] = fname
            print(f"  {kind:7s} ({map_key:6s}, 2k {fmt}) -> {fname} ({size:,} bytes)")

        manifest[role] = {
            "asset_id": asset_id,
            "url": f"https://polyhaven.com/a/{asset_id}",
            "license": "CC0 1.0",
            "files": role_files,
        }

    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nUpdated {manifest_path} — total roles: {len(manifest)} ({', '.join(manifest.keys())})")


if __name__ == "__main__":
    main()
