"""Lists what each material covers near the Robson, Water Street and Mainland pictures."""
import unreal as u, collections
u.EditorLoadingAndSavingUtils.load_map('/Game/Yaletown/Generated45/FirstDrive'); acc = collections.Counter()
for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
    for c in a.get_components_by_class(u.StaticMeshComponent):
        m = c.get_editor_property('static_mesh')
        if not m: continue
        b = m.get_bounding_box(); o = a.get_actor_location(); s = a.get_actor_scale3d()
        for name, (x, y) in dict(robson=(-12000, -104700), water=(97385, -108814), mainland=(5750, -5400)).items():
            if o.x + b.min.x * s.x - 500 < x < o.x + b.max.x * s.x + 500 and o.y + b.min.y * s.y - 500 < y < o.y + b.max.y * s.y + 500:
                for i in range(c.get_num_materials()):
                    q = c.get_material(i)
                    if q: acc[(name, q.get_path_name().split('.')[0], a.get_actor_label())] += 1
for k in sorted(acc): u.log('SHOPMAT ' + ' | '.join(k))
u.log('FIRSTDRIVE_OK shopmats')
