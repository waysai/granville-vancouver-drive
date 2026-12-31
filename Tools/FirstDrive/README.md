# Reproducing the Yaletown test

**Current build** Follow [Drive10 instructions](../Mainland/README.md) for the photo pilot. For the previous versions follow [Drive08 instructions](../Downtown/README.md) for the expanded map. Use -Name Drive08 explicitly. The historical commands below are for the previous Generated06 level and would overwrite the previous build if used unchanged.

Run PowerShell from the Granville root. The target machine has UE 5.9 under the user profile. The build and editor scripts accept -EngineRoot for another location. Use HANDOFF.md for current build status.

1. To package the saved map, run .\Tools\FirstDrive\Package.ps1 -Name Drive07. That script reads GameDefaultMap and builds both target receipts. The non-hot-reload flag avoids the separate Launcher editor session. Close any editor using this project and any previous instance of the build before packaging.
2. To run a short automated test use .\Tools\FirstDrive\Smoke.ps1 -Name Drive07 -Drive -Capture. This requests an offscreen 960×540 fixed-timestep run with Unreal Enhanced Input forcing W. Expect images in Builds/Drive07/Windows/Granville/Saved/Screenshots/Windows. See Saved/Drive07-Smoke.log. Fixed-timestep smoke runs are not performance tests.
3. To change geometry first edit geometry.py and run the following. It interpolates a continuous two-metre grid from Yaletown profiles, creates estimated curbs, extrudes footprints and draws provisional parking stripes. Python packages stay outside the editor runtime.

~~~powershell
uv run --no-project --with "shapely>=2.1" --with scipy python Tools/FirstDrive/geometry.py
~~~

4. Before regenerating, increment the GeneratedNN folder in generate.py. Meshes and materials already present in that folder will be reused. The script refuses to overwrite a saved level. Keep authored scenery elsewhere. Run .\Tools\FirstDrive\Editor.ps1 and inspect Saved/FirstDriveEditor.log for FIRSTDRIVE_OK. Then update EditorStartupMap and GameDefaultMap in Config/DefaultEngine.ini to the new map path and repackage. The Python commandlet runs without a renderer, so rely on cooking to compile material graphs.
5. For input diagnostics run .\Tools\FirstDrive\Editor.ps1 probe.py and read Saved/probe.txt. This replaces the latest editor log. The vehicle template uses the shared assets from Templates/TemplateResources/Standard/Vehicles/Content and Templates/TemplateResources/High/Input/Content under Content/Vehicles and Content/Input respectively. Preserve these paths.

## Drive07 runtime tests

The dashboard is a native AHUD installed by the district manager. It reuses the saved Generated06 map. Rebuild C++ and package only. The earlier FirstDrive directory is the baseline. Use -Name Drive07 explicitly for packaging and profiling.

~~~powershell
.\Tools\FirstDrive\DashTest.ps1 -Name Drive07 -Capture
.\Tools\FirstDrive\LoopBench.ps1 -Name Drive07 -Seconds 80 -Route loop
.\Tools\FirstDrive\LoopBench.ps1 -Name Drive07 -Seconds 90 -Route hills
~~~

DashTest uses the optional -TestDash launch flag. The packaged game sends simulated key events to its local controller to exercise the real pause bindings, settings, HUD and cruise controls. Inspect Saved/Drive07-DashTest.log. The -Capture option dumps a sequence of 1280×720 frames. Do not use this timed run for performance claims. Both tests run with audio disabled. Check the audio mix by ear in an interactive session. LoopBench now filters by start time so it preserves other agents’ earlier CSVs and screenshots.


