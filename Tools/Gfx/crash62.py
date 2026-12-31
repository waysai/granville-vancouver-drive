"""Crash spark and glass materials in /Game/Yaletown/FX49 (cooked by name)."""
from pathlib import Path
import unreal as u
root = Path(u.Paths.project_dir()).resolve(); OUT = '/Game/Yaletown/FX49'
lib, tools, M, P = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools(), u.MaterialEditingLibrary, u.MaterialProperty


def material(name, **props):
    p = f'{OUT}/{name}'
    if lib.does_asset_exist(p): m = u.load_asset(p); M.delete_all_material_expressions(m)
    else: m = tools.create_asset(name, OUT, u.Material, u.MaterialFactoryNew())
    for k, v in props.items(): m.set_editor_property(k, v)
    return m


def node(m, cls, **props):
    n = M.create_material_expression(m, cls, -600, 0)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n


def wire(a, out, b, pin): assert M.connect_material_expressions(a, out, b, pin), (a, out, b, pin)


def custom(m, code, size, inputs):
    """HLSL node. inputs: name -> (node, output pin)"""
    n = node(m, u.MaterialExpressionCustom, code=code, output_type=getattr(u.CustomMaterialOutputType, f'CMOT_FLOAT{size}')); arr = []
    for k in inputs: i = u.CustomInput(); i.set_editor_property('input_name', k); arr.append(i)
    n.set_editor_property('inputs', arr)
    for k, (s, pin) in inputs.items(): wire(s, pin, n, k)
    return n


def scalar(m, name, v): return node(m, u.MaterialExpressionScalarParameter, parameter_name=name, default_value=v), ''
def vector(m, name, *v): return node(m, u.MaterialExpressionVectorParameter, parameter_name=name, default_value=u.LinearColor(*v, 1)), ''
def data(m, i): return node(m, u.MaterialExpressionPerInstanceCustomData, data_index=i), ''
def texobj(m, t): return node(m, u.MaterialExpressionTextureObject, texture=t, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS), ''
def out(n, prop): assert M.connect_material_property(n, '', prop)


m = material('M_Spark62', shading_model=u.MaterialShadingModel.MSM_UNLIT, used_with_instanced_static_meshes=True)
out(node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(60, 21, 4, 1)), P.MP_EMISSIVE_COLOR); assert lib.save_loaded_asset(m, False)
m = material('M_Shard62', used_with_instanced_static_meshes=True)
out(node(m, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(.42, .52, .52, 1)), P.MP_BASE_COLOR); out(node(m, u.MaterialExpressionConstant, r=.08), P.MP_ROUGHNESS)
out(node(m, u.MaterialExpressionConstant, r=1.0), P.MP_SPECULAR); assert lib.save_loaded_asset(m, False)
u.log('FIRSTDRIVE_OK crash62')
