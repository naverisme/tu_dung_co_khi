"""VIS-06/07: tạo mẫu đường viền hốc từ một ảnh khay đã được setup trống."""

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Tuple

import cv2
import numpy as np


class TrạngTháiThiếtLậpHốc(str, Enum):
    OK = "OK"
    KHÔNG_TÌM_THẤY_HỐC = "KHONG_TIM_THAY_HOC"
    ĐẦU_VÀO_KHÔNG_HỢP_LỆ = "DAU_VAO_KHONG_HOP_LE"


@dataclass(frozen=True)
class MẫuHốcTrống:
    """Một hốc nhìn thấy đầy đủ trong ảnh baseline trống."""

    id_hốc: str
    bounding_box: Tuple[int, int, int, int]
    tâm: Tuple[float, float]
    diện_tích_px: float
    contour: Tuple[Tuple[int, int], ...]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class KếtQuảThiếtLậpHốcTrống:
    trạng_thái: TrạngTháiThiếtLậpHốc
    các_hốc: Tuple[MẫuHốcTrống, ...]
    baseline_pocket_mask: np.ndarray
    lý_do: Tuple[str, ...] = ()


class BộThiếtLậpHốcTrống:
    """Đăng ký viền hốc từ mask hốc của một frame khay trống.

    IDs được sinh từ vị trí tương đối trong frame setup hiện thời. Không có
    toạ độ hay polygon hốc nào được nhúng sẵn trong mô-đun.
    """

    def __init__(self, min_component_area_ratio: float = 0.001):
        self.min_component_area_ratio = min_component_area_ratio

    def thiết_lập(self, cavity_mask: np.ndarray) -> KếtQuảThiếtLậpHốcTrống:
        if not isinstance(cavity_mask, np.ndarray) or cavity_mask.ndim != 2:
            empty = np.zeros((0, 0), dtype=np.uint8)
            return KếtQuảThiếtLậpHốcTrống(
                TrạngTháiThiếtLậpHốc.ĐẦU_VÀO_KHÔNG_HỢP_LỆ,
                (),
                empty,
                ("cavity_mask_must_be_single_channel",),
            )

        binary = np.where(cavity_mask > 0, 255, 0).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(binary)
        minimum_area = max(1, round(binary.size * self.min_component_area_ratio))
        baseline_mask = np.zeros_like(binary)
        contours = []
        for label in range(1, count):
            if stats[label, cv2.CC_STAT_AREA] < minimum_area:
                continue
            component = np.where(labels == label, 255, 0).astype(np.uint8)
            component_contours, _ = cv2.findContours(component, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if component_contours:
                contour = max(component_contours, key=cv2.contourArea)
                contours.append(contour)
                cv2.drawContours(baseline_mask, [contour], -1, 255, thickness=cv2.FILLED)

        if not contours:
            return KếtQuảThiếtLậpHốcTrống(
                TrạngTháiThiếtLậpHốc.KHÔNG_TÌM_THẤY_HỐC,
                (),
                baseline_mask,
                ("no_complete_cavity_component_in_empty_baseline",),
            )

        # Thứ tự đọc chỉ tạo ID ổn định trong một lần setup; nó không là ROI cố định.
        contours.sort(key=self._reading_order_key)
        pockets = tuple(self._to_pocket(index, contour) for index, contour in enumerate(contours, start=1))
        return KếtQuảThiếtLậpHốcTrống(TrạngTháiThiếtLậpHốc.OK, pockets, baseline_mask)

    @staticmethod
    def mask_cho_hốc(shape: Tuple[int, int], pocket: MẫuHốcTrống) -> np.ndarray:
        mask = np.zeros(shape, dtype=np.uint8)
        contour = np.asarray(pocket.contour, dtype=np.int32).reshape((-1, 1, 2))
        cv2.drawContours(mask, [contour], -1, 255, thickness=cv2.FILLED)
        return mask

    @staticmethod
    def _reading_order_key(contour: np.ndarray) -> Tuple[float, float]:
        moments = cv2.moments(contour)
        x, y, width, height = cv2.boundingRect(contour)
        center_y = moments["m01"] / moments["m00"] if moments["m00"] else y + height / 2
        center_x = moments["m10"] / moments["m00"] if moments["m00"] else x + width / 2
        return (round(center_y / max(1, height)), center_x)

    @staticmethod
    def _to_pocket(index: int, contour: np.ndarray) -> MẫuHốcTrống:
        x, y, width, height = cv2.boundingRect(contour)
        moments = cv2.moments(contour)
        center_x = moments["m10"] / moments["m00"] if moments["m00"] else x + width / 2
        center_y = moments["m01"] / moments["m00"] if moments["m00"] else y + height / 2
        return MẫuHốcTrống(
            id_hốc=f"hốc_{index:03d}",
            bounding_box=(int(x), int(y), int(x + width), int(y + height)),
            tâm=(round(center_x, 3), round(center_y, 3)),
            diện_tích_px=round(float(cv2.contourArea(contour)), 3),
            contour=tuple((int(point[0][0]), int(point[0][1])) for point in contour),
        )
