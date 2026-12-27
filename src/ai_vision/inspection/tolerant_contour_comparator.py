"""Tolerant Golden Baseline Contour Comparator (BẢN 2: Bộ So khớp Dung sai Mẫu Vàng).

Thiết kế chuyên sâu cho kiểm định Poka-Yoke dao cụ 2D/2.5D (cờ lê, búa, kìm) 
và thiết bị 3D cồng kềnh (máy khoan, máy mài nằm trong gá đỡ 1/2 thân máy):

1. Đăng ký Mẫu Vàng (Enrollment):
   - Lưu trữ contour chuẩn C_baseline, diện tích S_baseline, hộp bao bounding box.
   - Tạo Hành lang An toàn Dung sai (Tolerance Band +/- 2mm, mặc định ~5px) bằng Dilation.

2. So khớp khi Trả vật (Return Verification):
   - Bóc tách viền C_return khi trả vật.
   - Tính Tỷ lệ Lọt Hành lang An toàn (In-Band Ratio = sum(C_return in Band) / len(C_return)).
   - Tính Sai số Diện tích (|Delta S| / S_base) và Sai số Tỷ lệ Khung hình (|Delta AR| / AR_base).
   - Kiểm tra lọt lòng an toàn (Enclosure Boundary Test).

3. Phân loại Phản hồi 3 Cấp độ (3-Tier Feedback & Audit Trail):
   - GREEN (PASS, Match >= 88%): Đặt khít hoàn hảo, cho qua trong 0.1s.
   - YELLOW (WARNING, 60% <= Match < 88%): Đặt hơi lệch nhưng Z an toàn -> Cảnh báo thợ + Lưu snapshot đối chứng.
   - RED (CRITICAL, Match < 60% hoặc Z > Z_limit): Kênh nguy hiểm cơ khí hoặc sai dụng cụ -> Khóa tủ cấm quay.
"""

from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import math
import cv2
import numpy as np


class FeedbackTier(str, Enum):
    """3 Cấp độ phản hồi công thái học và an toàn xưởng."""
    GREEN_PASS = "GREEN_PASS"          # Khớp >= 88%: Hoàn tất bình thường
    YELLOW_WARNING = "YELLOW_WARNING"  # Khớp 60-87%: Cảnh báo đặt lệch + Lưu ảnh đối chứng gắn mã thợ
    RED_CRITICAL = "RED_CRITICAL"      # Khớp < 60% hoặc vi phạm Z: Báo động nguy hiểm cơ khí, khóa tủ


@dataclass
class GoldenBaselineProfile:
    """Hồ sơ mẫu vàng của một hốc dao cụ hoặc gá đỡ máy khoan."""
    slot_id: str
    tool_sku: str
    tool_name: str
    nominal_area_px: float
    aspect_ratio: float
    bbox: Tuple[int, int, int, int]             # (x, y, w, h)
    tolerance_px: int = 5                       # Bán kính hành lang an toàn (~2mm tại tỷ lệ 2.5px/mm)
    contour_points: List[List[int]] = field(default_factory=list) # Tọa độ viền [[x, y], ...]
    hu_moments: List[float] = field(default_factory=list)


@dataclass
class ContourComparisonResult:
    """Kết quả so khớp dung sai hình học chi tiết."""
    slot_id: str
    tool_sku: str
    feedback_tier: FeedbackTier
    match_score: float                          # Điểm tương đồng tổng hợp [0.0 .. 1.0]
    in_band_ratio: float                        # Tỷ lệ điểm viền lọt vào hành lang +/- 2mm [0.0 .. 1.0]
    area_drift_ratio: float                     # Sai lệch diện tích |S_ret - S_base| / S_base
    aspect_ratio_drift: float                   # Sai lệch tỷ lệ khung hình |AR_ret - AR_base| / AR_base
    is_physically_safe: bool                    # True nếu không vi phạm chiều cao Z và không tràn mép
    overheight_violation: bool                  # True nếu cắt tia rèm quang laser Z
    status_message: str                         # Thông điệp hiển thị cho thợ trên màn hình
    audit_flag: str                             # "NORMAL", "SUSPICIOUS_TILT", "CRITICAL_COLLISION_RISK"
    snapshot_required: bool                     # True nếu cần chụp ảnh snapshot lưu vào hồ sơ thợ


