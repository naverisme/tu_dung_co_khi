"""Evaluate measurements against the reference of the same registered pocket."""

from dataclasses import asdict

import numpy as np

from ..tách_nền_khay.phát_hiện_vật_toàn_khay import ỨngViênVật
from ..trích_xuất_hình_học.đo_phủ_kích_thước import DungSaiPhủ, đo_phủ_kích_thước, so_sánh_phủ_kích_thước
from .hồ_sơ_setup import MẫuVậtTheoHốc, góc_và_độ_ổn_định, tỷ_lệ_bão_hòa
from .dung_sai_ba_vùng import phân_loại_sai_lệch, tổng_hợp_tiêu_chí
from ..trích_xuất_hình_học.phân_bố_pixel import so_sánh_phân_bố


def đánh_giá_hốc(
    mẫu: MẫuVậtTheoHốc, ứng_viên: ỨngViênVật, mask_hốc: np.ndarray,
    ảnh: np.ndarray, chính_sách: dict,
    quyết_định: dict | None = None,
    cached_profile: dict | None = None, chi_tiết: bool = True,
) -> dict:
    measured = đo_phủ_kích_thước(ứng_viên.mask_lõi, mask_hốc)
    comparison = so_sánh_phủ_kích_thước(mẫu.số_đo, measured, DungSaiPhủ(
        chính_sách["width_tolerance"], chính_sách["height_tolerance"], chính_sách["center_tolerance"]))
    angle, stability = góc_và_độ_ổn_định(ứng_viên.mask_lõi)
    angle_delta = abs((angle - mẫu.góc + 90) % 180 - 90)
    area_ratio = measured.pixel_vật / mẫu.số_đo.pixel_vật
    saturation_delta = tỷ_lệ_bão_hòa(ảnh, mask_hốc) - mẫu.tỷ_lệ_bão_hòa
    outside_delta = measured.tỷ_lệ_pixel_ngoài_hốc - mẫu.số_đo.tỷ_lệ_pixel_ngoài_hốc
    reasons = []
    if measured.chạm_biên_ảnh:
        reasons.append("OBJECT_TOUCHES_IMAGE_EDGE")
    if min(stability, mẫu.độ_ổn_định_trục) < chính_sách["minimum_axis_stability"]:
        reasons.append("UNCERTAIN_ORIENTATION")
    if angle_delta > chính_sách["maximum_angle_degrees"]:
        reasons.append("ROTATED_OBJECT_SIZE_UNCERTAIN")
    if not chính_sách["minimum_core_area_ratio"] <= area_ratio <= chính_sách["maximum_core_area_ratio"]:
        reasons.append("CHANGE_SUPPORT_DIFFERS_FROM_SETUP")
    if saturation_delta > chính_sách["maximum_saturation_increase"]:
        reasons.append("INCREASED_GLARE")
    if reasons:
        state = "CAN_XAC_NHAN"
    elif comparison.trạng_thái_vị_trí == "LECH_TAM" or outside_delta > chính_sách["maximum_outside_increase"]:
        state = "SAI_VI_TRI_THU_NGHIEM"
    elif comparison.trạng_thái_kích_thước == "NGOAI_DUNG_SAI_DO_PHU":
        state = "SAI_DO_PHU_THU_NGHIEM"
    else:
        state = "DAT_DO_PHU_THU_NGHIEM"
    criteria, profiles = {}, {}
    if quyết_định is not None:
        def judge(error, limit, band):
            return phân_loại_sai_lệch(float(error), limit, quyết_định[band])

        placement = tổng_hợp_tiêu_chí([
            judge(max(abs(comparison.lệch_tâm_ngang), abs(comparison.lệch_tâm_dọc)),
                  chính_sách["center_tolerance"], "position_uncertainty"),
            judge(max(0.0, outside_delta), chính_sách["maximum_outside_increase"], "outside_uncertainty"),
        ])
        stable_axis = min(stability, mẫu.độ_ổn_định_trục) >= chính_sách["minimum_axis_stability"]
        orientation = (judge(angle_delta, chính_sách["maximum_angle_degrees"], "angle_uncertainty_degrees")
                       if stable_axis else "CAN_XAC_NHAN")
        size = tổng_hợp_tiêu_chí([
            judge(abs(comparison.tỷ_lệ_ngang_so_mẫu - 1), chính_sách["width_tolerance"], "span_uncertainty"),
            judge(abs(comparison.tỷ_lệ_dọc_so_mẫu - 1), chính_sách["height_tolerance"], "span_uncertainty"),
        ])
        profiles = so_sánh_phân_bố(mẫu.mask_lõi, ứng_viên.mask_lõi, cached_profile, chi_tiết)
        shape = judge(profiles["maximum_distance"], quyết_định["profile_distance_limit"], "profile_uncertainty")
        if orientation != "DAT":
            size = shape = "CAN_XAC_NHAN"
        if "CHANGE_SUPPORT_DIFFERS_FROM_SETUP" in reasons:
            size = "CAN_XAC_NHAN"
        if area_ratio < chính_sách["minimum_core_area_ratio"]:
            # A fragment or edge artifact cannot establish the pose of the full tool.
            placement = orientation = shape = "CAN_XAC_NHAN"
            reasons.append("INSUFFICIENT_SUPPORT_FOR_TOOL_POSE")
        if measured.chạm_biên_ảnh or "INCREASED_GLARE" in reasons:
            placement = orientation = size = shape = "CAN_XAC_NHAN"
        criteria = {"presence": "CO_BANG_CHUNG", "position": placement,
                    "orientation": orientation, "coverage_size": size,
                    "pixel_distribution": shape, "identity": "CHUA_NHAN_DANG_LOAI_VAT"}
        if "KHONG_DAT" in (placement, orientation):
            state = "SAI_VI_TRI_THU_NGHIEM"
        elif size == "KHONG_DAT":
            state = "SAI_DO_PHU_THU_NGHIEM"
        elif shape == "KHONG_DAT":
            state = "SAI_PHAN_BO_PIXEL_THU_NGHIEM"
        elif reasons or "CAN_XAC_NHAN" in (placement, orientation, size, shape):
            state = "CAN_XAC_NHAN"
        else:
            state = "DAT_DO_PHU_THU_NGHIEM"
    return {"pocket_id": mẫu.id_hốc, "candidate_id": ứng_viên.id_vật,
            "state": state, "reasons": reasons, "measurement": asdict(measured),
            "comparison": asdict(comparison), "angle_delta_degrees": angle_delta,
            "axis_stability": stability, "core_area_ratio": area_ratio,
            "saturation_increase": saturation_delta, "outside_fraction_increase": outside_delta,
            "criteria": criteria, "profiles": profiles,
            "decision_guard_bands": quyết_định}
