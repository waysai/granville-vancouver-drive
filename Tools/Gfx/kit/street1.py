# First test street (Generated50Kit): the original 40 pieces. Run by layer_kit.py, which supplies piece, block, level and the rest.
# A: Gastown brick warehouse, 4 bays, 3 upper floors
x0, x1 = 18., 34.; z, lo = level(x0, x1, W, W + 14); note['A'] = (z, lo); H = z + 4.6 + 11.4; block('A', x0, x1, W, W + 14, lo - 1, H, 0, (.62, .36, .30))
for i, s in enumerate(('HeritageTimberShopfront', 'CafeFrontFoldingWindows', 'RestaurantFront', 'HeritageTimberShopfront')): piece('Ground_' + s, x0 + 2 + 4 * i, W, z, paint={'Body': (.14, .20, .34)} if i == 3 else None); piece('Trim_SimpleBrickCornice', x0 + 2 + 4 * i, W, z + 4.6)
piece('Trim_FabricAwning4m', x0 + 6, W, z)
for f, s in enumerate(('ArchedBrick', 'HeritageSash', 'WarehouseGrid')):
    zf = z + 4.6 + 3.8 * f
    for i in range(4): piece('Window_' + s, x0 + 2 + 4 * i, W, zf)
    for k in range(5): piece('Trim_BrickPierOneFloor', x0 + .33 + 4 * k - (.66 if k == 4 else 0), W, zf)
for i, s in enumerate(('BottomLadder', 'Middle', 'Top')): piece('Balcony_FireEscape' + s, x1 - 2, W, z + 5.35 + 3.8 * i)
piece('Trim_CorniceOutsideCorner', x0, W, H, 90); piece('Trim_CorniceOutsideCorner', x1, W, H)
for i in (4, 8, 12): piece('Trim_DeepBracketedCornice', x0 + i, W, H)
piece('Roof_WoodenWaterTank', x0 + 11, W + 8, H); piece('Roof_VentPipeCluster', x0 + 4, W + 5, H); piece('Roof_SmallAC', x0 + 7, W + 4, H)
# B: mixed main-street block, 3 bays, 2 upper floors: recessed balconies, bay windows, mid-century strips
x0, x1 = 38., 50.; z, lo = level(x0, x1, W, W + 14); note['B'] = (z, lo); H = z + 4.6 + 7.6; block('B', x0, x1, W, W + 14, lo - 1, H + .9, 2, (.80, .74, .64))
for i, s in enumerate(('RestaurantFront', 'RollerShutterBay', 'ParkadeEntrance')): piece('Ground_' + s, x0 + 2 + 4 * i, W, z)
for f in (0, 1): piece('Balcony_ChinatownRecessedBalcony', x0 + 2, W, z + 4.6 + 3.8 * f); piece('Window_BayWindowMiddle', x0 + 6, W, z + 5.15 + 3.8 * f - .55); piece('Window_MidCenturyStrip', x0 + 10, W, z + 4.6 + 3.8 * f)
piece('Window_BayWindowBottomBracket', x0 + 6, W, z + 4.05); piece('Window_BayWindowTopCap', x0 + 6, W, H); piece('Trim_StoneCornice', x0 + 2, W, H); piece('Trim_StoneCornice', x0 + 10, W, H); piece('Trim_FabricAwning3m', x0 + 2, W, z)
# C: glass condo tower on a commercial base
x0, x1 = 54., 66.; z, lo = level(x0, x1, W, W + 14); note['C'] = (z, lo); PH = z + 4.6; TH = PH + 9 * 2.8; block('Cbase', x0, x1, W, W + 14, lo - 1, PH, 7, (.6, .6, .6)); block('Ctower', x0, x1, W + .01, W + 12, PH, TH, 7, (.30, .31, .33))
for x, s in ((2, 'ModernGlassShopfront'), (6, 'OfficeLobbyEntrance'), (9.5, 'CondoLobbyEntrance')): piece('Ground_' + s, x0 + x, W, z)
piece('Trim_SteelGlassCanopy', x0 + 6, W, z)
for f in range(9):
    zf = PH + 2.8 * f
    for i in range(4): piece('Window_CondoFloorToCeiling', x0 + 1.5 + 3 * i, W, zf)
    for i in range(4): piece('Window_CondoFloorToCeiling', x1, W + 1.5 + 3 * i, zf, -90) if i < 4 else None
    if f: piece('Balcony_GlassCorner', x1, W, zf) if f % 2 else None; piece('Balcony_' + ('GlassRail', 'SolidConcrete', 'MetalBar')[f % 3], x0 + 1.5, W, zf); piece('Balcony_' + ('GlassRail', 'SolidConcrete', 'MetalBar')[f % 3], x0 + 4.5, W, zf)
piece('Roof_StairElevatorBox', x0 + 8, W + 7, TH); piece('Roof_LargeRooftopAC', x0 + 3, W + 8, TH); piece('Roof_DuctRun', x0 + 3, W + 5, TH)
# D: roof and wall equipment at eye level
gz = lambda x, w: next(v for v in (ground(x, w),) if v is not None); x0 = 69.; z, lo = level(x0, x0 + 10, W, W + 12); block('Dpad', x0, x0 + 10.5, W - 1, W + 14, lo - 1, z + .05, 7, (.5, .5, .5)); block('Dwall', x0, x0 + 10.5, W + 14, W + 14.4, lo - 1, z + 4.5, 2, (.7, .68, .62)); note['D'] = (z, lo); z += .05
piece('Roof_GasMeterCluster', x0 + 2, W + 14, z); piece('Roof_DownpipeSet', x0 + 4.5, W + 14, z)
for s, x, w in (('LargeRooftopAC', 2.4, .5), ('SmallAC', 6, .5), ('VentPipeCluster', 8.8, .5), ('DuctRun', 2.6, 4), ('WoodenWaterTank', 7.5, 5), ('StairElevatorBox', 7.5, 10.5)): piece('Roof_' + s, x0 + x, W + w, z)
