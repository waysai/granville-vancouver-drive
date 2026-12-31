"""Quick material-only refresh: GFX_MATS=Generated47 rewrites the building materials in that map's folder."""
import os, sys, unreal as u
sys.path.insert(0, u.Paths.project_dir() + 'Tools/Gfx/variety'); import kit as K
K.OUT = '/Game/Yaletown/' + os.environ['GFX_MATS']; K.building()
if K.lib.does_asset_exist(K.OUT + '/M_Trim47'): K.trim()
u.log('FIRSTDRIVE_OK mats')
