import pytest
import numpy as np
import cv2
from src.core.types import GeometricMetrics
from src.ai_vision.inspection.geometric_feature_extractor import GeometricFeatureExtractor


class TestGeometricFeatureExtractor:
    """Kiểm thử độ chính xác của bộ trích xuất đặc tính hình học xác định."""

    @pytest.fixture
    def extractor(self):
        return GeometricFeatureExtractor(tray_dimensions=(800, 400))

    def test_extract_metrics_synthetic_rectangle(self, extractor):
        """Kiểm thử trích xuất trên hình chữ nhật nhân tạo (mô phỏng thân cờ lê)."""
        # Tạo ảnh crop 400x150 chứa một hình chữ nhật dài 300x40 ở giữa
        crop = np.zeros((400, 150, 3), dtype=np.uint8)
        cv2.rectangle(crop, (55, 50), (95, 350), (200, 200, 200), -1)

        metrics, mask = extractor.extract_metrics_from_crop(crop)

        assert metrics.length_px == pytest.approx(300.0, abs=5.0)
        assert metrics.width_px == pytest.approx(40.0, abs=5.0)
        assert metrics.aspect_ratio == pytest.approx(7.5, abs=0.5)
        assert metrics.solidity >= 0.95
        assert metrics.extent >= 0.95
        assert metrics.euler_holes == 0
        assert len(metrics.hu_moments) == 7

    def test_euler_holes_detection_box_end(self, extractor):
        """Kiểm thử tính toán Topo học: Cờ lê tròng có 1 lỗ tròn bên trong."""
        crop = np.zeros((400, 150, 3), dtype=np.uint8)
        # Thân cờ lê
        cv2.rectangle(crop, (55, 50), (95, 320), (200, 200, 200), -1)
        # Đầu tròng tròn ngoài r=35
        cv2.circle(crop, (75, 350), 35, (200, 200, 200), -1)
        # Lỗ tròng tròn rỗng bên trong r=18 (màu đen)
        cv2.circle(crop, (75, 350), 18, (0, 0, 0), -1)

        metrics, mask = extractor.extract_metrics_from_crop(crop)

        assert metrics.euler_holes >= 1
        assert metrics.solidity < 0.90 # Do có lỗ rỗng bên trong làm giảm solidity

    def test_identical_shapes_yield_perfect_similarity(self, extractor):
        """2 vật thể giống hệt nhau phải đạt điểm tương đồng 1.0."""
        crop = np.zeros((400, 150, 3), dtype=np.uint8)
        cv2.rectangle(crop, (55, 50), (95, 350), (200, 200, 200), -1)

        m1, _ = extractor.extract_metrics_from_crop(crop)
        m2, _ = extractor.extract_metrics_from_crop(crop)

        sim = extractor.compute_geometric_similarity(m1, m2)
        assert sim == pytest.approx(1.0, abs=0.001)

    def test_different_sizes_yield_penalized_similarity(self, extractor):
        """Cờ lê 14mm dài 320px vs cờ lê 8mm dài 180px phải có độ tương đồng thấp (< 0.65)."""
        crop_long = np.zeros((400, 150, 3), dtype=np.uint8)
        cv2.rectangle(crop_long, (55, 40), (95, 360), (200, 200, 200), -1) # dài 320px

        crop_short = np.zeros((400, 150, 3), dtype=np.uint8)
        cv2.rectangle(crop_short, (60, 120), (90, 280), (200, 200, 200), -1) # dài 160px

        m_long, _ = extractor.extract_metrics_from_crop(crop_long)
        m_short, _ = extractor.extract_metrics_from_crop(crop_short)

        sim = extractor.compute_geometric_similarity(m_long, m_short)
        assert sim < 0.65

    def test_serialization_roundtrip(self, extractor):
        """Đảm bảo chuyển đổi to_dict và from_dict bảo toàn toàn bộ dữ liệu 16-D."""
        crop = np.zeros((400, 150, 3), dtype=np.uint8)
        cv2.rectangle(crop, (55, 50), (95, 350), (200, 200, 200), -1)
        m, _ = extractor.extract_metrics_from_crop(crop)

        d = extractor.to_dict(m)
        restored = extractor.from_dict(d)

        assert restored.length_px == m.length_px
        assert restored.width_px == m.width_px
        assert restored.aspect_ratio == m.aspect_ratio
        assert restored.solidity == m.solidity
        assert restored.euler_holes == m.euler_holes
        assert restored.hu_moments == m.hu_moments
