"""Run the whole geo-prep workflow, top to bottom.

This is the file to read to understand how the pieces fit. It:
  1. defines a config,
  2. ingests a mix of vector and raster datasets,
  3. reprojects each to the target CRS,
  4. repairs vector geometries (rasters skip this),
  5. clips everything to a project footprint,
  6. exports the prepared datasets back to disk.

Run with:  python examples/run_prep.py
"""

from __future__ import annotations

import geopandas as gpd

from gis_cleaning_pipeline import (
    Clipper,
    Exporter,
    GeometryRepairer,
    Ingestor,
    PrepConfig,
    Reprojector,
    get_logger,
)

log = get_logger()

def main(
    input_paths: dict[str, str],
    footprint: gpd.GeoDataFrame,
    output_dir: str = "output",
) -> list:
    # 1) Config - the one place that defines what we're targeting.
    config = PrepConfig(
        target_crs="EPSG:6933",   # equal-area; swap for UTM if you need distances
        chunk_size=100_000,
        raster_block_size=512,
    )

    # 2) Ingest every file into a Dataset (auto vector/raster detection).
    ingestor = Ingestor()
    datasets = ingestor.load_many(input_paths)

    # Build the step objects once, reuse across all datasets.
    reprojector = Reprojector(config)
    repairer = GeometryRepairer(config)
    clipper = Clipper(config, footprint)
    exporter = Exporter(config, output_dir=output_dir, vector_format="gpkg")

    # 3-6) Run each dataset through the same steps.
    results = []
    for ds in datasets:
        log.info("=== processing %s ===", ds.name)
        ds = reprojector.apply(ds)   # step 3
        ds = repairer.apply(ds)      # step 4 (raster passes through)
        ds = clipper.apply(ds)       # step 5
        ds = exporter.apply(ds)      # step 6 - write to disk
        results.append(ds)

    log.info("All done: %d datasets prepared and exported to %s/",
             len(results), output_dir)
    return results


if __name__ == "__main__":
    # Replace these with your real files and footprint.
    example_inputs = {
        "parcels": "data/parcels.shp",
        "landcover": "data/landcover.tif",
    }
    example_footprint = gpd.read_file("data/project_footprint.shp")
    main(example_inputs, example_footprint)
