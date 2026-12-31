"""Runs the development game for a while so new shaders finish compiling before pictures: python warm.py [seconds] [console command]"""
import os, subprocess, sys, time
from pathlib import Path
root = Path(__file__).resolve().parents[2]; exe = Path(os.environ['USERPROFILE']) / 'Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
go = sys.argv[2] if len(sys.argv) > 2 else 'BugItGo -42126 -309883 -340 0 -169 0'
p = subprocess.Popen(f'"{exe}" "{root / "Granville.uproject"}" -game -unattended -NoSplash -NoSound -RenderOffscreen -windowed -ResX=1280 -ResY=720 -Weather=4 -ExecCmds="{go}" -abslog="{root / "Saved/Gfx/warm.log"}"')
time.sleep(float(sys.argv[1]) if len(sys.argv) > 1 else 60); p.kill(); p.wait(); print('warm')
