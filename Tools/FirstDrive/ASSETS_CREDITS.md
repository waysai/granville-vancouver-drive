# Asset Sources & Licenses (CAD $0 Budget)

All third-party textures, data, and template assets used in Yaletown First Drive are free and documented below.

## PBR Materials — Poly Haven (CC0 1.0 Public Domain)

Downloaded 2026-12-24 and 2026-12-25 via the Poly Haven public API (`Tools/FirstDrive/fetch_pbr.py` -> `Tools/FirstDrive/Textures/`, imported to `/Game/Yaletown/Textures/`):

| Role in Yaletown | Poly Haven Asset | Source URL | Maps Used (2K) | License |
| --- | --- | --- | --- | --- |
| Wet road asphalt (`M_Road`) | `asphalt_03` | https://polyhaven.com/a/asphalt_03 | Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Heritage red brick (`M_Brick`) | `red_brick_03` | https://polyhaven.com/a/red_brick_03 | Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Wet sidewalk concrete (`M_Pavement`) | `concrete_pavement` | https://polyhaven.com/a/concrete_pavement | Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Weathered loading dock timber (`M_Dock`) | `weathered_planks` | https://polyhaven.com/a/weathered_planks | Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Architectural tower concrete/limestone (`M_Stone`, `M_Sand`, `M_Cornice`) | `concrete_wall_004` | https://polyhaven.com/a/concrete_wall_004 | Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Dark brushed steel canopies/poles/mullions (`M_Awning`, `M_Pole`, `M_Mullion`) | `metal_plate` | https://polyhaven.com/a/metal_plate | Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Wet street tree bark (`M_TreeTrunk`) | `bark_brown_01` | https://polyhaven.com/a/bark_brown_01 | Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Heritage plaster/stucco trim (`M_Plaster`) | `white_stucco_02` | https://polyhaven.com/a/white_stucco_02 | Diffuse, `nor_dx`, Rough | CC0 1.0 |

## Unreal Engine 5.9 Template Assets

- Epic Games UE 5.9 `TP_VehicleAdvBP` and shared `Input` and `Vehicles` packs (temporary prototype sports car, parked/traffic meshes, HUD, and input contexts). Keep within this UE5 project per Epic Games Unreal Engine EULA.

## Procedural & Original Assets

- All Yaletown 3D geometry (`Road`, `Pavement`, `Dock`, `Brick`, `Cornice`, `Mullion`, `Awning`, `Storefront`, `PatioHeater`, `Pole`, `LampHead`, `TreeTrunk`, `TreeCanopy`, `Hydrant`, `SignStreet`, `Paint`, `Barrier`) is generated procedurally by `Tools/FirstDrive/geometry.py` & `generate.py`.
- Rain ambience, inline-6 engine hum, wet tire spray, and traffic horn are synthesized procedurally in C++ (`Source/Granville/YaletownWorldManager.cpp`).

## Geographic & Street Data

- City of Vancouver Open Data — [Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/) (public streets, traffic signals, building footprints 2015, storefront inventory, street lighting poles, public trees, hydrants, parking meters, sidewalk/pavement ratings, right-of-way widths).
- Natural Resources Canada CanElevation HRDEM (BC Lower Mainland 2016, 1 m) — [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).
- OpenStreetMap street directions, sidewalks, crossings, steps, parking areas, and dock frontages — © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See `Tools/Yaletown/README.md`, `STREETS.md`, and `FACADES.md`.

## Drive09 streets

Original procedural geometry and texture sheet from Tools/Downtown/fronts.py and atlas.py. The texture uses rasterized Roboto lettering from the local UE installation. No font files are included in the sheet. Shop names and window dressing are illustrative. See [street data attribution](../Downtown/README.md) and [build notes](../Downtown/FRONTS.md).

## Mainland pilot & Drive11 heritage expansion

