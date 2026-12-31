"""Generate Drive17 (/Game/Yaletown/Generated17/FirstDrive): Phase 2 Skyline Crowns, Surveyed Hero Spires, Waterfront Marinas & Canada Place Neighbor Podiums."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True, 'DRIVE14': True, 'DRIVE15': True, 'DRIVE16': True, 'DRIVE17': True},
)
