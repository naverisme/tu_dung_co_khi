"""Tier-2 zero-retraining material anti-spoofing verifier (deterministic + optional ONNX)."""

from pathlib import Path
from time import perf_counter
from typing import Sequence

import cv2
import numpy as np

from src.dung_chung.types import MaterialReference, MaterialVerificationResult, PocketMaskCache


def _l2_normalize(vec: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vec))
    if norm < 1e-8 or not np.isfinite(norm):
        return np.zeros_like(vec, dtype=np.float32)
    return (vec / norm).astype(np.float32)


def extract_masked_pocket_roi(
    rectified_bgr: np.ndarray,
    cache: PocketMaskCache,
    out_size: tuple[int, int] = (128, 128),
) -> np.ndarray:
    """Slice tight pocket ROI, mask exterior to neutral gray to avoid background shortcuts."""
    x, y, w, h = cache.roi_xywh
    crop = rectified_bgr[y:y + h, x:x + w].copy()
    crop[cache.pocket_roi == 0] = (128, 128, 128)
    return cv2.resize(crop, out_size, interpolation=cv2.INTER_AREA)


class DeterministicTexturePatchBackend:
    """Fast OpenCV/NumPy patch-grid material descriptor (zero weights, <3 ms on RPi 4)."""

    def __init__(self, grid_rc: tuple[int, int] = (4, 4), roi_size: tuple[int, int] = (128, 128)):
        self.grid_rc = grid_rc
        self.roi_size = roi_size
        self.name = f"deterministic_patch_{grid_rc[0]}x{grid_rc[1]}"

    def _patch_descriptor(self, lab: np.ndarray, hsv: np.ndarray, gx: np.ndarray, gy: np.ndarray, mag: np.ndarray, lap: np.ndarray) -> np.ndarray:
        l_ch, a_ch, b_ch = lab[:, :, 0], lab[:, :, 1], lab[:, :, 2]
        ang = (np.degrees(np.arctan2(gy, gx)) + 180.0) % 180.0
        hist, _ = np.histogram(ang, bins=4, range=(0.0, 180.0), weights=mag)
        hist = hist.astype(np.float32)
        h_sum = float(hist.sum())
        orient = (hist / h_sum) * 0.8 if h_sum > 1e-6 else np.zeros(4, dtype=np.float32)
        specular = float(np.mean((l_ch > 220.0) & (hsv[:, :, 1] < 35)))
        lap_energy = float(np.log1p(float(np.var(lap))) / 8.0)
        vec = np.asarray([
            (float(np.mean(l_ch)) - 128.0) / 128.0,
            (float(np.mean(a_ch)) - 128.0) / 48.0,
            (float(np.mean(b_ch)) - 128.0) / 48.0,
            float(np.std(l_ch)) / 64.0,
            float(np.std(a_ch)) / 32.0,
            float(np.std(b_ch)) / 32.0,
            float(np.mean(mag)) / 60.0,
            float(np.std(mag)) / 60.0,
            float(np.percentile(mag, 90)) / 120.0,
            *orient.tolist(),
            lap_energy,
            specular * 3.0,
        ], dtype=np.float32)
        return _l2_normalize(vec)

    def embed(self, masked_roi_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        lab = cv2.cvtColor(masked_roi_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        hsv = cv2.cvtColor(masked_roi_bgr, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(masked_roi_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        mag = np.hypot(gx, gy)
        lap = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)

        rows, cols = self.grid_rc
        h, w = masked_roi_bgr.shape[:2]
        patches = []
        for r in range(rows):
            y0, y1 = (r * h) // rows, ((r + 1) * h) // rows
            for c in range(cols):
                x0, x1 = (c * w) // cols, ((c + 1) * w) // cols
                patches.append(self._patch_descriptor(
                    lab[y0:y1, x0:x1], hsv[y0:y1, x0:x1],
                    gx[y0:y1, x0:x1], gy[y0:y1, x0:x1],
                    mag[y0:y1, x0:x1], lap[y0:y1, x0:x1],
                ))
        patch_arr = np.stack(patches, axis=0)
        global_vec = _l2_normalize(patch_arr.ravel())
        return global_vec, patch_arr


class OnnxEmbeddingBackend:
    """Optional ONNX Runtime INT8 embedding backend (e.g. MobileNetV3-Small)."""

    def __init__(self, model_path: Path | str, input_size: tuple[int, int] = (160, 160)):
        self.model_path = Path(model_path)
        self.roi_size = input_size
        self.name = f"onnx:{self.model_path.name}"
        if not self.model_path.is_file():
            raise FileNotFoundError(f"ONNX embedding model not found: {self.model_path}")
        try:
            import onnxruntime as ort
        except ImportError as error:
            raise RuntimeError("onnxruntime is required for OnnxEmbeddingBackend.") from error
        self.session = ort.InferenceSession(str(self.model_path), providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name

    def _run_tensor(self, bgr: np.ndarray) -> np.ndarray:
        rgb = cv2.cvtColor(cv2.resize(bgr, self.roi_size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        arr = rgb.astype(np.float32) / 255.0
        mean = np.asarray([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.asarray([0.229, 0.224, 0.225], dtype=np.float32)
        tensor = np.transpose((arr - mean) / std, (2, 0, 1))[None, ...]
        return np.asarray(self.session.run(None, {self.input_name: tensor})[0], dtype=np.float32)

    def embed(self, masked_roi_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        out = self._run_tensor(masked_roi_bgr)
        if out.ndim == 4:
            # Spatial feature map [1, C, H, W] -> global pool + flattened patch vectors.
            fmap = out[0]
            global_vec = _l2_normalize(fmap.mean(axis=(1, 2)))
            patches = np.asarray([_l2_normalize(v) for v in fmap.reshape(fmap.shape[0], -1).T], dtype=np.float32)
            return global_vec, patches
        global_vec = _l2_normalize(out.ravel())
        h, w = masked_roi_bgr.shape[:2]
        quads = [
            masked_roi_bgr[:h // 2, :w // 2], masked_roi_bgr[:h // 2, w // 2:],
            masked_roi_bgr[h // 2:, :w // 2], masked_roi_bgr[h // 2:, w // 2:],
        ]
        patches = np.stack([_l2_normalize(self._run_tensor(q).ravel()) for q in quads], axis=0)
        return global_vec, patches


class MaterialVerifierV2:
    """Zero-retraining Tier-2 material verifier with strict veto-only semantics."""

    def __init__(
        self,
        backend=None,
        min_global_cosine: float = 0.88,
        min_patch_cosine: float = 0.78,
        max_bad_patch_fraction: float = 0.25,
    ):
        self.backend = backend or DeterministicTexturePatchBackend()
        self.min_global_cosine = float(min_global_cosine)
        self.min_patch_cosine = float(min_patch_cosine)
        self.max_bad_patch_fraction = float(max_bad_patch_fraction)

    def build_reference(
        self,
        pocket_id: str,
        occupied_frames_rect: Sequence[np.ndarray],
        cache: PocketMaskCache,
    ) -> MaterialReference:
        if not occupied_frames_rect:
            raise ValueError(f"Pocket '{pocket_id}' requires at least one occupied setup frame.")
        globals_list, patches_list = [], []
        for frame in occupied_frames_rect:
            roi = extract_masked_pocket_roi(frame, cache, self.backend.roi_size)
            g_vec, p_arr = self.backend.embed(roi)
            globals_list.append(g_vec)
            patches_list.append(p_arr)
        min_intra = 1.0
        if len(globals_list) >= 2:
            sims = [
                float(np.dot(globals_list[i], globals_list[j]))
                for i in range(len(globals_list))
                for j in range(i + 1, len(globals_list))
            ]
            min_intra = float(min(sims))
        return MaterialReference(
            pocket_id=pocket_id,
            backend_name=self.backend.name,
            global_prototypes=tuple(tuple(float(v) for v in g) for g in globals_list),
            patch_prototypes=tuple(
                tuple(tuple(float(v) for v in row) for row in p_arr) for p_arr in patches_list
            ),
            min_intra_cosine=min_intra,
        )

    def verify_pocket(
        self,
        pocket_id: str,
        rectified_bgr: np.ndarray,
        cache: PocketMaskCache,
        reference: MaterialReference,
    ) -> MaterialVerificationResult:
        started = perf_counter()
        if reference.backend_name != self.backend.name:
            raise ValueError(
                f"Material reference backend '{reference.backend_name}' != active '{self.backend.name}'."
            )
        roi = extract_masked_pocket_roi(rectified_bgr, cache, self.backend.roi_size)
        g_now, p_now = self.backend.embed(roi)
        g_protos = np.asarray(reference.global_prototypes, dtype=np.float32)
        global_cos = float(np.max(g_protos @ g_now))

        p_protos = np.asarray(reference.patch_prototypes, dtype=np.float32)
        # Shape: [K, N_patches, D] dot [N_patches, D] -> max over K prototypes per patch.
        patch_sims = np.max(np.einsum("knd,nd->kn", p_protos, p_now), axis=0)
        effective_global = (
            min(self.min_global_cosine, max(0.70, reference.min_intra_cosine - 0.05))
            if reference.min_intra_cosine < 1.0
            else self.min_global_cosine
        )
        bad_fraction = float(np.mean(patch_sims < self.min_patch_cosine))
        reasons: list[str] = []
        if global_cos < effective_global:
            reasons.append(f"MATERIAL_GLOBAL_COSINE_LOW:{global_cos:.3f}<{effective_global:.3f}")
        if bad_fraction > self.max_bad_patch_fraction:
            reasons.append(f"MATERIAL_PATCH_SPOOF_HIGH:{bad_fraction:.2f}>{self.max_bad_patch_fraction:.2f}")
        return MaterialVerificationResult(
            pocket_id=pocket_id,
            passed=(not reasons),
            global_cosine=global_cos,
            bad_patch_fraction=bad_fraction,
            backend_name=self.backend.name,
            elapsed_ms=(perf_counter() - started) * 1000.0,
            reasons=tuple(reasons),
        )
