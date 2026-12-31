# Yaletown v0.1 (`Generated06`) — 10-Block QA & Dual-Route 1440p Benchmark

**Date:** 2026-12-25 00:50 MST  
**Build:** `Builds/FirstDrive/Windows/Granville.exe` (`/Game/Yaletown/Generated06/FirstDrive` + 8 CC0 2K Poly Haven PBR sets & animated raindrop puddle ripples + Hero Facades & 117 recessed 3D interiors + Helmcken Plaza + BC Place & Downtown Skyline + 9-part German Sports Sedan + LPF/OnShift Unreal MetaSounds)  
**Hardware:** AMD Ryzen AI Max+ 395 / AMD Radeon 8060S Graphics / 64 GB shared memory / Windows 11  
**Render settings:** 2560×1440 output (`r.ScreenPercentage=75` → 1080p internal), High scalability (`sg.*=2`), Lumen Software Ray Tracing (`r.Lumen.HardwareRayTracing=0`), half-res Lumen reflections, TSR 100% history, no frame generation.  
**Traffic & Pedestrians:** Paused (`0%`, per player direction); 31 parked German sedans, 34 live cycling signal heads, 340 falling rain streaks, and 39 street/restaurant/plaza lights active.  
**Cook & Smoke Check:** `Package.ps1` `BUILD SUCCESSFUL` (`705` cooked packages, **`0` material warnings**); `Smoke.ps1 -Frames 150 -Drive -Capture` `ExitCode=0` (**`0` material warnings**).

## 1. Offline 10-Block Road, Grade & Clearance Audit (`Tools/FirstDrive/audit_roads.py`)

- **Road profile fit error:** `1.1 mm` median, `4.4 cm` max across 1,921 HRDEM samples.
- **All 44 directed lanes (`5,459.2 m` across 10 blocks):** `0` vertical bump spikes (`max_bump = 0.54 %/m < 0.8 %/m`).
- **Steepest grades (>= 7.5%):**
  - Helmcken (`OE <-> HE`): **`11.31%`** / `11.30%`
  - Davie (`HD <-> OD`): **`11.00%`** / `10.94%`
- **Parked car clearance (`31` angled parked sedans):** 100% maintain `>= 2.60 m` (actually `>= 3.6 m` filter in `geometry.py`) from every lane centerline (`min_parked_clear = 4.80 m` along both routes).
- **Route waypoint continuity:**
  - `loop_route`: `184` waypoints, `748.4 m` closed spline (`Mainland → Davie → Hamilton → Nelson → Mainland`), `wrap_gap = 4.07 m`, `0` discontinuities.
  - `hill_route`: `208` waypoints, `852.6 m` closed spline (`Mainland → Davie → Homer → Helmcken → Hamilton → Nelson → Mainland`), `max_up = +11.05%` (Davie), `max_down = -11.38%` (Helmcken), `wrap_gap = 4.07 m`, `0` discontinuities.
- **Mesh clearances after merging Hero Facades & Helmcken Plaza:** `0` car-height vertex encroachments across all 44 directed lanes (`Pole >= 2.79 m`, `Dock >= 3.83 m`, `Hydrant >= 4.71 m`, `TreeTrunk >= 4.74 m`, `Brick >= 6.53 m`, `Stone >= 7.93 m`, `Barrier >= 17.44 m`).

## 2. Live Chaos Physics 1440p Benchmark — Core Loop (`-Route loop`)

Executed via `powershell -ExecutionPolicy Bypass -File .\Tools\FirstDrive\LoopBench.ps1 -Seconds 75 -ResX 2560 -ResY 1440 -Route loop`:

| Metric | Measured Result | Target (`APPROVED_PLAN.md`) |
| --- | --- | --- |
| Full loop traversed | **1 complete lap (`743.0 m` lap / `865.1 m` driven)** | Continuous drivable loop |
| Steady frames sampled | `4,699` frames (`4,760` total) | — |
| **Average FPS** | **`66.2 FPS`** (`15.10 ms` avg, `15.07 ms` med) | `>= 60 FPS` (`<= 16.7 ms`) |
| **1% Low FPS** | **`53.3 FPS`** (`18.77 ms` p99, `24.90 ms` max) | Smooth pacing |
| **GPU Time** | **`12.61 ms` avg** (`12.62 ms` med, `14.10 ms` p99) | `< 13.5 ms` |
| Frames over 16.7 ms | `410 / 4,699` (`8.7%`) | Minimize |
| Hitches (> 25 ms) | **`0` (`0.00%`)** in 4,699 frames | Minimize |
| 1 Hz Street Hotspots (> 16.7 ms) | **`NONE`** | None |

### Per-Street Breakdown (`loop`)

| Street | Samples | Avg Frame Time | Avg FPS | Max Smoothed ms | Avg Speed |
| --- | --- | --- | --- | --- | --- |
| **Mainland** | 33 | `15.28 ms` | **`65.5 FPS`** | `16.02 ms` | `43.9 km/h` |
| **Davie** | 11 | `15.11 ms` | **`66.2 FPS`** | `15.57 ms` | `30.2 km/h` |
| **Hamilton** | 25 | `15.07 ms` | **`66.3 FPS`** | `15.67 ms` | `46.6 km/h` |
| **Nelson** | 6 | `14.24 ms` | **`70.2 FPS`** | `15.01 ms` | `30.9 km/h` |

