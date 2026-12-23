"""Runtime measurement utilities for algorithmic benchmarking."""

from __future__ import annotations

import time
from typing import Callable, TypeVar

T = TypeVar("T")


def measure_runtime(func: Callable[..., T], *args: object, **kwargs: object) -> tuple[T, float]:
    """Execute a callable and return (result, elapsed_milliseconds)."""
    start = time.perf_counter()
    result = func(*args, **kwargs)
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 4)
    return result, elapsed_ms
