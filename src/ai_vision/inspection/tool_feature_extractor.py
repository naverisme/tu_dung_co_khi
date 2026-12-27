"""Tool Feature Extractor (Cơ chế 2: Vector đặc trưng vật thể AI).

Performs:
1. Extract 576-D unit feature vector (Embedding) from tool image crop via MobileNetV3 / Vision Backbone.
2. Search and match against the entire tool catalog database to identify SKU.
"""

from typing import Dict, List, Optional
import cv2
import numpy as np
import os

from src.core.types import ToolIdentityMetrics
from src.ai_vision.inspection.geometric_feature_extractor import GeometricFeatureExtractor


class ToolFeatureExtractor:
    """Trích xuất vector đặc trưng và thẩm định danh tính chủng loại vật."""

    REGISTRATION_THRESHOLD = 0.50  # Dưới 0.50 là vật lạ chưa từng đăng ký trong toàn bộ xưởng
    CATEGORY_MATCH_THRESHOLD = 0.75 # Đạt từ 0.75 trở lên là đúng chính xác mã chủng loại cao

    def __init__(self, use_gpu: bool = False, local_weights_path: Optional[str] = None):
        self.device = "cpu"
        self._torch = None
        self._image_factory = None
        self.model = None
        self.transform = None
        self.geo_extractor = GeometricFeatureExtractor()
        
        local_weights_path = local_weights_path or os.environ.get("VISION_LEGACY_EMBEDDING_WEIGHTS")
        self.backend = "HANDCRAFTED_FALLBACK_NOT_AI"
        self.backend_error = None
        if local_weights_path:
            try:
                import torch
                import torchvision.models as models
                import torchvision.transforms as transforms
                from PIL import Image
                self._torch, self._image_factory = torch, Image
                self.device = "cuda" if use_gpu and torch.cuda.is_available() else "cpu"
                # Never download model weights implicitly at server startup.
                mobilenet = models.mobilenet_v3_small(weights=None)
                mobilenet.load_state_dict(torch.load(local_weights_path, map_location="cpu", weights_only=True))
                self.model = mobilenet.features
                self.avgpool = mobilenet.avgpool
                self.model.eval()
                self.model.to(self.device)
                
                self.transform = transforms.Compose([
                    transforms.Resize((128, 128)),
                    transforms.ToTensor(),
                    transforms.Normalize(
                        mean=[0.485, 0.456, 0.406],
                        std=[0.229, 0.224, 0.225]
                    )
                ])
                self.backend = "LOCAL_MOBILENET_WEIGHTS"
            except Exception as error:
                self.model = None
                self.backend_error = str(error)

    def extract_embedding(
        self,
        tool_crop_bgr: np.ndarray,
        tool_mask: Optional[np.ndarray] = None
    ) -> np.ndarray:
        """
        Trích xuất vector đặc trưng đơn vị (L2 Normalized) 576 chiều từ ảnh cắt vật thể.
        Nếu tool_mask được cung cấp: loại bỏ 100% phông xốp neon & bóng đổ,
        chỉ giữ lại phần thân kim loại trên nền đen tuyệt đối [0, 0, 0].
        """
        if tool_crop_bgr is None or tool_crop_bgr.size == 0:
            return np.zeros(576, dtype=np.float32)

        # Lọc sạch nền (Foreground Masking & Tight Bounding Box Crop)
        processed_crop = tool_crop_bgr
        if tool_mask is not None and tool_mask.shape[:2] == tool_crop_bgr.shape[:2]:
            pts = cv2.findNonZero(tool_mask)
            if pts is not None and len(pts) > 50:
                bx, by, bw, bh = cv2.boundingRect(pts)
                h, w = tool_crop_bgr.shape[:2]
                pad = 4
                x1 = max(0, bx - pad)
                y1 = max(0, by - pad)
                x2 = min(w, bx + bw + pad)
                y2 = min(h, by + bh + pad)
                masked = cv2.bitwise_and(tool_crop_bgr, tool_crop_bgr, mask=tool_mask)
                processed_crop = masked[y1:y2, x1:x2]
            else:
                processed_crop = cv2.bitwise_and(tool_crop_bgr, tool_crop_bgr, mask=tool_mask)

        if self.model is not None and self._torch is not None:
            try:
                rgb = cv2.cvtColor(processed_crop, cv2.COLOR_BGR2RGB)
                pil_img = self._image_factory.fromarray(rgb)
                tensor = self.transform(pil_img).unsqueeze(0).to(self.device)
                
                with self._torch.no_grad():
                    feat = self.model(tensor)
                    feat = self.avgpool(feat)
                    vec = self._torch.flatten(feat, 1).squeeze(0).cpu().numpy()
                
                norm = np.linalg.norm(vec)
                if norm > 1e-6:
                    vec = vec / norm
                return vec.astype(np.float32)
            except Exception:
                pass

        return self._extract_edge_cv_signature(processed_crop)

    def _extract_edge_cv_signature(self, crop_bgr: np.ndarray) -> np.ndarray:
        """Thuật toán dự phòng offline: Trích xuất vector hình thái học & gradient 576-D."""
        resized = cv2.resize(crop_bgr, (64, 64))
        hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        mag, ang = cv2.cartToPolar(gx, gy)
        
        hist_hog, _ = np.histogram(ang, bins=144, range=(0, 2 * np.pi), weights=mag)
        hist_h, _ = np.histogram(hsv[:, :, 0], bins=144, range=(0, 180))
        hist_s, _ = np.histogram(hsv[:, :, 1], bins=144, range=(0, 256))
        hist_v, _ = np.histogram(hsv[:, :, 2], bins=144, range=(0, 256))
        
        raw_vec = np.concatenate([hist_hog, hist_h, hist_s, hist_v]).astype(np.float32)
        norm = np.linalg.norm(raw_vec)
        if norm > 1e-6:
            raw_vec = raw_vec / norm
        return raw_vec

    @staticmethod
    def compute_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
        """Tính Cosine Similarity giữa 2 vector đặc trưng đơn vị: dot(a, b)."""
        if vec_a is None or vec_b is None:
            return 0.0
        vec_a = np.asarray(vec_a, dtype=np.float32).flatten()
        vec_b = np.asarray(vec_b, dtype=np.float32).flatten()
        
        if len(vec_a) != len(vec_b):
            return 0.0
            
        norm_a = np.linalg.norm(vec_a)
        norm_b = np.linalg.norm(vec_b)
        if norm_a < 1e-6 or norm_b < 1e-6:
            return 0.0
            
        sim = float(np.dot(vec_a, vec_b) / (norm_a * norm_b))
        return round(float(np.clip(sim, -1.0, 1.0)), 4)

    def identify_tool(
        self,
        tool_crop_bgr: np.ndarray,
        registered_catalogs: Dict[str, Dict], # sku_id -> {'name': str, 'embedding': List[float], 'geometry': dict}
        allowed_tray_skus: List[str],         # Danh sách các mã SKU thuộc về khay hiện tại
        tool_mask: Optional[np.ndarray] = None,
    ) -> ToolIdentityMetrics:
        """Thực hiện toàn bộ Cổng 2: Nhận diện danh tính Hybrid (75% Hình học + 25% AI Vector)."""
        # 1. Trích xuất đặc tính hình học thực tế (Geometric Ground Truth)
        cand_geo, cand_clean_mask = self.geo_extractor.extract_metrics_from_crop(
            tool_crop_bgr, candidate_mask=tool_mask
        )
        applied_mask = cand_clean_mask if cand_clean_mask is not None else tool_mask

        # Nếu vùng vật thể quá nhỏ (< 300 px) -> Không có vật thể thực tế
        if cand_geo.area_px < 300:
            return ToolIdentityMetrics(
                matched_sku=None,
                matched_name="Trống",
                similarity_score=0.0,
                geometric_similarity=0.0,
                ai_similarity=0.0,
                geometric_metrics=cand_geo,
                is_registered=False,
                belongs_to_this_tray=False
            )

        # 2. Trích xuất vector AI (đã khử sạch nền)
        test_vec_masked = self.extract_embedding(tool_crop_bgr, tool_mask=applied_mask)
        test_vec_raw = self.extract_embedding(tool_crop_bgr)

        best_sku = None
        best_name = ""
        max_hybrid_sim = -1.0
        best_geo_sim = 0.0
        best_ai_sim = 0.0

        # Tra cứu đối chiếu với toàn bộ kho CSDL
        for sku_id, meta in registered_catalogs.items():
            master_vec = meta.get("embedding")
            master_geo_dict = meta.get("geometry")

            geo_sim = 0.0
            if master_geo_dict:
                master_geo = GeometricFeatureExtractor.from_dict(master_geo_dict)
                geo_sim = self.geo_extractor.compute_geometric_similarity(cand_geo, master_geo)

            ai_sim = 0.0
            if master_vec is not None:
                m_arr = np.array(master_vec)
                sim_masked = self.compute_similarity(test_vec_masked, m_arr)
                sim_raw = self.compute_similarity(test_vec_raw, m_arr)
                ai_sim = max(0.0, max(sim_masked, sim_raw))

            # Trọng số kết hợp Hybrid: 75% Chân lý hình học + 25% AI Vector
            if master_geo_dict and master_vec is not None:
                hybrid_sim = 0.75 * geo_sim + 0.25 * ai_sim
            elif master_geo_dict:
                hybrid_sim = geo_sim
            elif master_vec is not None:
                hybrid_sim = ai_sim
            else:
                hybrid_sim = 0.0

            if hybrid_sim > max_hybrid_sim:
                max_hybrid_sim = hybrid_sim
                best_geo_sim = geo_sim
                best_ai_sim = ai_sim
                best_sku = sku_id
                best_name = meta.get("name", sku_id)

        # 1. Kiểm tra xem vật có tồn tại trong hệ thống không?
        is_registered = bool(max_hybrid_sim >= self.REGISTRATION_THRESHOLD and best_sku is not None)
        
        # 2. Nếu đã đăng ký, kiểm tra xem có thuộc khay này không?
        belongs_to_this_tray = bool(is_registered and best_sku in allowed_tray_skus)

        return ToolIdentityMetrics(
            matched_sku=best_sku if is_registered else None,
            matched_name=best_name if is_registered else "Unknown",
            similarity_score=round(max_hybrid_sim, 4) if max_hybrid_sim > -1.0 else 0.0,
            geometric_similarity=round(best_geo_sim, 4),
            ai_similarity=round(best_ai_sim, 4),
            geometric_metrics=cand_geo,
            is_registered=is_registered,
            belongs_to_this_tray=belongs_to_this_tray,
        )
