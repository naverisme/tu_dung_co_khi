# Chiến lược Kiểm chứng Toàn diện (Verification & Test Strategy)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `06-verification` |
| **Phạm vi áp dụng** | Quy trình đo kiểm, thử nghiệm phần mềm, kiểm tra cơ điện và thị giác máy tính |
| **Mã định danh liên quan** | `TEST-STRAT-001` |
| **Người chịu trách nhiệm** | Hiền (Chủ trì Đo kiểm) & Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này xác định chiến lược kiểm thử đa tầng (Multi-tier Testing Strategy), thiết lập môi trường đo kiểm, tập dữ liệu mẫu và các kịch bản tiêm lỗi thử nghiệm (Fault Injection) nhằm chứng minh toàn bộ các yêu cầu chức năng (FR) và phi chức năng (NFR) đã được thỏa mãn trước khi bàn giao vận hành thực tế.

---

## 2. Các Cấp độ Kiểm thử Hệ thống (Testing Levels)

```mermaid
graph TD
    L1["Cấp 1: Kiểm thử Đơn vị (Unit Tests)<br/>- Thuật toán nhận diện vector mặt<br/>- Thuật toán sắp xếp khay tối ưu<br/>- Logic phân loại 3 trạng thái kiểm đếm"]
    L2["Cấp 2: Kiểm thử Tích hợp & Giả lập (Integration & HIL)<br/>- Giao tiếp Modbus TCP Pi <-> PLC<br/>- Kiểm tra Idempotent Command Nonce<br/>- Giả lập camera và sensor ngõ vào"]
    L3["Cấp 3: Kiểm thử Cơ điện Thực tế (Hardware Commissioning)<br/>- Thử tải lệch tâm & phanh giữ A5<br/>- Thử hành trình cửa vít me & mành quang chống kẹp<br/>- Kiểm tra thời gian đáp ứng di chuyển khay"]
    L4["Cấp 4: Kiểm thử Nghiệm thu Đầu-cuối (E2E Acceptance)<br/>- Luồng Mượn / Trả hoàn chỉnh<br/>- Thử nghiệm ngoại lệ Phương án A<br/>- Tiêm lỗi E-STOP & Mất nguồn đột ngột"]

    L1 --> L2 --> L3 --> L4
```

---

## 3. Các Phép Đo lường & Tiêu chuẩn Kiểm tra Chuyên sâu

### 3.1. Kiểm chứng Cơ điện & Động lực học (Mechanical & Electrical Test)
1. **Thử tải lệch tâm và phanh giữ tải:** Nạp $15\text{ kg}$ tải trọng ở một bên nhánh xích khay, bên đối diện để trống. Kích hoạt quay servo, sau đó ngắt nguồn đột ngột để kiểm tra:
   - Phanh ma sát từ tính của Servo Panasonic A5 phải giữ cứng trục motor trong vòng $\le 10\text{ mm}$ hành trình trôi.
   - Không có hiện tượng trượt răng xích tải hoặc tuột tải tự do.
2. **Thử nghiệm khóa liên động cửa:** Cố tình mở hé cửa $5\text{ mm}$ và phát lệnh quay khay qua phần mềm. Đo điện áp cấp chân Servo-ON: điện áp phải bằng 0V, PLC phải từ chối phát xung.
3. **Thử nghiệm mành quang chống kẹp:** Đặt thanh chắn xốp thử nghiệm vào giữa cửa khi cửa đang đóng ở tốc độ tối đa. Cửa phải dừng và lùi lại trong $\le 50\text{ ms}$, lực ép đo được $\le 50\text{ N}$.

### 3.2. Kiểm chứng Thị giác Máy tính & Quang học (Vision Benchmark)
1. **Benchmark Nhận diện Khuôn mặt (Camera 1):** Tập kiểm thử gồm 50 khuôn mặt khác nhau, thử nghiệm dưới các góc nghiêng $\pm 15^\circ$, điều kiện ánh sáng 200 - 800 Lux. Tiêu chí: FAR $\le 0.1\%$, FRR $\le 2\%$, thời gian xử lý $\le 1.5\text{s}$.
2. **Benchmark Kiểm đếm Poka-Yoke (Camera 2):** Kiểm tra với các dụng cụ kim loại sáng bóng (chrome vanadium) dễ bị lóa sáng (cờ lê 10, 12, 14, tua vít các loại). Đo đạc độ chính xác phân loại hộc khay định hình (Empty / Present). Tiêu chí: Độ chính xác phát hiện $\ge 98\%$.

### 3.3. Thử nghiệm Tiêm Lỗi (Fault Injection & Recovery Testing)
* **Tiêm lỗi mất kết nối cáp mạng:** Rút cáp mạng Ethernet giữa Pi và PLC trong lúc servo đang quay khay. Kiểm tra: PLC phải hoàn tất an toàn khay hiện tại rồi dừng phanh; Pi chuyển sang giao diện lỗi mạng, tự động khôi phục khi cắm lại cáp.
* **Tiêm lỗi gửi trùng lệnh:** Giả lập Pi gửi liên tiếp 5 lệnh `MoveTray(3)` cùng `Nonce = 105`. Kiểm tra: PLC chỉ thực thi duy nhất 1 lần, bỏ qua 4 lệnh trùng lặp.
* **Tiêm lỗi ngoại lệ Phương án A:** Cố tình lấy thiếu 1 dụng cụ và không sửa trong cả 2 lượt kiểm đếm. Kiểm tra: Tủ phải dừng phiên, không tự động quay về Home, lưu giao dịch `CHỜ XÁC MINH` kèm 3 ảnh bằng chứng.

---

## 4. Ma trận tham chiếu & Truy vết liên quan

| Cấp độ kiểm thử | Tài liệu chi tiết | Nhóm yêu cầu bao phủ |
|:---:|---|---|
| Cấp 1 & 2 (Software / HIL) | `[acceptance-tests.md](acceptance-tests.md)` | `[REQ-FR-001]`, `[REQ-FR-003]`, `[REQ-NFR-005]` |
| Cấp 3 (Hardware & Safety) | `[acceptance-tests.md](acceptance-tests.md)` | `[REQ-FR-004]`, `[REQ-FR-005]`, `[REQ-NFR-002]` |
| Cấp 4 (E2E & Exception) | `[acceptance-tests.md](acceptance-tests.md)` | `[REQ-FR-008]`, `[REQ-FR-009]`, `[REQ-FR-010]` |
