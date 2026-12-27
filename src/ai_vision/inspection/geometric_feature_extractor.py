"""Geometric Feature Extractor (Chân lý Hình học Xác định - Deterministic Ground Truth).

Trích xuất và so khớp bộ 16 đặc tính hình học bất biến của dao cụ:
1. Chiều dài cực đại chuẩn hóa (Normalized Length)
2. Chiều rộng cực tiểu chuẩn hóa (Normalized Width)
3. Tỷ số khung hình tự nhiên (Aspect Ratio = L / W)
4. Diện tích vật thể (Contour Area)
5. Tỷ số lấp đầy bao lồi (Solidity = Area / Convex Hull Area)
6. Tỷ số lấp đầy hộp bao (Extent = Area / Bounding Box Area)
7. Độ nén đẳng chu vi (Compactness = 4 * pi * Area / Perimeter^2)
8. Tỷ số bất đối xứng khối lượng đầu-đuôi (Head-to-Tail Asymmetry)
9. Đặc trưng Topo học Euler (Euler Holes: đếm lỗ tròn kín - Cờ lê tròng = 1, Cờ lê miệng = 0)
10-16. Bộ 7 bất biến mô-men Hu log-scale (Hu Moments invariant to translation, scale, rotation)
"""

from typing import Dict, Optional, Tuple, Any
import math
import cv2
import numpy as np

from src.core.types import GeometricMetrics


