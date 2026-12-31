"""Test line-up of every Duet asset on Pacific Boulevard: Saved/Gfx/duet/lineup.json for layer_duet.py (DUET_USE=lineup, DUET_OUT=Generated56Test) and Saved/Gfx/duet/views_lineup.json."""
import csv, glob, json, math
d = json.load(open('Content/Yaletown/Data/downtown.json')); lane = next(l['pts'] for l in d['lanes'] if l['pts'][0][:2] == [114825.0, -28478.0]); J = 'Tools/PhotoAsset/Incoming/DuetJobs/'
cum = [0]
for a, b in zip(lane, lane[1:]): cum.append(cum[-1] + math.dist(a, b))
def at(s):
    i = max(j for j in range(len(cum) - 1) if cum[j] <= s); f = (s - cum[i]) / (cum[i + 1] - cum[i]); a, b = lane[i], lane[i + 1]; return [a[k] + (b[k] - a[k]) * f for k in range(3)], math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
P, V = {}, {}
def put(n, s, right, turn, r=(1, 1, 1), r2=(1, 1, 1), lights=1, up=0):
    p, y = at(s); a = math.radians(y + 90); P.setdefault(n, []).append([round(p[0] + right * math.cos(a), 1), round(p[1] + right * math.sin(a), 1), round(p[2] + up, 1), round(y + turn, 2), 1, *r, *r2, 0, lights])
def view(k, s, cam, text): p, y = at(s); V[k] = [f'{p[0]:.0f} {p[1]:.0f} {p[2] + 60:.0f} {y:.0f}', cam, text]
rows = {}
for f in glob.glob(J + '**/manifest.csv', recursive=True):
    if '_Source' not in f:
        for r in csv.DictReader(open(f, encoding='utf-8-sig')): rows[r['name']] = r