Visual references from Wikimedia Commons include [Brick Building](https://commons.wikimedia.org/wiki/File:Brick_Building.jpg) by Cam1214, 2011, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) and [Mainland at Helmcken](https://commons.wikimedia.org/wiki/File:Yaletown_Mainland_St_view_at_Helmcken_St_2026.JPG) by Canmenwalker, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Photographs were consulted for architectural features. The Mainland 1100/1000 and Hamilton 1100/1000 heritage kit (`Tools/Mainland/build.py`, `materials.py`, `T_Mainland.png` 4096×2048) contains original procedural geometry and original procedural textures; no photograph is embedded or modified. See [the pilot notes](../Mainland/README.md).

## Drive11 procedural landmarks, shaders & street realism (CAD $0, original)

- **Surveyed Landmarks & Waterfront (`Tools/Downtown/landmarks11.py`, `Tools/FirstDrive/import_landmarks11.py`):** 100% original procedural 3D meshes and UE 5.9 procedural materials (`M_BCPlaceRing`, `M_BCPlaceMembrane`, `M_ScienceWorldDome`, `M_WaterFront`, `M_LandmarkGlass`, `M_LandmarkWarmGlow`, `M_LandmarkConcrete`, `M_LandmarkMast`) positioned using City of Vancouver Open Data footprints and public geographic coordinates.
- **Parallax Interiors & Vancouverism Balconies (`Tools/FirstDrive/parallax_shaders.py`, `Tools/Downtown/vancouverism.py`):** 100% original procedural balcony slab/glass geometry and UE 5.9 tangent-space parallax & Fresnel glass shaders (`M_Rooms_Parallax`, `M_Dining_Parallax`, `M_BalconySlab`, `M_VanGlass`) sampling the existing original `T_Frontage.png`.
- **Street View Anatomy & Rain Atmosphere (`Tools/Downtown/street_detail11.py`, `Tools/FirstDrive/pbr_shaders.py`):** 100% original procedural meshes (`MistHalo`, `TrolleyWire`, `BikeLaneGreen`, `RoadMarkings`, `FoliageCard`) and UE 5.9 procedural shaders (`M_MistHalo`, `M_BikeLaneGreen`, `M_TrolleyWire`, `M_FoliageCard`, upgraded tire-rut `M_Road` on Poly Haven CC0 `asphalt_03`). No third-party copyrighted textures or models added.

## Drive12–Drive15 Phases 1–4 procedural infrastructure, districts, widebody sedan & 360° skyline (CAD $0, original)

- **Phase 1 Grounded Outer Infrastructure (`Tools/Downtown/street_ground12.py`, `pbr_shaders.py`):** 100% original procedural streetlamp poles, signal mast arms, outer sidewalks, False Creek Seawall railings/globes/trees, bridge piers, opaque wet foliage (`M_FoliageOpaque`), and additive headlight mist cones (`M_HeadlightCone`).
- **Phase 2 Iconic Vancouver Districts (`Tools/Downtown/districts13.py`, `Tools/Downtown/T_District13.png`):** 100% original procedural geometry and Pillow-rasterized marquee/clock/transit-ad atlas (Vogue, Orpheum, Commodore, Gastown Steam Clock + animated `M_SteamPlume`, Robson retail canopies, bus shelters, West End trees; Gastown brick roadway uses Poly Haven CC0 `red_brick_03`).
- **Phase 3 Widebody Clear Coat Sedan & Curbs (`Tools/FirstDrive/sedan.py`, `build_vehicle_audio.py`, `Tools/Downtown/parked14.py`):** 100% original parametric widebody sedan (`2,762` tris) with UE 5.9 `MSM_ClearCoat` material and original curb micro-details (storm grates, bike racks, cafe patios).
- **Phase 4 360° Vancouver Skyline (`Tools/Downtown/skyline15.py`):** 100% original low-poly procedural silhouettes for Canada Place (5 sails), Harbour Centre Lookout UFO tower, and the North Shore Mountain ridge (Cypress, The Lions, Grouse, Crown, Mount Seymour) positioned using public geographic coordinates.

## Drive16–Drive21 Map-First 6-Phase Milestone (CAD $0, original)

- **Phase 1 West Coast Gateway (`Tools/Downtown/westcoast16.py`):** 100% original procedural meshes (`9,225` tris) and UE 5.9 materials (`M_BayWater`, `M_LionsGateGreen`, `M_ConiferDark`, `M_BeachSand`) for the English Bay Inukshuk, beach promenade, 3 anchored cargo freighters, Lost Lagoon & Jubilee Fountain, 195 Stanley Park conifers, and Lions Gate Bridge towers/necklace lights using public geographic coordinates.
- **Phase 2 Skyline Crowns & Marinas (`Tools/Downtown/skyline_crowns17.py`):** 100% original procedural rooftop crowns, spires, red aviation beacons, 5 surveyed hero crowns (Marine Building, Shangri-La, Paradox, One Wall Centre, TD Tower), Convention Centre waterfront podiums, and Coal Harbour / False Creek floating marina piers & moored yachts (`8,706` tris).
- **Phase 3 Citywide Road Markings & Atmosphere (`Tools/Downtown/road_markings18.py`, `YaletownWorldManager.cpp`, `YaletownDriveHUD.cpp`):** 100% original procedural double-yellow centerlines (`M_YellowPaint`), white lane dashes, outer crosswalk bars (`28,536` tris), 14-light neighborhood-tinted streetlight pool, and 5-preset `F6` Pacific skies.
- **Phase 4 Animated Cockpit & Multi-Color Fleet (`Tools/FirstDrive/sedan.py`, `build_vehicle_audio.py`):** 100% original 12-part widebody sedan (`2,954` tris) adding standalone rotating steering wheel (`SM_GermanSedan_SteerWheel`), glowing digital dash (`SM_GermanSedan_DashGlow`), glowing brake rotors (`SM_GermanSedan_BrakeGlow`), 6 UE 5.9 Clear Coat player paints (`M_Sedan_Paint_0..5`), and 4 metallic parked-fleet paints (`M_Parked_Paint_0..3`).
- **Phase 5 GPS Navigation, Photo Drone & Grand Tour (`Tools/Downtown/build_tour20.py`, `YaletownWorldManager.cpp`, `YaletownDriveHUD.cpp`):** 100% original Dijkstra street-graph router, 6-DOF Photo Drone camera, and 7.82 km Grand Downtown Tour waypoint spline derived from City of Vancouver Open Data / OpenStreetMap road topology.
- **Phase 6 TransLink Trolleybus, Yellow Cab & Living Streets (`Tools/FirstDrive/transit21.py`, `build_vehicle_audio.py`, `YaletownWorldManager.cpp`):** 100% original 5-part TransLink New Flyer Trolleybus (`340` tris, `SM_Trolleybus_*`), Yellow Vancouver Cab paint (`M_Taxi_Body`), and 450 m radius-streamed traffic/pedestrian controller. No paid or copyrighted third-party models/textures added.

## Drive22–Drive27B Map Expansion & Driving Experience Milestone (CAD $0, original + open geographic data)

- **Phase 1 Stanley Park Coastal Loop (`Tools/Downtown/fetch_stanley22.py`, `stanley22.py`):** 1 m elevation crop (`Source/dtm_stanley.tif`) from Natural Resources Canada CanElevation HRDEM 2016 ([Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada)); Stanley Park Drive road centerlines (`Source/stanley_osm.json`) from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) ([ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)). All 3D meshes (`57,164` tris: coastal road ribbon, embankments, guardrails, Brockton Point Lighthouse, Prospect Point terrace, Siwash Rock, 520 conifers) are 100% original procedural.
- **Phase 2 Burrard Street Bridge & Elevated Viaducts (`Tools/Downtown/bridges23.py`):** Road alignments from City of Vancouver Open Data ([Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/)). All 3D multi-level decks, piers, jersey barriers, Art Deco twin stone gateway towers, and Vanier Park loop (`21,016` tris) are 100% original procedural.
- **Phase 3 Animated Expo Line SkyTrain & Civic Landmarks (`Tools/Downtown/civic_skytrain24.py`, `Tools/FirstDrive/skytrain24.py`):** 100% original procedural elevated guideway, Stadium–Chinatown Station, 5-part Mark III SkyTrain car (`240` tris), VPL Central Branch Colosseum, Vancouver Art Gallery, and Chinatown Millennium Gate & lanterns (`5,892` tris).
- **Phase 4–6 Atmosphere, Checkpoints & 3-Car Garage (`Tools/FirstDrive/garage27.py`, `Source/Granville/*.cpp`):** 100% original procedural 24-hour sky/fog/spray system, holographic checkpoint arches, JDM Twin-Turbo Coupe (`252` tris), PNW Electric Touring SUV (`204` tris), and Cockpit Wiper Blade (`24` tris). Total project asset spend remains **CAD $0**.

