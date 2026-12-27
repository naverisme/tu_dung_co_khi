# Thị giác Đồ vật (`thi_giac_do_vat/`)

Chứa **toàn bộ thuật toán kiểm đếm đồ vật và chống gian lận vật liệu** của tủ dụng cụ cơ khí. Cấm import `thi_giac_khuon_mat/`, Tầng 1, Tầng 3 hoặc Tầng 4.

- `geometry.py` — Hiệu chỉnh méo `(K, D)`, định vị 4 AprilTag `36h11` / ArUco sub-pixel, nắn phẳng `800×400`.
- `pocket_evaluator.py` — Học nền đa ảnh (MAD), cache ROI từng hốc, lọc bóng đổ Lambertian, phát hiện tràn viền cơ khí & dị vật `FOD`.
- `change_detector.py` — So khớp trực tiếp `before-vs-after` trên từng hốc tĩnh chống đổi tráo.
- `material_verifier.py` — Xác thực vật liệu Tầng 2 (`4×4 patch` & `OnnxEmbeddingBackend` `MobileNetV3-Small INT8`).
- `scripts/` — `benchmark_desktop.py` và `benchmark_rpi4.py`.
- `tests/` — `test_thi_giac_do_vat.py` (15 ca kiểm thử thuật toán + ảnh thật `test1`).
