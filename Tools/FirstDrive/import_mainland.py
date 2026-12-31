"""Import the original Mainland pilot surface kit. The photographs stay outside UE."""
import json,unreal as u
from pbr_shaders import _const,_binary
def install(root,folder,mesh,spawn,material):
    src=root/'Tools/Mainland'
    payload=json.loads((src/'mainland.json').read_text())
    lib=u.EditorAssetLibrary
    tools=u.AssetToolsHelpers.get_asset_tools()
    edit=u.MaterialEditingLibrary
    if not lib.does_asset_exist(folder+'/T_Mainland'):
        task=u.AssetImportTask()
        task.filename=str(src/'T_Mainland.png')
        task.destination_path=folder
        task.destination_name='T_Mainland'
        task.automated=True
        task.save=True
        tools.import_asset_tasks([task])
    tex=u.load_asset(folder+'/T_Mainland')
    assert tex
    tex.set_editor_property('never_stream',True)
    assert lib.save_loaded_asset(tex,False)
    colors={'Oxide':(.34,.079,.041),'Russet':(.48,.17,.081),'Lime':(.61,.49,.34),'Steel':(.03,.049,.057),
            'Umber':(.14,.053,.027),'Shadow':(.011,.016,.019),'Pearl':(.51,.52,.47),'Brass':(.67,.395,.106),
            'Walnut':(.19,.086,.04),'Wine':(.44,.016,.026),'Glow':(1,.56,.22),'Leaf':(.049,.19,.086)}
    def surface(k):
        if k=='Brick':return material(k)
        if k=='Interior':
            p=folder+'/M_Dining_Parallax'
            if lib.does_asset_exist(p):return u.load_asset(p)
            return u.load_asset('/Game/Yaletown/Generated09B/M_Dining')
        name='M_Pilot_'+k
        if lib.does_asset_exist(folder+'/'+name):return u.load_asset(folder+'/'+name)
        mat=tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
        def plug(node,tag):assert edit.connect_material_property(node,'',getattr(u.MaterialProperty,'MP_'+tag))
        if k in colors:
            mat.set_editor_property('two_sided',True)
            rgb=edit.create_material_expression(mat,u.MaterialExpressionConstant3Vector,-620,-160)
            rgb.set_editor_property('constant',u.LinearColor(*colors[k],1))
        else:
            rgb=edit.create_material_expression(mat,u.MaterialExpressionTextureSample,-620,-160)
            rgb.set_editor_property('texture',tex)
        plug(rgb,'BASE_COLOR')
        power={'Glass':.56,'Plaque':1.6,'Glow':3.7,'Lime':.046,'Wine':.21,'Leaf':.12}.get(k,.044)
        plug(_binary(mat,u.MaterialExpressionMultiply,rgb,_const(mat,power,-440,184),-180,140),'EMISSIVE_COLOR')
        plug(_const(mat,{'Glass':.16,'Brass':.25,'Steel':.3}.get(k,.68),-180,260),'ROUGHNESS')
        if k in ('Brass','Steel'):plug(_const(mat,.61,-180,337),'METALLIC')
        assert lib.save_loaded_asset(mat,False)
        return mat
    for k,d in payload['meshes'].items():
        c=spawn(u.StaticMeshActor,'Mainland_'+k).static_mesh_component
        c.set_static_mesh(mesh(folder+'/SM_Pilot_'+k,k,d,False))
        c.set_material(0,surface(k))
        c.set_collision_profile_name('NoCollision')
        for tag in ['cast_shadow','affect_distance_field_lighting','visible_in_ray_tracing']:
            c.set_editor_property(tag,False)
    u.log('MAINLAND_OK '+str(payload['stats']))
    return payload['patch']
