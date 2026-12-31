# Drive09 | Street façades

The final level Generated09B reuses the Generated08 streets, buildings and water, plus the original Generated06 core. Keep Generated09 for its shared static meshes. All 99 façade meshes have collision and shadow casting off. The builder drops the old rectangular lit strips in this version only. A 480 m grid groups the large sets of shop, window and trim geometry so the renderer can skip distant areas outside the view.

The 4096 × 2048 shared texture sheet contains 16 fictional shop designs, eight restaurant back walls and eight room variations with lit or shaded glass. Original procedural artwork in atlas.py uses the Roboto typeface installed with UE 5.9 for rasterized lettering. No font files are redistributed. The positions and names are decorative, not a business directory. The original landmark signs remain in Yaletown. The shop windows use flat interior artwork, with projecting 3D fabric awnings, illuminated hems, vertical frames and blade signs. The core restaurant bays retain recessed counters, partitions and pendant lights. The revised sheet also has clothing rails, record covers, books, bakery cases and flower displays. 142 additional panels cover bright feature glazing. The second pass excludes overlays from distance-field lighting and ray tracing, keeps the atlas resident and uses distance culling for the tiled meshes.

## Reproduce

Run these from the project root with the editor and game closed. The inputs are Tools/Downtown/district.json and Content/Yaletown/Data/downtown.json from [the road build](README.md). No redownload is necessary.

~~~powershell
uv run --no-project --with pillow python Tools/Downtown/atlas.py
uv run --no-project --with scipy python Tools/Downtown/fronts.py
uv run --no-project --with numpy python Tools/Downtown/check_fronts.py
~~~

The saved level is protected. When editing geometry, update the source mesh folder in build_fronts.py for any changed groups. Existing meshes are reused by name. For a fresh iteration change the fronts output folder in Tools/FirstDrive/generate.py, include the new map in the expanded path check in YaletownWorldManager.cpp, then run Tools/FirstDrive/Editor.ps1 fronts09.py. Verify FRONTAGE_OK and FIRSTDRIVE_OK in Saved/FirstDriveEditor.log. Update both map entries in Config/DefaultEngine.ini. The existing saved map only needs packaging.

~~~powershell
.\Tools\FirstDrive\Package.ps1 -Name Drive09
.\Tools\FirstDrive\CityTest.ps1 -Name Drive09 -Capture
.\Tools\FirstDrive\DashTest.ps1 -Name Drive09 -Capture
.\Tools\FirstDrive\LoopBench.ps1 -Name Drive09 -Seconds 80 -Route loop
~~~

Use a fresh name for experiments to keep the verified package intact. For new names adjust the lane count check in DashTest.ps1. Existing street source attribution is in [the expansion notes](README.md).