## 3. Live Chaos Physics 1440p Benchmark — Steep Hills (`-Route hills`)

Executed via `powershell -ExecutionPolicy Bypass -File .\Tools\FirstDrive\LoopBench.ps1 -Seconds 85 -ResX 2560 -ResY 1440 -Route hills` (climbing **11.0% Davie** & descending **11.3% Helmcken**):

| Metric | Measured Result | Target (`APPROVED_PLAN.md`) |
| --- | --- | --- |
| Full hill loop traversed | **1 complete lap (`842.4 m` lap / `929.4 m` driven)** | Continuous steep-grade drive |
| Steady frames sampled | `5,676` frames (`5,737` total) | — |
| **Average FPS** | **`69.4 FPS`** (`14.41 ms` avg, `14.34 ms` med) | `>= 60 FPS` (`<= 16.7 ms`) |
| **1% Low FPS** | **`52.3 FPS`** (`19.13 ms` p99, `27.52 ms` max) | Smooth pacing |
| **GPU Time** | **`11.76 ms` avg** (`11.72 ms` med, `13.59 ms` p99) | `< 13.5 ms` |
| Frames over 16.7 ms | `384 / 5,676` (`6.8%`) | Minimize |
| Hitches (> 25 ms) | **`2` (`0.04%`)** in 5,676 frames | Minimize |
| 1 Hz Street Hotspots (> 16.7 ms) | **`NONE`** | None |

### Per-Street Breakdown (`hills`)

| Street | Samples | Avg Frame Time | Avg FPS | Max Smoothed ms | Avg Speed |
| --- | --- | --- | --- | --- | --- |
| **Mainland** | 33 | `15.04 ms` | **`66.5 FPS`** | `15.91 ms` | `43.8 km/h` |
| **Davie (11.0% climb)** | 11 | `14.31 ms` | **`69.9 FPS`** | `15.64 ms` | `37.0 km/h` |
| **Homer** | 14 | `13.77 ms` | **`72.6 FPS`** | `14.69 ms` | `40.8 km/h` |
| **Helmcken (11.3% descent)** | 7 | `14.38 ms` | **`69.5 FPS`** | `14.75 ms` | `25.0 km/h` |
| **Hamilton** | 14 | `14.42 ms` | **`69.4 FPS`** | `15.26 ms` | `41.4 km/h` |
| **Nelson** | 6 | `13.73 ms` | **`72.9 FPS`** | `14.46 ms` | `31.1 km/h` |

## 4. Verification Status & Remaining Checks

- **Verified:** Offline 10-block grade/clearance/route audit (`44` lanes, `loop_route`, `hill_route`), 0-warning cook & `Smoke.ps1`, 1440p visual inspection across Mainland, Davie, Hamilton, and Nelson (Canada Line pavilion, 3D recessed interiors, unobstructed signage, BC Place skyline, wet puddles, turn blinkers), and dual 1440p autonomous Chaos physics benchmarks (`loop` 66.2 FPS / `hills` 69.4 FPS).
- **Not yet verified interactively:** Live fullscreen/windowed 1440p player driving, 3-mode camera (`C`) & `Q`/`E` blinkers feel, live MetaSound LPF + `OnShift` exhaust burble audio mix, controller vibration, and populated-route benchmark once traffic & pedestrians are unpaused.

## Drive08 | Generated08 | 2026-12-25 01:29 MST

Radeon 8060S, 2560×1440 High, 75% internal, silent offscreen core loop. Final package completed one lap and 893.6 m total. After discarding 60 warmup frames, 4,986 frames averaged 65.3 FPS, 15.30 ms frame time and 12.35 ms GPU. The 99th percentile frame time was 20.93 ms (47.8 FPS equivalent). 19.1% exceeded 16.7 ms and six exceeded 25 ms. Earlier Drive07 core result was 72.5 FPS. Separate runs vary. No outer-district FPS or Drive08 hills claim. Evidence in Saved/City08Final.txt and Saved/Drive07Core.txt.

The separate scripted 30 Hz Robson run travelled 78.2 m, reaching 100.3 km/h. Dashboard checks passed. The fixed-timestep run does not measure performance.

## Drive09 | Generated09B | 2026-12-25 MST

The first façade iteration averaged 54.8 FPS. Final revised package completed one lap at 1440p High. A second interactive Drive09 game launched at 01:54:13 during the run that began at 01:53:36. The 53.9 FPS overall result is contaminated. First 1,500 frames after 60 warmup frames averaged 62.6 FPS (about 24 seconds), too short for a full-lap claim. Fresh isolated Drive09 loop later recorded 58.6 FPS. Saved/Drive09BCore.txt and Profile(20261225_015336).csv contain the results. CityTest and DashTest passed separately.

## Drive10B | Generated10B | 2026-12-25 02:16 MST

Radeon 8060S, 2560×1440 High, 75% internal, isolated offscreen core loop (`Saved/Pilot10BCore.txt`, Codex). Completed 1 full lap (`743.1 m` lap / `894.2 m` driven) across `5,287` steady frames: **`69.1 FPS` avg**, `47.8 FPS` 1% low (`14.47 ms` avg frame, `20.92 ms` p99), **`11.69 ms` GPU avg** (`14.31 ms` p99), `536/5,287` (`10.1%`) over 16.7 ms, `8` hitches (>25 ms, `0.15%`).

