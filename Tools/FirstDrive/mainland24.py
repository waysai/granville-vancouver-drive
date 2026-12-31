"""Run via Editor.ps1. Builds /Game/Yaletown/Generated24/FirstDrive (Phase 3: Animated Expo Line SkyTrain & Civic Landmarks)."""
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
DRIVE24 = True
OUTPUT_FOLDER = '/Game/Yaletown/Generated24'
exec(Path(__file__).with_name('generate.py').read_text(encoding='utf8'))
