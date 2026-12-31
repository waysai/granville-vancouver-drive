"""Inspect SportsCar BP, wheels, paint material, and IMCs for clean Yaletown tuning."""
import unreal as u
lines = []
for p in ['/Game/VehicleTemplate/Input/IMC_Vehicle_Default', '/Game/VehicleTemplate/Input/IMC_Vehicle_MouseLook']:
    imc = u.load_asset(p)
    lines.append(f'=== {p} ===')
    if imc:
        dkm = imc.get_editor_property('default_key_mappings')
        ms = dkm.get_editor_property('mappings') if dkm else []
        for m in ms:
            lines.append(f'  {m.action.get_name() if m.action else None} -> {m.key.export_text()}')

for p in ['/Game/VehicleTemplate/Blueprints/SportsCar/SportsCar_WheelsFront',
          '/Game/VehicleTemplate/Blueprints/SportsCar/SportsCar_WheelsRear']:
    cls = u.load_class(None, p + '.' + p.split('/')[-1] + '_C')
    lines.append(f'=== {p} ===')
    if cls:
        cdo = u.get_default_object(cls)
        for prop in ['friction_force_multiplier', 'cornering_stiffness', 'side_slip_modifier',
                     'suspension_max_raise', 'suspension_max_drop', 'suspension_damping_ratio',
                     'spring_rate', 'max_brake_torque', 'max_hand_brake_torque', 'slip_threshold']:
            try:
                lines.append(f'  {prop} = {cdo.get_editor_property(prop)}')
            except Exception as e:
                lines.append(f'  {prop} ERR: {e}')

mi = u.load_asset('/Game/Vehicles/SportsCar/Materials/MI_SportsCarBody')
lines.append('=== MI_SportsCarBody ===')
if mi:
    lines.append('  vector_params: ' + str([(vp.parameter_info.name, vp.parameter_value) for vp in mi.get_editor_property('vector_parameter_values')]))
    lines.append('  scalar_params: ' + str([(sp.parameter_info.name, sp.parameter_value) for sp in mi.get_editor_property('scalar_parameter_values')]))

bp_cls = u.load_class(None, '/Game/VehicleTemplate/Blueprints/SportsCar/BP_VehicleAdvSportsCar.BP_VehicleAdvSportsCar_C')
lines.append('=== BP_VehicleAdvSportsCar CDO ===')
if bp_cls:
    cdo = u.get_default_object(bp_cls)
    vmc = cdo.get_editor_property('vehicle_movement_component')
    lines.append(f'  vmc = {vmc}')
    if vmc:
        for prop in ['mass', 'chassis_height', 'drag_coefficient', 'downforce_coefficient', 'engine_setup', 'steering_setup']:
            try:
                lines.append(f'  vmc.{prop} = {vmc.get_editor_property(prop)}')
            except Exception as e:
                lines.append(f'  vmc.{prop} ERR: {e}')

from pathlib import Path
out = Path(u.Paths.project_dir()).resolve() / 'Saved/probe_veh.txt'
out.write_text('\n'.join(lines), encoding='utf8')
u.log('FIRSTDRIVE_OK probe_veh')