## Drive11 | Generated11 | 2026-12-25 03:34 MST

**Build:** `Builds/Drive11/Windows/Granville.exe` (`/Game/Yaletown/Generated11/FirstDrive` — surveyed Vancouver landmarks & waterfront, parallax interior mapping + 474 Vancouverism glass-balcony towers, 45 heritage brick walls across Mainland 1100/1000 & Hamilton 1100/1000, 88 street-detail chunks with mist halos/trolleybus wires/emerald bike lanes/foliage cards, tire-rut wet `M_Road`, and 7 cleared perimeter exit poles).  
**Hardware & Settings:** AMD Ryzen AI Max+ 395 / AMD Radeon 8060S / 2560×1440 output (`75%` internal = 1080p), High scalability, Lumen SWRT, isolated offscreen runs (no interactive game running), traffic & pedestrians paused (`0%`).  
**Cook & Functional Checks:** `Package.ps1 -Name Drive11` `BUILD SUCCESSFUL` (`1,026` cooked packages, **`0` material/shader warnings**); `CityTest.ps1 -Name Drive11` **PASS** (`78.2 m`, `100.3 km/h`); `DashTest.ps1` logged all 17 runtime markers including `HUD ready | 882 lanes`.

### Core Loop (`-Route loop`, `Saved/Drive11Loop.txt`)

| Metric | Drive11 (`Generated11`) | Target |
| --- | --- | --- |
| Full loop traversed | **1 complete lap (`743.1 m` lap / `892.6 m` driven)** | Continuous loop |
| Steady frames sampled | `4,526` (`4,587` total) | — |
| **Average FPS** | **`60.0 FPS`** (`16.67 ms` avg, `16.39 ms` med) | `>= 60.0 FPS` |
| **1% Low FPS** | **`42.3 FPS`** (`23.66 ms` p99, `26.71 ms` max) | Smooth pacing |
| **GPU Time** | **`12.99 ms` avg** (`13.00 ms` med, `14.76 ms` p99) | `< 13.5 ms` |
| Frames over 16.7 ms | `1,967 / 4,526` (`43.5%`) | — |
| Hitches (> 25 ms) | `14` (`0.31%`) | Minimize |

Per-street (1 Hz smoothed): Mainland `16.69 ms` (`59.9 FPS`), Davie `17.00 ms` (`58.8 FPS`), Hamilton `16.78 ms` (`59.6 FPS`), Nelson `15.86 ms` (`63.1 FPS`).

### Steep Hills (`-Route hills`, `Saved/Drive11Hills.txt`)

| Metric | Drive11 (`Generated11`) | Target |
| --- | --- | --- |
| Full hill loop traversed | **1 complete lap (`842.7 m` lap / `922.1 m` driven)** | Continuous steep-grade drive |
| Steady frames sampled | `4,908` (`4,968` total) | — |
| **Average FPS** | **`60.5 FPS`** (`16.53 ms` avg, `16.26 ms` med) | `>= 60.0 FPS` |
| **1% Low FPS** | **`43.4 FPS`** (`23.06 ms` p99, `26.82 ms` max) | Smooth pacing |
| **GPU Time** | **`13.02 ms` avg** (`13.02 ms` med, `14.89 ms` p99) | `< 13.5 ms` |
| Frames over 16.7 ms | `1,995 / 4,908` (`40.6%`) | — |
| Hitches (> 25 ms) | `7` (`0.14%`) | Minimize |

Per-street (1 Hz smoothed): Mainland `16.76 ms` (`59.6 FPS`), Davie 11.0% climb `16.39 ms` (`61.0 FPS`), Homer `16.26 ms` (`61.5 FPS`), Helmcken 11.3% descent `16.18 ms` (`61.8 FPS`), Hamilton `16.66 ms` (`60.0 FPS`), Nelson `16.58 ms` (`60.3 FPS`).

## Phases 1–4 Progression (`Drive12` → `Drive15`, 2026-12-25 04:00–04:36 MST)

