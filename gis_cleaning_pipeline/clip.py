"""Step 5 - Clip every dataset to a project footprint.

The footprint is a single polygon (or set of polygons) in the target CRS. Both
kinds are clipped, each with the right tool:
  - VECTOR -> geopandas.clip
  - RASTER -> rasterio.mask (windowed/streamed), written to a temp GeoTIFF.

The footprint is auto-reprojected to the target CRS if needed, so you can pass
it in any CRS.
"""

from __future__ import annotations

import os
import tempfile

import geopandas as gpd
import rasterio
from rasterio.mask import mask as rio_mask

from .config import PrepConfig
from .dataset import Dataset
from .logging_utils import get_logger, timed


class Clipper:
    """Cut vector and raster datasets to a shared project footprint."""

    def __init__(self, config: PrepConfig, footprint: gpd.GeoDataFrame) -> None:
        self.config = config
        self.log = get_logger()
        # Ensure the footprint is in the target CRS so every clip lines up.
        if footprint.crs is None:
            raise ValueError("Footprint has no CRS.")
        if f"EPSG:{footprint.crs.to_epsg()}" != config.target_crs:
            footprint = footprint.to_crs(config.target_crs)
        self.footprint = footprint
        self._geoms = list(footprint.geometry)

    @timed("clip")
    def apply(self, ds: Dataset) -> Dataset:
        if ds.is_vector:
            return self._clip_vector(ds)
        return self._clip_raster(ds)

     ### ----------------- Internal functions ----------------- ###
    def _clip_vector(self, ds: Dataset) -> Dataset:
        gdf: gpd.GeoDataFrame = ds.data
        before = len(gdf)
        clipped = gpd.clip(gdf, self.footprint)
        self.log.info(
            "[%s] vector clipped: %d -> %d features.", ds.name, before, len(clipped)
        )
        ds.data = clipped
        return ds

    def _clip_raster(self, ds: Dataset) -> Dataset:
        src_path = ds.data["path"]
        block = self.config.raster_block_size
        tmp_fd, tmp_path = tempfile.mkstemp(suffix=".tif", prefix=f"{ds.name}_clip_")
        os.close(tmp_fd)

        with rasterio.open(src_path) as src:
            out_image, out_transform = rio_mask(src, self._geoms, crop=True)
            profile = src.profile.copy()
            profile.update(
                height=out_image.shape[1], width=out_image.shape[2],
                transform=out_transform, tiled=True,
                blockxsize=block, blockysize=block,
            )
            with rasterio.open(tmp_path, "w", **profile) as dst:
                dst.write(out_image)

        self.log.info(
            "[%s] raster clipped to footprint -> %dx%d px.",
            ds.name, profile["width"], profile["height"],
        )
        ds.data = {"profile": profile, "path": tmp_path}
        ds.meta["shape"] = (profile["count"], profile["height"], profile["width"])
        return ds
