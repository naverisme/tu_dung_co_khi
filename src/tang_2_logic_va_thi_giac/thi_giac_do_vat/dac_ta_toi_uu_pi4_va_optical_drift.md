# Đặc tả con: Tối ưu Raspberry Pi 4, Tích hợp ONNX & `Optical Drift Monitor` (`thi_giac_do_vat/`)

> Kế hoạch kỹ thuật chi tiết để đưa tốc độ trên Pi 4 từ `~550 ms / 2 khung` xuống `< 320 ms`, tích hợp model vật liệu thật và giám sát suy giảm quang học 24/7.

---

## 1. Phân tích Điểm nghẽn Thực nghiệm trên Raspberry Pi 4 (ARM64)

Số đo thực tế tại `800×400 @ 2 px/mm`, `t=4`: `rect = 21.35 ms`, `diff = 71.11 ms`, `insp = 185.05 ms`, `p50 = 550.25 ms / 2 khung`, `RSS = 143.6 MB`.

| Hạng mục tối ưu `insp` (`185 ms → mục tiêu < 80 ms`) | Nguyên nhân chậm hiện tại | Giải pháp xác định (không đổi kết quả toán) |
| :--- | :--- | :--- |
| **Bỏ `np.sqrt` ở khoảng cách `Lab`** | Tính `np.linalg.norm(diff, axis=2)` toàn ảnh trên `320,000` pixel | Dùng bình phương khoảng cách `(dL² + da² + db²) > T²` |
| **Lấy mẫu nền thưa khi ước lượng ánh sáng** | `np.median`/`np.percentile` đơn luồng trên toàn bộ nền ổn định | Lấy mẫu bước nhảy `step=4` (giảm `16×` phần tử, sai lệch median `< 0.5`) |
| **Dùng OpenCV `cv2.absdiff` / C++ SIMD** | Phép toán NumPy tạo nhiều mảng tạm `float32` | Tái sử dụng buffer ROI & ưu tiên hàm OpenCV tối ưu ARM NEON |
| **Chỉ tính `Sobel` bên trong ROI hốc thay đổi** | Tính `compute_grad_magnitude` cả khung khi hầu hết hốc tĩnh | Tính gradient cục bộ trên `changed` bbox khi `shadow_rejection_enabled=True` |

## 2. Giao thức Tích hợp & Đánh giá Model `MobileNetV3-Small INT8` (`.onnx`)

- **Đầu vào chuẩn:** ảnh ROI hốc đã mask nền `224×224`, chuẩn hóa ImageNet, xuất vector L2-norm `576` chiều.
- **Lưới xác minh `4×4` patch:** vẫn giữ kiểm chứng cục bộ để bắt chiêu dán miếng giấy/nhựa che một phần vật thật.
- **Ngưỡng nghiệm thu trước khi đưa vào vận hành thật:**
  - Bộ test tối thiểu `>= 30` mẫu vật thật (đa góc xoay, có lóa dầu/crôm) + `>= 30` mẫu vật giả đồng hình (bìa carton, xốp, gỗ, nhựa sơn bạc, đồ rẻ cùng cỡ).
  - Yêu cầu **tách biệt rõ phân bố cosine:** `p05(vật thật) > p95(vật giả)` với khoảng an toàn `>= 0.08`.
  - Độ trễ suy luận trên Pi 4 ARM64 (`onnxruntime` `INT8`, `intra_op_num_threads=2`): mục tiêu `<= 40 ms / hốc`.
  - Thiếu file `.onnx` hoặc sai checksum SHA-256 → **fail-closed rõ ràng (`E105`)**, tuyệt đối không tự quay ngầm về backend giả.

## 3. Đặc tả `Optical Drift Monitor` (Bảo trì Dự đoán)

Theo dõi trung bình trượt `7 ngày` trên các giao dịch `PASS` sạch:

| Chỉ số | Ngưỡng cảnh báo vàng (Vệ sinh) | Ngưỡng cảnh báo đỏ (Dừng hiệu chỉnh) |
| :--- | :---: | :---: |
| **Độ sáng nền LED (`mean_bg_luma`)** | Giảm `> 12%` so với lúc Setup | Giảm `> 25%` (LED suy yếu / bụi dày) |
| **Sai số tái chiếu AprilTag (`reproj_err_px`)** | `> 1.2 px` | `> 1.8 px` (cận ngưỡng cứng `2.0 px`) |
| **Độ nét ảnh (`sharpness_var`)** | Giảm `> 25%` so với mốc Setup | Giảm `> 45%` (ống kính bẩn / lỏng nét) |
| **Nhiệt độ `SoC` lúc chạy Vision** | `> 75°C` | `> 82°C` |

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-VIS-*`)
| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-VIS-01` | So sánh kết quả sau tối ưu `dL²+da²+db²` vs bản cũ | Trùng khớp `100%` trạng thái hốc trên toàn bộ 11 kịch bản |
| `TC-VIS-02` | Benchmark trên Pi 4 (`800×400, t=4`) | `insp <= 80 ms`, `p50 <= 320 ms / 2 khung`, `RSS <= 180 MB` |
| `TC-VIS-03` | Nạp file `.onnx` thật trên tập `30` thật + `30` giả | `p05(thật) - p95(giả) >= 0.08` |
| `TC-VIS-04` | Sửa `1` byte file `.onnx` | Từ chối nạp do sai SHA-256 |
| `TC-VIS-05` | Giả lập `mean_bg_luma` giảm `18%` trong 7 ngày | Phát cảnh báo vàng vệ sinh ống kính/LED |
| `TC-VIS-06` | `reproj_err_px = 1.9 px` lặp lại `3` lần liên tiếp | Phát cảnh báo đỏ hiệu chỉnh camera |
