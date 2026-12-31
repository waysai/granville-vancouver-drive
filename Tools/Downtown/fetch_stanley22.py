"""Fetch 1 m HRDEM LiDAR (dtm_stanley.tif) and OpenStreetMap Stanley Park Drive road centerlines.

Run from project root:
    uv run --no-project --with rasterio --with requests python Tools/Downtown/fetch_stanley22.py
"""

from __future__ import annotations

import json
from pathlib import Path
import requests
import rasterio as rio
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds

HERE = Path(__file__).resolve().parent
SRC = HERE / "Source"


def fetch_lidar():
    out_tif = SRC / "dtm_stanley.tif"
    if out_tif.exists() and out_tif.stat().st_size > 100_000:
        print(f"dtm_stanley.tif already exists ({out_tif.stat().st_size / 1e6:.2f} MB)")
        return
    d = json.loads((SRC / "hrdem.json").read_text(encoding="utf8"))
    url = d["features"][1]["assets"]["dtm"]["href"]
    print("Fetching 1 m HRDEM Stanley Park LiDAR:", url)
    with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MULTIRANGE="SERIAL"):
        with rio.open(url) as src:
            w = from_bounds(
                *transform_bounds("EPSG:4326", src.crs, -123.163, 49.268, -123.118, 49.316),
                src.transform,
            ).round_offsets().round_lengths()
            data = src.read(1, window=w, masked=True)
            print("DTM_STANLEY window:", w, "valid:", int(data.count()), "min/max:", float(data.min()), float(data.max()))
            with rio.open(
                out_tif,
                "w",
                driver="GTiff",
                height=data.shape[0],
                width=data.shape[1],
                count=1,
                dtype="float32",
                crs=src.crs,
                transform=src.window_transform(w),
                nodata=-32767,
                compress="deflate",
            ) as dst:
                dst.write(data.filled(-32767), 1)
    print(f"Saved {out_tif} ({out_tif.stat().st_size / 1e6:.2f} MB)")


def fetch_osm():
    out_osm = SRC / "stanley_osm.json"
    if out_osm.exists() and out_osm.stat().st_size > 50_000:
        print(f"stanley_osm.json already exists ({out_osm.stat().st_size / 1e3:.1f} KB)")
        return
    query = (
        '[out:json][timeout:30];'
        '('
        'way["highway"~"^(primary|secondary|tertiary|unclassified|residential|trunk|trunk_link|primary_link|secondary_link)$"]'
        '(49.286,-123.163,49.316,-123.118);'
        ');'
        'out body;>;out skel qt;'
    )
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://lz4.overpass-api.de/api/interpreter",
    ]
    for ep in endpoints:
        try:
            print("Querying Overpass:", ep)
            r = requests.post(ep, data={"data": query}, timeout=35, headers={"User-Agent": "GranvilleVancouverDrive/1.0"})
            if r.status_code == 200 and len(r.content) > 10_000:
                out_osm.write_bytes(r.content)
                j = r.json()
                ways = [e for e in j.get("elements", []) if e.get("type") == "way"]
                names = sorted(set(w.get("tags", {}).get("name", "") for w in ways))
                print(f"Saved {out_osm} ({len(r.content) / 1e3:.1f} KB), {len(ways)} ways, names={names[:20]}")
                return
            print("HTTP", r.status_code, len(r.content))
        except Exception as exc:
            print("Endpoint failed:", ep, exc)
    raise RuntimeError("All Overpass endpoints failed")


if __name__ == "__main__":
    fetch_lidar()
    fetch_osm()