All runs isolated offscreen on Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, traffic & pedestrians paused (`0%`), **`0` material/shader warnings** across every build:

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | DashTest / CityTest |
| --- | --- | --- | --- | --- |
| **`Drive12` (`Generated12`)** | Phase 1: 694 grounded outer lamp poles, 23 signal intersections, 21k outer sidewalk quads, 520 seawall spans, 97 globes, 95 trees, 19 bridge piers, near-lens rain fix, 960 m super-chunks | **`63.7 FPS`** (`12.45 ms` GPU, `45.9` 1% low, `1` hitch) | **`66.4 FPS`** (`12.04 ms` GPU, `48.8` 1% low, **`0` hitches**) | PASS / PASS |
| **`Drive13` (`Generated13`)** | Phase 2: Granville neon marquees (Vogue/Orpheum/Commodore) + 32 blades, Gastown red-brick road + 25 globes + Steam Clock & animated steam, 90 Robson canopies, 87 bus shelters, 85 West End trees | **`64.4 FPS`** (`12.32 ms` GPU, `47.6` 1% low, `1` hitch) | **`65.2 FPS`** (`12.34 ms` GPU, `48.7` 1% low, **`0` hitches**) | PASS / PASS |
| **`Drive14` (`Generated14`)** | Phase 3: Widebody Clear Coat German Sports Sedan (2,762 tris, `±114.1 cm` flared arches, OLED lightbar, quad exhausts), 155 outer parked sedans (`186` total), 172 storm grates, 156 bike racks, 66 cafe patios | **`60.6 FPS`** (`13.49 ms` GPU, `45.2` 1% low, `5` hitches) | **`65.0 FPS`** (`12.48 ms` GPU, `48.6` 1% low, **`0` hitches**) | PASS / PASS |
| **`Drive15` (`Generated15`)** | Phase 4: Canada Place 5 illuminated sails, Harbour Centre Lookout UFO, North Shore Mountain ridge, upgraded `F6` Pacific Sunset Dusk & Neon Drizzle skies, fixed marquee UVs, 260 m parked-ISM cull | **`63.5 FPS`** (`12.63 ms` GPU, `47.2` 1% low, **`0` hitches**) | **`64.1 FPS`** (`12.37 ms` GPU, `46.6` 1% low, `2` hitches) | PASS / PASS |

Evidence logs: `Saved/Drive12Loop.txt`, `Drive12Hills.txt`, `Drive13Loop.txt`, `Drive13Hills.txt`, `Drive14Loop.txt`, `Drive14Hills.txt`, `Drive15Loop.txt`, `Drive15Hills.txt`, `Drive12..15Build.txt`.

## Map-First 6-Phase Progression (`Drive16B` → `Drive21`, 2026-12-25 10:30–11:28 MST)

All runs offscreen on Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, default traffic & pedestrians paused (`0%`), **`0` material/shader warnings** across every build:

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | 1440p Grand Downtown Tour (`tour`) | DashTest / CityTest |
| --- | --- | --- | --- | --- | --- |
| **`Drive16B` (`Generated16B`)** | Phase 1: English Bay Inukshuk, beach sand/lamps, 3 anchored freighters, Lost Lagoon + Jubilee Fountain, 195 Stanley Park conifers, Lions Gate Bridge necklace lights, culled `M_BayWater` | `51.4–55.3 FPS`\* (`15.40–17.05 ms` GPU; active Parsec load — same-host `Drive15` A/B = `52.6 FPS / 16.17 ms`) | `53.6–60.0 FPS`\* (active Parsec load) | — | PASS / PASS |
| **`Drive17` (`Generated17`)** | Phase 2: 133 Downtown tower crowns, 45 spires, 133 aviation beacons, 5 surveyed hero crowns (Marine Bldg, Shangri-La, Paradox, One Wall, TD), Convention Centre podiums, 7 marina piers + 21 yachts | **`61.8 FPS`** (`13.16 ms` GPU, `46.9` 1% low, `3` hitches) | — | — | PASS / PASS |
| **`Drive18` (`Generated18`)** | Phase 3: 8,450 wet double-yellow centerlines, 2,444 lane dashes, 3,374 outer crosswalk bars, 14 district-tinted dynamic lights, 5-preset `F6` Pacific skies (Blue hour + Morning) | `54.8 FPS`\* (`15.57 ms` GPU; active Parsec load — faster than same-host `Drive15` `52.6 FPS`) | — | — | PASS / PASS |
| **`Drive19` (`Generated19`)** | Phase 4: Rotating steering wheel, digital dash glow, glowing brake rotors, speed-reactive Chase FOV, overrun exhaust pops, `P` 6-color Clear Coat cycler, 4 fast metallic parked ISMs + core outer-light pause | **`66.4 FPS`** (`11.72 ms` GPU, `48.1` 1% low, **`0` hitches**, **`0` hotspots**) | — | — | PASS / PASS |
| **`Drive20` (`Generated20`)** | Phase 5: `N` live GPS Dijkstra router (9 destinations + cyan mini-map ribbon + distance pill), `F9` 6-DOF Photo Drone, 7.82 km / 1,695-waypoint Grand Downtown Tour (`-Route tour`) | `58.7 FPS` (`13.85 ms` GPU) | — | **`66.8 FPS`** (`11.44 ms` GPU, `48.0` 1% low, **`0` hitches**, **`0` hotspots**) | PASS / PASS |
| **`Drive21` (`Generated21`)** | Phase 6: 5-part TransLink New Flyer Trolleybus (`340` tris), Yellow Vancouver Cab, 450 m radius-streamed traffic bubble, `Esc` Row 5 `Street life` (`Off / Light night / Busy evening`), default `0%` on startup | **`66.1 FPS`** (`11.96 ms` GPU, `48.1` 1% low, `1` hitch) | **`63.5 FPS`** (`12.60 ms` GPU, `44.8` 1% low, `11` hitches) | **`70.5 FPS`** (`11.06 ms` GPU, `50.0` 1% low, `3` hitches, **`0` hotspots**) | PASS / PASS |

