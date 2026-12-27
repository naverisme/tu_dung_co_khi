"""Reference data belongs to one pocket and setup; inspection never updates it."""

from dataclasses import dataclass
import hashlib

import numpy as np

from ..tách_nền_khay.chênh_lệch_cố_định import MẫuNềnCốĐịnh
from ..trích_xuất_hình_học.đo_phủ_kích_thước import PhủKíchThước


@dataclass(frozen=True)
class MẫuVậtTheoHốc:
    id_hốc: str
    mask_lõi: np.ndarray
    số_đo: PhủKíchThước
    góc: float
    độ_ổn_định_trục: float
    tỷ_lệ_bão_hòa: float


@dataclass(frozen=True)
class HồSơSetup:
    id_setup: str
    nền: MẫuNềnCốĐịnh
    masks_hốc: dict[str, np.ndarray]
    mẫu_vật: dict[str, MẫuVậtTheoHốc]
    mã_ảnh_setup_có_vật: str
    chính_sách: dict


def mã_ảnh(ảnh: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(ảnh).tobytes()).hexdigest()


def góc_và_độ_ổn_định(mask: np.ndarray) -> tuple[float, float]:
    ys, xs = np.nonzero(mask)
    if len(xs) < 3:
        return 0.0, 0.0
    values, vectors = np.linalg.eigh(np.cov(np.column_stack((xs, ys)), rowvar=False))
    axis = vectors[:, 1]
    angle = float(np.degrees(np.arctan2(axis[1], axis[0])) % 180)
    return angle, float(values[1] / max(values[0], 1e-9))


def tỷ_lệ_bão_hòa(ảnh: np.ndarray, mask: np.ndarray) -> float:
    return float(np.mean(np.all(ảnh[mask > 0] >= 250, axis=1)))
