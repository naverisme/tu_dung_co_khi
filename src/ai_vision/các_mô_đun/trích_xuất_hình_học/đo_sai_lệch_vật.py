"""Đo vị trí và kích thước vật so với mẫu đúng trong cùng hốc."""

from dataclasses import asdict, dataclass
import numpy as np


@dataclass(frozen=True)
class SaiLệchVật:
    lệch_tâm_ngang_theo_rộng_hốc: float
    lệch_tâm_dọc_theo_dài_hốc: float
    tỷ_lệ_diện_tích_so_mẫu: float
    tỷ_lệ_rộng_so_mẫu: float
    tỷ_lệ_dài_so_mẫu: float
    tỷ_lệ_vật_trong_hốc: float
    giảm_tỷ_lệ_trong_hốc_so_mẫu: float
    iou_so_mẫu: float
    lệch_tâm_dọc_trục_hốc: float
    lệch_tâm_ngang_trục_hốc: float
    tỷ_lệ_dài_theo_trục_hốc: float
    tỷ_lệ_rộng_theo_trục_hốc: float
    độ_ổn_định_trục_hốc: float

    def to_dict(self) -> dict:
        return asdict(self)


def đo_sai_lệch_vật(mask_mẫu: np.ndarray, mask_hiện_tại: np.ndarray, mask_hốc: np.ndarray) -> SaiLệchVật:
    """Dùng mask đầy đủ, gồm phần nằm ngoài hốc, để đo đặt lệch."""
    if any(not isinstance(mask, np.ndarray) or mask.ndim != 2 for mask in (mask_mẫu, mask_hiện_tại, mask_hốc)):
        raise ValueError("All masks must be single-channel images.")
    if mask_mẫu.shape != mask_hiện_tại.shape or mask_mẫu.shape != mask_hốc.shape:
        raise ValueError("All masks must have the same shape.")
    reference = mask_mẫu > 0
    current = mask_hiện_tại > 0
    pocket = mask_hốc > 0
    if not np.any(reference) or not np.any(current) or not np.any(pocket):
        raise ValueError("Reference, current object and pocket masks must be non-empty.")

    ref_y, ref_x = np.nonzero(reference)
    cur_y, cur_x = np.nonzero(current)
    pocket_y, pocket_x = np.nonzero(pocket)
    pocket_width = int(pocket_x.max() - pocket_x.min() + 1)
    pocket_height = int(pocket_y.max() - pocket_y.min() + 1)
    ref_width = int(ref_x.max() - ref_x.min() + 1)
    ref_height = int(ref_y.max() - ref_y.min() + 1)
    current_width = int(cur_x.max() - cur_x.min() + 1)
    current_height = int(cur_y.max() - cur_y.min() + 1)
    intersection = int(np.count_nonzero(reference & current))
    union = int(np.count_nonzero(reference | current))
    current_inside = float(np.count_nonzero(current & pocket) / current.sum())
    reference_inside = float(np.count_nonzero(reference & pocket) / reference.sum())
    pocket_points = np.column_stack((pocket_x, pocket_y)).astype(np.float64)
    covariance = np.cov(pocket_points, rowvar=False)
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)
    long_axis = eigenvectors[:, 1]
    if long_axis[1] < 0:
        long_axis = -long_axis
    short_axis = np.array((long_axis[1], -long_axis[0]))
    axis_stability = float(eigenvalues[1] / max(eigenvalues[0], 1e-9))

    reference_points = np.column_stack((ref_x, ref_y)).astype(np.float64)
    current_points = np.column_stack((cur_x, cur_y)).astype(np.float64)
    center_delta = current_points.mean(axis=0) - reference_points.mean(axis=0)

    def projected_extent(points: np.ndarray, axis: np.ndarray) -> float:
        projection = points @ axis
        return float(projection.max() - projection.min() + 1.0)

    pocket_length = projected_extent(pocket_points, long_axis)
    pocket_breadth = projected_extent(pocket_points, short_axis)
    reference_length = projected_extent(reference_points, long_axis)
    reference_breadth = projected_extent(reference_points, short_axis)
    current_length = projected_extent(current_points, long_axis)
    current_breadth = projected_extent(current_points, short_axis)
    return SaiLệchVật(
        lệch_tâm_ngang_theo_rộng_hốc=round(float((cur_x.mean() - ref_x.mean()) / pocket_width), 5),
        lệch_tâm_dọc_theo_dài_hốc=round(float((cur_y.mean() - ref_y.mean()) / pocket_height), 5),
        tỷ_lệ_diện_tích_so_mẫu=round(float(current.sum() / reference.sum()), 5),
        tỷ_lệ_rộng_so_mẫu=round(float(current_width / ref_width), 5),
        tỷ_lệ_dài_so_mẫu=round(float(current_height / ref_height), 5),
        tỷ_lệ_vật_trong_hốc=round(current_inside, 5),
        giảm_tỷ_lệ_trong_hốc_so_mẫu=round(reference_inside - current_inside, 5),
        iou_so_mẫu=round(float(intersection / union), 5),
        lệch_tâm_dọc_trục_hốc=round(float(center_delta @ long_axis / pocket_length), 5),
        lệch_tâm_ngang_trục_hốc=round(float(center_delta @ short_axis / pocket_breadth), 5),
        tỷ_lệ_dài_theo_trục_hốc=round(float(current_length / reference_length), 5),
        tỷ_lệ_rộng_theo_trục_hốc=round(float(current_breadth / reference_breadth), 5),
        độ_ổn_định_trục_hốc=round(axis_stability, 5),
    )
