"""Optional local ONNX classifier with an explicit, versioned preprocessing contract."""

import hashlib
from pathlib import Path
import threading

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.điều_phối_kiểm_tra.nhánh_ai import DựĐoánAI, YêuCầuAI


class BộPhânLoạiONNX:
    def __init__(self, settings: dict, base_dir: Path):
        path = (base_dir / settings["weights"]).resolve()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if not settings.get("sha256") or digest != settings["sha256"]:
            raise ValueError("AI weights hash mismatch or missing; model revision is mandatory.")
        self.labels = settings["labels"]
        if not self.labels or any(not isinstance(label, str) or not label for label in self.labels):
            raise ValueError("Explicit nonempty class labels are required.")
        self.size = tuple(settings["input_size_wh"])
        if len(self.size) != 2 or any(not isinstance(v, int) or not 1 <= v <= 2048 for v in self.size):
            raise ValueError("Invalid model input dimensions.")
        self.scale = float(settings["scale"])
        self.mean = tuple(settings["mean_bgr"])
        if (not np.isfinite(self.scale) or self.scale <= 0 or len(self.mean) != 3
                or not np.isfinite(self.mean).all()):
            raise ValueError("Invalid model normalization.")
        if not isinstance(settings["swap_rb"], bool) or not isinstance(settings["output_is_logits"], bool):
            raise ValueError("Explicit model channel/output convention required.")
        self.swap_rb, self.logits = settings["swap_rb"], settings["output_is_logits"]
        self.model_id = "onnx-classifier:" + digest
        self.net = cv2.dnn.readNetFromONNX(str(path))
        self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
        self.lock = threading.Lock()

    def predict_batch(self, requests: list[YêuCầuAI]) -> list[DựĐoánAI]:
        if not requests:
            return []
        blob = cv2.dnn.blobFromImages([row.ảnh for row in requests], self.scale, self.size,
                                     self.mean, swapRB=self.swap_rb, crop=False)
        with self.lock:
            self.net.setInput(blob)
            scores = np.asarray(self.net.forward(), dtype=np.float64)
        if scores.shape != (len(requests), len(self.labels)) or not np.isfinite(scores).all():
            raise ValueError("ONNX classifier must return finite [batch, classes] scores.")
        if self.logits:
            scores = np.exp(scores - scores.max(axis=1, keepdims=True))
            scores /= scores.sum(axis=1, keepdims=True)
        if np.any(scores < 0) or np.any(scores > 1):
            raise ValueError("Unbounded model scores; check the declared output convention.")
        return [DựĐoánAI(row.id_vùng, self.labels[int(np.argmax(values))], float(values.max()))
                for row, values in zip(requests, scores)]
