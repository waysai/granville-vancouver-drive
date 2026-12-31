<div align="center">

<img src="media/hero-gastown.jpg" alt="A silver sedan on wet red brick beside the steam clock in Gastown at night, under string lights" width="100%">

# Granville: Vancouver Drive

**A rainy-night drive through Vancouver.**

Free-roam driving through a downtown Vancouver built from real map data. Made by Waylon in Unreal Engine 5.9.

[**Download for Windows**](../../releases/latest) · [**Watch the trailer**](#trailer) · [Controls](#controls) · [Places to go](#places-to-go) · [How it works](#how-it-works) · [Credits](CREDITS.md)

</div>

---

Rain taps the roof as you pull away from Mainland Street in Yaletown. Restaurant lights stretch across the wet road. Turn toward Gastown's brick streets, follow the water along False Creek, or head through Stanley Park and over Lions Gate Bridge.

There's no mission to fail and no finish line unless you want one. Pick a street and see where it takes you.

<div align="center">
<img src="media/drive.webp" alt="Animated clip: Robson Street in the rain, Gastown at dusk, a drift by the waterfront, and Lions Gate Bridge with sparks from the barrier" width="80%">
</div>

## Trailer

https://github.com/user-attachments/assets/2bd0ea82-5ed8-4ef1-8291-0c27728121c5

71 seconds, with sound. Everything in it was filmed in the game. The sharper 1080p version is in [Releases](../../releases/latest).

## What you can do

- **Drive six cars.** Sedans, coupes and SUVs, with rear-wheel and all-wheel drive. Switch any time with **V**.
- **Change how they feel.** Touring, Sport, Drift and Muscle handling. Rain cuts your grip, so the same corner drives differently in the wet.
- **Pick your sky.** Rainy night, drizzle, dusk, blue hour or a clear morning, or let a full day pass.
- **Share the road.** Cars, trolleybuses and pedestrians obey the lights at 116 crossings. Block the road for no reason and someone will honk.
- **Race the clock.** Four checkpoint circuits, speed traps, and best times that are saved.
- **Find 20 landmarks**, from the steam clock to the Lions Gate towers.
- **Take photos.** Fly a drone camera around the city.
- **Or do nothing.** Turn on cruise and let the car follow traffic around the block.

## Places to go

| | |
|:---:|:---:|
| ![Dark green coupe on Water Street at dusk](media/gastown-dusk.jpg)<br>**Gastown** · brick streets and string lights | ![Red coupe facing the lantern-lit gate](media/chinatown.jpg)<br>**Chinatown** · the gate over Pender Street |
| ![Driving toward the green bridge tower](media/lions-gate.jpg)<br>**Lions Gate Bridge** · out to the North Shore | ![Fast through glowing arches in the rain](media/robson-rain.jpg)<br>**Robson Street** · light arches and road spray |
| ![Downtown towers at sunset from the bridge](media/skyline-dusk.jpg)<br>**Burrard Bridge** · the skyline at sunset | ![White SUV on a forest road](media/suv-stanley-park.jpg)<br>**Stanley Park** · the coastal loop |
| ![Pink cherry trees along a West End street](media/cherry-blossoms.jpg)<br>**West End** · cherry blossoms | ![Neon and puddles on Granville Street](media/granville-street.jpg)<br>**Granville Street** · neon after rain |

All pictures, the clip and the trailer are from the game.

## By the numbers

| | | | |
|:---:|:---:|:---:|:---:|
| **100 km**<br>of lanes to drive | **1,822**<br>street-front buildings | **4,267**<br>shopfront sections | **116**<br>crossings with working lights |
| **20,018**<br>pieces of building detail | **1,300+**<br>trees | **241 km/h**<br>reached on Burrard Bridge | **0 of 529**<br>traffic crossings on a red light |

- **The first map script to this release took one week**, from 24 to 31 December 2026, and more than 60 numbered builds.
- **Driving every lane once would take about two hours** at 50 km/h.
- **There's three times more code for building Vancouver than for driving in it:** about 33,000 lines of Python against 10,000 lines of C++.
- **Three AIs took turns building it.** Claude, Codex and Google Antigravity shared one folder and left each other handoff notes.

## Play on Windows

1. Download `Granville-Vancouver-Drive-Windows.zip` from [**Releases**](../../releases/latest).
2. Extract **the whole ZIP** to a folder.
3. Run `Granville.exe`. You don't need Unreal Engine.

Windows may say the publisher is unknown, because the game isn't signed. If the game doesn't start, run `Engine\Extras\Redist\en-us\vc_redist.x64.exe` from the extracted folder. It's Microsoft's standard runtime.

**What you need:** 64-bit Windows with a DirectX 12 graphics card, and about 2 GB of free space. The game has only been tested on one PC: a Ryzen AI Max+ 395 with Radeon 8060S graphics. There it averaged about 64 FPS at 1440p on a rainy city loop with traffic, measured with sound off. Slower PCs can lower the graphics preset under **Esc**.

> **This is an early preview.** Expect rough edges. See [known issues](#known-issues).

## Controls

| Driving | Keyboard | Controller |
|---|---|---|
| Accelerate / brake and reverse | **W** / **S** or arrows | Right / left trigger |
| Steer | **A** **D** or arrows | Left stick |
| Handbrake | **Space** | Left shoulder |
| Horn | **F** | Press left stick |
| Back onto the road | **R** | D-pad up |
| Shift down / up, or back to automatic | **Z** / **X**, **B** | |
| Lights, turn signals | **L**, **Q** / **E** | |

| Everything else | Keyboard |
|---|---|
| Change car / paint / handling | **V** / **P** / **H** |
| Change camera | **C** |
| Change weather / 24-hour sky | **F6** / **T** |
| Travel to another district | **F7** |
| Cruise with traffic | **F8** |
| Navigation / checkpoint circuits | **N** / **G** |
| Photo drone, then take a photo | **F9**, **F12** |
| Less or more traffic / people | **[** **]** / **-** **=** |
| Mute / hide the dials | **M** / **F3** |
| Settings / all controls | **Esc** / **F1** |

## How it works

**The map is real data.** Python tools turn City of Vancouver streets and building outlines, plus Canada's laser height survey, into roads, hills and buildings at their true positions. Landmarks, shopfronts and trees are modelled on top. The street network has 1,103 lanes. [Map tools](Tools/Downtown)

**The traffic follows rules.** Drivers and walkers share the same 36-second light cycle, and right of way applies everywhere else. In the last automated run, traffic made 529 crossings and none on red. [Street rules](Source/Granville/YaletownStreetRules.cpp) · [Traffic](Source/Granville/YaletownWorldManager.cpp)

**The cars are tuned to slide.** The handling sits on Unreal's Chaos Vehicles: steering that eases off with speed, grip that drops in the rain, and help catching a slide without taking it away from you. [Handling](Source/Granville/YaletownVehicleRigComponent.cpp)

**The sound follows what's near you.** Engines blend real recordings with a synthesised motor. Gulls and boats fade in by the water, and rain sounds different from the driver's seat. [Sound](Source/Granville/YaletownAudioComponent.cpp)

### What's in this repository

About 10,000 lines of C++ game code, 33,000 lines of Python city tools, and the map data. The 4.5 GB of Unreal models, textures and levels isn't included, so **you can read the code here but can't rebuild the game from it**. To play, use the download.

## Known issues

- Construction sites have no collision, so you drive straight through them.
- The shoreline is close to the real one, not exact. You can drive into the water; press **R** to get back.
- Some places are simplified, and shop interiors are pictures behind glass.
- SkyTrain's sound is a tram recording.
- Cruise mode can lightly bump other cars.

Found something else? [Open an issue](../../issues) with the street name and what happened.

## Credits

Made by Waylon, with Claude, Codex and Google Antigravity as AI development partners. Many of the 3D models were made with Claude in Blender.

Map data: contains information licensed under the [Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/) and the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada), and © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The combined street network is available under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

Sedan, coupe and SUV models by [vinish.dev](https://vinish.dev/free-3d-models/), CC BY 4.0, modified. Textures from Poly Haven and sounds from BigSoundBank, both CC0. Full list in [CREDITS.md](CREDITS.md).

The game's own code and art are © 2026 Waylon, all rights reserved. You're welcome to play the game and read the code, but please don't copy, change or reuse the code or art without permission. Map data and third-party work keep their own licences.

This is an independent project. It isn't affiliated with or endorsed by the City of Vancouver, TransLink, or any business or venue whose name appears in the game.

Granville: Vancouver Drive uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere. Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved.
