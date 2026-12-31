# Yaletown street network

[Map](Yaletown.svg) · [GIS geometry](Yaletown.geojson) · [Local coordinates](network.json)

This first pass models 3,748 m of street centreline. The ten numbered areas are enclosed by vehicle roads. They are not legal parcel boundaries. The Helmcken plaza crosses area 07 and remains walkable. Area 08 includes a large interior where local access roads and driveways still need review. The small extension along Homer and Richards to Smithe gives traffic a way back to Richards and Nelson.

## First drive

Start 22 m before Davie on Mainland, facing Davie. The provisional centreline position in Unreal centimetres is X 1547.3, Y -1563.9, yaw 134.695 degrees. Resolve height, lane offset and crosswalk clearance in the driving level. Follow four right turns onto Davie, Hamilton, Nelson and Mainland. Pass the plaza and finish at the spawn point. The 772.7 m distance follows street centrelines through junctions before corner smoothing.

## Data conventions

- Origin MD is Mainland at Davie. Local X increases east, Y increases south, in metres. Multiply by 100 for Unreal. GeoJSON uses WGS84 longitude then latitude. Elevation samples are stored separately in profiles.json.
- Each node has a readable name. Each link contains a polyline ordered from a to b. Mode one follows this order, both permits either direction and plaza excludes motor traffic. Separate carriageways share a centreline in this model. Hamilton near Drake is simplified to the through direction.
- The 17 signal matches are nearest City points within 15 m. A null result means unconfirmed. Signal offsets are recorded in metres. Signal phases, stop lines, exact poles and turn controls require further work.
- Connectivity assumes street directions only. Check posted turn restrictions, temporary closures, lane widths, modeled grades and collision before treating the route as drivable. The game preview is unsuitable for navigation.

## Rebuild

From this folder, use Python 3.9 or newer. The committed network can be checked and drawn offline without downloads.

~~~powershell
python verify.py
python preview.py
~~~

To refresh geometry, download both City exports and run the generator before redrawing. The source records must share vertices. Generation stops if selected crossings or continuous street paths disappear. Recheck direction and access annotations manually when updating.

~~~powershell
curl.exe -fSL https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/public-streets/exports/json -o "$env:TEMP/vancouver-streets.json"
curl.exe -fSL https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/traffic-signals/exports/json -o "$env:TEMP/signals.json"
python build.py "$env:TEMP/vancouver-streets.json" "$env:TEMP/signals.json"
python preview.py
~~~

## Sources and credits

Contains information licensed under the [Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/). The City provides [public streets](https://opendata.vancouver.ca/explore/dataset/public-streets/) and [traffic signals](https://opendata.vancouver.ca/explore/dataset/traffic-signals/). See [City Land Regulation By-law 8735, designated area 11](https://bylaws.vancouver.ca/8735c.pdf#page=16) for Helmcken Neighbourhood Plaza.

Direction and access annotations use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The combined network database is provided under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep attribution and provide the adapted database when distributing the map. Review [the district](https://www.openstreetmap.org/#map=17/49.2757/-123.1215) including [Mainland](https://www.openstreetmap.org/way/174056664), [Hamilton](https://www.openstreetmap.org/way/31926171) and [the plaza](https://www.openstreetmap.org/way/972117035).

## Building and terrain pass

[Height plan and loop profile](Heights.svg) · [Building GeoJSON](Buildings.geojson) · [Local footprints](buildings.json) · [Road profiles](profiles.json)

The source snapshots predate the street network. Use them for preliminary massing and grades. Confirm redevelopment, entrances, tower setbacks and curb elevations separately. All local Z values are in metres above the terrain sample at Mainland and Davie (8.215 m in the terrain raster). Multiply local XYZ by 100 for Unreal centimetres. The road at the proposed spawn is about 6 cm above the origin before adding vehicle clearance.

### Buildings

The selection covers the ten road blocks plus a 35 m buffer around the links. It retains whole polygons that touch this area. The 113 City records include pieces of adjoining structures and accessory buildings. City outline IDs repeat across parcel boundaries. Use the object ID in id as the unique key within this snapshot. The first ring is the exterior and subsequent rings are holes. GeoJSON is in longitude and latitude.

For each polygon, sample the 1 m terrain and surface grids inside a 1.5 m inset. Fall back to the full shape for fewer than ten interior pixels. Base Z is median terrain. Estimated height is the 90th percentile surface minus median terrain. This is a roof estimate, potentially affected by vegetation, rooftop equipment and data age. The three records with fewer than 12 pixels or median height below 2.5 m have null heights. Keep them out of automated extrusion until reviewed.

The 42 variable roof flags indicate a surface spread over 6 m between the 10th and 90th percentiles. Check these for separate podiums and towers before extruding. The edge flag marks polygons extending past the study area. Roof percentile Z values are relative to the common origin, not the building base.

### Streets

Each link has one profile in network order. There are 1,921 samples across 30 motor links, counting endpoints per link. Helmcken plaza has a separate pedestrian profile. Terrain values are medians of nine bilinear samples in a 3 by 3 grid spaced one metre apart. Samples follow the original polylines at intervals up to 2 m. The terrain_m array retains these raster elevations. The xyz array smooths them with a Gaussian filter of two sample intervals and blends back to shared junction elevations over 12 m.

The road surface model spans 15.83 m vertically. Review the short peak grades on Helmcken (11.58%) and Davie (11.29%) between Homer and Hamilton before vehicle tuning. A terrain grid does not resolve pavement crowns, suspended road decks or precise lane elevations. The chart begins at the intersection, 22 m beyond the provisional spawn.

### Rebuild and attribution

The three files in Source are the inputs. The City export uses the polygon from longitude -123.1266 to -123.1172 and latitude 49.2729 to 49.2797. The two federal GeoTIFFs are cropped to the projected bounds of longitude -123.127 to -123.117 and latitude 49.2725 to 49.2800 in EPSG 3979. They retain the original grid. Run these commands from Tools/Yaletown. The last two scripts use only the Python standard library.

~~~powershell
uv run --no-project --with rasterio --with "shapely>=2.1" --with scipy --with pyproj python terrain.py
python height_map.py
python check_terrain.py
~~~

Contains information licensed under the [Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/) from [Building Footprints 2015](https://opendata.vancouver.ca/explore/dataset/building-footprints-2015/) and the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada) from Natural Resources Canada, [CanElevation HRDEM](https://open.canada.ca/data/en/dataset/957782bf-847c-4644-a757-e383c0057995), [BC Lower Mainland 2016, 1 m](https://datacube.services.geo.ca/api/collections/hrdem-lidar/items/BC-Lower_Mainland_2016-1m). Road access annotations carry the OpenStreetMap attribution above.

## Street detail

[Explore the street layers](Streets.html) or review [width, sidewalk, parking, dock and furniture sources](STREETS.md).

## Façades and restaurant lighting

[Field guide](FACADES.md) · [15 reference locations](Frontages.svg) · [Storefront inventory](Storefronts.csv)
