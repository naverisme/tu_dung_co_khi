"""Hợp đồng định vị khay, không ràng buộc một phương pháp nhận biết cụ thể."""

from dataclasses import dataclass
from typing import Optional, Protocol, Tuple

import numpy as np


@dataclass(frozen=True)
class KếtQuảĐịnhVịKhay:
    """Đầu ra chung cho mọi chiến lược định vị khay."""

    góc_khay: Optional[Tuple[Tuple[float, float], ...]]
    phương_pháp: str
    độ_tin_cậy: float
    lý_do: Optional[str] = None


class BộĐịnhVịKhay(Protocol):
    """Giao diện để thay thế thủ công, ArUco, contour hay mô hình AI."""

    def định_vị(self, khung_bgr: np.ndarray) -> KếtQuảĐịnhVịKhay:
        """Suy ra bốn góc khay theo TL, TR, BR, BL từ frame hiện tại."""


class ĐịnhVịTừSetupThủCông:
    """Nhận kết quả chọn góc do công cụ setup trả về tại thời điểm chạy.

    Lớp này không lưu toạ độ trong mã hay profile. Công cụ setup/UI cung cấp
    góc của frame đang hiển thị, sau đó các module sau chỉ dùng hợp đồng chung.
    """

    def __init__(self, góc_được_chọn: Optional[Tuple[Tuple[float, float], ...]] = None):
        self.góc_được_chọn = góc_được_chọn

    def định_vị(self, khung_bgr: np.ndarray) -> KếtQuảĐịnhVịKhay:
        if self.góc_được_chọn is None:
            return KếtQuảĐịnhVịKhay(None, "setup_thủ_công", 0.0, "chưa_chọn_góc")
        if len(self.góc_được_chọn) != 4:
            return KếtQuảĐịnhVịKhay(None, "setup_thủ_công", 0.0, "cần_bốn_góc")
        return KếtQuảĐịnhVịKhay(self.góc_được_chọn, "setup_thủ_công", 1.0)


__all__ = [
    "BộĐịnhVịKhay",
    "KếtQuảĐịnhVịKhay",
    "ĐịnhVịTừSetupThủCông",
]
