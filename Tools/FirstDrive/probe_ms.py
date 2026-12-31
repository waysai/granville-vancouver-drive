"""Inspect BP_VehicleAdvSportsCar components (cameras, spring arms, mesh slots) and MetaSounds Python/Engine APIs."""
import unreal as u
from pathlib import Path

lines = []
bp_cls = u.load_class(None, '/Game/VehicleTemplate/Blueprints/SportsCar/BP_VehicleAdvSportsCar.BP_VehicleAdvSportsCar_C')
cdo = u.get_default_object(bp_cls)
lines.append('=== BP_VehicleAdvSportsCar CDO properties ===')
for prop in ['back_spring_arm', 'back_camera', 'front_spring_arm', 'front_camera', 'mesh', 'vehicle_movement_component']:
    try:
        v = cdo.get_editor_property(prop)
        lines.append(f'  {prop} = {v}')
    except Exception as e:
        lines.append(f'  {prop} ERR: {e}')

# Check SCS (SimpleConstructionScript) components on BP_VehicleAdvPawnBase and BP_VehicleAdvSportsCar
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
for bp_path in ['/Game/VehicleTemplate/Blueprints/BP_VehicleAdvPawnBase', '/Game/VehicleTemplate/Blueprints/SportsCar/BP_VehicleAdvSportsCar']:
    bp = u.load_asset(bp_path)
    lines.append(f'=== Subobjects of {bp_path} ===')
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    for h in handles:
        d = sub.k2_find_subobject_data_from_handle(h)
        obj = u.SubobjectDataBlueprintFunctionLibrary.get_object(d)
        lines.append(f'  {u.SubobjectDataBlueprintFunctionLibrary.get_variable_name(d)} -> {type(obj).__name__ if obj else None}')

# Check SKM_SportsCar material slots & bones
skm = u.load_asset('/Game/Vehicles/SportsCar/SKM_SportsCar')
lines.append('=== SKM_SportsCar materials ===')
if skm:
    for m in skm.get_editor_property('materials'):
        lines.append(f'  slot={m.material_slot_name} mat={m.material_interface.get_name() if m.material_interface else None}')

# Check MetaSound classes available in UE Python
ms_classes = [n for n in dir(u) if 'MetaSound' in n or 'Metasound' in n]
lines.append('=== MetaSound classes in unreal module ===')
lines.append(str(ms_classes[:40]))

(Path(u.Paths.project_dir()).resolve() / 'Saved/probe_ms.txt').write_text('\n'.join(lines), encoding='utf8')
u.log('FIRSTDRIVE_OK probe_ms')
