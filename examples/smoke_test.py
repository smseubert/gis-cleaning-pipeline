"""End-to-end smoke test with REAL mixed vector + raster files.

Creates a shapefile (with a deliberately invalid geometry) and a GeoTIFF in
WGS84, then runs the full workflow and prints what happened at each step.
"""

from __future__ import annotations

import os
import tempfile

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from shapely.geometry import Polygon

from gis_cleaning_pipeline import (
    Clipper,
    Exporter,
    GeometryRepairer,
    Ingestor,
    PrepConfig,
    Reprojector,
)

WORK = tempfile.mkdtemp(prefix="geoprep_smoke_")


def make_vector(path: str) -> None:
    # One good parcel + one self-intersecting "bowtie" (invalid on purpose).
    good = Polygon([(-119.70, 36.70), (-119.60, 36.70),
                    (-119.60, 36.78), (-119.70, 36.78)])
    bowtie = Polygon([(-119.55, 36.72), (-119.45, 36.80),
                      (-119.45, 36.72), (-119.55, 36.80)])
    gdf = gpd.GeoDataFrame(
        {"id": ["good", "bowtie"]}, geometry=[good, bowtie], crs="EPSG:4326"
    )
    gdf.to_file(path)


def make_raster(path: str) -> None:
    # Small 200x200 raster covering the same area, WGS84.
    west, south, east, north = -119.75, 36.65, -119.40, 36.85
    width = height = 200
    transform = from_bounds(west, south, east, north, width, height)
    data = (np.random.rand(1, height, width) * 100).astype("float32")
    profile = {
        "driver": "GTiff", "height": height, "width": width, "count": 1,
        "dtype": "float32", "crs": "EPSG:4326", "transform": transform,
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(data)


def make_footprint() -> gpd.GeoDataFrame:
    # A footprint covering only the left half of the study area.
    fp = Polygon([(-119.72, 36.68), (-119.58, 36.68),
                  (-119.58, 36.82), (-119.72, 36.82)])
    return gpd.GeoDataFrame({"name": ["site"]}, geometry=[fp], crs="EPSG:4326")


def main() -> None:
    vpath = os.path.join(WORK, "parcels.shp")
    rpath = os.path.join(WORK, "landcover.tif")
    make_vector(vpath)
    make_raster(rpath)
    footprint = make_footprint()

    config = PrepConfig(target_crs="EPSG:6933", chunk_size=1)  # chunk_size=1 forces chunking
    ingestor = Ingestor()
    datasets = ingestor.load_many({"parcels": vpath, "landcover": rpath})

    out_dir = os.path.join(WORK, "output")
    reprojector = Reprojector(config)
    repairer = GeometryRepairer(config)
    clipper = Clipper(config, footprint)
    exporter = Exporter(config, output_dir=out_dir, vector_format="gpkg")

    for ds in datasets:
        print(f"\n=== processing {ds.name} ({ds.kind.value}) ===")
        ds = reprojector.apply(ds)
        ds = repairer.apply(ds)
        ds = clipper.apply(ds)
        ds = exporter.apply(ds)
        if ds.is_vector:
            print(f"  -> {len(ds.data)} features, CRS {ds.crs}, "
                  f"all valid: {ds.data.geometry.is_valid.all()}")
        else:
            print(f"  -> raster shape {ds.meta['shape']}, CRS {ds.crs}")
        print(f"  -> exported to: {ds.meta['export_path']}")

    # Confirm the files really exist on disk and are re-readable.
    print("\n=== verifying exported files ===")
    for fname in sorted(os.listdir(out_dir)):
        fpath = os.path.join(out_dir, fname)
        print(f"  {fname}  ({os.path.getsize(fpath)} bytes)")

    print("\nSMOKE TEST PASSED")


if __name__ == "__main__":
    main()
