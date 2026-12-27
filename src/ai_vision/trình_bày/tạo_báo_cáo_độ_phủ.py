"""Convert projection measurements to JSON-ready audit data."""

from typing import Sequence

from src.ai_vision.các_mô_đun.trích_xuất_hình_học import ĐộPhủTheoTrục


def tạo_báo_cáo_độ_phủ(các_số_đo: Sequence[ĐộPhủTheoTrục]) -> dict:
    """Keep original pixel counts and image coordinates; never infer a verdict."""
    return {
        "schema_version": "axis_coverage.v1",
        "coordinate_system": "rectified_tray",
        "method": "UNDILATED_DENSE_CHANGE_ROW_COLUMN_PROJECTION",
        "interpretation": "Pixels per row describe horizontal coverage; pixels per column describe vertical coverage.",
        "candidates": [{
            "id": item.id_vật,
            "assigned_pocket_id": item.id_hốc,
            "view_bbox_xywh": list(item.vùng_xem_xywh),
            "pocket_bbox_xywh": list(item.hộp_hốc_xywh) if item.hộp_hốc_xywh else None,
            "changed_pixels_per_row": item.pixel_theo_hàng.tolist(),
            "changed_pixels_per_column": item.pixel_theo_cột.tolist(),
            "pocket_pixels_per_row": item.pixel_hốc_theo_hàng.tolist(),
            "pocket_pixels_per_column": item.pixel_hốc_theo_cột.tolist(),
            "rows_with_change": item.số_hàng_có_thay_đổi,
            "columns_with_change": item.số_cột_có_thay_đổi,
            "changed_pixel_centroid_xy": [round(value, 3) for value in item.tâm_pixel_xy],
        } for item in các_số_đo],
        "limitations": [
            "A changed-pixel projection is not a complete physical object silhouette.",
            "These two images do not calibrate acceptance thresholds for position or size.",
        ],
    }
