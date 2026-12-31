"""Patch ISM & Nanite usage flags on existing Generated03 materials without touching the map."""
import unreal as u
lib = u.EditorAssetLibrary
folder = '/Game/Yaletown/Generated03'
for name, nanite in [('M_Slate', True), ('M_Awning', True), ('M_LampHead', False), ('M_SignalRed', False), ('M_RainStreak', False)]:
    m = u.load_asset(folder + '/' + name)
    assert m, f'Missing {name}'
    m.set_editor_property('used_with_instanced_static_meshes', True)
    if nanite:
        m.set_editor_property('used_with_nanite', True)
    assert lib.save_loaded_asset(m, False)
    u.log('Patched ISM flags on ' + name)
u.log('FIRSTDRIVE_OK patch_ism')
