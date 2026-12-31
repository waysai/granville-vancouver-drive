"""Imports Saved/Gfx/sound/S_*.wav to /Game/Yaletown/Audio62. Run: Tools/FirstDrive/Editor.ps1 -Script Tools/Gfx/sound/import62.py"""
from pathlib import Path
import unreal as u
W = sorted((Path(u.Paths.project_dir()).resolve() / 'Saved/Gfx/sound').glob('S_*.wav')); OUT = '/Game/Yaletown/Audio62'; tasks = []
for w in W:
    t = u.AssetImportTask(); t.filename = str(w); t.destination_path = OUT; t.destination_name = w.stem; t.automated = t.replace_existing = True; t.save = False; tasks.append(t)
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks); n = 0
for w in W:
    s = u.load_asset(f'{OUT}/{w.stem}'); assert isinstance(s, u.SoundWave), w
    s.set_editor_property('looping', not any(k in w.stem for k in ('Hit_', 'Horn', 'Ship', 'Siren'))); assert u.EditorAssetLibrary.save_loaded_asset(s, False); n += 1
u.log(f'FIRSTDRIVE_OK sounds {n}')
