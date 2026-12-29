// CitySense: tree / grass / built cover + summer NDVI around each bird observation point
// Points uploaded as a Table asset (bird_points.csv)
var points = ee.FeatureCollection('projects/bold-gadget-495514-q7/assets/bird_points');

// ---- Land cover from ESA WorldCover 2021 (10 m) ----
var wc = ee.ImageCollection('ESA/WorldCover/v200').first().select('Map');
var tree  = wc.eq(10).rename('tree');    // 10 = tree cover
var grass = wc.eq(30).rename('grass');   // 30 = grassland
var built = wc.eq(50).rename('built');   // 50 = built-up

// ---- Summer NDVI from Sentinel-2 (June–August 2021, cloud-masked median) ----
var israel = points.geometry().bounds().buffer(1000);
var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(israel)
  .filterDate('2021-06-01', '2021-09-01')
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 30))
  .map(function (img) {
    var scl = img.select('SCL');
    var ok = scl.neq(3).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10)); // drop shadow/cloud/cirrus
    return img.updateMask(ok);
  });
var ndvi = s2.median().normalizedDifference(['B8', 'B4']).rename('ndvi');

var stack = tree.addBands(grass).addBands(built).addBands(ndvi);

// ---- Average inside 50, 100 and 250 m buffers ----
var result = points;
[50, 100, 250].forEach(function (r) {
  var names = ['tree_' + r, 'grass_' + r, 'built_' + r, 'ndvi_' + r];
  result = stack.rename(names).reduceRegions({
    collection: result.map(function (f) { return f.buffer(r); }),
    reducer: ee.Reducer.mean(),
    scale: 10,
    tileScale: 4
  }).map(function (f) { return f.setGeometry(f.geometry().centroid(1)); });
});

// tree/grass/built = share of the buffer (0–1); ndvi = mean NDVI (-1..1)
Export.table.toDrive({
  collection: result,
  description: 'citysense_vegetation',
  fileFormat: 'CSV',
  selectors: ['point_id',
              'tree_50', 'grass_50', 'built_50', 'ndvi_50',
              'tree_100', 'grass_100', 'built_100', 'ndvi_100',
              'tree_250', 'grass_250', 'built_250', 'ndvi_250']
});
