"""Step 3 - Reproject each dataset to the config's target CRS.

Vector and raster have different needs, so this step checks the dataset kind
and dispatches:
  - VECTOR -> geopandas.to_crs (uses pyproj under the hood)
  - RASTER -> rasterio.warp.reproject, written to a temp GeoTIFF in blocks

If a dataset is already in the target CRS, it is left untouched.
"""

from __future__ import annotations

import os
import tempfile

import geopandas as gpd
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling

from .config import PrepConfig
from .dataset import Dataset
from .logging_utils import get_logger, timed


class Reprojector:
    """Bring any Dataset into config.target_crs."""

    def __init__(self, config: PrepConfig) -> None:
        self.config = config
        self.log = get_logger()

    @timed("reproject")
    def apply(self, ds: Dataset) -> Dataset:
        target = self.config.target_crs
        if ds.crs == target:
            self.log.info("[%s] already in %s; skipping reproject.", ds.name, target)
            return ds
        if ds.is_vector:
            return self._reproject_vector(ds, target)
        return self._reproject_raster(ds, target)

     ### ----------------- Internal functions ----------------- ###
    def _reproject_vector(self, ds: Dataset, target: str) -> Dataset:
        gdf: gpd.GeoDataFrame = ds.data
        out = gdf.to_crs(target)
        self.log.info("[%s] vector reprojected %s -> %s", ds.name, ds.crs, target)
        ds.data = out
        ds.crs = target
        return ds

    def _reproject_raster(self, ds: Dataset, target: str) -> Dataset:
        src_path = ds.data["path"]
        block = self.config.raster_block_size
        tmp_fd, tmp_path = tempfile.mkstemp(suffix=".tif", prefix=f"{ds.name}_reproj_")
        os.close(tmp_fd)

        with rasterio.open(src_path) as src:
            transform, width, height = calculate_default_transform(
                src.crs, target, src.width, src.height, *src.bounds
            )
            profile = src.profile.copy()
            profile.update(
                crs=target, transform=transform, width=width, height=height,
                tiled=True, blockxsize=block, blockysize=block,
            )
            with rasterio.open(tmp_path, "w", **profile) as dst:
                # Reproject band by band; rasterio streams internally.
                for i in range(1, src.count + 1):
                    reproject(
                        source=rasterio.band(src, i),
                        destination=rasterio.band(dst, i),
                        src_transform=src.transform,
                        src_crs=src.crs,
                        dst_transform=transform,
                        dst_crs=target,
                        resampling=Resampling.nearest,
                    )
        self.log.info("[%s] raster reprojected %s -> %s", ds.name, ds.crs, target)
        ds.data = {"profile": profile, "path": tmp_path}
        ds.crs = target
        return ds
