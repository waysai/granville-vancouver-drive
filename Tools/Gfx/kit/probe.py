import unreal as u
O='/Game/Yaletown/KitProbe'; D=u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'Tools/PhotoAsset/Incoming/BuildingKit_Full/VancouverBuildingKit/FBX/'; n='SM_VBK_Ground_HeritageTimberShopfront_01'; C=u.GeometryScript_Collision
for tag,comb,hull in (('a',True,None),('b',False,None),('c',True,True),('d',True,False),('none',None,None)):
    t=u.AssetImportTask(); t.filename=D+n+'.fbx'; t.destination_path=O+tag; t.destination_name=n; t.automated=t.replace_existing=True
    if comb is not None:
        o=u.FbxImportUI(); o.import_mesh=True; o.import_materials=o.import_textures=False; o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH; o.automated_import_should_detect_type=False; m=o.static_mesh_import_data; m.set_editor_property('combine_meshes',comb); m.set_editor_property('auto_generate_collision',False)
        if hull is not None: m.set_editor_property('one_convex_hull_per_ucx',hull)
        t.options=o
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    for p in t.imported_object_paths:
        s=u.load_asset(p)
        if isinstance(s,u.StaticMesh): u.log(f'PROBE {tag} {p} shapes={C.get_simple_collision_shape_count(C.get_simple_collision_from_static_mesh(s))} tris={s.get_num_triangles(0)} text={s.get_editor_property("body_setup").get_editor_property("agg_geom").export_text()[:260]}')
    u.EditorAssetLibrary.delete_directory(O+tag)
u.log('FIRSTDRIVE_OK probe')
