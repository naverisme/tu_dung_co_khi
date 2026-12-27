"""Frame and Tray Locator Engine (BƯỚC 1: Định vị & Nắn phẳng Phối cảnh Khay).

Transforms oblique angle camera views (~60°) to standardized 2D Top-Down planar view (800x400)
using 4-point Perspective Homography transformation.

Supports:
1. Preset calibration corners from tray profile / configuration.
2. ArUco 4-marker quadrilateral detection (DICT_4X4_50).
3. Automatic color-boundary contour fallback.
"""

from typing import List, Optional, Tuple
import cv2
import numpy as np


class FrameTrayLocator:
    """Định vị khay và nắn phẳng phối cảnh đưa về hệ toạ độ chuẩn hoá 2D Top-Down."""

    DEFAULT_TARGET_SIZE = (800, 400)  # (w, h) chuẩn hoá top-down

    def __init__(self, target_size: Optional[Tuple[int, int]] = None):
        self.target_size = target_size or self.DEFAULT_TARGET_SIZE

    def warp_perspective(
        self,
        img_bgr: np.ndarray,
        corners: List[List[int]],
        target_size: Optional[Tuple[int, int]] = None,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Nắn phẳng phối cảnh 4 góc (Perspective Homography Warp).
        corners order: [Top-Left, Top-Right, Bottom-Right, Bottom-Left]
        """
        dst_w, dst_h = target_size or self.target_size
        src_pts = np.array(corners, dtype=np.float32)
        dst_pts = np.array([
            [0, 0],
            [dst_w - 1, 0],
            [dst_w - 1, dst_h - 1],
            [0, dst_h - 1]
        ], dtype=np.float32)

        try:
            M = cv2.getPerspectiveTransform(src_pts, dst_pts)
            M_inv = cv2.getPerspectiveTransform(dst_pts, src_pts)
            warped_bgr = cv2.warpPerspective(
                img_bgr, M, (dst_w, dst_h), flags=cv2.INTER_LINEAR
            )
        except Exception:
            warped_bgr = cv2.resize(img_bgr, (dst_w, dst_h))
            M = np.eye(3, dtype=np.float32)
            M_inv = np.eye(3, dtype=np.float32)

        return warped_bgr, M, M_inv

    def detect_aruco_corners(self, img_bgr: np.ndarray) -> Optional[List[List[int]]]:
        """
        Tự động phát hiện 4 thẻ ArUco (DICT_4X4_50) dán ở 4 góc viền khay:
        - ID 0: Top-Left
        - ID 1: Top-Right
        - ID 2: Bottom-Right
        - ID 3: Bottom-Left
        """
        try:
            dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
            parameters = cv2.aruco.DetectorParameters()
            detector = cv2.aruco.ArucoDetector(dictionary, parameters)
            corners, ids, _ = detector.detectMarkers(img_bgr)

            if ids is not None and len(ids) >= 4:
                id_list = ids.flatten().tolist()
                id_map = {id_list[idx]: corners[idx][0] for idx in range(len(id_list))}

                if all(k in id_map for k in [0, 1, 2, 3]):
                    c0 = id_map[0][0]  # TL của marker 0
                    c1 = id_map[1][1]  # TR của marker 1
                    c2 = id_map[2][2]  # BR của marker 2
                    c3 = id_map[3][3]  # BL của marker 3
                    return [
                        [int(c0[0]), int(c0[1])],
                        [int(c1[0]), int(c1[1])],
                        [int(c2[0]), int(c2[1])],
                        [int(c3[0]), int(c3[1])],
                    ]
        except Exception:
            pass
        return None

    def auto_detect_foam_corners(self, img_bgr: np.ndarray) -> List[List[int]]:
        """Tự động phân đoạn tìm 4 góc khay xốp dựa trên vùng màu Neon và dụng cụ."""
        h, w = img_bgr.shape[:2]
        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        neon = cv2.inRange(hsv, np.array([75, 45, 40]), np.array([135, 255, 255]))
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        tools = (gray > 130) & (neon == 0)

        active = cv2.bitwise_or(neon, tools.astype(np.uint8) * 255)
        # Bỏ phần trần LED phía trên cùng (y < 20%)
        active[:int(h * 0.20), :] = 0

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 25))
        dilated = cv2.dilate(active, kernel, iterations=3)
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        best_box = None
        max_area = 0
        for c in contours:
            area = cv2.contourArea(c)
            if area > max_area and area > (w * h * 0.08):
                max_area = area
                best_box = cv2.boundingRect(c)

        if best_box is not None:
            bx, by, bw, bh = best_box
            pad_x = int(bw * 0.05)
            pad_y = int(bh * 0.05)
            x1 = max(0, bx - pad_x)
            y1 = max(0, by - pad_y)
            x2 = min(w - 1, bx + bw + pad_x)
            y2 = min(h - 1, by + bh + pad_y)
            return [
                [x1, y1],
                [x2, y1],
                [x2, y2],
                [x1, y2],
            ]

        # Mặc định vùng trung tâm
        return [
            [int(w * 0.15), int(h * 0.30)],
            [int(w * 0.85), int(h * 0.30)],
            [int(w * 0.85), int(h * 0.85)],
            [int(w * 0.15), int(h * 0.85)],
        ]

    def locate_tray(
        self,
        raw_bgr: np.ndarray,
        preset_corners: Optional[List[List[int]]] = None,
        target_size: Optional[Tuple[int, int]] = None,
    ) -> Tuple[np.ndarray, List[List[int]], np.ndarray]:
        """
        Định vị và nắn phẳng khay theo thứ tự ưu tiên:
        1. Preset calibration corners (từ tray profile JSON).
        2. ArUco markers 4 góc nếu có trong ảnh.
        3. Tự động phân đoạn màu xốp.
        
        Trả về: (rectified_bgr, corners, homography_matrix)
        """
        corners = None
        if preset_corners is not None and len(preset_corners) == 4:
            corners = preset_corners
        else:
            corners = self.detect_aruco_corners(raw_bgr)
            if corners is None:
                corners = self.auto_detect_foam_corners(raw_bgr)

        rectified_bgr, M, _ = self.warp_perspective(raw_bgr, corners, target_size=target_size)
        return rectified_bgr, corners, M
