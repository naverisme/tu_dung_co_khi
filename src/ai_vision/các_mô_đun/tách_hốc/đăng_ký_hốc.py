"""VIS-06: register visible cavity candidates and their geometry."""

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Optional, Tuple

import cv2
import numpy as np


class TrạngTháiHiểnThịHốc(str, Enum):
    HOÀN_CHỈNH = "HOAN_CHINH"
    CHE_KHUẤT_HOẶC_MẢNH = "CHE_KHUAT_HOAC_MANH"


@dataclass(frozen=True)
class HốcĐãĐăngKý:
    id_tạm: str
    trạng_thái_hiển_thị: TrạngTháiHiểnThịHốc
    bounding_box: Tuple[int, int, int, int]
    tâm: Tuple[float, float]
    diện_tích_px: float
    góc_deg: float
    dài_px: float
    rộng_px: float
    shape_distance_tới_tham_chiếu: Optional[float]
    contour: Tuple[Tuple[int, int], ...]

    def to_dict(self) -> dict:
        data = asdict(self)
        data["trạng_thái_hiển_thị"] = self.trạng_thái_hiển_thị.value
        return data


class BộĐăngKýHốc:
    """Converts visible cavity components into auditable geometric candidates.

    A reference contour is optional. When present, it only classifies visibility
    in a test setup; it never creates missing cavity pixels behind a tool.
    """

    def __init__(self, ngưỡng_shape_hoàn_chỉnh: float = 0.12):
        self.ngưỡng_shape_hoàn_chỉnh = ngưỡng_shape_hoàn_chỉnh

    def đăng_ký(
        self,
        cavity_mask: np.ndarray,
        reference_mask: Optional[np.ndarray] = None,
    ) -> Tuple[HốcĐãĐăngKý, ...]:
        if not isinstance(cavity_mask, np.ndarray) or cavity_mask.ndim != 2:
            raise ValueError("cavity_mask must be a single-channel image.")
        contours, _ = cv2.findContours(cavity_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        reference_contour = self._largest_contour(reference_mask) if reference_mask is not None else None
        ordered = sorted(contours, key=lambda contour: cv2.boundingRect(contour)[0])
        registered = []
        for index, contour in enumerate(ordered, start=1):
            registered.append(self._geometry(f"hốc_{index}", contour, reference_contour))
        return tuple(registered)

    def _geometry(self, identifier: str, contour: np.ndarray, reference: Optional[np.ndarray]) -> HốcĐãĐăngKý:
        x, y, width, height = cv2.boundingRect(contour)
        moments = cv2.moments(contour)
        center = (
            round(moments["m10"] / moments["m00"], 3) if moments["m00"] else float(x + width / 2),
            round(moments["m01"] / moments["m00"], 3) if moments["m00"] else float(y + height / 2),
        )
        (_, _), (side_a, side_b), angle = cv2.minAreaRect(contour)
        length, width_px = sorted((float(side_a), float(side_b)), reverse=True)
        if side_a < side_b:
            angle += 90.0
        shape_distance = float(cv2.matchShapes(reference, contour, cv2.CONTOURS_MATCH_I1, 0.0)) if reference is not None else None
        status = (
            TrạngTháiHiểnThịHốc.HOÀN_CHỈNH
            if shape_distance is not None and shape_distance <= self.ngưỡng_shape_hoàn_chỉnh
            else TrạngTháiHiểnThịHốc.CHE_KHUẤT_HOẶC_MẢNH
        )
        return HốcĐãĐăngKý(
            id_tạm=identifier,
            trạng_thái_hiển_thị=status,
            bounding_box=(int(x), int(y), int(x + width), int(y + height)),
            tâm=center,
            diện_tích_px=round(float(cv2.contourArea(contour)), 3),
            góc_deg=round(float(angle % 180.0), 3),
            dài_px=round(length, 3),
            rộng_px=round(width_px, 3),
            shape_distance_tới_tham_chiếu=round(shape_distance, 5) if shape_distance is not None else None,
            contour=tuple((int(point[0][0]), int(point[0][1])) for point in contour),
        )

    @staticmethod
    def _largest_contour(mask: np.ndarray) -> Optional[np.ndarray]:
        if not isinstance(mask, np.ndarray) or mask.ndim != 2:
            raise ValueError("reference_mask must be a single-channel image.")
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        return max(contours, key=cv2.contourArea) if contours else None
