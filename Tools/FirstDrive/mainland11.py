"""Generate Drive11 (/Game/Yaletown/Generated11/FirstDrive): landmarks, parallax towers, expanded heritage brick, street realism, and pole seam fixes."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True},
)