## Drive28–Drive32 "Vancouver Complete" Milestone (CAD $0, original + open geographic data)

- **Phase 1 Lions Gate Bridge & North Shore (`Tools/Downtown/lionsgate28.py`):** 100% original procedural elevated Causeway, Lions Gate drivable deck, Ambleside North Shore Overlook loop & Brockton Point Totem Poles silhouette (`16,356` tris).
- **Phase 2 Granville Island & 3-Bridge Ring (`Tools/Downtown/granville_island29.py`):** Road alignments from City of Vancouver Open Data (OGL-Vancouver); 100% original procedural Granville Bridge, Cambie Bridge, False Creek South Shore & Granville Island Public Market halls (`19,270` tris).
- **Phase 3 Living Harbor & Snowcaps (`Tools/FirstDrive/harbor30.py`, `Tools/Downtown/snowcaps30.py`):** 100% original procedural TransLink SeaBus catamaran, Harbour Air floatplane, False Creek Aquabus mini-ferries (`264` tris) and North Shore alpine snowcap peaks (`84` tris).
- **Phase 4–5 Sculpted Garage, Audio & Photo Studio (`Tools/FirstDrive/garage31.py`, `Source/Granville/*.cpp`):** 100% original 12-point smooth widebody JDM Twin-Turbo Coupe & PNW Electric Touring SUV (`1,104` tris), per-car MetaSound audio/manual shifting, Photo Mode Studio (`F9`+`F12`), and 20-Landmark Discovery Passport. Total project asset budget remains **CAD $0**.

