"""Generate Drive20 (/Game/Yaletown/Generated20/FirstDrive): Phase 5 Live GPS Dijkstra Router (N), Free-Roam Photo Drone Mode (F9) & Grand Downtown Tour Benchmark."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True, 'DRIVE14': True, 'DRIVE15': True, 'DRIVE16': True, 'DRIVE17': True, 'DRIVE18': True, 'DRIVE19': True, 'DRIVE20': True},
)
