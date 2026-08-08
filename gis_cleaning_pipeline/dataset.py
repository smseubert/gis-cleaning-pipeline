"""The Dataset wrapper - the one small abstraction that keeps steps clean.

Vector and raster data behave differently at every step (reproject, repair,
clip). Instead of scattering `if raster / if vector` checks everywhere, we tag
each loaded file once as VECTOR or RASTER. Each step then asks the dataset what
kind it is and dispatches to the right logic.

- VECTOR datasets hold a geopandas.GeoDataFrame in `.data`.
- RASTER datasets hold an open rasterio dataset / array info in `.data`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Kind(str, Enum):
    VECTOR = "vector"
    RASTER = "raster"


@dataclass
class Dataset:
    """A loaded GIS dataset plus the metadata every step needs.

    Attributes:
        name: A short label used in logs and output filenames.
        kind: Kind.VECTOR or Kind.RASTER.
        data: The payload - a GeoDataFrame for vectors, or for rasters a dict
            with the array and its rasterio profile (see Ingestor).
        crs: The dataset's current CRS as a string (e.g. "EPSG:4326").
        source_path: Where it was read from (for traceability).
    """

    name: str
    kind: Kind
    data: Any
    crs: str | None = None
    source_path: str | None = None
    meta: dict = field(default_factory=dict)

    @property
    def is_vector(self) -> bool:
        return self.kind is Kind.VECTOR

    @property
    def is_raster(self) -> bool:
        return self.kind is Kind.RASTER

    def __repr__(self) -> str:  # concise, log-friendly
        return f"Dataset(name={self.name!r}, kind={self.kind.value}, crs={self.crs})"
