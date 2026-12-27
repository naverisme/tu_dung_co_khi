"""Dynamic mask windows in the original frame coordinates; no fixed ROI values."""

import cv2
import numpy as np


def cửa_sổ_mask(mask: np.ndarray, padding: int = 0) -> tuple[int, int, int, int]:
    """Return x0, y0, x1, y1, including a clipped processing halo."""
    if mask.ndim != 2 or padding < 0 or not np.any(mask):
        raise ValueError("A nonempty 2D mask and nonnegative padding are required.")
    x, y, width, height = cv2.boundingRect(mask)
    return (max(0, x - padding), max(0, y - padding),
            min(mask.shape[1], x + width + padding), min(mask.shape[0], y + height + padding))


def lát_cắt_vùng(box: tuple[int, int, int, int]) -> tuple[slice, slice]:
    x0, y0, x1, y1 = box
    return slice(y0, y1), slice(x0, x1)
