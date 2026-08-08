"""One shared, configured logger for the whole workflow.

Import get_logger() anywhere and you get the same handler/format, so every step
logs consistently. A small timer decorator is included for clear per-step timing.
"""

from __future__ import annotations

import functools
import time
from typing import Callable, TypeVar

import logging

_CONFIGURED = False
F = TypeVar("F", bound=Callable)


def get_logger(name: str = "geo_prep") -> logging.Logger:
    """Return the shared logger, setting up its handler exactly once."""
    global _CONFIGURED
    logger = logging.getLogger(name)
    if not _CONFIGURED:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-7s | %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        _CONFIGURED = True
    return logger


def timed(step_name: str) -> Callable[[F], F]:
    """Decorator: log how long a step takes. Usage: @timed("reproject")."""

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            log = get_logger()
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                log.info("%s finished in %.3fs", step_name, time.perf_counter() - start)

        return wrapper  # type: ignore[return-value]

    return decorator
