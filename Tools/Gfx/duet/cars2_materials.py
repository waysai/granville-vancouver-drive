# Run by import_duet2.py (its helpers are in scope). City vehicles, number plates, and player cars (hero2_materials.py).
# Floats per copy: 3 plate (2-127), 4 beacon on (above 1.5), 5 flash phase, 6 brake, 7 lights.
def plated(name, s, u0, v0):
    m, c, o, w, v = plain(name, s); x = u.load_asset(f'{O}/T_Car_Plates_BC'); assert x
    K.out(K.custom(m, f'''float2 q = (UV - float2({u0}, {v0})) / float2(.25, .0625); float2 dx = ddx(UV) * float2(.5, 1), dy = ddy(UV) * float2(.5, 1); float3 c = C;
if (P > 1.5 && q.x > 0 && q.x < 1 && q.y > 0 && q.y < 2) {{ float n = floor(P + .5); float2 cell = float2(fmod(n, 8), floor(n / 8)); c = Texture2DSampleGrad(Atlas, AtlasSampler, (cell + frac(q)) / float2(8, 16), dx, dy).rgb; }}
return c * lerp(1, .8, W);''', 3, C=(c[0], 'RGB'), W=w, UV=K.uv(m), P=own(m, 3, 0.), Atlas=K.tex(m, x)), P.MP_BASE_COLOR); K.save(m)
def lampuv(name, s, code):
    m, *_ = plain(name, s); e = samp(m, s, 'E')
    K.out(K.custom(m, code, 3, E=(e[0], 'RGB'), UV=K.uv(m), T=K.node(m, u.MaterialExpressionTime), N=K.param(m, 'NightFactor'), F=own(m, 4, 0.), H=own(m, 5, 0.), B=own(m, 6, 0.), L=own(m, 7, 1.)), P.MP_EMISSIVE_COLOR); K.save(m)
plated('M_Car_Trim', 'T_Car_Exterior', .75, .5); plated('M_CV_Trim', 'T_CV_Exterior', .25, .625)
K.save(plain('M_CV_Body', 'T_CV_Exterior', 0)[0]); dark('M_CV_Glass', 'T_CV_Exterior')
K.save(plain('M_CV_Wheel', 'T_CV_Wheel', fix='C *= .55; ')[0])
AMB = 'float a = step(.5, UV.x) * step(UV.x, .75) * step(UV.y, .25); '
lampuv('M_CV_GlowFront', 'T_CV_Lights', AMB + '''float n = saturate(N), warm = step(.5, UV.x) * step(.75, UV.y), sign = step(UV.x, .5) * step(.75, UV.y);
return E * lerp(L * lerp(lerp(.35, 7, n) * lerp(1, .2, a), lerp(1.5, 2, n), sign), lerp(.8, 2.6, n), warm);''')
lampuv('M_CV_GlowRear', 'T_CV_Lights', AMB + 'float n = saturate(N); return E * L * lerp(lerp(.12, 1.6, n) + B * lerp(3, 6, n), lerp(.05, .4, n), a);')
lampuv('M_CV_GlowBeacon', 'T_CV_Lights', '''float k = floor((UV.x - .5) * 8), t = frac(T * 1.2 + H);   // 0 red, 1 blue, 2 amber, 3 white
float q = k == 1 ? frac(t + .5) : t, twice = step(q, .5) * step(frac(q * 4), .55), turn = pow(saturate(cos(6.2832 * q)), 2);
return E * (.02 + step(1.5, F) * (k == 2 ? turn : twice) * lerp(3, 9, saturate(N)));''')
exec(open(R + 'Tools/Gfx/duet/hero2_materials.py', encoding='utf-8').read())
