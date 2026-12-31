import json,math,os,xml.etree.ElementTree as et,collections
from pathlib import Path
base=Path(__file__).resolve().parent
def read(f):return json.loads((base/f).read_text(encoding="utf8"))
def write(f,d): (base/f).write_text(json.dumps(d,ensure_ascii=False,allow_nan=False,indent=1),encoding="utf8")
g=read('network.json')
lon,lat=g['nodes']['MD']['lonlat']
q=1-.00669437999014*math.sin(math.radians(lat))**2
east=math.pi/180*6378137*math.cos(math.radians(lat))/math.sqrt(q)
south=math.pi/180*6378137*(1-.00669437999014)/q**1.5
def xy(p):return [round((p[0]-lon)*east,3),round((lat-p[1])*south,3)]
def rot(p):
 z=complex(*xy(p))*complex(.703,.711)
 return round(z.real,1),round(z.imag,1)
def city(k):return read('Source/Streets/'+k+'.json')
def coords(row):return row['geom']['geometry']['coordinates']
