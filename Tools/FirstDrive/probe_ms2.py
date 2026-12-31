"""Probe wheel/chassis bounds on BP_VehicleAdvSportsCar and MetaSoundBuilderSubsystem methods."""
import unreal as u
from pathlib import Path

lines = []
# 1. Exact bounds of SM_SportsCar and wheel subobject relative transforms
sm_car = u.load_asset('/Game/Vehicles/SportsCar/SM_SportsCar')
if sm_car:
    b = sm_car.get_bounds()
    lines.append(f'SM_SportsCar bounds: origin={b.origin}, box_extent={b.box_extent}')
sm_whl = u.load_asset('/Game/Vehicles/SportsCar/SM_SportsCar_Wheel')
if sm_whl:
    b = sm_whl.get_bounds()
    lines.append(f'SM_SportsCar_Wheel bounds: origin={b.origin}, box_extent={b.box_extent}')

sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
bp = u.load_asset('/Game/VehicleTemplate/Blueprints/SportsCar/BP_VehicleAdvSportsCar')
for h in sub.k2_gather_subobject_data_for_blueprint(bp):
    d = sub.k2_find_subobject_data_from_handle(h)
    name = str(u.SubobjectDataBlueprintFunctionLibrary.get_variable_name(d))
    obj = u.SubobjectDataBlueprintFunctionLibrary.get_object(d)
    if obj and any(k in name for k in ('Wheel', 'Chasis', 'SpringArm', 'Camera', 'Headlight')):
        try:
            loc = obj.get_editor_property('relative_location')
            rot = obj.get_editor_property('relative_rotation')
            extra = ''
            if 'SpringArm' in name:
                extra = f" len={obj.get_editor_property('target_arm_length')} lag={obj.get_editor_property('enable_camera_lag')}"
            lines.append(f'  {name}: loc={loc}, rot={rot}{extra}')
        except Exception as e:
            lines.append(f'  {name}: {e}')

# 2. Probe MetaSoundBuilderSubsystem methods & node search
msb = u.get_engine_subsystem(u.MetaSoundBuilderSubsystem)
lines.append('=== MetaSoundBuilderSubsystem ===')
lines.append('  methods: ' + str([m for m in dir(msb) if not m.startswith('_')]))
lines.append('=== MetaSoundSourceBuilder ===')
if hasattr(u, 'MetaSoundSourceBuilder'):
    lines.append('  methods: ' + str([m for m in dir(u.MetaSoundSourceBuilder) if not m.startswith('_')]))
lines.append('=== MetaSoundEditorSubsystem ===')
mse = u.get_editor_subsystem(u.MetaSoundEditorSubsystem)
if mse:
    lines.append('  methods: ' + str([m for m in dir(mse) if not m.startswith('_')]))

# Test creating a quick in-memory MetaSoundSourceBuilder to verify node class names
try:
    sb, on_play, on_fin, outs, res = msb.create_source_builder(
        'TestEngine', u.MetaSoundOutputAudioFormat.MONO, False)
    lines.append(f'  create_source_builder res={res}, outs={len(outs)}')
    for nname in [('UE', 'Saw', 'Audio'), ('UE', 'Sine', 'Audio'), ('UE', 'Triangle', 'Audio'),
                  ('UE', 'Biquad Filter', 'Audio'), ('UE', 'Multiply', 'Float'), ('UE', 'Multiply', 'Audio'),
                  ('UE', 'Add', 'Float'), ('UE', 'Add', 'Audio'), ('UE', 'Map Range', 'Float'),
                  ('UE', 'Audio Mixer (Mono, 4)', ''), ('UE', 'Mono Mixer (3)', '')]:
        cn = u.MetasoundFrontendClassName(namespace=nname[0], name=nname[1], variant=nname[2])
        nh, nres = sb.add_node_by_class_name(cn, 1)
        lines.append(f'  node {nname} -> {nres}')
except Exception as e:
    lines.append(f'  builder test ERR: {e}')

(Path(u.Paths.project_dir()).resolve() / 'Saved/probe_ms2.txt').write_text('\n'.join(lines), encoding='utf8')
u.log('FIRSTDRIVE_OK probe_ms2')
