# Đặc tả con: Đăng ký, Xác thực Tuần tự & Hủy Dữ liệu Khuôn mặt (`thi_giac_khuon_mat/`)

> Thiết kế vận hành an toàn nếu doanh nghiệp bật kênh xác thực sinh trắc học **phụ trợ** sau RFID/PIN, bổ sung cho [`README.md`](README.md), [`dac_ta_doc_the_rfid_qr_pin.md`](../../tang_1_phan_cung/xac_thuc_the/dac_ta_doc_the_rfid_qr_pin.md) và [`dac_ta_w5_quan_ly_nguoi_dung.md`](../quy_trinh/dac_ta_w5_quan_ly_nguoi_dung.md).

---

## 1. Chính sách Mặc định & Điều kiện Kích hoạt

- **Trạng thái mặc định:** **TẮT** (`DisabledFaceVerifier`). Trong xưởng cơ khí (khẩu trang, kính bảo hộ, dầu mỡ, ngược sáng), kênh chính luôn là **RFID/QR + PIN**.
- **Điều kiện bắt buộc trước khi bật:**
  1. Có sự đồng ý lưu dữ liệu sinh trắc học (`consent_signed = True`) của nhân viên.
  2. Mô hình chạy **100% offline** trên Pi 4 (`ONNX INT8`), không gửi ảnh mặt lên cloud.
  3. **Cấm thay thế hoàn toàn RFID+PIN:** Face AI chỉ đóng vai trò 1-to-1 xác minh lại chủ thẻ (`rfid_uid` chọn sẵn template → so khớp), không chạy tìm kiếm 1-to-N.

---

## 2. Quy trình 3 Vòng đời (`ENROLL → VERIFY → DELETE`)

```mermaid
flowchart TD
    EN["1. DANG KY (ADMIN + Re-Auth + Consent)"] --> CAP["Chup 3 anh chinh dien (khong khau trang, du sang)"]
    CAP --> QG{"Quality Gate: blur, pose, 1 face?"}
    QG -->|"Khong"| CAP
    QG -->|"Dat"| EMB["Trich vector embedding -> Ma hoa AES-256 -> Luu DB"]
    VER["2. XAC THUC (chay sau RFID + PIN, cua dang dong)"] --> SEQ["Nap model -> verify(frame) 1-to-1"]
    SEQ --> REL["Giai phong RAM model ngay (truoc khi chay thi_giac_do_vat)"]
    REL --> DEC{"score >= tau va live=True?"}
    DEC -->|"Co"| PASS["verified=True -> Vao phien W1"]
    DEC -->|"Khong / Loi"| FB["Fallback PIN / Tu choi E301 (Fail-Closed)"]
    OFF["3. NGHI VIEC (W5 OFFBOARD_USER)"] --> DEL["Xoa vinh vien embedding + ghi audit_logs"]
```

---

## 3. Ràng buộc Tài nguyên Raspberry Pi 4 & Giả mã

- **Chạy tuần tự tuyệt đối (Sequential Execution):** bộ nhớ trên Pi 4 (4 GB) và nhiệt SoC không cho phép giữ đồng thời mô hình Face AI và pipeline kiểm định đồ vật trong RAM.

```text
ham verify_face_for_card_holder(user_id, frame_bgr):
  neu not config.face_auth_enabled:
    return FaceVerificationResult(False, None, 0.0, "FACE_AUTH_DISABLED_USE_RFID_PIN")
  neu cabinet_door_open:
    return FaceVerificationResult(False, None, 0.0, "FACE_AUTH_ONLY_WHEN_DOOR_CLOSED")
  try:
    session = load_face_onnx_session()           # Chi nap khi can xac thuc
    ok_quality, reason = check_face_quality(frame_bgr)
    neu not ok_quality:
      return FaceVerificationResult(False, None, 0.0, reason)
    score = cosine_similarity(extract_embedding(session, frame_bgr), load_decrypted_ref(user_id))
    return FaceVerificationResult(score >= config.threshold, user_id if score >= config.threshold else None,
                                  float(score), "MATCH" if score >= config.threshold else "LOW_SCORE")
  cuoi_cung:
    del session                                  # Giai phong RAM ngay, tranh OOM cung thi_giac_do_vat
```

- **Quy tắc dữ liệu riêng tư:** **không** lưu ảnh mặt thô vĩnh viễn sau khi trích xuất vector khi đăng ký; chỉ lưu vector mã hóa (AES-256) kèm `model_version` để có thể xóa sạch trong 1 lệnh khi `OFFBOARD_USER`.

---

## 4. Bảng Xử lý Lỗi

| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E301` | Điểm khớp `< threshold`, nghi ảnh in (liveness fail), hoặc model đang tắt | Từ chối `verified=False`, chuyển về fallback RFID/PIN |
| `E105` | Ngược sáng, có `> 1` khuôn mặt trong khung, hoặc thiếu file model ONNX | Fail-closed, không tự mở cửa |
| `E502` | Vector giải mã sai checksum hoặc sai `model_version` | Vô hiệu hóa template, yêu cầu Admin đăng ký lại |

---

## 5. Ma trận Kiểm thử Nghiệm thu (`TC-FACE-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-FACE-01` | Mặc định `DisabledFaceVerifier.verify(frame)` | Luôn trả `verified=False`, `reason="FACE_AUTH_DISABLED_USE_RFID_PIN"` |
| `TC-FACE-02` | Đăng ký có `2` khuôn mặt trong ảnh hoặc thiếu ánh sáng | Cổng chất lượng từ chối lưu template |
| `TC-FACE-03` | Xác thực khi có file model giả lập và cửa đang mở | Chặn chạy (`FACE_AUTH_ONLY_WHEN_DOOR_CLOSED`) |
| `TC-FACE-04` | So sánh RSS bộ nhớ trước và sau khi xác thực | Session model được giải phóng trước khi chạy `thi_giac_do_vat/` |
| `TC-FACE-05` | `W5 OFFBOARD_USER` với user đã từng đăng ký khuôn mặt | Xóa vĩnh viễn vector sinh trắc học và ghi `audit_logs` |
| `TC-FACE-06` | Import kiểm thử ranh giới kiến trúc | `thi_giac_khuon_mat/` không import `thi_giac_do_vat/`, T1, T3, T4 |
