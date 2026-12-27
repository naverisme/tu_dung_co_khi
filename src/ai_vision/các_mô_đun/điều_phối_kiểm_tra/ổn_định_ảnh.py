"""Bounded preview history for settling detection, not a hand/occlusion detector."""

import cv2
import numpy as np


class BộChờỔnĐịnh:
    def __init__(self, policy: dict) -> None:
        self.policy = dict(policy)
        if (policy["required_frames"] < 2 or int(policy["required_frames"]) != policy["required_frames"]
                or policy["preview_max_side"] < 16 or int(policy["preview_max_side"]) != policy["preview_max_side"]
                or any(not np.isfinite(v) or v < 0 for v in policy.values())
                or not 0 <= policy["changed_fraction_limit"] <= 1 or policy["timeout_seconds"] <= 0):
            raise ValueError("Invalid settling policy.")
        self.xóa()

    def xóa(self) -> None:
        self.anchor = None
        self.previous = None
        self.count = 0

    def cập_nhật(self, frame: np.ndarray) -> dict:
        height, width = frame.shape[:2]
        ratio = min(1.0, self.policy["preview_max_side"] / max(height, width))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        preview = cv2.resize(gray, (max(1, round(width * ratio)), max(1, round(height * ratio))), interpolation=cv2.INTER_AREA)
        if self.previous is None:
            self.anchor, self.previous, self.count = preview.copy(), preview, 1
            return {"stable": False, "consecutive_frames": 1, "preview_shape": list(preview.shape)}
        diffs = [cv2.absdiff(preview, ref) for ref in (self.previous, self.anchor)]
        mean = max(float(np.mean(delta)) for delta in diffs)
        fraction = max(float(np.mean(delta > self.policy["pixel_delta_limit"])) for delta in diffs)
        quiet = mean <= self.policy["mean_delta_limit"] and fraction <= self.policy["changed_fraction_limit"]
        self.count = self.count + 1 if quiet else 1
        if not quiet:
            self.anchor = preview.copy()
        self.previous = preview
        return {"stable": self.count >= self.policy["required_frames"], "consecutive_frames": self.count,
                "mean_delta": mean, "changed_fraction": fraction, "preview_shape": list(preview.shape),
                "proves_hand_absence": False}
