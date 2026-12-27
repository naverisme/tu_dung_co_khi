"""One session owns one setup; explicit increasing events trigger settled inspection."""

from copy import deepcopy
from time import perf_counter

import numpy as np

from ..kiểm_tra_theo_setup.chuẩn_bị_setup import chuẩn_bị_setup
from ..kiểm_tra_theo_setup.luồng_kiểm_tra import kiểm_tra_theo_setup
from .nhánh_ai import BộNhậnDạngAI, chạy_ai_quan_sát
from .ổn_định_ảnh import BộChờỔnĐịnh


class PhiênKiểmTra:
    """Synchronous, single-caller offline interface; no hardware/PLC side effects."""

    def __init__(self, setup, policy: dict, adapter: BộNhậnDạngAI | None = None) -> None:
        if policy.get("schema_version") != "inspection_execution.v1" or policy["output_mode"] not in ("van_hanh", "chan_doan"):
            raise ValueError("Unsupported execution policy.")
        if not isinstance(policy["ai_shadow"]["enabled"], bool) or not 0 <= policy["ai_shadow"]["roi_padding_fraction"] <= 1:
            raise ValueError("Invalid AI execution policy.")
        self.policy = deepcopy(policy)
        self.prepared = chuẩn_bị_setup(setup)
        self.settling = BộChờỔnĐịnh(policy["stability"])
        self.adapter = adapter
        self.active = None
        self.last_request_id = -1
        self.last_frame_id = -1
        self.last_time = -1.0
        self.inspections = 0

    def _time(self, now: float) -> None:
        if not np.isfinite(now) or now < 0 or now < self.last_time:
            raise ValueError("A nondecreasing monotonic timestamp is required.")
        self.last_time = now

    def yêu_cầu(self, request_id: int, now: float) -> None:
        self._time(now)
        if self.active is not None:
            raise ValueError("Another inspection request is pending.")
        if not isinstance(request_id, int) or request_id <= self.last_request_id:
            raise ValueError("Request ids must be strictly increasing.")
        self.last_request_id = request_id
        self.active = (request_id, now)
        self.settling.xóa()

    def kiểm_tra_hết_hạn(self, now: float) -> dict | None:
        self._time(now)
        if self.active and now - self.active[1] >= self.policy["stability"]["timeout_seconds"]:
            request_id = self.active[0]
            self.active = None
            self.settling.xóa()
            return {"state": "CAN_XAC_NHAN_HET_THOI_GIAN", "request_id": request_id, "inspection_ran": False}
        return None

    def nhận_ảnh(self, frame: np.ndarray, frame_id: int, now: float,
                 setup_id: str, scene_clear: bool = False) -> dict:
        if not isinstance(frame_id, int) or frame_id <= self.last_frame_id:
            self.settling.xóa()
            raise ValueError("Frame ids must be strictly increasing; stale frames cannot settle a request.")
        self.last_frame_id = frame_id
        expired = self.kiểm_tra_hết_hạn(now)
        if expired:
            return expired
        if self.active is None:
            return {"state": "IDLE", "inspection_ran": False}
        if setup_id != self.prepared.setup.id_setup:
            self.settling.xóa()
            raise ValueError("Frame belongs to a different setup.")
        if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8 or frame.shape != self.prepared.setup.nền.ảnh_nền.shape:
            self.settling.xóa()
            raise ValueError("Expected a full-resolution rectified BGR frame matching setup.")
        if scene_clear is not True:
            self.settling.xóa()
            return {"state": "CHO_VUNG_QUAN_SAT_THONG_THOANG", "inspection_ran": False}
        stable = self.settling.cập_nhật(frame)
        if not stable["stable"]:
            return {"state": "CHO_ANH_ON_DINH", "inspection_ran": False, "settling": stable}
        request_id = self.active[0]
        self.active = None
        self.settling.xóa()
        start = perf_counter()
        try:
            result = kiểm_tra_theo_setup(self.prepared.setup, frame, setup_id,
                                         self.policy["output_mode"], self.prepared)
        except (ValueError, RuntimeError) as error:
            return {"state": "CAN_XAC_NHAN_LOI_XU_LY", "inspection_ran": True,
                    "request_id": request_id, "error_type": type(error).__name__, "detail": str(error)}
        self.inspections += 1
        result.báo_cáo["ai_shadow"] = chạy_ai_quan_sát(result, self.prepared.setup.masks_hốc,
                                                       self.policy["ai_shadow"], self.adapter)
        result.báo_cáo["session"] = {"request_id": request_id, "frame_id": frame_id,
                                      "scene_clear_source": "CALLER_ASSERTION_NOT_AUTOMATIC_HAND_DETECTION",
                                      "settling": stable, "setup_prepared_array_bytes": self.prepared.retained_array_bytes,
                                      "core_plus_shadow_ms": (perf_counter() - start) * 1000}
        return {"state": "COMPLETED", "inspection_ran": True, "request_id": request_id, "result": result}
