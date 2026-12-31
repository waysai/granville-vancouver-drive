"""Run via Editor.ps1. Builds /Game/Yaletown/Generated31/FirstDrive (Phase 4 Vancouver Complete: High-Detail Sculpted Garage, Per-Car Audio/Physics, Manual Shifting & Clean Cambie/Granville Bridges)."""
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
DRIVE25 = True
DRIVE26 = True
DRIVE27 = True
DRIVE28 = True
DRIVE29 = True
DRIVE30 = True
DRIVE31 = True
OUTPUT_FOLDER = '/Game/Yaletown/Generated31'
exec(Path(__file__).with_name('generate.py').read_text(encoding='utf8'))