lin = lambda h: [round(((int(h[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4, 4) for i in (0, 2, 4)]
cars = [n for n in rows if n.startswith('SM_Car_')]
for g in (0, 1):   # turn: front points to local +Y, so turn = wanted heading - 90
    s = 1500 + g * 3500; view(f'tcar{g}', s, '-100,0,260,1500,0,60,60', 'cars')
    for i, n in enumerate(cars[g * 6:g * 6 + 6]): t = [float(x) for x in next(v for k, v in rows[n].items() if k.startswith('tint')).split(',')]; put(n.replace('SM_Car_', 'SM_CarP_'), s + 1000 + (i // 3) * 750, (i % 3 - 1) * 420, (180 + 35 if g == 0 else 35) - 90, t)
s = 8500; view('tped0', s, '0,0,170,900,0,90,60', 'people'); ped = [n for n in rows if n.startswith('SM_Ped')]
for i, n in enumerate([n for n in ped if 'Walk1' in n or 'Ride1' in n or not any(x in n for x in ('Walk2', 'Walk3', 'Walk4', 'Ride'))]): t = rows[n]['tint_colours'].split('#'); put(n, s + 550 + i // 8 * 260, (i % 8 - 3.5) * 110 + i // 8 * 40, 180 - 90 + (i % 3 - 1) * 30, lin(t[1][:6]), lin(t[2][:6]))
s = 10300; view('tped1', s, '0,0,170,700,0,90,60', 'walk poses')
for j, w in enumerate(('RainShellA', 'ElderM', 'DogWalkerF')):
    for k in range(4): put(next(n for n in ped if w in n and f'Walk{k + 1}' in n), s + 500 + j * 250, (k - 1.5) * 150, 0 - 90 + 90)
s = 12000; view('tplant0', s, '0,0,300,2000,0,600,75', 'trees')
for i, n in enumerate(('StreetMapleSmall', 'StreetMapleMedium', 'StreetMapleLarge', 'FloweringCherry', 'BareWinterTree', 'DouglasFir', 'WesternRedcedar')): put(f'SM_Plants_{n}_01', s + 1800 + (i > 4) * 1700, (i - 2) * 900 if i < 5 else (i - 5.5) * 1500, 0)
s = 16500; view('tplant1', s, '0,0,200,900,0,60,62', 'small plants')
for i, n in enumerate(('FernGroup', 'PlanterFill', 'IvyPanel', 'HedgeStraight', 'HedgeCorner', 'ShrubRhododendron', 'ShrubSpirea')): put(f'SM_Plants_{n}_01', s + 700 + i // 4 * 300, (i % 4 - 1.5) * 260, 180 - 90)
s = 18200; view('tbus0', s, '-200,-900,260,1500,-100,150,70', 'buses')
def wheels(n, s, right, turn):
    _, y = at(s); a = math.radians(turn)
    for q in rows[n]['wheel_positions (x, y, z m)'].split(';'):
        x, yy, z = [float(v) for v in q[q.index('(') + 1:q.index(')')].split(',')]; f = 'SM_Transport_BusWheel' + ('Front' if q.strip()[0] == 'F' else 'RearDual') + '_01'; lx, ly = 100 * x, -100 * yy; put(f, s + lx * math.cos(a) - ly * math.sin(a), right + lx * math.sin(a) + ly * math.cos(a), turn + (180 if x > 0 else 0), up=100 * z)
B = [.22, .42, .47]
for n, ds, r in (('SM_Transport_Trolleybus12m_01', 1300, 350), ('SM_Transport_TrolleybusArtic18mFront_01', 1300, -250), ('SM_Transport_TrolleybusArtic18mRear_01', 1300 + 922.5, -250)): put(n, s + ds, r, 180 - 90, B); wheels(n, s + ds, r, 180 - 90)
json.dump(dict(pieces=P), open('Saved/Gfx/duet/lineup.json', 'w')); 
s0 = cum[-1]; p2 = 1500
lane2 = [l['pts'] for l in d['lanes'] if l['pts'][0][:2] == [95860.0, -23861.0]][0]; lane = lane2; cum = [0]
for a, b in zip(lane, lane[1:]): cum.append(cum[-1] + math.dist(a, b))
s = 1500; view('ttrans0', s, '-300,-1500,500,1700,0,200,75', 'train, ferry, plane, station')
for n, ds, r, t, up in (('TrainCar', 900, 500, 180, 0), ('HarbourFerry', 2600, -700, 90, 120), ('Floatplane', 1300, -800, 120, 25), ('StationEntrance', 3000, 900, 180, 0)): put(f'SM_Transport_{n}_01', s + ds, r, t - 90, (.85, .85, .85), up=up)
s = 7500; view('twater0', s, '0,0,350,1600,0,80,70', 'waterfront')
W = [('Seawall_RailSection', 2), ('Dock_FloatSection', 1), ('Dock_Gangway', 1), ('Dock_PilingGroup', 1), ('Seawall_LifeRingPost', 1), ('Park_DriftwoodLogs', 1), ('Park_PicnicTable', 1), ('Park_Sign', 1), ('Park_ViewingBinoculars', 1), ('Park_KayakRack', 1), ('Park_BikeRack', 1)]
for i, (n, _) in enumerate(W): r = rows[f'SM_{n}_01']['tint_colours']; put(f'SM_{n}_01', s + 900 + i // 4 * 550, (i % 4 - 1.5) * 480, 180 - 90, lin(r.split('#')[1][:6]) if '#' in r else (1, 1, 1))
s = 11500; view('twater1', s, '0,-300,350,1700,0,250,75', 'boats')
for n, ds, r in (('Boat_Sailboat', 1700, -500), ('Boat_Motorboat', 1300, 300), ('Dock_FerryDock', 3300, 300)): t = rows[f'SM_{n}_01']['tint_colours']; put(f'SM_{n}_01', s + ds, r, 180 - 90 + 40, lin(t.split('#')[1][:6]), up=60)
json.dump(dict(pieces=P), open('Saved/Gfx/duet/lineup.json', 'w')); json.dump(V, open('Saved/Gfx/duet/views_lineup.json', 'w'), indent=1); print({k: len(v) for k, v in P.items()}.__len__(), sum(map(len, P.values())), len(V), cum[-1])
