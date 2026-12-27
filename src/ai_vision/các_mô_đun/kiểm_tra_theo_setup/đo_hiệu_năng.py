"""Stage wall time and retained NumPy buffers; neither metric changes verdicts."""

from contextlib import contextmanager
from dataclasses import fields, is_dataclass
from time import perf_counter

import numpy as np


class BộĐoHiệuNăng:
    def __init__(self) -> None:
        self.bắt_đầu = perf_counter()
        self.các_bước = {}

    @contextmanager
    def bước(self, tên: str):
        start = perf_counter()
        try:
            yield
        finally:
            self.các_bước[tên] = self.các_bước.get(tên, 0.0) + (perf_counter() - start) * 1000

    def kết_quả(self) -> dict:
        return {"stage_ms": dict(self.các_bước), "processing_ms": (perf_counter() - self.bắt_đầu) * 1000,
                "clock": "perf_counter_wall_time", "includes_rendering_or_disk_io": False}


def byte_mảng_giữ_lại(value) -> int:
    """Count unique owning ndarray buffers, excluding Python/container overhead."""
    seen, buffers = set(), set()

    def walk(item):
        if id(item) in seen:
            return 0
        seen.add(id(item))
        if isinstance(item, np.ndarray):
            owner = item
            while isinstance(owner.base, np.ndarray):
                owner = owner.base
            if id(owner) in buffers:
                return 0
            buffers.add(id(owner))
            return owner.nbytes
        if is_dataclass(item):
            return sum(walk(getattr(item, field.name)) for field in fields(item))
        if isinstance(item, dict):
            return sum(walk(v) for v in item.values())
        if isinstance(item, (list, tuple)):
            return sum(walk(v) for v in item)
        return 0

    return int(walk(value))


def rss_hiện_tại() -> int | None:
    """Optional process RSS snapshot, not a per-inspection peak measurement."""
    try:
        import psutil
        return int(psutil.Process().memory_info().rss)
    except (ImportError, OSError):
        return None