class GeometricFeatureExtractor:
    """Bộ trích xuất và đo đạc trắc địa hình học xác định cho dao cụ cơ khí."""

    def __init__(self, tray_dimensions: Tuple[int, int] = (800, 400)):
        self.tray_w, self.tray_h = tray_dimensions

    def extract_contour_and_hierarchy(
        self,
        tool_crop_bgr: np.ndarray,
        candidate_mask: Optional[np.ndarray] = None
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Optional[np.ndarray]]:
        """
        Trích xuất contour mẹ (ngoài cùng) và các contour con (lỗ rỗng bên trong) kèm ma trận phân cấp.
        Trả về: (external_contour, clean_mask, hierarchy)
        """
        if tool_crop_bgr is None or tool_crop_bgr.size == 0:
            return None, None, None

        h, w = tool_crop_bgr.shape[:2]
        if candidate_mask is not None and candidate_mask.shape[:2] == (h, w) and np.count_nonzero(candidate_mask) > 100:
            bin_img = candidate_mask.copy()
        else:
            gray = cv2.cvtColor(tool_crop_bgr, cv2.COLOR_BGR2GRAY)
            # Lọc song phương bảo toàn góc cạnh sắc nét
            filtered = cv2.bilateralFilter(gray, 7, 45, 45)
            _, bin_img = cv2.threshold(filtered, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            # Kiểm tra 4 mép viền của ảnh crop: mép viền luôn là phông nền
            border_px = np.concatenate([bin_img[0, :], bin_img[-1, :], bin_img[:, 0], bin_img[:, -1]])
            if np.mean(border_px) > 127: # Nếu mép viền bị trắng -> đảo ngược để vật thể là màu trắng trên nền đen
                bin_img = cv2.bitwise_not(bin_img)

        # Làm mịn và khép kín đường bao thân dao cụ
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        bin_clean = cv2.morphologyEx(bin_img, cv2.MORPH_CLOSE, kernel)
        bin_clean = cv2.morphologyEx(bin_clean, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)))

        # Trích xuất phân cấp 2 cấp CCOMP (để đếm lỗ rỗng bên trong thân)
        cnts, hierarchy = cv2.findContours(bin_clean, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            return None, None, None

        # Lọc các contour có diện tích đủ lớn (> 500 px)
        valid_cnts = [(idx, c) for idx, c in enumerate(cnts) if cv2.contourArea(c) > 600]
        if not valid_cnts:
            return None, None, None

        # Contour mẹ lớn nhất
        best_idx, best_cnt = max(valid_cnts, key=lambda item: cv2.contourArea(item[1]))

        # Tạo mask sạch của riêng contour này
        mask = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(mask, [best_cnt], -1, 255, -1)

        return best_cnt, mask, hierarchy

    def extract_metrics_from_contour(
        self,
        contour: np.ndarray,
        crop_shape: Tuple[int, int],
        hierarchy: Optional[np.ndarray] = None
    ) -> GeometricMetrics:
        """
        Trích xuất toàn bộ 16 chỉ số hình học bất biến từ một đường bao contour cụ thể.
        """
        if contour is None or len(contour) < 3:
            return GeometricMetrics()

        h_crop, w_crop = crop_shape[:2]
        area = float(cv2.contourArea(contour))
        perimeter = float(cv2.arcLength(contour, True))

        # 1. Hộp bao xoay hướng (Rotated Bounding Box)
        rect = cv2.minAreaRect(contour)
        w_box, h_box = rect[1]
        length_px = float(max(w_box, h_box))
        width_px = float(min(w_box, h_box))
        aspect_ratio = float(length_px / max(1.0, width_px))

        # Chuẩn hóa theo kích thước khay
        length_norm = float(length_px / max(1.0, float(self.tray_h)))
        width_norm = float(width_px / max(1.0, float(self.tray_w)))

        # 2. Bao lồi và Solidity
        hull = cv2.convexHull(contour)
        hull_area = float(cv2.contourArea(hull))
        solidity = float(area / max(1.0, hull_area))

        # 3. Hộp bao đứng và Extent
        x, y, bw, bh = cv2.boundingRect(contour)
        extent = float(area / max(1.0, float(bw * bh)))

        # 4. Độ nén đẳng chu vi (Compactness: hình tròn = 1.0, que dài mảnh < 0.2)
        compactness = float((4.0 * math.pi * area) / max(1.0, perimeter ** 2))

        # 5. Tỷ số bất đối xứng khối lượng đầu - đuôi (Asymmetry Ratio)
        # Cắt đôi diện tích theo trục dọc của Bounding Box
        mask_cnt = np.zeros((h_crop, w_crop), dtype=np.uint8)
        cv2.drawContours(mask_cnt, [contour], -1, 255, -1)
        mid_y = y + bh // 2
        top_half_area = float(np.count_nonzero(mask_cnt[y:mid_y, x:x+bw]))
        bottom_half_area = float(np.count_nonzero(mask_cnt[mid_y:y+bh, x:x+bw]))
        asymmetry_ratio = float(top_half_area / max(1.0, bottom_half_area))

        # 6. Topo học (Euler Holes: đếm số lỗ rỗng khép kín)
        euler_holes = 0
        if hierarchy is not None and len(hierarchy) > 0:
            # Trong RETR_CCOMP, các lỗ rỗng con có parent là contour mẹ
            h_data = hierarchy[0]
            for node in h_data:
                # node: [Next, Previous, First_Child, Parent]
                # Nếu có parent >= 0 thì là lỗ rỗng bên trong
                if node[3] >= 0:
                    euler_holes += 1

        # 7. Bộ 7 bất biến mô-men Hu (log-scale)
        moments = cv2.moments(contour)
        hu = cv2.HuMoments(moments).flatten()
        hu_log = []
        for h_val in hu:
            val = float(h_val)
            sign = 1.0 if val >= 0 else -1.0
            log_h = -sign * math.log10(abs(val) + 1e-15)
            hu_log.append(round(log_h, 4))

        return GeometricMetrics(
            length_px=round(length_px, 1),
            width_px=round(width_px, 1),
            length_norm=round(length_norm, 4),
            width_norm=round(width_norm, 4),
            aspect_ratio=round(aspect_ratio, 2),
            area_px=round(area, 1),
            solidity=round(solidity, 4),
            extent=round(extent, 4),
            compactness=round(compactness, 4),
            asymmetry_ratio=round(asymmetry_ratio, 3),
            euler_holes=int(euler_holes),
            hu_moments=hu_log
        )

    def extract_metrics_from_crop(
        self,
        tool_crop_bgr: np.ndarray,
        candidate_mask: Optional[np.ndarray] = None
    ) -> Tuple[GeometricMetrics, Optional[np.ndarray]]:
        """Trích xuất trực tiếp từ ảnh cắt ROI một hốc rãnh."""
        cnt, mask, hier = self.extract_contour_and_hierarchy(tool_crop_bgr, candidate_mask=candidate_mask)
        if cnt is None:
            return GeometricMetrics(), None
        metrics = self.extract_metrics_from_contour(cnt, tool_crop_bgr.shape[:2], hierarchy=hier)
        return metrics, mask

    def compute_geometric_similarity(
        self,
        metrics_a: GeometricMetrics,
        metrics_b: GeometricMetrics
    ) -> float:
        """
        Tính điểm tương đồng hình học có trọng số [0.0 .. 1.0] giữa 2 bộ đặc tính.
        Không thể đánh lừa: Khác kích thước, khác hình dạng, hay khác số lỗ rỗng sẽ bị trừ điểm lập tức!
        """
        if metrics_a is None or metrics_b is None:
            return 0.0

        if metrics_a.area_px < 100 or metrics_b.area_px < 100:
            return 0.0

        # 1. Điểm số chiều dài & chiều rộng vật lý (Exponential decay)
        len_diff = abs(metrics_a.length_px - metrics_b.length_px) / max(metrics_a.length_px, metrics_b.length_px, 1.0)
        score_len = math.exp(-3.5 * len_diff)

        width_diff = abs(metrics_a.width_px - metrics_b.width_px) / max(metrics_a.width_px, metrics_b.width_px, 1.0)
        score_width = math.exp(-3.5 * width_diff)

        # 2. Điểm số Aspect Ratio
        ar_diff = abs(metrics_a.aspect_ratio - metrics_b.aspect_ratio) / max(metrics_a.aspect_ratio, metrics_b.aspect_ratio, 0.1)
        score_ar = math.exp(-2.5 * ar_diff)

        # 3. Điểm số Solidity & Extent
        solidity_diff = abs(metrics_a.solidity - metrics_b.solidity)
        extent_diff = abs(metrics_a.extent - metrics_b.extent)
        score_shape = max(0.0, 1.0 - 0.5 * (solidity_diff + extent_diff))

        # 4. Điểm số bất đối xứng khối lượng
        asym_diff = abs(metrics_a.asymmetry_ratio - metrics_b.asymmetry_ratio) / max(metrics_a.asymmetry_ratio, metrics_b.asymmetry_ratio, 0.1)
        score_asym = max(0.0, 1.0 - asym_diff)

        # 5. Điểm số Topo học Euler (Lỗ rỗng khép kín: cờ lê tròng vs cờ lê miệng)
        score_euler = 1.0 if metrics_a.euler_holes == metrics_b.euler_holes else 0.0

        # 6. Điểm số 7 bất biến Hu Moments
        score_hu = 0.5
        if metrics_a.hu_moments and metrics_b.hu_moments and len(metrics_a.hu_moments) == len(metrics_b.hu_moments):
            hu_dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(metrics_a.hu_moments[:4], metrics_b.hu_moments[:4])))
            score_hu = math.exp(-hu_dist / 3.0)

        # Tổng hợp có trọng số chuẩn mực công nghiệp
        total_score = (
            0.25 * score_len +
            0.15 * score_width +
            0.15 * score_ar +
            0.15 * score_shape +
            0.10 * score_asym +
            0.10 * score_euler +
            0.10 * score_hu
        )

        return round(float(np.clip(total_score, 0.0, 1.0)), 4)

    @staticmethod
    def to_dict(metrics: GeometricMetrics) -> Dict[str, Any]:
        """Tuần tự hóa đối tượng GeometricMetrics sang dictionary JSON."""
        return {
            "length_px": metrics.length_px,
            "width_px": metrics.width_px,
            "length_norm": metrics.length_norm,
            "width_norm": metrics.width_norm,
            "aspect_ratio": metrics.aspect_ratio,
            "area_px": metrics.area_px,
            "solidity": metrics.solidity,
            "extent": metrics.extent,
            "compactness": metrics.compactness,
            "asymmetry_ratio": metrics.asymmetry_ratio,
            "euler_holes": metrics.euler_holes,
            "hu_moments": metrics.hu_moments
        }

    @staticmethod
    def from_dict(d: Optional[Dict[str, Any]]) -> GeometricMetrics:
        """Khôi phục đối tượng GeometricMetrics từ dictionary JSON."""
        if not d or not isinstance(d, dict):
            return GeometricMetrics()
        return GeometricMetrics(
            length_px=float(d.get("length_px", 0.0)),
            width_px=float(d.get("width_px", 0.0)),
            length_norm=float(d.get("length_norm", 0.0)),
            width_norm=float(d.get("width_norm", 0.0)),
            aspect_ratio=float(d.get("aspect_ratio", 0.0)),
            area_px=float(d.get("area_px", 0.0)),
            solidity=float(d.get("solidity", 0.0)),
            extent=float(d.get("extent", 0.0)),
            compactness=float(d.get("compactness", 0.0)),
            asymmetry_ratio=float(d.get("asymmetry_ratio", 0.0)),
            euler_holes=int(d.get("euler_holes", 0)),
            hu_moments=list(d.get("hu_moments", []))
        )
