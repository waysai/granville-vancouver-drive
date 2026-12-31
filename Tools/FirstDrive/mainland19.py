"""Generate Drive19 (/Game/Yaletown/Generated19/FirstDrive): Phase 4 Live Animated Cockpit, Digital Dash, Hot Brake Rotors, Sensory Camera Feel, 6 Live Clear Coat Paints & Multi-Color Parked Fleet."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True, 'DRIVE14': True, 'DRIVE15': True, 'DRIVE16': True, 'DRIVE17': True, 'DRIVE18': True, 'DRIVE19': True},
)
