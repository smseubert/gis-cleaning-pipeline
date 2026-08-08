"""Step 6 - Export prepared datasets back to disk.

Writes each Dataset to an output folder, choosing the right writer by kind:
  - VECTOR -> GeoPackage (.gpkg) by default, or shapefile/GeoJSON/Parquet
  - RASTER -> tiled GeoTIFF, copied block by block so large rasters never load
    fully into memory.

Filenames are derived from the dataset name, so `parcels` -> `parcels.gpkg`.
"""

from __future__ import annotations

import os

import geopandas as gpd
import rasterio
from rasterio.windows import Window

from .config import PrepConfig
from .dataset import Dataset
from .logging_utils import get_logger, timed

# Map a friendly vector format name to (driver, file extension).
_VECTOR_FORMATS = {
    "gpkg": ("GPKG", ".gpkg"),
    "shapefile": ("ESRI Shapefile", ".shp"),
    "geojson": ("GeoJSON", ".geojson"),
    "parquet": ("Parquet", ".parquet"),
}


class Exporter:
    """Write prepared vector and raster datasets to an output directory."""

    def __init__(
        self,
        config: PrepConfig,
        output_dir: str,
        vector_format: str = "gpkg",
    ) -> None:
        self.config = config
        self.log = get_logger()
        self.output_dir = output_dir
        if vector_format not in _VECTOR_FORMATS:
            raise ValueError(
                f"Unsupported vector_format '{vector_format}'. "
                f"Choose from {list(_VECTOR_FORMATS)}."
            )
        self.vector_format = vector_format
        os.makedirs(output_dir, exist_ok=True)

    @timed("export")
    def apply(self, ds: Dataset) -> Dataset:
        """Write the dataset to disk and record the path in ds.meta."""
        if ds.is_vector:
            out_path = self._export_vector(ds)
        else:
            out_path = self._export_raster(ds)
        ds.meta["export_path"] = out_path
        return ds

    def export_all(self, datasets: list[Dataset]) -> list[str]:
        """Export several datasets; return the list of written paths."""
        paths = [self.apply(ds).meta["export_path"] for ds in datasets]
        self.log.info("Exported %d datasets to %s", len(paths), self.output_dir)
        return paths

     ### ----------------- Internal functions ----------------- ###
    def _export_vector(self, ds: Dataset) -> str:
        driver, ext = _VECTOR_FORMATS[self.vector_format]
        out_path = os.path.join(self.output_dir, f"{ds.name}{ext}")
        gdf: gpd.GeoDataFrame = ds.data
        if gdf.empty:
            self.log.warning("[%s] vector is empty; writing empty file.", ds.name)
        # Parquet uses a dedicated writer; everything else goes through to_file.
        if self.vector_format == "parquet":
            gdf.to_parquet(out_path)
        else:
            gdf.to_file(out_path, driver=driver)
        self.log.info(
            "[%s] vector exported -> %s (%d features)", ds.name, out_path, len(gdf)
        )
        return out_path

    def _export_raster(self, ds: Dataset) -> str:
        src_path = ds.data["path"]
        block = self.config.raster_block_size
        out_path = os.path.join(self.output_dir, f"{ds.name}.tif")

        with rasterio.open(src_path) as src:
            profile = src.profile.copy()
            profile.update(tiled=True, blockxsize=block, blockysize=block,
                           compress="lzw")
            with rasterio.open(out_path, "w", **profile) as dst:
                # Copy window by window so we never hold the whole raster in RAM.
                for _, window in self._iter_windows(src.width, src.height, block):
                    dst.write(src.read(window=window), window=window)

        self.log.info("[%s] raster exported -> %s", ds.name, out_path)
        return out_path

    @staticmethod
    def _iter_windows(width: int, height: int, block: int):
        for row_off in range(0, height, block):
            for col_off in range(0, width, block):
                w = min(block, width - col_off)
                h = min(block, height - row_off)
                yield (row_off, col_off), Window(col_off, row_off, w, h)
