"""Generate Drive12 (/Game/Yaletown/Generated12/FirstDrive): Phase 1 grounded outer streets, seawall, refined rain/headlights & 960 m super-chunk FPS recovery."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True},
)
