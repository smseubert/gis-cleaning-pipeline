"""Configuration for the geo-prep workflow.

A single, plain settings object. No CRS registry - you name the target CRS
directly. Everything a step needs to know lives here so behavior is easy to
see and change in one place.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PrepConfig:
    """Settings shared by every step.

    Attributes:
        target_crs: The CRS every dataset is reprojected to, e.g. "EPSG:6933"
            (equal-area, good for areas) or "EPSG:32610" (UTM, good for
            distances). Set this to whatever your project needs.
        chunk_size: Rows per batch when repairing vector geometries. Smaller =
            lower peak memory, slightly slower. 100k is a safe default.
        raster_block_size: Pixel block edge for windowed raster reads/writes.
            512 means 512x512 tiles are processed at a time.
        snap_grid_size: Precision-snapping grid (in target-CRS units) used to
            remove sliver polygons during repair.
        drop_invalid: If True, geometries that cannot be repaired are dropped
            (with a warning) instead of aborting the run.
    """

    target_crs: str = "EPSG:6933"
    chunk_size: int = 100_000
    raster_block_size: int = 512
    snap_grid_size: float = 0.001
    drop_invalid: bool = True
