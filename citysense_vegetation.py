"""
CitySense: tree / grass / built cover + summer NDVI around each bird observation point.
Python version of gee_vegetation_script.js (uses the Google Earth Engine Python API).

Install once:   pip install earthengine-api pandas
Run:            python citysense_vegetation.py
Output:         citysense_vegetation.csv (same folder)
"""
import ee
import pandas as pd

PROJECT = "bold-gadget-495514-q7"   # your Earth Engine Cloud project
POINTS_CSV = "bird_points.csv"
OUT_CSV = "citysense_vegetation.csv"
RADII = [50, 100, 250]              # buffer radius in metres
BATCH = 1000                        # points sent to Earth Engine per request

# ---- Log in (opens a browser the first time) ----
try:
    ee.Initialize(project=PROJECT)
except Exception:
    ee.Authenticate()
    ee.Initialize(project=PROJECT)

# ---- Land cover from ESA WorldCover 2021 (10 m) ----
wc = ee.ImageCollection("ESA/WorldCover/v200").first().select("Map")
tree = wc.eq(10).rename("tree")     # 10 = tree cover
grass = wc.eq(30).rename("grass")   # 30 = grassland
built = wc.eq(50).rename("built")   # 50 = built-up

# ---- Summer NDVI from Sentinel-2 (June-August 2021, cloud-masked median) ----
def mask_clouds(img):
    scl = img.select("SCL")
    ok = scl.neq(3).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10))
    return img.updateMask(ok)

israel = ee.Geometry.Rectangle([34.2, 29.4, 35.95, 33.4])
s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
      .filterBounds(israel)
      .filterDate("2021-06-01", "2021-09-01")
      .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30))
      .map(mask_clouds))
ndvi = s2.median().normalizedDifference(["B8", "B4"]).rename("ndvi")

stack = tree.addBands(grass).addBands(built).addBands(ndvi)

# ---- Compute buffer means, a batch of points at a time ----
points = pd.read_csv(POINTS_CSV)
rows = []
for start in range(0, len(points), BATCH):
    chunk = points.iloc[start:start + BATCH]
    feats = [ee.Feature(ee.Geometry.Point([lon, lat]), {"point_id": int(pid)})
             for pid, lat, lon in zip(chunk.point_id, chunk.latitude, chunk.longitude)]
    fc = ee.FeatureCollection(feats)
    out = {int(pid): {"point_id": int(pid)} for pid in chunk.point_id}
    for r in RADII:
        res = stack.reduceRegions(
            collection=fc.map(lambda f: f.buffer(r)),
            reducer=ee.Reducer.mean(),
            scale=10,
            tileScale=4,
        ).getInfo()
        for f in res["features"]:
            p = f["properties"]
            for band in ["tree", "grass", "built", "ndvi"]:
                out[p["point_id"]][f"{band}_{r}"] = p.get(band)
    rows.extend(out.values())
    print(f"done {min(start + BATCH, len(points))} / {len(points)} points")

cols = ["point_id"] + [f"{b}_{r}" for r in RADII for b in ["tree", "grass", "built", "ndvi"]]
pd.DataFrame(rows)[cols].to_csv(OUT_CSV, index=False)
print("saved", OUT_CSV)
