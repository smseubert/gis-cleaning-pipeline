"""Step 2 - Ingest heterogeneous datasets.

Reads vector files (shapefile, GeoPackage, GeoJSON, GeoParquet - anything
geopandas can open) and raster files (GeoTIFF and other rasterio formats) and
wraps each in a Dataset tagged with its kind. Rasters are read lazily by profile
here; the heavy pixel work happens later in windowed blocks.
"""

from __future__ import annotations

import os

import geopandas as gpd
import rasterio

from .dataset import Dataset, Kind
from .logging_utils import get_logger, timed

# File extensions we treat as raster; everything else geopandas tries as vector.
RASTER_EXTS = {".tif", ".tiff", ".geotiff", ".img", ".vrt", ".jp2"}


class Ingestor:
    """Load a file (or many) into Dataset objects."""

    def __init__(self) -> None:
        self.log = get_logger()

    @timed("ingest")
    def load(self, path: str, name: str | None = None) -> Dataset:
        """Load a single file, auto-detecting vector vs raster by extension."""
        name = name or os.path.splitext(os.path.basename(path))[0]
        ext = os.path.splitext(path)[1].lower()

        if ext in RASTER_EXTS:
            return self._load_raster(path, name)
        return self._load_vector(path, name)

    def load_many(self, paths: dict[str, str]) -> list[Dataset]:
        """Load several files. `paths` maps name -> file path."""
        datasets = []
        for name, path in paths.items():
            datasets.append(self.load(path, name=name))
        self.log.info("Ingested %d datasets.", len(datasets))
        return datasets

    ### ----------------- Internal functions ----------------- ###
    def _load_vector(self, path: str, name: str) -> Dataset:
        gdf = gpd.read_file(path)
        if gdf.crs is None:
            raise ValueError(f"[{name}] vector has no CRS.")
        crs = f"EPSG:{gdf.crs.to_epsg()}" if gdf.crs.to_epsg() else str(gdf.crs)
        self.log.info("[%s] vector loaded: %d features, CRS %s", name, len(gdf), crs)
        return Dataset(name=name, kind=Kind.VECTOR, data=gdf, crs=crs, source_path=path)

    def _load_raster(self, path: str, name: str) -> Dataset:
        # Read the profile now; keep the array read for the windowed steps.
        with rasterio.open(path) as src:
            profile = src.profile.copy()
            crs = f"EPSG:{src.crs.to_epsg()}" if src.crs else None
            shape = (src.count, src.height, src.width)
        if crs is None:
            raise ValueError(f"[{name}] raster has no CRS.")
        self.log.info("[%s] raster loaded: shape %s, CRS %s", name, shape, crs)
        return Dataset(
            name=name,
            kind=Kind.RASTER,
            data={"profile": profile, "path": path},
            crs=crs,
            source_path=path,
            meta={"shape": shape},
        )

    def from_geodataframe(self, gdf: gpd.GeoDataFrame, name: str) -> Dataset:
        """Wrap an in-memory GeoDataFrame (handy for tests/notebooks)."""
        if gdf.crs is None:
            raise ValueError(f"[{name}] GeoDataFrame has no CRS.")
        crs = f"EPSG:{gdf.crs.to_epsg()}" if gdf.crs.to_epsg() else str(gdf.crs)
        return Dataset(name=name, kind=Kind.VECTOR, data=gdf, crs=crs)
