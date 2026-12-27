"""Unit tests for Tolerant Golden Baseline Contour Comparator (Bản 2 - Advanced Poka-Yoke)."""

import pytest
import numpy as np
import cv2

from src.ai_vision.inspection.tolerant_contour_comparator import (
    TolerantContourComparator,
    FeedbackTier,
    GoldenBaselineProfile,
)


def _create_synthetic_tool_crop(shape=(200, 100), shift_x=0, shift_y=0, angle_deg=0):
    """Tạo ảnh cắt giả lập với vật thể hình cờ lê/máy khoan."""
    h, w = shape
    img = np.zeros((h, w, 3), dtype=np.uint8)

    # Thân dụng cụ (Hình chữ nhật giữa)
    center = (w // 2 + shift_x, h // 2 + shift_y)
    rect_w, rect_h = 24, 120

    rect = ((center[0], center[1]), (rect_w, rect_h), angle_deg)
    box = cv2.boxPoints(rect)
    box = np.int32(box)
    cv2.fillPoly(img, [box], (220, 220, 220))

    # Đầu kẹp tròn phía trên
    top_pt = (int(center[0]), int(center[1] - rect_h // 2))
    cv2.circle(img, top_pt, 20, (220, 220, 220), -1)

    return img


def test_enrollment_and_serialization():
    comparator = TolerantContourComparator(default_tolerance_px=6)
    tool_img = _create_synthetic_tool_crop((200, 100))

    baseline = comparator.create_golden_baseline(
        slot_id="SLOT_01",
        tool_sku="DRILL_18V",
        tool_name="Máy Khoan Pin 18V",
        crop_bgr=tool_img
    )

    assert baseline is not None
    assert baseline.slot_id == "SLOT_01"
    assert baseline.nominal_area_px > 1000
    assert len(baseline.contour_points) > 20
    assert baseline.tolerance_px == 6

    # Test serialization
    data = TolerantContourComparator.baseline_to_dict(baseline)
    restored = TolerantContourComparator.baseline_from_dict(data)
    assert restored.tool_sku == baseline.tool_sku
    assert restored.nominal_area_px == baseline.nominal_area_px


def test_perfect_and_slight_clearance_match_green():
    comparator = TolerantContourComparator(default_tolerance_px=6)
    base_img = _create_synthetic_tool_crop((200, 100), shift_x=0, shift_y=0)

    baseline = comparator.create_golden_baseline(
        slot_id="SLOT_01",
        tool_sku="WRENCH_14",
        tool_name="Cờ Lê 14",
        crop_bgr=base_img
    )

    # Trường hợp 1: Trả vật chuẩn 100%
    res_perfect = comparator.compare(baseline, base_img)
    assert res_perfect.feedback_tier == FeedbackTier.GREEN_PASS
    assert res_perfect.match_score >= 0.90
    assert res_perfect.snapshot_required is False

    # Trường hợp 2: Trả vật hơi xô lệch 2 pixel do độ rơ hốc (+/- 1mm)
    return_slight_shift = _create_synthetic_tool_crop((200, 100), shift_x=2, shift_y=1)
    res_slight = comparator.compare(baseline, return_slight_shift)
    assert res_slight.feedback_tier == FeedbackTier.GREEN_PASS
    assert res_slight.in_band_ratio >= 0.85


def test_tilted_misaligned_warning_yellow():
    comparator = TolerantContourComparator(default_tolerance_px=5)
    base_img = _create_synthetic_tool_crop((200, 100))

    baseline = comparator.create_golden_baseline(
        slot_id="SLOT_01",
        tool_sku="DRILL_18V",
        tool_name="Máy Khoan Pin 18V",
        crop_bgr=base_img
    )

    # Thợ đặt máy khoan bị xoay xiên 11 độ trong gá đỡ (nhưng Z vẫn an toàn)
    tilted_img = _create_synthetic_tool_crop((200, 100), shift_x=3, angle_deg=11)
    res_tilt = comparator.compare(baseline, tilted_img, overheight_detected=False)

    assert res_tilt.feedback_tier == FeedbackTier.YELLOW_WARNING
    assert 0.60 <= res_tilt.match_score < 0.88
    assert res_tilt.snapshot_required is True
    assert res_tilt.audit_flag == "SUSPICIOUS_TILT"
    assert "CẢNH BÁO" in res_tilt.status_message


def test_overheight_violation_critical_red():
    comparator = TolerantContourComparator(default_tolerance_px=5)
    base_img = _create_synthetic_tool_crop((200, 100))

    baseline = comparator.create_golden_baseline(
        slot_id="SLOT_01",
        tool_sku="DRILL_18V",
        tool_name="Máy Khoan Pin 18V",
        crop_bgr=base_img
    )

    # Thợ đặt kênh máy khoan cắt tia rèm quang Laser Z (overheight_detected = True)
    res_overheight = comparator.compare(baseline, base_img, overheight_detected=True)

    assert res_overheight.feedback_tier == FeedbackTier.RED_CRITICAL
    assert res_overheight.is_physically_safe is False
    assert res_overheight.overheight_violation is True
    assert res_overheight.snapshot_required is True
    assert "BÁO ĐỘNG ĐỎ" in res_overheight.status_message
    assert res_overheight.audit_flag == "CRITICAL_COLLISION_RISK"


def test_wrong_tool_critical_red():
    comparator = TolerantContourComparator(default_tolerance_px=5)
    base_img = _create_synthetic_tool_crop((200, 100))

    baseline = comparator.create_golden_baseline(
        slot_id="SLOT_01",
        tool_sku="DRILL_18V",
        tool_name="Máy Khoan Pin 18V",
        crop_bgr=base_img
    )

    # Thợ bỏ một vật nhỏ xíu (như cờ lê 8 vào hốc máy khoan)
    tiny_img = np.zeros((200, 100, 3), dtype=np.uint8)
    cv2.circle(tiny_img, (50, 100), 10, (200, 200, 200), -1)

    res_wrong = comparator.compare(baseline, tiny_img, overheight_detected=False)
    assert res_wrong.feedback_tier == FeedbackTier.RED_CRITICAL
    assert res_wrong.match_score < 0.60
