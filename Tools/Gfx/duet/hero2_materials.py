# Run by import_duet2.py after cars2_materials.py (its helpers are in scope). The extra player cars: normal meshes, so parameters instead of floats per copy.
# YaletownVehicleRigComponent sets Tint, Wetness, ColL, ColR, TurnL, TurnR, Reverse and Dash.
def hvec(m, n, v=(0, 0, 0)): return K.node(m, u.MaterialExpressionVectorParameter, parameter_name=n, default_value=u.LinearColor(*v, 1))
def hero(name, s, code='', **props):
    m, c, o, w, v = plain(name, s, ism={}, **props)
    if code: K.out(K.custom(m, code, 3, C=(c[0], 'RGB'), T=hvec(m, 'Tint', (1, 1, 1)), W=w), P.MP_BASE_COLOR)
    return m, c, o
m, c, o = hero('M_Hero_Body', 'T_Hero_Exterior', 'return C * T * lerp(1, .92, W);', shading_model=u.MaterialShadingModel.MSM_CLEAR_COAT)
K.out(K.const(m, 1.), P.MP_CUSTOM_DATA0); K.out(K.const(m, .04), P.MP_CUSTOM_DATA1); K.save(m)
K.save(hero('M_Hero_Trim', 'T_Hero_Exterior')[0])
K.save(hero('M_Hero_Wheel', 'T_Hero_Wheel', 'return C * lerp(1, T, smoothstep(.45, .65, C.g)) * lerp(1, .85, W);')[0])   # only the light rim and caliper paint takes the tint, not tyres and discs
m, c, o = hero('M_Hero_Interior', 'T_Hero_Interior', 'return C;'); K.out((o[0], 'G'), P.MP_ROUGHNESS); K.save(m)   # stays dry
m, c, o = hero('M_Hero_GlowDash', 'T_Hero_Interior', 'return C;'); K.out((o[0], 'G'), P.MP_ROUGHNESS); e = samp(m, 'T_Hero_Interior', 'E')
K.out(K.custom(m, 'return E * D;', 3, E=(e[0], 'RGB'), D=K.param(m, 'Dash')), P.MP_EMISSIVE_COLOR); K.save(m)
for name in ('M_Hero_GlowFront', 'M_Hero_GlowRear'):   # local +X is the car's left
    m, c, o = hero(name, 'T_Hero_Lights'); e = samp(m, 'T_Hero_Lights', 'E')
    K.out(K.custom(m, '''float k = max(E.r, max(E.g, E.b)), left = step(0, X.x), amber = step(E.b * 3, E.r) * step(E.r * .2, E.g) * step(.02, k);
return k * lerp(lerp(CR, CL, left), lerp(TR, TL, left), amber) + RV * step(k, .02) * step(.5, C.g);''', 3, E=(e[0], 'RGB'), C=(c[0], 'RGB'), X=K.node(m, u.MaterialExpressionLocalPosition),
        CL=hvec(m, 'ColL'), CR=hvec(m, 'ColR'), TL=hvec(m, 'TurnL'), TR=hvec(m, 'TurnR'), RV=K.param(m, 'Reverse', 0.)), P.MP_EMISSIVE_COLOR); K.save(m)
m = K.material('M_Hero_Glass', blend_mode=u.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING); c = samp(m, 'T_Hero_Exterior', 'BC')
K.out(K.custom(m, 'return C * .5;', 3, C=(c[0], 'RGB')), P.MP_BASE_COLOR); K.out(K.const(m, .06), P.MP_ROUGHNESS); K.out(K.const(m, 1.), P.MP_SPECULAR)
K.out(K.custom(m, 'return lerp(A, max(A, .92), F);', 1, A=(c[0], 'A'), F=K.node(m, u.MaterialExpressionFresnel, exponent=3., base_reflect_fraction=0.)), P.MP_OPACITY); K.save(m)