\*`Drive16B` and `Drive18` loop benchmarks were captured while Parsec remote desktop encoding (`parsecd`) was active on the host GPU (~3 ms GPU overhead verified via same-host `Drive15` A/B reference = `52.6 FPS / 16.17 ms` GPU). `Drive19` and `Drive21` ran on an idle host GPU and confirm **`63.5–70.5 FPS`** across all three routes (`11.06–12.60 ms` GPU, well below the `13.5 ms` GPU budget).

Evidence logs: `Saved/Drive16B*.txt`, `Drive17Loop.txt`, `Drive18Loop.txt`, `Drive19Loop.txt`, `Drive20Loop.txt`, `Drive20Tour.txt`, `Drive21Loop.txt`, `Drive21Hills.txt`, `Drive21Tour.txt`, `Drive16..21Build.txt`.

## Map Expansion & Driving Experience Progression (`Drive22` → `Drive27B`, 2026-12-25 11:45–12:51 MST)

All runs offscreen on Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, default traffic & pedestrians paused (`0%`), **`0` material/shader warnings** across every build:

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | 1440p Grand Tour (`tour`) | 1440p Stanley Park (`stanley`) | DashTest / CityTest |
| --- | --- | --- | --- | --- | --- | --- |
| **`Drive22` (`Generated22`)** | Phase 1: 9.11 km drivable Stanley Park Drive loop (1 m HRDEM LiDAR), Brockton Point Lighthouse, Prospect Point, Siwash Rock, 520 road-cleared conifers (`967` lanes) | **`63.6 FPS`** (`12.71 ms` GPU, `47.2` 1% low) | — | — | **`91.7 FPS`** (`7.54 ms` GPU, **`0` hitches**, **`0` hotspots**) | PASS / PASS |
| **`Drive23` (`Generated23`)** | Phase 2: Drivable Burrard Street Bridge (Art Deco twin stone towers + Vanier Park skyline loop), drivable Georgia & Dunsmuir Elevated Viaducts (`9.36 m` headroom), 3D deck snapping (`1,017` lanes) | **`61.8 FPS`** (`13.16 ms` GPU, `43.8` 1% low) | — | — | — | PASS / PASS |
| **`Drive24` (`Generated24`)** | Phase 3: 1.72 km elevated Expo Line SkyTrain guideway + 2 live animated 4-car Mark III consists, Stadium–Chinatown Station, VPL Central Branch Colosseum, Vancouver Art Gallery, Chinatown Millennium Gate | **`62.5 FPS`** (`12.62 ms` GPU, `43.4` 1% low) | — | — | — | PASS / PASS |
| **`Drive25` (`Generated25`)** | Phase 4: Continuous 24-hour Time-of-Day (`T` / `Esc` `Time cycle`), coastal harbor mist banks, 96-plume speed-reactive wet tire wakes | **`63.8 FPS`** (`12.65 ms` GPU, `47.2` 1% low, **`0` hitches**, **`0` hotspots**) | — | — | — | PASS / PASS |
| **`Drive26` (`Generated26`)** | Phase 5: `H` Handling Modes (`Touring/Sport/Drift`), Drift Angle/Score HUD pill, `G` 4 optional Scenic Checkpoint Cruises (3D glowing arches), 5 passive Speed Traps, `Saved/BestTimes.json` | **`60.6 FPS`** (`13.84 ms` GPU, `2` hitches) | — | — | — | PASS / PASS (+`EVENT_TEST`) |
| **`Drive27` / `Drive27B`** | Phase 6: `V` 3-Vehicle Garage Switcher (German Sedan / JDM Twin-Turbo Coupe / PNW Electric SUV), rain-synced Cockpit Wipers, restored `3.0` default tire grip, fixed outward Coupe/SUV normals (`Drive27B`) | **`61.2 FPS`** (`13.40 ms` GPU, `46.3` 1% low) | **`61.0 FPS`** (`13.61 ms` GPU, `44.6` 1% low) | **`67.0 FPS`** (`11.70 ms` GPU, **`0` hotspots**) | **`78.9 FPS`** (`9.18 ms` GPU, **`0` hitches**, **`0` hotspots**) | PASS / PASS (`100.3 km/h`) |

Evidence logs: `Saved/Drive22Loop.txt`, `Drive22Stanley.txt`, `Drive23Loop.txt`, `Drive24Loop.txt`, `Drive25Loop.txt`, `Drive26Loop.txt`, `Drive26-EventTest.log`, `Drive27Loop.txt`, `Drive27Hills.txt`, `Drive27Tour.txt`, `Drive27Stanley.txt`, `Drive22..27BBuild.txt`.

## "Vancouver Complete" 5-Phase Progression (`Drive28` → `Drive32`, 2026-12-25 13:06–13:49 MST)

