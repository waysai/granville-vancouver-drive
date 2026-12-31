# Second test street (Generated51Kit): all 26 bonus pieces, filled out with a few of the original 40. Run by layer_kit.py, which supplies piece, block, level and the rest.
CREAM, SIDING = (.84, .80, .70), (.46, .55, .60)
# B: stone theatre, bank and hotel, 6 m of it set back 4 m, 3 upper floors
x0, xc, x1, wb = 18., 24., 32., W + 4; z, lo = level(x0, x1, W, W + 14); note['B'] = (z, lo); H = z + 4.6 + 8.4; block('Bback', x0, xc + 1, wb, W + 14, lo - 1, H + .9, 2, CREAM); block('Bfront', xc, x1, W, W + 14, lo - 1, H + .9, 2, CREAM)
piece('Ground_TheatreEntrance', x0 + 3, wb, z); piece('Ground_BankEntranceColumns', xc + 2, W, z); piece('Ground_HotelEntrance', xc + 6, W, z)
for f in range(3):
    zf = z + 4.6 + 2.8 * f
    for x, w in ((x0 + 1.5, wb), (x0 + 4.5, wb), (xc + 2, W), (xc + 6, W)): piece('Window_JulietWindowRail', x, w, zf)
piece('Trim_DeepBracketedCornice', xc - 4, wb, H); piece('Trim_CorniceInsideCorner', xc, wb, H); piece('Trim_CorniceOutsideCorner', xc, W, H, 90); piece('Trim_DeepBracketedCornice', xc + 4, W, H); piece('Trim_CorniceOutsideCorner', x1, W, H); piece('Trim_TriangularPediment', xc + 4, W, H + 1.02)
# D: 1960s apartments over two townhouse doors
x0, x1 = 33., 39.; z, lo = level(x0, x1, W, W + 14); note['D'] = (z, lo); H = z + 4.6 + 4 * 2.8; block('D', x0, x1, W, W + 12, lo - 1, H, 7, (.80, .79, .74))
for i in (0, 1):
    x = x0 + 1.5 + 3 * i; piece('Ground_TownhouseEntranceSteps', x, W, z, paint={'Trim': (.42, .10, .08)} if i else None); piece('Roof_RoofGardenPlanter', x, W + .9, H)
    for f in range(4): piece('Window_CondoFloorToCeiling', x, W, z + 4.6 + 2.8 * f); piece('Balcony_RoundedMidCenturyBalcony', x, W, z + 4.6 + 2.8 * f)
# E: wooden house with a porch, 45 degree roof and dormer
x0, x1 = 40.5, 45.5; xm = x0 + 2.5; z, lo = level(x0, x1, W, W + 10); note['E'] = (z, lo); H = z + 7.4; block('E', x0, x1, W, W + 10, lo - 1, H, 2, SIDING)
g0, g1, e = x0 - .3, x1 + .3, .45; ROOF = (.20, .21, .23); r = .7071
faces('Eroof', [([(g0, W - e, H - e), (g1, W - e, H - e), (g1, W + 5, H + 5), (g0, W + 5, H + 5)], (0, -r, r), 7, ROOF), ([(g0, W + 10 + e, H - e), (g1, W + 10 + e, H - e), (g1, W + 5, H + 5), (g0, W + 5, H + 5)], (0, r, r), 7, ROOF)]
    + [([(x, W, H), (x, W + 10, H), (x, W + 5, H + 5)], (s, 0, 0), 2, SIDING) for x, s in ((x0, -1), (x1, 1))])
piece('Balcony_WoodHousePorch', xm, W, z); piece('Window_DormerWindow', xm, W + 1.2 + 1.094, H + 1.2)
for x in (-1.2, 1.2): piece('Window_HeritageSash', xm + x, W, z + 3.8)
# A: heritage corner building, shops on both street sides and a corner turret. The 6 m gap before it keeps the corner in view.
x0, x1 = 51.5, 65.5; z, lo = level(x0, x1, W, W + 14); note['A'] = (z, lo); H = z + 4.6 + 7.6; block('A', x0, x1, W, W + 14, lo - 1, H + .9, 0, (.62, .36, .30))
piece('Ground_CornerShopEntrance', x0, W, z, 90); piece('Window_CornerTurret', x0, W, z + 8.4, 90)
for i, (a, b) in enumerate((('HeritageTimberShopfront_02', 'CafeFrontFoldingWindows_02'), ('HeritageTimberShopfront_03', 'CafeFrontFoldingWindows_03'), ('RestaurantFront_03', 'RestaurantFront_02'))):
    k = 4 + 4 * i
    for s, x, w, y in ((a, x0 + k, W, 0), (b, x0, W + k, 90)):
        piece('Ground_' + s, x, w, z, y, {'Body': (.14, .20, .34)} if s == 'HeritageTimberShopfront_03' else {'Body': (.10, .22, .17)} if s == 'RestaurantFront_03' else None); piece('Trim_DeepBracketedCornice', x, w, H, y)
        for f, q in enumerate(('HeritageSash', 'ArchedBrick')): piece('Window_' + q, x, w, z + 4.6 + 3.8 * f, y)
piece('Trim_HeritageIronCanopy', x0 + 4, W, z)   # one only: it hides the shop sign behind it
# C: glass office tower
x0, x1 = 67., 79.; z, lo = level(x0, x1, W, W + 14); note['C'] = (z, lo); PH = z + 4.6; TH = PH + 8 * 2.8 + .6; block('Cbase', x0, x1, W, W + 14, lo - 1, PH, 7, (.6, .6, .6)); block('Ctower', x0, x1, W + .01, W + 12, PH, TH, 7, (.30, .31, .33))
for i, s in enumerate(('ModernGlassShopfront_02', 'OfficeLobbyEntrance', 'ModernGlassShopfront_03')): piece('Ground_' + s, x0 + 2 + 4 * i, W, z)
for f in range(8):
    for i in range(4): piece('Window_CurtainWallPanel', x0 + 1.5 + 3 * i, W, PH + 2.8 * f); piece('Window_CurtainWallPanel', x0, W + 1.5 + 3 * i, PH + 2.8 * f, 90)
for i in range(3): piece('Trim_ParapetCap', x0 + 2 + 4 * i, W, TH - .265); piece('Trim_ParapetCap', x0, W + 2 + 4 * i, TH - .265, 90)
piece('Roof_CoolingTower', x0 + 3, W + 7, TH); piece('Roof_RoofMastRedLight', x0 + 8.5, W + 4, TH)