## Drive33 Textures Upgrade — 4K Hero Urban + 8 New CC0 Poly Haven PBR Sets & Animated Water (CAD $0)

Downloaded 2026-12-25 via Poly Haven public API (`Tools/FirstDrive/fetch_pbr_upgrade33.py` -> `Tools/FirstDrive/Textures/`, imported to `/Game/Yaletown/Textures4K/` and `/Game/Yaletown/Textures/`):

| Role in Drive33 | Poly Haven Asset | Source URL | Resolution & Maps | License |
| --- | --- | --- | --- | --- |
| Wet road asphalt (`M_Road`) | `asphalt_03` (upgraded) | https://polyhaven.com/a/asphalt_03 | **4K** Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Heritage brick & Gastown roadway (`M_Brick`, `M_PlazaBrick`, `M_GastownBrickRoad`) | `red_brick_03` (upgraded) | https://polyhaven.com/a/red_brick_03 | **4K** Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Wet sidewalk concrete (`M_Pavement`) | `concrete_pavement` (upgraded) | https://polyhaven.com/a/concrete_pavement | **4K** Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Stanley Park forest floor & canopy (`M_StanleyGround`, `M_StanleyConifer`) | `forest_floor` | https://polyhaven.com/a/forest_floor | 2K Diffuse, `nor_dx`, Rough | CC0 1.0 |
| North Shore granite mountains & Inukshuk (`M_NorthShoreNear`, `M_NorthShoreFar`, `M_InukshukStone`) | `cliff_side` | https://polyhaven.com/a/cliff_side | 2K Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Granville Island Public Market siding (`M_MarketYellow`, `M_MarketRed`) | `corrugated_iron_02` | https://polyhaven.com/a/corrugated_iron_02 | 2K Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Burrard Art Deco towers, VPL & Art Gallery (`M_CivicSandstone`, `M_CivicLimestone`) | `large_sandstone_blocks` | https://polyhaven.com/a/large_sandstone_blocks | 2K Diffuse, `nor_dx`, Rough | CC0 1.0 |
| English Bay shoreline beach (`M_EnglishBaySand`) | `coast_sand_01` | https://polyhaven.com/a/coast_sand_01 | 2K Diffuse, `nor_dx`, Rough | CC0 1.0 |
| North Shore mountain snowcaps (`M_MountainSnow`) | `snow_02` | https://polyhaven.com/a/snow_02 | 2K Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Bridges, viaducts & SkyTrain guideway (`M_BridgeConcrete`) | `concrete_wall_008` | https://polyhaven.com/a/concrete_wall_008 | 2K Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Lions Gate Bridge heritage steel (`M_LionsGateGreen`) | `painted_metal_shutter` | https://polyhaven.com/a/painted_metal_shutter | 2K Diffuse, `nor_dx`, Rough | CC0 1.0 |
| Animated ocean & harbor water (`M_BayWater`) | Procedural (`pbr_shaders.py`) | Original UE 5.9 dual-wave shader | 0 textures (cross-scrolling harmonic normal + Fresnel) | Original |

