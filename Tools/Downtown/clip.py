import os,json,rasterio as rio
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds
from concurrent.futures import ThreadPoolExecutor
d=json.load(open('Tools/Downtown/Source/hrdem.json'))
def get(pair):
 i,k=pair
 url=d['features'][i]['assets'][k]['href']
 print(url,flush=True)
 with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_TIMEOUT='24', GDAL_HTTP_MULTIRANGE='SERIAL'):
  with rio.open(url) as src:
   w=from_bounds(*transform_bounds('EPSG:4326',src.crs,-123.1505,49.269,-123.099,49.298),src.transform).round_offsets().round_lengths()
   data=src.read(1,window=w,masked=True)
   print(i,k,w,data.count(),data.min(),data.max(),flush=True)
   with rio.open(f'Tools/Downtown/Source/{k}.tif','w',driver='GTiff',height=data.shape[0],width=data.shape[1],count=1,dtype='float32',crs=src.crs,transform=src.window_transform(w),nodata=-32767,compress='deflate') as dst:dst.write(data.filled(-32767),1)
with ThreadPoolExecutor(4) as ex:list(ex.map(get,[(i,k) for i in (1,) for k in ['dtm','dsm']]))

