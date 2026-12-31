# Downtown free drive | Drive08

[District overview](Downtown.svg) · [Driving controls](../../FIRST_DRIVE.md)

Drive08 keeps the original Yaletown core and opens its perimeter. The City network contributes 880 connected source segments covering 78.16 km including the core. The HUD and reset use 44 existing lanes plus 838 outer street polylines. F7 cycles through central Robson, Water Street, Pacific Boulevard, western Robson and Davie at Mainland. Turn off F8 cruise first. Cruise paths still cover Yaletown only.

## What the map represents

- Local coordinates are metres east and south of Mainland at Davie, with the original 8.21546 m terrain datum. Unreal uses centimetres. The mesh retains the inner two-metre triangles, joins them to a seven-metre outer grid and blends smoothed LiDAR elevations at the seam. The closest boundary edge midpoint was 38 m from a street sample. This check cannot detect obstacles on top of the mesh.
- Outer roads share a continuous asphalt surface with approximate ten-metre edge markings. Street directions, turn restrictions, curbs, grade separations and cul-de-sacs are provisional. No bridge crossings, Stanley Park network, complete shoreline or outer traffic routing. Stay on marked streets. R resets near a centreline.
- The 1,985 outer shells use older footprints and approximate heights from surface samples, with a nine-metre fallback. The downtown mesh replaces the earlier decorative skyline and distant stadium backdrop. Landmark detail, including BC Place, needs rebuilding at surveyed coordinates. The core restaurant fronts remain.
- Brightness, contrast, bloom, moonlight, sky fill and haze are adjusted in the generated map. The outer light positions are estimates. A pool of eight nearby shadowless lights keeps the real-time cost bounded.

## Inputs and credits

Contains information licensed under the [Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/). Source/streets.json is the [City street export](https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/public-streets/exports/json). Source/footprints.json is the [2015 footprint export](https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/building-footprints-2015/exports/json?where=local_area%20in%20%28%27Downtown%27%2C%27West%20End%27%29) for Downtown and West End.

Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). Natural Resources Canada [HRDEM Lower Mainland 2016](https://datacube.services.geo.ca/api/collections/hrdem-lidar/items/BC-Lower_Mainland_2016-1m), terrain and surface, retained in the local Source folder. The core includes © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Provide the combined network under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) on distribution. See [core credits](../FirstDrive/ASSETS_CREDITS.md).

## Rebuild from the project root

Keep Tools/FirstDrive/district.json and Content/Yaletown/Data/traffic.json as the original core inputs. Source/ contains the downloaded data. clip.py can refresh the two cropped rasters from the saved metadata.

~~~powershell
uv run --no-project --with rasterio --with "shapely>=2.1" --with scipy --with pyproj python Tools/Downtown/build.py
uv run --no-project python Tools/Downtown/preview.py
~~~

The builder writes district.json, shells.json, routes.json and Content/Yaletown/Data/downtown.json. Back these up before experimenting. For a new level increment the expanded output folder in Tools/FirstDrive/generate.py and change the map check in YaletownWorldManager.cpp to match. Keep Generated06 assets available. Run Tools/FirstDrive/Editor.ps1 downtown.py, check FIRSTDRIVE_OK, then set both maps in Config/DefaultEngine.ini. Existing saved levels are protected. To package the existing map and test with no editor or game running, use PowerShell.

~~~powershell
.\Tools\FirstDrive\Package.ps1 -Name Drive08
.\Tools\FirstDrive\CityTest.ps1 -Name Drive08 -Capture
.\Tools\FirstDrive\DashTest.ps1 -Name Drive08
.\Tools\FirstDrive\LoopBench.ps1 -Name Drive08 -Seconds 80 -Route loop
~~~

CityTest drives straight on Robson after using the travel code. DashTest exercises controls. Both use simulated inputs and silent offscreen rendering. Use only LoopBench for frame timing.

Run `uv run --no-project --with "shapely>=2.1" --with numpy python Tools/Downtown/audit.py` to test triangle orientation and probe the road centre and one metre either side of each staged path at five positions per segment. It checks mesh coverage, excluding above-ground obstacles.