Total project asset spend across all 16 Poly Haven CC0 PBR sets (48 maps) + procedural meshes/shaders remains **CAD $0**.

## Drive34–Drive36 Hero Corridors Round 1 & Citywide Outer PBR (CAD $0, 100% original procedural)

- **Parametric Hero Corridor Kit Engine (`Tools/Downtown/corridor_kit.py`, `corridors34.py`, `corridors35.py`, `Tools/FirstDrive/import_corridors.py`):** 100% original procedural 3D architectural facade kits (`566` dressed building walls across Gastown, Granville, Robson, Davie Village/Denman & Chinatown, Davie & Bute Rainbow Crosswalks, Granville Island Public Market Arcade, and Coal Harbour Promenade Shelters) + original Pillow-generated atlases (`T_CorridorInterior.png` 4096×2048, `T_CorridorSigns.png` 2048×2048) reusing existing Poly Haven CC0 PBR materials (`asphalt_03`, `red_brick_03`, `large_sandstone_blocks`, `concrete_wall_008`, `weathered_planks`).
- **Citywide Outer-Facade PBR Maps (`Tools/Downtown/frontage_pbr36.py`):** 100% original procedural Sobel DirectX Normal (`T_Frontage_N.png`) and glass/masonry Roughness (`T_Frontage_R.png`) maps synthesized from the existing original `T_Frontage.png`.
- **Player-Following Storefront Bounce Pool (`Source/Granville/YaletownWorldManager.h/.cpp`):** 100% original C++ dynamic 6-light streaming pool over `942` corridor light anchors (`Content/Yaletown/Data/corridor_lights.json`). Total project asset spend remains **CAD $0**.


## Drive37 Hero Corridors Round 2 Variety Kit (CAD $0, 100% original procedural)

- **Round 2 Architectural Corridors & Atlases (`Tools/Downtown/corridors37.py`, `corridor_kit.py`, `T_CorridorInteriorR2.png` 4096×2048, `T_CorridorSignsR2.png` 2048×2048):** 100% original procedural 3D corridor storefronts (`+770` walls across Alberni Luxury Row, Burrard/W Georgia/W Hastings Art Deco Financial, Beach Ave Coastal & Crosstown Indie Lofts → `1,336` combined across 9 districts), original Pillow-generated luxury/Art Deco/coastal/loft interior & sign atlases, double-height portals, stepped arch hoods, vertical louver fins, sidewalk bistro tables/chairs, and `+1,262` bounce light anchors (`2,204` total). Total project asset spend remains **CAD $0**.

## Drive38 Hero Corridors Round 3 Variety Kit (CAD $0, 100% original procedural)

- **Round 3 Architectural Corridors & Atlases (`Tools/Downtown/corridors38.py`, `corridor_kit.py`, `T_CorridorInteriorR3.png` 4096×2048, `T_CorridorSignsR3.png` 2048×2048):** 100% original procedural 3D corridor storefronts (`+1,612` walls across Stadium/Marinaside, Midtown Tech/Theatre, Coal Harbour/W Pender Heritage & West End Village Lanes → `2,948` combined across 13 districts), original Pillow-generated brewpub/gallery/club/village interior & sign atlases (48 interior themes & 96 signs total), open-slat pergola rafters, copper-patina Beaux-Arts pediments, cornice light bars, sidewalk flower stalls, and `+2,443` bounce light anchors (`4,647` total). Total project asset spend remains **CAD $0**.

## Drive39 Hero Corridors Round 4 Peninsula Completion (CAD $0, 100% original procedural)

