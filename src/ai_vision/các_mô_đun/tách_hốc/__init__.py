"""Mô-đun suy ra mask và biên hốc động từ ảnh khay trống đã đăng ký."""

from .tách_hốc_màu import BộTáchHốcMàu, ChínhSáchTáchHốc, KếtQuảTáchHốc, TrạngTháiTáchHốc
from .hốc_tham_chiếu import BộTríchXuấtHốcThamChiếu, HốcThamChiếu
from .đăng_ký_hốc import BộĐăngKýHốc, HốcĐãĐăngKý, TrạngTháiHiểnThịHốc
from .thiết_lập_hốc_trống import (
    BộThiếtLậpHốcTrống,
    KếtQuảThiếtLậpHốcTrống,
    MẫuHốcTrống,
    TrạngTháiThiếtLậpHốc,
)

__all__ = [
    "BộTáchHốcMàu",
    "ChínhSáchTáchHốc",
    "KếtQuảTáchHốc",
    "TrạngTháiTáchHốc",
    "BộTríchXuấtHốcThamChiếu",
    "HốcThamChiếu",
    "BộĐăngKýHốc",
    "HốcĐãĐăngKý",
    "TrạngTháiHiểnThịHốc",
    "BộThiếtLậpHốcTrống",
    "KếtQuảThiếtLậpHốcTrống",
    "MẫuHốcTrống",
    "TrạngTháiThiếtLậpHốc",
]