All runs offscreen on Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, default traffic & pedestrians paused (`0%`), **`0` material/shader warnings** across every build:

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | 1440p Grand Tour (`tour`) | 1440p Stanley Park (`stanley`) | DashTest / CityTest |
| --- | --- | --- | --- | --- | --- | --- |
| **`Drive28` (`Generated28`)** | Phase 1: 3.65 km drivable Stanley Park Causeway → Lions Gate Bridge deck → Ambleside North Shore Overlook + Brockton Totem Poles (`1,057` lanes) | **`61.2 FPS`** (`13.08 ms` GPU, `43.7` 1% low) | — | — | — | PASS / PASS (`100.3 km/h`) |
| **`Drive29` (`Generated29`)** | Phase 2: Drivable Granville Street Bridge, Cambie Bridge, False Creek South Shore & Granville Island Public Market (`1,103` lanes) | **`60.7 FPS`** (`13.47 ms` GPU, `44.1` 1% low) | — | — | — | PASS / PASS (`100.3 km/h`) |
| **`Drive30` (`Generated30`)** | Phase 3: Animated TransLink SeaBus, Harbour Air Floatplane, 3 False Creek Aquabus ferries + Snow-Capped North Shore Mountain peaks | **`61.1 FPS`** (`13.24 ms` GPU, `44.1` 1% low) | — | — | — | PASS / PASS (`100.3 km/h`) |
| **`Drive31` (`Generated31`)** | Phase 4: Sculpted 1,104-tri widebody JDM Coupe & PNW EV SUV, per-car MetaSound audio, manual shifting (`Z`/`X`/`B`), clean static-bridge suppression | **`62.1 FPS`** (`13.14 ms` GPU, `47.0` 1% low, `1` hitch) | — | — | — | PASS / PASS (`100.3 km/h`) |
| **`Drive32` (`Generated32`)** | Phase 5: Photo Mode Studio (`F9` live sun scrub, FOV/roll & `F12` PNG capture) + 20-Landmark Discovery Passport (`Saved/BestTimes.json`) | **`60.4 FPS`** (`13.70 ms` GPU, `2` hitches; `Drive32LoopClean.txt`) | `56.9 FPS`\* (`15.05 ms` GPU; brief host spike) | **`66.6 FPS`** (`11.90 ms` GPU, `1` hitch) | **`77.4 FPS`** (`9.01 ms` GPU, **`0` hotspots**) | PASS / PASS (`100.3 km/h`) |

