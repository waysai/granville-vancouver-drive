"""Generate Drive21 (/Game/Yaletown/Generated21/FirstDrive): Phase 6 Radius-Streamed Downtown Traffic, TransLink Trolleybuses, Yellow Vancouver Cabs & Streamed Rain Pedestrians."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True, 'DRIVE14': True, 'DRIVE15': True, 'DRIVE16': True, 'DRIVE17': True, 'DRIVE18': True, 'DRIVE19': True, 'DRIVE20': True, 'DRIVE21': True},
)
