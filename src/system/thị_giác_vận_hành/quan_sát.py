"""Bounded aggregate timings; do not retain photos or operator identities."""

from collections import deque
import threading
import numpy as np


class QuanSátHiệuNăng:
    def __init__(self, max_samples: int = 200):
        self.samples = deque(maxlen=max_samples)
        self.lock = threading.Lock()

    def add(self, stages: dict) -> None:
        if any(not isinstance(v, (int, float)) or not np.isfinite(v) or v < 0 for v in stages.values()):
            raise ValueError("Timing values must be finite and nonnegative.")
        with self.lock:
            self.samples.append(dict(stages))

    def summary(self) -> dict:
        with self.lock:
            samples = list(self.samples)
        names = sorted({name for item in samples for name in item})
        return {name: {"samples": len(values), "p50_ms": float(np.percentile(values, 50)),
                       "p95_ms": float(np.percentile(values, 95))}
                for name in names if (values := [item[name] for item in samples if name in item])}
