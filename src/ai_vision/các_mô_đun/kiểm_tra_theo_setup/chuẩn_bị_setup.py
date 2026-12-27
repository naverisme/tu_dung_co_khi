"""Session-owned snapshot and reusable features; recreate when setup changes."""

from copy import deepcopy
from dataclasses import dataclass, fields, is_dataclass

import cv2
import numpy as np

from .hồ_sơ_setup import HồSơSetup
from .đo_hiệu_năng import byte_mảng_giữ_lại
from src.ai_vision.preprocessing.vùng_ảnh import cửa_sổ_mask, lát_cắt_vùng


def _freeze_arrays(item) -> None:
    if isinstance(item, np.ndarray):
        item.flags.writeable = False
    elif is_dataclass(item):
        for field in fields(item):
            _freeze_arrays(getattr(item, field.name))
    elif isinstance(item, dict):
        for value in item.values():
            _freeze_arrays(value)


@dataclass(frozen=True)
class SetupĐãChuẩnBị:
    setup: HồSơSetup
    lab_nền: np.ndarray
    profiles: dict
    retained_array_bytes: int
    gray_nền: np.ndarray | None = None
    blurred_gray_nền: np.ndarray | None = None
    local_rings: dict | None = None
    local_windows: dict | None = None


def chuẩn_bị_setup(setup: HồSơSetup) -> SetupĐãChuẩnBị:
    owned = deepcopy(setup)
    # Lab8 values are exact integers; float arithmetic happens at subtraction.
    lab = cv2.cvtColor(owned.nền.ảnh_nền, cv2.COLOR_BGR2LAB)
    profiles = {key: {name: np.count_nonzero(ref.mask_lõi, axis=axis).astype(float)
                      for name, axis in (("columns", 0), ("rows", 1))}
                for key, ref in owned.mẫu_vật.items()}
    gray = cv2.cvtColor(owned.nền.ảnh_nền, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    rings, windows = {}, {}
    light_policy = owned.chính_sách.get("illumination")
    if light_policy:
        from .ánh_sáng_từng_hốc import _vành_quanh_hốc
        radius = max(1, round(min(gray.shape) * light_policy["ring_width_fraction"]))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1, radius * 2 + 1))
        for key, mask in owned.masks_hốc.items():
            _, _, width, height = cv2.boundingRect(mask)
            search = max(1, int(np.ceil(min(width, height) * light_policy["maximum_local_translation_fraction"]))) + 1
            windows[key] = cửa_sổ_mask(mask, radius + search)
            expanded = _vành_quanh_hốc(mask, kernel, radius)
            rings[key] = expanded[lát_cắt_vùng(windows[key])].copy()
    _freeze_arrays(owned)
    _freeze_arrays(profiles)
    _freeze_arrays(rings)
    gray.flags.writeable = blurred.flags.writeable = False
    lab.flags.writeable = False
    return SetupĐãChuẩnBị(owned, lab, profiles,
                          byte_mảng_giữ_lại((owned, lab, profiles, gray, blurred, rings)),
                          gray, blurred, rings, windows)
