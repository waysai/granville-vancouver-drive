"""Generate Drive13 (/Game/Yaletown/Generated13/FirstDrive): Phase 2 Granville Entertainment District Neon, Gastown Steam Clock & Brick Road, Robson Retail & Bus Shelters, West End Trees."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True},
)
