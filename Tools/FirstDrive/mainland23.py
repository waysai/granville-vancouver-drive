"""Run via Editor.ps1. Builds /Game/Yaletown/Generated23/FirstDrive (Phase 2: Drivable Burrard Street Bridge & Georgia/Dunsmuir Viaducts)."""
from pathlib import Path

DOWNTOWN = True
FRONTS = True
PILOT = True
DRIVE11 = True
DRIVE12 = True
DRIVE13 = True
DRIVE14 = True
DRIVE15 = True
DRIVE16 = True
DRIVE17 = True
DRIVE18 = True
DRIVE19 = True
DRIVE20 = True
DRIVE21 = True
DRIVE22 = True
DRIVE23 = True
OUTPUT_FOLDER = '/Game/Yaletown/Generated23'
exec(Path(__file__).with_name('generate.py').read_text(encoding='utf8'))