- **Round 4 West End Residential & Peninsula Completion (`Tools/Downtown/corridors39.py`, `corridor_kit.py`, `T_CorridorInteriorR4.png` 4096×2048, `T_CorridorSignsR4.png` 2048×2048):** 100% original procedural 3D residential lobbies, courtyards & waterfront storefronts (`+990` walls across West End Edwardian Heritage, Mid-Century Modern West End, Stanley Park Edge & Coal Harbour/Railtown → `3,938` combined across 17 distinct Vancouver districts), original Pillow-generated residential/mid-century/parkside/marina interior & nameplate atlases (64 interior themes & 128 signs total), carved stone porch lantern gate pillars, 1960s perforated breeze-block piers, continuous evergreen garden hedges, and `+1,351` bounce light anchors (`5,998` total). Total project asset spend remains **CAD $0**.

## Photo-to-3D Asset Pipeline (`Tools/PhotoAsset/`, 2026-12-25, CAD $0)

- **Google Colab Hunyuan3D-2 Notebook (`Tools/PhotoAsset/Hunyuan3D2_Colab.ipynb`):** Uses open-source **Tencent Hunyuan3D-2 / 2mini** on Colab GPU to generate 2K textured `.glb` props from user-supplied photos.
- **Lossless GLB -> UE 5.9 Importer (`Tools/PhotoAsset/prepare_glb.py`, `import_photo_props.py`, `ImportProp.ps1`):** 100% original pipeline preserving full-res UV0 and Albedo/Normal/Roughness/Metallic PBR textures under `/Game/Yaletown/CustomProps/`. Blurry local TripoSR test files were removed; original synthetic studio test image `Tools/PhotoAsset/Inbox/gastown_steam_clock.jpg` is retained as a sample Colab input (CAD $0).

## Playtest Improvement Milestone (`Drive41`–`Drive43`, CAD $0)

### Hero Player Garage Vehicles — vinish.dev (CC BY 4.0)

