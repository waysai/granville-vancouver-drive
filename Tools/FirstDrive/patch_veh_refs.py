"""Add hidden cook references for German Sedan meshes & MetaSound engine into Generated05/FirstDrive without rebuilding city."""
import unreal as u

level = '/Game/Yaletown/Generated05/FirstDrive'
world = u.EditorLoadingAndSavingUtils.load_map(level)
assert world, f'Failed to load {level}'
actors = u.get_editor_subsystem(u.EditorActorSubsystem)

existing = {a.get_actor_label() for a in actors.get_all_level_actors()}

sedan_refs = [
    ('_CookRef_SedanBody',        '/Game/Yaletown/Vehicle/SM_GermanSedan_Body'),
    ('_CookRef_SedanGlass',       '/Game/Yaletown/Vehicle/SM_GermanSedan_Glass'),
    ('_CookRef_SedanTrim',        '/Game/Yaletown/Vehicle/SM_GermanSedan_Trim'),
    ('_CookRef_SedanHeadLights',  '/Game/Yaletown/Vehicle/SM_GermanSedan_HeadLights'),
    ('_CookRef_SedanTailLights',  '/Game/Yaletown/Vehicle/SM_GermanSedan_TailLights'),
    ('_CookRef_SedanBrakeLights', '/Game/Yaletown/Vehicle/SM_GermanSedan_BrakeLights'),
]
for label, mesh_path in sedan_refs:
    if label in existing:
        continue
    sm = u.load_asset(mesh_path)
    assert sm, f'Missing {mesh_path}'
    a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -50000), u.Rotator(0, 0, 0))
    a.set_actor_label(label)
    c = a.static_mesh_component
    c.set_static_mesh(sm)
    c.set_collision_profile_name('NoCollision')
    c.set_editor_property('cast_shadow', False)
    a.set_actor_hidden_in_game(True)

if '_CookRef_MetaSoundEngine' not in existing:
    ms = u.load_asset('/Game/Yaletown/Audio/MS_GermanSedanEngine')
    assert ms, 'Missing /Game/Yaletown/Audio/MS_GermanSedanEngine'
    aa = actors.spawn_actor_from_class(u.AmbientSound, u.Vector(0, 0, -50000), u.Rotator(0, 0, 0))
    aa.set_actor_label('_CookRef_MetaSoundEngine')
    ac = aa.audio_component
    ac.set_sound(ms)
    ac.set_editor_property('auto_activate', False)

assert u.EditorLoadingAndSavingUtils.save_map(world, level)
u.log('FIRSTDRIVE_OK patch_veh_refs')
