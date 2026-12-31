"""Generate Drive15 (/Game/Yaletown/Generated15/FirstDrive): Phase 4 Complete 360 Vancouver Skyline (Canada Place 5 Sails, Harbour Centre UFO, North Shore Mountains) + Pacific Sunset Dusk & Neon Drizzle Skies."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True, 'DRIVE14': True, 'DRIVE15': True},
)
