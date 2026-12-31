# Mainland Street photo pilot | Drive10

The pilot covers selected frontage walls on the 1100 block between Helmcken and Davie. Eight City building outlines anchor the work. This is a visual reconstruction with estimated bay spacing and decorative details. It is not a survey or an up-to-date tenant directory.

## What the photographs show

- [Brick Building.jpg](https://commons.wikimedia.org/wiki/File:Brick_Building.jpg), Cam1214, 28 November 2011, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Commons identifies 1152 Mainland. The oblique view shows reddish masonry, shallow arch heads above dark multi-pane glazing, pale projecting sills, a heavy cornice, sloping dark red canopies and metal stays. Used to choose details for City object 24775709, associated with both 1144 and 1152 in the project storefront table. The precise divisions and signs are estimates.
- [Yaletown Mainland St view at Helmcken St 2026.JPG](https://commons.wikimedia.org/wiki/File:Yaletown_Mainland_St_view_at_Helmcken_St_2026.JPG), Canmenwalker, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The wider view shows contrasting warehouse fronts, deep continuous dock cover, pale window frames, overhead steel ties and greenery. It informs the block rhythm. It does not show every bay.

Both photographs were viewed as architectural references. No photo pixels, adapted images, Google data or camera captures are packaged. An AI assistant identified visual features and authored a procedural kit. Building dimensions come from existing City footprints and LiDAR estimates. New textures are generated from scratch using drawing primitives and Roboto lettering from Unreal. Existing street, brick and interior materials retain the [project credits](../FirstDrive/ASSETS_CREDITS.md). The seven other walls extrapolate the two reference views. Roof elevations, sill heights, materials, plants, light colours, shop divisions and tenant plaques require field verification.

## Implementation

- Tools/Mainland/build.py lists wall endpoints in the same local east/south metre system as Tools/Yaletown. It removes only Drive09 decorative quads within the selected frontage strips in a separate patch. It keeps the original roads, building collision, traffic settings, map and cruise routes. None of the new decorative meshes has collision.
- Tools/Mainland/materials.py generates a 2048-square atlas for window interiors and address panels. The new projecting sills, arch segments, casings, metal supports, loading-dock slats, hanging lights and planters are mesh geometry. Windows and display interiors still use flat artwork behind the trim.
- The editor entry point is Tools/FirstDrive/mainland10.py. Reuse assets from Generated06, Generated08, Generated09 and Generated09B. Keep those folders. The default map is Generated10B/FirstDrive. Use a fresh output folder for future iterations. Update the expanded map test in YaletownWorldManager.cpp and both defaults in Config/DefaultEngine.ini for that folder. Never overwrite a saved level.

~~~powershell
uv run --no-project --with scipy python Tools/Mainland/build.py
uv run --no-project --with pillow python Tools/Mainland/materials.py
# Only for new map generation after incrementing the destination folder
.\Tools\FirstDrive\Editor.ps1 mainland10.py
# To package and test an existing level
.\Tools\FirstDrive\Package.ps1 -Name Drive10
.\Tools\Mainland\Views.ps1
.\Tools\FirstDrive\DashTest.ps1 -Name Drive10 -Capture
.\Tools\FirstDrive\LoopBench.ps1 -Name Drive10 -Seconds 80 -Route loop
~~~

From the packaged executable, optional development flags -MainlandView=1, 2 and 3 select fixed inspection cameras (1152, Helmcken approach, restaurant row). Launch normally for driving. These are illustrative camera positions with no calibration to the Commons photos.

