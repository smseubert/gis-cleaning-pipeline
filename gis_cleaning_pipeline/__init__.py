"""gis_cleaning_pipeline - a simple, readable GIS data-prep workflow.

Five plain steps, one class each, tied together by a script you can read top to
bottom (see examples/run_prep.py):

    1. PrepConfig       - what we're targeting (target CRS, chunk sizes)
    2. Ingestor         - load vector + raster files into Dataset objects
    3. Reprojector      - bring each dataset to the target CRS
    4. GeometryRepairer - repair/snap vector geometries (raster passes through)
    5. Clipper          - cut every dataset to a project footprint
    6. Exporter         - write prepared datasets back out to disk

Memory is kept in check by chunked vector processing.
"""

from .config import PrepConfig
from .dataset import Dataset, Kind
from .ingest import Ingestor
from .reproject import Reprojector
from .repair import GeometryRepairer
from .clip import Clipper
from .export import Exporter
from .logging_utils import get_logger

__all__ = [
    "PrepConfig",
    "Dataset",
    "Kind",
    "Ingestor",
    "Reprojector",
    "GeometryRepairer",
    "Clipper",
    "Exporter",
    "get_logger",
]
