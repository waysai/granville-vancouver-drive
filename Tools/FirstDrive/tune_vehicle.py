"""Tune vehicle paint (German sports sedan Daytona Graphite) and simcade Forza Horizon wet-street handling."""
import unreal as u

lib = u.EditorAssetLibrary

# 1. Repaint MI_SportsCarBody from orange to sleek metallic Daytona Graphite
mi = u.load_asset('/Game/Vehicles/SportsCar/Materials/MI_SportsCarBody')
assert mi, 'Missing MI_SportsCarBody'
u.MaterialEditingLibrary.set_material_instance_vector_parameter_value(
    mi, 'Paint Tint', u.LinearColor(0.14, 0.17, 0.22, 1.0))
assert lib.save_loaded_asset(mi, False)
u.log('Updated MI_SportsCarBody Paint Tint to Daytona Graphite')

# 2. Tune front & rear wheels for body roll, crisp turn-in, and progressive wet-street tail-out recovery
wheel_cfg = {
    '/Game/VehicleTemplate/Blueprints/SportsCar/SportsCar_WheelsFront': {
        'friction_force_multiplier': 2.65,
        'cornering_stiffness': 1150.0,
        'side_slip_modifier': 1.05,
        'suspension_max_raise': 13.0,
        'suspension_max_drop': 12.0,
        'suspension_damping_ratio': 0.42,
        'spring_rate': 185.0,
        'max_brake_torque': 4800.0,
        'max_hand_brake_torque': 6000.0,
        'slip_threshold': 28.0,
    },
    '/Game/VehicleTemplate/Blueprints/SportsCar/SportsCar_WheelsRear': {
        'friction_force_multiplier': 2.45,
        'cornering_stiffness': 980.0,
        'side_slip_modifier': 0.88,
        'suspension_max_raise': 13.0,
        'suspension_max_drop': 12.0,
        'suspension_damping_ratio': 0.42,
        'spring_rate': 185.0,
        'max_brake_torque': 2200.0,
        'max_hand_brake_torque': 7200.0,
        'slip_threshold': 45.0,
    },
}

for asset_path, props in wheel_cfg.items():
    bp = u.load_asset(asset_path)
    cls = u.load_class(None, asset_path + '.' + asset_path.split('/')[-1] + '_C')
    assert bp and cls, f'Missing {asset_path}'
    cdo = u.get_default_object(cls)
    for k, v in props.items():
        cdo.set_editor_property(k, v)
    assert lib.save_loaded_asset(bp, False)
    u.log('Tuned simcade wheel physics on ' + asset_path)

# 3. Tune sedan mass (~1680 kg German sports sedan weight)
car_path = '/Game/VehicleTemplate/Blueprints/SportsCar/BP_VehicleAdvSportsCar'
car_bp = u.load_asset(car_path)
car_cls = u.load_class(None, car_path + '.BP_VehicleAdvSportsCar_C')
assert car_bp and car_cls
car_cdo = u.get_default_object(car_cls)
vmc = car_cdo.get_editor_property('vehicle_movement_component')
if vmc:
    vmc.set_editor_property('mass', 1680.0)
    assert lib.save_loaded_asset(car_bp, False)
    u.log('Tuned BP_VehicleAdvSportsCar mass to 1680 kg')

u.log('FIRSTDRIVE_OK tune_vehicle')
