import unreal as u
from pathlib import Path
with (Path(u.Paths.project_saved_dir())/'probe.txt').open('w') as f:
    for cl,func in [('GeometryScript_MeshEdits','append_buffers_to_mesh'),('GeometryScript_NewAssetUtils','create_new_static_mesh_asset_from_mesh'),('GeometryScript_Normals','set_per_face_normals'),('GeometryScript_MeshNormals','set_per_face_normals'),('GeometryScriptSimpleMeshBuffers',''),('GeometryScriptCreateNewStaticMeshAssetOptions',''),('StaticMeshEditorSubsystem','set_collision_complexity'),('InputMappingContext','get_mappings')]:
        c=getattr(u,cl,None)
        print(cl,getattr(c,func,None).__doc__ if func else getattr(c,'__doc__',None),file=f)
    print([k for k in dir(u) if k.startswith('GeometryScript_')],file=f)
    game=u.load_class(None,'/Game/VehicleTemplate/Blueprints/BP_VehicleAdvGameMode.BP_VehicleAdvGameMode_C')
    if game:print('pawn',u.get_default_object(game).get_editor_property('default_pawn_class'),file=f)
    ctx=u.load_asset('/Game/VehicleTemplate/Input/IMC_Vehicle_Default')
    if ctx:
        print(dir(ctx),type(ctx.default_key_mappings),dir(ctx.default_key_mappings),dir(u.CollisionTraceFlag),file=f)
        try:
            for m in ctx.default_key_mappings.mappings:print(m.action.get_name(),m.key.export_text(),file=f)
        except Exception as e:print(e,file=f)
u.log('FIRSTDRIVE_OK')


