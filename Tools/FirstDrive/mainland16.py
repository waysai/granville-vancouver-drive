"""Generate Drive16 (/Game/Yaletown/Generated16/FirstDrive): Phase 1 Stanley Park Gateway, English Bay Beach & Inukshuk, Anchored Freighters & Lions Gate Bridge Horizon."""
import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).with_name('generate.py')),
    init_globals={'DOWNTOWN': True, 'FRONTS': True, 'PILOT': True, 'DRIVE11': True, 'DRIVE12': True, 'DRIVE13': True, 'DRIVE14': True, 'DRIVE15': True, 'DRIVE16': True, 'OUTPUT_FOLDER': '/Game/Yaletown/Generated16B'},
)
