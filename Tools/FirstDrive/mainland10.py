"""Generate a separate pilot map using the existing city and six local mesh overrides."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('generate.py')),init_globals={'DOWNTOWN':True,'FRONTS':True,'PILOT':True})