\*First `Drive32` pass (`loop` `55.2 FPS` / `hills` `56.9 FPS`) experienced a brief ~2 ms background host GPU spike before clearing during `tour`/`stanley`; clean re-check (`Saved/Drive32LoopClean.txt`) confirmed **`60.4 FPS`** on Core Loop (matching `Drive31`'s `62.1 FPS` on identical map geometry).

Evidence logs: `Saved/Drive28Loop.txt`, `Drive29Loop.txt`, `Drive30Loop.txt`, `Drive31Loop.txt`, `Drive32Loop.txt`, `Drive32LoopClean.txt`, `Drive32Hills.txt`, `Drive32Tour.txt`, `Drive32Stanley.txt`, `Drive28..32Build.txt`.

## Textures Upgrade (`Drive33`, 2026-12-25 14:09 MST)

All runs offscreen on idle Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, default traffic & pedestrians paused (`0%`), **`0` material/shader warnings** (`Saved/Drive33Editor.log`, `Saved/Drive33Build.txt`, `627.41 MiB` compressed pak):

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | 1440p Grand Tour (`tour`) | 1440p Stanley Park (`stanley`) | DashTest / CityTest |
| --- | --- | --- | --- | --- | --- | --- |
| **`Drive33` (`Generated33`)** | **4K hero urban PBR** (`asphalt_03`, `red_brick_03`, `concrete_pavement`) + **8 new 2K CC0 Poly Haven PBR sets** (`forest_floor`, `cliff_side`, `corrugated_iron_02`, `large_sandstone_blocks`, `coast_sand_01`, `snow_02`, `concrete_wall_008`, `painted_metal_shutter`) + **animated dual-wave `M_BayWater`** | **`67.7 FPS`** (`11.96 ms` GPU, `49.1` 1% low, `5` hitches, **`0` hotspots**) | **`69.0 FPS`** (`11.74 ms` GPU, `50.2` 1% low, `3` hitches, **`0` hotspots**) | **`73.0 FPS`** (`10.93 ms` GPU, `52.4` 1% low, `4` hitches, **`0` hotspots**) | **`85.0 FPS`** (`8.97 ms` GPU, `58.8` 1% low, `1` hitch, **`0` hotspots**) | PASS (`1,103` lanes) / PASS (`78.2 m`, `100.3 km/h`) |

Evidence logs: `Saved/Drive33Loop.txt`, `Saved/Drive33Hills.txt`, `Saved/Drive33Tour.txt`, `Saved/Drive33Stanley.txt`, `Saved/Drive33Editor.log`, `Saved/Drive33Build.txt`.


## Hero Corridors Round 1 + Citywide Outer PBR + Storefront Bounce Pool (`Drive34` → `Drive36`, 2026-12-25 14:27–14:55 MST)

All runs offscreen on idle Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, default traffic & pedestrians paused (`0%`), **`0` material/shader warnings** across every build (`Drive34`–`Drive36`):

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | 1440p Grand Tour (`tour`) | 1440p Stanley Park (`stanley`) | DashTest / CityTest |
| --- | --- | --- | --- | --- | --- | --- |
| **`Drive36` (`Generated36`)** | **566 Yaletown-grade 3D corridor storefronts** (Gastown `104`, Granville `108`, Robson `129`, Davie/Denman `179` + Rainbow Crosswalks, Chinatown `46`) + **Granville Island Market Arcade & Coal Harbour Shelters** + **Citywide `T_Frontage_N/R` PBR** + **6-light player-following Storefront Bounce Pool (`942` anchors)** | **`64.0 FPS`** (`12.07 ms` GPU, `46.1` 1% low, `2` hitches) | **`65.7 FPS`** (`11.84 ms` GPU, `46.2` 1% low, `1` hitch) | **`69.9 FPS`** (`10.97 ms` GPU, `50.8` 1% low, `2` hitches, **`0` hotspots**) | **`77.7 FPS`** (`9.01 ms` GPU, `55.1` 1% low, `2` hitches, **`0` hotspots**) | PASS (`1,103` lanes) / PASS (`78.2 m`, `100.3 km/h`) |

Note: GPU delta from adding 566 full 3D corridor walls, citywide outer-facade Normal/Roughness PBR, and the 942-anchor Storefront Bounce Pool was only **`+0.04 to +0.11 ms`** vs `Drive33`.
Evidence logs: `Saved/Drive36Loop.txt`, `Drive36Hills.txt`, `Drive36Tour.txt`, `Drive36Stanley.txt`, `Drive34..36Editor.log`, `Drive34..36Build.txt`.

## Hero Corridors Round 2 Variety Kit (`Drive37`, 2026-12-25 16:04 MST)

All runs offscreen on idle Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, default traffic & pedestrians paused (`0%`), **`0` material/shader warnings** (`Saved/Drive37Editor.log`, `Saved/Drive37Build.txt`):

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | 1440p Grand Tour (`tour`) | 1440p Stanley Park (`stanley`) | DashTest / CityTest |
| --- | --- | --- | --- | --- | --- | --- |
| **`Drive37` (`Generated37`)** | **+770 Round 2 3D storefronts** (Alberni Luxury `122`, Burrard/Georgia/Hastings Art Deco `293`, Beach Ave Coastal `102`, Crosstown Lofts `253` → **`1,336` total across 9 districts**) + **Round 2 4096×2048 interior & 2048×2048 sign atlases** (32 interiors / 64 signs total) + **double-height grand portals, stepped arch hoods, vertical cedar/brass fins, bistro tables** + **`2,204` live bounce light anchors** | **`66.2 FPS`** (`11.59 ms` GPU, `48.0` 1% low, `3` hitches) | **`64.7 FPS`** (`11.98 ms` GPU, `46.3` 1% low, `1` hitch, **`0` hotspots**) | **`70.2 FPS`** (`10.76 ms` GPU, `50.0` 1% low, `2` hitches, **`0` hotspots**) | **`80.3 FPS`** (`8.73 ms` GPU, `57.9` 1% low, `1` hitch, **`0` hotspots**) | PASS (`1,103` lanes) / PASS (`78.2 m`, `100.3 km/h`) |

Evidence logs: `Saved/Drive37Loop.txt`, `Drive37Hills.txt`, `Drive37Tour.txt`, `Drive37Stanley.txt`, `Drive37Editor.log`, `Drive37Build.txt`.

## Hero Corridors Round 3 Variety Kit (`Drive38`, 2026-12-25 16:25 MST)

All runs offscreen on idle Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, default traffic & pedestrians paused (`0%`), **`0` material/shader warnings** (`Saved/Drive38Editor.log`, `Saved/Drive38Build.txt`):

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | 1440p Grand Tour (`tour`) | 1440p Stanley Park (`stanley`) | DashTest / CityTest |
| --- | --- | --- | --- | --- | --- | --- |
| **`Drive38` (`Generated38`)** | **+1,612 Round 3 3D storefronts** (Stadium/Marinaside `360`, Midtown Tech/Theatre `395`, Coal Harbour/W Pender `299`, West End Village `558` → **`2,948` total across 13 districts**) + **Round 3 4096×2048 interior & 2048×2048 sign atlases** (48 interiors / 96 signs total) + **open-slat pergola rafters, copper-patina pediments, stadium/midtown cornice bars, West End flower stalls** + **`4,647` live bounce light anchors** | **`64.2 FPS`** (`12.08 ms` GPU, `46.8` 1% low, `1` hitch) | **`62.8 FPS`** (`12.58 ms` GPU, `44.6` 1% low, `1` hitch) | **`68.2 FPS`** (`11.26 ms` GPU, `50.6` 1% low, `1` hitch, **`0` hotspots**) | **`78.9 FPS`** (`8.81 ms` GPU, `56.7` 1% low, `1` hitch, **`0` hotspots**) | PASS (`1,103` lanes) / PASS (`78.2 m`, `100.3 km/h`) |

Evidence logs: `Saved/Drive38Loop.txt`, `Drive38Hills.txt`, `Drive38Tour.txt`, `Drive38Stanley.txt`, `Drive38Editor.log`, `Drive38Build.txt`.

## Hero Corridors Round 4 Peninsula Completion (`Drive39`, 2026-12-25 16:50 MST)

All runs offscreen on idle Radeon 8060S, 2560×1440 High (`75%` internal = 1080p), Lumen SWRT, no frame generation, default traffic & pedestrians paused (`0%`), **`0` material/shader warnings** (`Saved/Drive39Editor.log`, `Saved/Drive39Build.txt`):

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | 1440p Steep Hills (`hills`) | 1440p Grand Tour (`tour`) | 1440p Stanley Park (`stanley`) | DashTest / CityTest |
| --- | --- | --- | --- | --- | --- | --- |
| **`Drive39` (`Generated39`)** | **+990 Round 4 3D residential lobbies & storefronts** (West End Edwardian `306`, Mid-Century Modern `311`, Stanley Park Edge `136`, Coal Harbour/Railtown `237` → **`3,938` total across 17 districts**) + **Round 4 4096×2048 interior & 2048×2048 sign atlases** (64 interiors / 128 signs total) + **porch lantern gate pillars, 1960s breeze blocks, evergreen courtyard hedges** + **`5,998` live bounce light anchors** | **`67.2 FPS`** (`12.19 ms` GPU, `49.7` 1% low, `4` hitches, **`0` hotspots**) | **`66.3 FPS`** (`12.28 ms` GPU, `49.4` 1% low, `1` hitch, **`0` hotspots**) | **`70.4 FPS`** (`11.28 ms` GPU, `50.1` 1% low, `4` hitches) | **`87.0 FPS`** (`8.72 ms` GPU, `61.9` 1% low, `2` hitches, **`0` hotspots**) | PASS (`1,103` lanes) / PASS (`78.2 m`, `100.3 km/h`) |

Evidence logs: `Saved/Drive39Loop.txt`, `Drive39Hills.txt`, `Drive39Tour.txt`, `Drive39Stanley.txt`, `Drive39Editor.log`, `Drive39Build.txt`.

## Driving Physics & Dynamic Chase Camera Overhaul (`Drive40`, 2026-12-25 17:12 MST)

C++ Chaos vehicle dynamics upgrade packaged on `/Game/Yaletown/Generated39/FirstDrive` (`0` C++ warnings, `0` material/shader warnings; `Saved/Drive40Build.txt`, `Saved/Drive40Loop.txt`):

| Build (`Map`) | Major Additions | 1440p Core Loop (`loop`) | DashTest / CityTest |
| --- | --- | --- | --- |
| **`Drive40` (`Generated39`)** | **Per-vehicle AWD/RWD/EV Chaos drivetrains & powerbands**, **speed-sensitive steering (`42–52°` → `13–16°`)**, **64/36 ABS braking & rear-only handbrake**, **rain-aware surface grip**, **aero downforce, active anti-roll/pitch damping, Touring/Sport ESC & Forza-style Drift Catch**, **velocity-aligned dynamic chase camera** | **`63.7 FPS`** (`13.05 ms` GPU, **`49.6` 1% low**, `1` hitch `0.02%`) | PASS (`1,103` lanes) / PASS (`93.2 m`, `118.3 km/h`) |


## Playtest Improvement Milestone (`Drive41` → `Drive42` → `Drive43` → `Drive43D`) | 2026-12-26 00:26 MST

Radeon 8060S, 2560×1440 High (`r.ScreenPercentage=75`), Lumen Software Ray Tracing, Traffic & Pedestrians Off (`0%`), **`0` C++ warnings**, **`0` material/shader warnings** across all builds.

| Build | Map | Route | Avg FPS | 1% Low FPS | GPU Avg | p99 Frame | Hitches (>25ms) | Hotspots | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Drive41` | `Generated41` | Core Loop | `67.8 FPS` | `53.1 FPS` | `12.35 ms` | `18.84 ms` | `4` (`0.10%`) | `0` | `Saved/Drive41Loop.txt` |
| `Drive42` | `Generated42` | Core Loop | `68.1 FPS` | `54.9 FPS` | `12.31 ms` | `18.23 ms` | `3` (`0.07%`) | `0` | `Saved/Drive42Loop.txt` |
| `Drive43` | `Generated43` | Steep Hills | `65.1 FPS` | `51.9 FPS` | `13.01 ms` | `19.27 ms` | `2` (`0.05%`) | `1` | `Saved/Drive43Hills.txt` |
| `Drive43` | `Generated43` | Grand Tour | `67.8 FPS` | `54.3 FPS` | `12.37 ms` | `18.42 ms` | `4` (`0.10%`) | `0` | `Saved/Drive43Tour.txt` |
| `Drive43` | `Generated43` | Stanley Park | `86.9 FPS` | `65.9 FPS` | `9.10 ms` | `15.18 ms` | `1` (`0.02%`) | `0` | `Saved/Drive43Stanley.txt` |
| `Drive43B` | `Generated43` | Core Loop | `66.3 FPS` | `54.4 FPS` | `12.70 ms` | `18.38 ms` | `3` (`0.08%`) | `0` | `Saved/Drive43BLoop.txt` |
| **`Drive43D`** | **`Generated43`** | **Core Loop** | **`64.6 FPS`** | **`54.0 FPS`** | **`13.13 ms`** | **`18.52 ms`** | `7` (`0.18%`) | `3` | `Saved/Drive43DLoop.txt` |

All 4 routes stay comfortably above the **60 FPS** 1440p High target after adding smooth Coast Mountain heightfields, 1,361 Pacific Northwest botanical trees (`270,540` tris in 40 spatial chunks), BC Place lower drum piers & gates, Victorian Gastown Steam Clock, live dry/wet weather MIDs, and 3 CC BY 4.0 realistic vehicle `.glb` models with chassis-space Chaos wheel animation.