Downloaded 2026-12-25 from [vinish.dev Realistic Cars](https://vinish.dev/free-3d-models/realistic-cars) under **Creative Commons Attribution 4.0 (CC BY 4.0)** (`Tools/PhotoAsset/Vehicles/`, split/aligned via `Tools/PhotoAsset/prepare_vehicle_glbs.py` and imported into `/Game/Yaletown/CustomProps/Vehicles/`):

| Garage Slot (`V` key) | Source Asset | Source URL | License |
| --- | --- | --- | --- |
| Car 0 — German Sports Sedan (`SM_HeroSedan_*`) | `sport-sedan.glb` by **vinish.dev** | https://models.vinish.dev/realistic-cars/sport-sedan.glb | CC BY 4.0 |
| Car 1 — Sports Coupe (`SM_HeroCoupe_*`) | `rear-engine-sports-coupe.glb` by **vinish.dev** | https://models.vinish.dev/realistic-cars/rear-engine-sports-coupe.glb | CC BY 4.0 |
| Car 2 — PNW Electric Touring SUV (`SM_HeroSuv_*`) | `luxury-suv.glb` by **vinish.dev** | https://models.vinish.dev/realistic-cars/luxury-suv.glb | CC BY 4.0 |

### Original Procedural Art & Shaders (`Drive41`–`Drive43`, CAD $0)

- **Pacific Northwest Botanical Foliage & ISM Tree Kit (`Tools/Downtown/foliage43.py`, `T_PNW_LeafCluster.png`, `T_PNW_ConiferFrond.png`):** 100% original procedural 1024×1024 RGBA broadleaf & evergreen conifer atlases and 4 instanced tree species (`UrbanMaple`, `UrbanOak`, `DouglasFir`, `RedCedar`).
- **Coast Mountains Heightfield, BC Place Concourse Portals, Sleek Luminaires & Victorian Gastown Steam Clock (`skyline15.py`, `landmarks11.py`, `bridges23.py`, `stanley22.py`, `districts13.py`):** 100% original procedural geometry, Pillow Roman-numeral clock dial, and UE 5.9 `MPC_Weather` / mountain snowline shaders. Total project asset spend remains **CAD $0**.

### Drive51 shops and standout pieces (CAD $0, original)

- **16 shop interiors, signs, long boards, food trucks, flower kiosks, light arches and string lights (`Tools/Gfx/make_shops46.py`, `geo46.py`, `layer46.py`):** original pictures and geometry made in code. Lettering is rasterized from the Roboto font in the local Unreal install. Shop and truck names are invented. No downloads.

## Drive52–Drive54 Building variety (CAD $0)
- **Building ages and heritage status (`Tools/Gfx/variety/city_buildings.json`):** City of Vancouver Open Data, `property-tax-report` and `heritage-sites` — contains information licensed under the [Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/).
- **Wall textures (`T_Wall47_*`, `T_Grime47`), murals and painted signs (`T_Mural47`):** made in code for this project (`make_walls47.py`, `make_murals47.py`), some from the CC0 texture sets already credited above. Murals, shop and hotel names are invented. Photos of Vancouver were only looked at for reference.

## DriveKit1 Vancouver Building Kit

- 40 modular building pieces and 4 shared texture sets, made for this project by the player with Claude Duet in Blender. The kit manifest lists every piece as original, with no outside models, textures or photos.
- Sign lettering is drawn with DejaVu Sans and DejaVu Serif (Bitstream Vera / DejaVu font licence). Shop names are invented.
- Bonus set (DriveKit2): 26 more pieces and one texture set, same origin. Sign lettering drawn with DejaVu, Liberation, Caladea and Carlito (SIL OFL) and FreeFont (GPL with font exception), as listed in the kit manifest.

## Drive59B Duet city assets
- 12 cars with 7 wheel types, 16 people, 14 plants, trolleybuses, train car, ferry, floatplane, station entrance and 14 waterfront pieces (`/Game/Yaletown/Duet`), made for this project by the player with Claude Duet in Blender. The manifests list every model and texture as original and procedural. Plate, taxi, van, bus and station names are invented.

## Drive62 sound (CAD $0)
- Additional sounds: Joseph SARDIN - BigSoundBank.com, CC0 1.0. Cut and mixed by `Tools/Gfx/sound/bake.py`: [AC Cobra engine (V8, for the coupes)](https://bigsoundbank.com/s0534.html), [Small gasoline engine (for the sedans)](https://bigsoundbank.com/s0966.html), [Aston Martin accelerating](https://bigsoundbank.com/s0600.html), [Ford Courier engine](https://bigsoundbank.com/s0896.html), [Big diesel engine (buses, trucks)](https://bigsoundbank.com/s0967.html), [Car interior, 80 km/h](https://bigsoundbank.com/s3098.html), [Car interior, 50 km/h](https://bigsoundbank.com/s3099.html), [Car door](https://bigsoundbank.com/s0655.html), [Tire squeal](https://bigsoundbank.com/s0500.html), [Screeching tires #4](https://bigsoundbank.com/s2371.html), [Screeching tires #2](https://bigsoundbank.com/s2369.html), [Rain on car roof](https://bigsoundbank.com/s1293.html), [Rain on car windshield](https://bigsoundbank.com/s1295.html), [Rain on concrete](https://bigsoundbank.com/s1289.html), [Recent car horn #1](https://bigsoundbank.com/s0257.html), [Recent car horn #2](https://bigsoundbank.com/s0258.html), [Truck horn](https://bigsoundbank.com/s2721.html), [Car passing, 50 km/h #3](https://bigsoundbank.com/s2987.html), [Ring road traffic](https://bigsoundbank.com/s1080.html), [Cheerful street](https://bigsoundbank.com/s2372.html), [Small restaurant conversations](https://bigsoundbank.com/s3542.html), [Crowd of 50-60 people](https://bigsoundbank.com/s3515.html), [Tram passing #4 (for SkyTrain)](https://bigsoundbank.com/s3374.html), [Tram passing #2 (for SkyTrain)](https://bigsoundbank.com/s3541.html), [Gulls on the harbor](https://bigsoundbank.com/s2573.html), [Masts whistling (marinas)](https://bigsoundbank.com/s2443.html), [Pontoon, marina](https://bigsoundbank.com/s1444.html), [Ocean liner horn](https://bigsoundbank.com/s0261.html), [Ambulance siren](https://bigsoundbank.com/s1463.html), [Two steel bars falling #1](https://bigsoundbank.com/s1776.html), [Two steel bars falling #2](https://bigsoundbank.com/s1777.html), [Steel bar falling #1](https://bigsoundbank.com/s1771.html), [Steel bar falling #3](https://bigsoundbank.com/s1773.html), [A mirror explodes](https://bigsoundbank.com/s0387.html), [Glass burst](https://bigsoundbank.com/s0148.html), [Broken glass](https://bigsoundbank.com/s0771.html).
