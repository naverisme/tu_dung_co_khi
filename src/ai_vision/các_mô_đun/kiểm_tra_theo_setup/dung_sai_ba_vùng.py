"""Engineering limits and explicit guard bands are not learned confidence levels."""

import numpy as np


def phân_loại_sai_lệch(error: float, limit: float, uncertainty: float) -> str:
    if any(not np.isfinite(v) or v < 0 for v in (error, limit, uncertainty)):
        raise ValueError("Finite nonnegative error, limit and uncertainty required.")
    if error > limit + uncertainty:
        return "KHONG_DAT"
    if error + uncertainty <= limit:
        return "DAT"
    return "CAN_XAC_NHAN"


def tổng_hợp_tiêu_chí(states: list[str]) -> str:
    if "KHONG_DAT" in states:
        return "KHONG_DAT"
    if any(value != "DAT" for value in states):
        return "CAN_XAC_NHAN"
    return "DAT"
