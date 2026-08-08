"""Step 4 - Repair invalid geometries (VECTOR ONLY).

Rasters have no geometries, so a raster dataset passes straight through
untouched. For vectors, this runs in memory-safe chunks:
  1. make_valid   - fix self-intersections, bowties, etc.
  2. set_precision - snap to a grid to remove sliver polygons
  3. drop anything still invalid/empty (with a warning) if drop_invalid=True.
"""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import shapely
from shapely.validation import make_valid

from .config import PrepConfig
from .dataset import Dataset
from .logging_utils import get_logger, timed


class GeometryRepairer:
    """Validate, repair, and snap vector geometries in bounded-memory chunks."""

    def __init__(self, config: PrepConfig) -> None:
        self.config = config
        self.log = get_logger()

    @timed("repair")
    def apply(self, ds: Dataset) -> Dataset:
        # Raster short-circuit - nothing to repair.
        if ds.is_raster:
            self.log.info("[%s] raster: no geometry repair needed; skipping.", ds.name)
            return ds

        gdf: gpd.GeoDataFrame = ds.data
        if gdf.empty:
            self.log.warning("[%s] empty vector; nothing to repair.", ds.name)
            return ds

        chunk_size = max(1, self.config.chunk_size)
        grid = self.config.snap_grid_size
        repaired_parts: list[pd.Series] = []
        n_chunks = 0

        for start in range(0, len(gdf), chunk_size):
            chunk = gdf.iloc[start : start + chunk_size]
            valid = chunk.geometry.apply(make_valid)
            snapped = valid.apply(lambda g: shapely.set_precision(g, grid_size=grid))
            repaired_parts.append(snapped)
            n_chunks += 1

        out = gdf.copy()
        out = out.set_geometry(pd.concat(repaired_parts))

        before = len(out)
        if self.config.drop_invalid:
            out = out[out.geometry.is_valid & ~out.geometry.is_empty]
        dropped = before - len(out)

        self.log.info(
            "[%s] repaired %d features in %d chunk(s); dropped %d.",
            ds.name, len(out), n_chunks, dropped,
        )
        ds.data = out
        return ds
