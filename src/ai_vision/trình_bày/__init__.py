"""Sinh ảnh trực quan từ kết quả lõi; không chứa thuật toán phán đoán."""

from .vẽ_hốc_và_vật import vẽ_hốc_và_vật
from .vẽ_báo_cáo_ảnh import tạo_bảng_ảnh, vẽ_trạng_thái_hốc
from .tạo_báo_cáo_dữ_liệu import tạo_báo_cáo_dữ_liệu
from .vẽ_sai_lệch_vật import tạo_lưới_tình_huống, vẽ_sai_lệch_vật
from .vẽ_so_sánh_căn_chỉnh import vẽ_so_sánh_căn_chỉnh
from .vẽ_vật_toàn_khay import vẽ_vật_toàn_khay
from .vẽ_pixel_trong_ngoài_hốc import vẽ_pixel_trong_ngoài_hốc
from .vẽ_độ_phủ_trục import tạo_bảng_độ_phủ, vẽ_độ_phủ_trục
from .tạo_báo_cáo_độ_phủ import tạo_báo_cáo_độ_phủ

__all__ = ["vẽ_hốc_và_vật", "tạo_bảng_ảnh", "vẽ_trạng_thái_hốc", "tạo_báo_cáo_dữ_liệu", "vẽ_sai_lệch_vật", "tạo_lưới_tình_huống", "vẽ_so_sánh_căn_chỉnh", "vẽ_vật_toàn_khay", "vẽ_pixel_trong_ngoài_hốc", "vẽ_độ_phủ_trục", "tạo_bảng_độ_phủ", "tạo_báo_cáo_độ_phủ"]
