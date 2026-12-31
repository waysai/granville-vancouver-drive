"""Run via Editor.ps1. Builds /Game/Yaletown/Generated22/FirstDrive (Phase 1: Drivable 9.1 km Stanley Park Drive Loop & Prospect Point)."""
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
OUTPUT_FOLDER = '/Game/Yaletown/Generated22'
exec(Path(__file__).with_name('generate.py').read_text(encoding='utf8'))