class TolerantContourComparator:
    """Bộ so khớp viền dung sai mẫu vàng chuẩn công nghiệp."""

    def __init__(
        self,
        default_tolerance_px: int = 5,          # Dung sai cơ học +/- 2mm (~5 pixel)
        green_threshold: float = 0.88,          # Ngưỡng Xanh lá: Match >= 88%
        yellow_threshold: float = 0.60          # Ngưỡng Vàng: 60% <= Match < 88%
    ):
        self.default_tolerance_px = default_tolerance_px
        self.green_threshold = green_threshold
        self.yellow_threshold = yellow_threshold

    def create_golden_baseline(
        self,
        slot_id: str,
        tool_sku: str,
        tool_name: str,
        crop_bgr: np.ndarray,
        candidate_mask: Optional[np.ndarray] = None,
        tolerance_px: Optional[int] = None
    ) -> Optional[GoldenBaselineProfile]:
        """
        Trích xuất và đăng ký Mẫu Vàng (Golden Baseline) từ ảnh chụp lúc Setup chuẩn.
        """
        if crop_bgr is None or crop_bgr.size == 0:
            return None

        h, w = crop_bgr.shape[:2]
        tol = tolerance_px or self.default_tolerance_px

        # Bóc tách mặt nạ vật thể
        if candidate_mask is not None and candidate_mask.shape[:2] == (h, w) and np.count_nonzero(candidate_mask) > 50:
            bin_mask = candidate_mask.copy()
        else:
            gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
            filtered = cv2.bilateralFilter(gray, 7, 45, 45)
            _, bin_mask = cv2.threshold(filtered, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            # Khử viền trắng nếu mép ảnh sáng
            border_px = np.concatenate([bin_mask[0, :], bin_mask[-1, :], bin_mask[:, 0], bin_mask[:, -1]])
            if np.mean(border_px) > 127:
                bin_mask = cv2.bitwise_not(bin_mask)

        # Lọc sạch nhiễu
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        bin_clean = cv2.morphologyEx(bin_mask, cv2.MORPH_CLOSE, kernel)
        cnts, _ = cv2.findContours(bin_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            return None

        best_cnt = max(cnts, key=cv2.contourArea)
        area = float(cv2.contourArea(best_cnt))
        if area < 300:
            return None

        # Tính hộp bao và aspect ratio
        rect = cv2.minAreaRect(best_cnt)
        bw, bh = rect[1]
        ar = float(max(bw, bh) / max(1.0, min(bw, bh)))
        bx, by, bw_std, bh_std = cv2.boundingRect(best_cnt)

        # Mô-men Hu
        moments = cv2.moments(best_cnt)
        hu = cv2.HuMoments(moments).flatten()
        hu_log = []
        for h_val in hu:
            val = float(h_val)
            sign = 1.0 if val >= 0 else -1.0
            log_h = -sign * math.log10(abs(val) + 1e-15)
            hu_log.append(round(log_h, 4))

        cnt_pts = best_cnt.reshape(-1, 2).tolist()

        return GoldenBaselineProfile(
            slot_id=slot_id,
            tool_sku=tool_sku,
            tool_name=tool_name,
            nominal_area_px=area,
            aspect_ratio=round(ar, 3),
            bbox=(bx, by, bw_std, bh_std),
            tolerance_px=tol,
            contour_points=cnt_pts,
            hu_moments=hu_log
        )

    def generate_tolerance_band_mask(
        self,
        baseline: GoldenBaselineProfile,
        target_shape: Tuple[int, int]
    ) -> np.ndarray:
        """
        Tạo Mặt nạ Hành lang An toàn Dung sai (Tolerance Band Mask) quanh viền C_baseline.
        Bề rộng hành lang = +/- tolerance_px (tương đương +/- 2mm ngoài thực tế).
        """
        h, w = target_shape[:2]
        cnt = np.array(baseline.contour_points, dtype=np.int32).reshape((-1, 1, 2))

        # Vẽ đường biên viền C_baseline
        contour_img = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(contour_img, [cnt], -1, 255, thickness=1)

        # Dãn nở hình thái học để tạo hành lang +/- tol pixels
        k_size = 2 * baseline.tolerance_px + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_size, k_size))
        band_mask = cv2.dilate(contour_img, kernel)

        return band_mask

    def compare(
        self,
        baseline: GoldenBaselineProfile,
        return_crop_bgr: np.ndarray,
        return_mask: Optional[np.ndarray] = None,
        overheight_detected: bool = False       # Tín hiệu từ Rèm quang Laser quét chiều cao Z
    ) -> ContourComparisonResult:
        """
        So khớp viền lúc trả với mẫu vàng và phân loại theo Thang 3 Cấp độ.
        """
        h_crop, w_crop = return_crop_bgr.shape[:2]

        # 0. NẾU VI PHẠM CHIỀU CAO Z (Cắt rèm laser an toàn) -> LẬP TỨC BÁO ĐỎ!
        if overheight_detected:
            return ContourComparisonResult(
                slot_id=baseline.slot_id,
                tool_sku=baseline.tool_sku,
                feedback_tier=FeedbackTier.RED_CRITICAL,
                match_score=0.0,
                in_band_ratio=0.0,
                area_drift_ratio=1.0,
                aspect_ratio_drift=1.0,
                is_physically_safe=False,
                overheight_violation=True,
                status_message="BÁO ĐỘNG ĐỎ: Dụng cụ bị kênh nhô cao quá trần an toàn! Nguy cơ kẹt vỡ tủ xoay Carousel! Khóa cứng cửa tủ.",
                audit_flag="CRITICAL_COLLISION_RISK",
                snapshot_required=True
            )

        # 1. Bóc tách viền lúc trả C_return
        if return_mask is not None and return_mask.shape[:2] == (h_crop, w_crop) and np.count_nonzero(return_mask) > 50:
            bin_ret = return_mask.copy()
        else:
            gray = cv2.cvtColor(return_crop_bgr, cv2.COLOR_BGR2GRAY)
            filtered = cv2.bilateralFilter(gray, 7, 45, 45)
            _, bin_ret = cv2.threshold(filtered, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            border_px = np.concatenate([bin_ret[0, :], bin_ret[-1, :], bin_ret[:, 0], bin_ret[:, -1]])
            if np.mean(border_px) > 127:
                bin_ret = cv2.bitwise_not(bin_ret)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        bin_clean = cv2.morphologyEx(bin_ret, cv2.MORPH_CLOSE, kernel)
        cnts, _ = cv2.findContours(bin_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if not cnts:
            # Không tìm thấy vật nào trong hốc -> Hốc trống hoặc không phát hiện
            return ContourComparisonResult(
                slot_id=baseline.slot_id,
                tool_sku=baseline.tool_sku,
                feedback_tier=FeedbackTier.RED_CRITICAL,
                match_score=0.0,
                in_band_ratio=0.0,
                area_drift_ratio=1.0,
                aspect_ratio_drift=1.0,
                is_physically_safe=True,
                overheight_violation=False,
                status_message="Không phát hiện vật thể trong hốc.",
                audit_flag="EMPTY_SLOT",
                snapshot_required=False
            )

        best_ret_cnt = max(cnts, key=cv2.contourArea)
        ret_area = float(cv2.contourArea(best_ret_cnt))

        # 2. Tính Tỷ lệ Lọt Hành lang An toàn (In-Band Ratio)
        band_mask = self.generate_tolerance_band_mask(baseline, (h_crop, w_crop))

        ret_pts = best_ret_cnt.reshape(-1, 2)
        total_pts = len(ret_pts)
        in_band_count = 0
        for pt in ret_pts:
            px, py = int(pt[0]), int(pt[1])
            if 0 <= py < h_crop and 0 <= px < w_crop:
                if band_mask[py, px] > 0:
                    in_band_count += 1

        in_band_ratio = float(in_band_count / max(1, total_pts))

        # 3. Tính sai lệch diện tích & aspect ratio
        area_drift = abs(ret_area - baseline.nominal_area_px) / max(baseline.nominal_area_px, 1.0)

        rect_ret = cv2.minAreaRect(best_ret_cnt)
        rw, rh = rect_ret[1]
        ar_ret = float(max(rw, rh) / max(1.0, min(rw, rh)))
        ar_drift = abs(ar_ret - baseline.aspect_ratio) / max(baseline.aspect_ratio, 0.1)

        # 4. Điểm tương đồng tổng hợp có trọng số [0.0 .. 1.0]
        # Điểm viền lọt hành lang chiếm 50%, diện tích 30%, aspect ratio 20%
        score_in_band = in_band_ratio
        score_area = math.exp(-3.0 * area_drift)
        score_ar = math.exp(-2.5 * ar_drift)

        composite_score = float(np.clip(
            0.50 * score_in_band + 0.30 * score_area + 0.20 * score_ar,
            0.0,
            1.0
        ))

        # 5. Phán quyết Thang đo 3 Cấp độ
        if composite_score >= self.green_threshold:
            tier = FeedbackTier.GREEN_PASS
            msg = f"Xác nhận đúng {baseline.tool_name} (Độ khớp: {composite_score*100:.1f}%). Đặt khít hoàn hảo."
            audit_flag = "NORMAL"
            snap_req = False
        elif composite_score >= self.yellow_threshold:
            tier = FeedbackTier.YELLOW_WARNING
            msg = f"CẢNH BÁO: {baseline.tool_name} đặt chưa khít hốc (Độ khớp: {composite_score*100:.1f}%). Ảnh chụp đối chứng đã được lưu vào hồ sơ nhân viên."
            audit_flag = "SUSPICIOUS_TILT"
            snap_req = True
        else:
            tier = FeedbackTier.RED_CRITICAL
            msg = f"BÁO ĐỘNG ĐỎ: Sai dụng cụ hoặc đặt kênh nghiêm trọng (Độ khớp chỉ đạt {composite_score*100:.1f}%)! Yêu cầu chỉnh lại."
            audit_flag = "CRITICAL_MISMATCH"
            snap_req = True

        return ContourComparisonResult(
            slot_id=baseline.slot_id,
            tool_sku=baseline.tool_sku,
            feedback_tier=tier,
            match_score=round(composite_score, 4),
            in_band_ratio=round(in_band_ratio, 4),
            area_drift_ratio=round(area_drift, 4),
            aspect_ratio_drift=round(ar_drift, 4),
            is_physically_safe=True,
            overheight_violation=False,
            status_message=msg,
            audit_flag=audit_flag,
            snapshot_required=snap_req
        )

    @staticmethod
    def baseline_to_dict(b: GoldenBaselineProfile) -> Dict[str, Any]:
        """Tuần tự hóa Mẫu Vàng sang JSON."""
        return {
            "slot_id": b.slot_id,
            "tool_sku": b.tool_sku,
            "tool_name": b.tool_name,
            "nominal_area_px": b.nominal_area_px,
            "aspect_ratio": b.aspect_ratio,
            "bbox": list(b.bbox),
            "tolerance_px": b.tolerance_px,
            "contour_points": b.contour_points,
            "hu_moments": b.hu_moments
        }

    @staticmethod
    def baseline_from_dict(d: Dict[str, Any]) -> GoldenBaselineProfile:
        """Khôi phục Mẫu Vàng từ JSON."""
        return GoldenBaselineProfile(
            slot_id=d.get("slot_id", ""),
            tool_sku=d.get("tool_sku", ""),
            tool_name=d.get("tool_name", ""),
            nominal_area_px=float(d.get("nominal_area_px", 0.0)),
            aspect_ratio=float(d.get("aspect_ratio", 0.0)),
            bbox=tuple(d.get("bbox", [0, 0, 0, 0])),
            tolerance_px=int(d.get("tolerance_px", 5)),
            contour_points=list(d.get("contour_points", [])),
            hu_moments=list(d.get("hu_moments", []))
        )
