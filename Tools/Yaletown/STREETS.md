# Yaletown street layers

[Interactive map](Streets.html) · [Restaurant district sheet](Streets.svg) · [Widths](widths.csv) · [Local data](streets.json) · [GeoJSON](Streets.geojson)

Open Streets.html locally. Use Restaurants or District, drag to pan, scroll to zoom, and select a feature for its source and attributes. Switch off overlapping layers to inspect those below. Counts are feature records. The map is rotated with Nelson to the right of Davie and north toward the upper right.

## Placement and confidence

The 16 m search radius around the network can include nearby driveways and cross streets. Local geometry uses X east and Y south in metres from Mainland at Davie. Link IDs follow network.json. These exports are 2D. Sample the existing terrain or finished sidewalk mesh for Z when placing objects. Check collisions, accessibility and lane clearance before spawning vehicles or props.

- **Walking routes** include 109 clipped OpenStreetMap sidewalk paths and 88 crossings. The 103 City sidewalk condition segments are a separate inventory overlay. Do not generate two sets of pavements. Paths do not establish full paved extents. Curb points include lowered crossings.
- **Widths** are preliminary. At seven stations from 20% to 80% along each link, intersect perpendicular lines with the nearest OSM sidewalk path on each side between 2.7 and 21 m from the centreline. Subtract an assumed 1.5 m from each median path offset. Left and right follow the stored a-to-b direction. The width includes any intervening bike facilities, parking and medians. The viewer centres the total band for readability. Preserve the asymmetric offsets for modeling. Both Pacific links lack paired observations and use a 22 m placeholder. The separate [City right-of-way records](https://opendata.vancouver.ca/explore/dataset/right-of-way-widths/) preserve raw property-line widths with original unit labels where present.
- **Parking** includes 25 OSM areas and 362 estimated stall polygons. The model follows end angles on diagonal banks, assumes 2.55 m perpendicular spacing for angled spaces and 6 m length for parallel spaces, and clips to mapped boundaries. It does not locate actual painted stripes. Meter records can share a post, and zone markers are data points. Neither establishes stall count. Accessible and motorcycle records may overlap the modeled stalls.
- **Review flags** identify 33 candidates close to a crossing, step, hydrant, accessible or motorcycle location, or loading zone. The proximity filters use 1, 0.75, 3, 4, 4 and 1 m respectively for game layout review only. Unflagged candidates also require driveway, sign, turn clearance and collision checks.
- **Loading docks** are four inferred runs on the west sides of the 1000 and 1100 blocks of Mainland and Hamilton. They follow portions of OSM paths 972119772, 895770575, 972119782 and 728181688. Mapped stairs help locate the raised walks. Individual platform ends, breaks, widths, heights and current uses remain unverified. One separately mapped loading zone is a curb use. See the [City district study](https://vancouver.ca/files/cov/2018-03-22-yaletown-emergency-access-update.pdf), [1132 Hamilton heritage report](https://council.vancouver.ca/20100323/documents/phea1.pdf#page=7) and [1038 Hamilton history](https://www.heritagesitefinder.ca/location/1038-hamilton-st-vancouver-bc).
- **Furnishings** include benches, bicycle parking, bins, post boxes, bus stops and a bollard. Trees, light poles and hydrants have separate controls. The 292 lighting records occupy 289 distinct coordinates. Resolve colocated records before generating props. Point locations do not specify orientation or fixture dimensions.

## Rebuild and sources

Use Python 3.10+ with Shapely 2.1 or later. From this directory run the following against the saved snapshots.

~~~powershell
uv run --no-project --with "shapely>=2.1" python streets.py
python street_view.py
uv run --no-project --with "shapely>=2.1" python check_streets.py
~~~

The SVG and HTML regenerate from the local data. The PNG is a rendered copy. To refresh, use the [City catalogue](https://opendata.vancouver.ca/) JSON exports for the dataset names in Source/Streets and the [OSM API extract](https://api.openstreetmap.org/api/0.6/map?bbox=-123.127,49.2725,-123.117,49.28) with the same bounding box. Save the OSM extract as api.openstreetmap.org-yal.dat in the temporary directory and run extract_osm.py. Recheck referenced dock paths and the curved parking polygon before rebuilding if source vertices change.

Contains information licensed under the [Open Government Licence – Vancouver](https://opendata.vancouver.ca/pages/licence/), including sidewalks, rights of way, meters, special parking, lighting poles, hydrants and trees. The building backdrop uses the [existing terrain pass](README.md) with Natural Resources Canada data. © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The adapted streets database is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Retain attribution and provide the adapted database when distributing the map.
