"""Generate Drive14 (/Game/Yaletown/Generated14/FirstDrive): Phase 3 widebody clearcoat German sedan, 155 outer curb-parked sedans, storm grates, bike racks & cafe patios."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True, 'DRIVE14': True},
)
