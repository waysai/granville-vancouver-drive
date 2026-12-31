"""Generate Drive18 (/Game/Yaletown/Generated18/FirstDrive): Phase 3 Citywide Double Yellow Centerlines, White Lane Dividers, Outer Crosswalks, 14 District-Tinted Lights & 5-Preset Skies."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True, 'DRIVE14': True, 'DRIVE15': True, 'DRIVE16': True, 'DRIVE17': True, 'DRIVE18': True},
)
