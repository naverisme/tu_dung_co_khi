# Luồng Quy trình Hoạt động Toàn diện (Workflows)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `02-scenarios` |
| **Phạm vi áp dụng** | Quy trình phối hợp đa tác nhân (Công nhân, Pi, PLC, Cơ cấu) |
| **Mã định danh liên quan** | `WF-MAIN-001`, `WF-TRAY-CYCLE`, `WF-RECOVERY-001` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này mô hình hóa luồng công việc nghiệp vụ vận hành đầu-cuối dưới dạng các làn trách nhiệm (Swimlanes), phân định ranh giới phối hợp chuẩn xác giữa Con người, Phần mềm quản lý máy tính nhúng (Pi), Bộ điều khiển logic thời gian thực (PLC) và Cơ cấu cơ khí chấp hành.

---

## 2. Sơ đồ Luồng Vận hành Tổng thể Đa làn (System Swimlane Workflow)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng (Công nhân)
    participant UI as Kiosk Web App (Pi)
    participant AI as Phân hệ Thị giác AI
    participant PLC as PLC Panasonic
    participant MECH as Cơ cấu Cơ khí & Phanh

    Note over U,MECH: GIAI ĐOẠN 1: KHỞI TẠO & XÁC THỰC
    U->>UI: Chạm "Bắt đầu xác thực"
    UI->>AI: Yêu cầu mở Camera 1 nhận diện
    AI-->>UI: Trả vector & ID: Hợp lệ (Công nhân)
    UI->>U: Hiển thị danh mục [Mượn] / [Trả]
    U->>UI: Chọn danh mục vật tư & Số lượng

    Note over U,MECH: GIAI ĐOẠN 2: CHU TRÌNH PHỤC VỤ KHAY DÙNG CHUNG
    UI->>PLC: Lệnh gọi Khay X (Transaction_ID: 101)
    PLC->>MECH: Kiểm tra Cửa đóng 100% & Nhả phanh BRK-OFF
    PLC->>MECH: Phát xung Servo A5 quay khay mục tiêu
    MECH-->>PLC: Tín hiệu INP + Cảm biến định vị khay
    PLC->>MECH: Đóng phanh BRK giữ cứng rotor
    PLC-->>UI: Báo hoàn tất gọi khay (TRAY_ARRIVED)

    UI->>MECH: Bật LED buồng khay
    UI->>AI: Chụp ảnh trước thao tác (IMG_PRE)
    AI-->>UI: Lưu snapshot IMG_PRE thành công
    UI->>PLC: Yêu cầu mở cửa thao tác
    PLC->>MECH: Stepper quay vít me kéo mở cửa
    MECH-->>PLC: Công tắc hành trình MỞ HẾT tác động
    PLC-->>UI: Báo Cửa đã mở hoàn toàn

    Note over U,MECH: GIAI ĐOẠN 3: THAO TÁC & KIỂM ĐẾM POKA-YOKE
    U->>MECH: Lấy/Đặt vật tư trong lòng khay
    U->>UI: Chạm nút "HOÀN TẤT"
    UI->>PLC: Yêu cầu đóng cửa
    PLC->>MECH: Kiểm tra mành quang an toàn & Kéo đóng cửa
    MECH-->>PLC: Công tắc hành trình ĐÓNG HẾT tác động
    PLC-->>UI: Báo Cửa đã đóng hoàn toàn

    UI->>MECH: Bật LED buồng khay
    UI->>AI: Chụp ảnh sau thao tác (IMG_POST) & Đối soát
    AI-->>UI: Trả kết quả kiểm đếm (KHỚP / SAI LỆCH / KHÔNG XÁC ĐỊNH)

    alt Kết quả = KHỚP (Match)
        UI->>UI: Cập nhật CSDL Tồn kho & Ghi giao dịch thành công
        UI->>U: Báo hoàn tất, chuẩn bị khay tiếp theo hoặc kết thúc
    else Kết quả = SAI LỆCH (Mismatch) - Lượt 1
        UI->>U: Cảnh báo sai lệch, mở cửa cho sửa sai lần 1
        UI->>PLC: Yêu cầu mở lại cửa
        U->>MECH: Sắp xếp/chỉnh lại vật tư
        U->>UI: Chạm "HOÀN TẤT LẠI"
        UI->>PLC: Yêu cầu đóng cửa
        UI->>AI: Chụp ảnh và kiểm đếm lần 2
        alt Sửa sai thành công (KHỚP)
            UI->>UI: Ghi nhận giao dịch thành công
        else Vẫn SAI LỆCH sau lượt sửa (Phương án A)
            UI->>UI: Khóa phiên, lưu trạng thái CHỜ XÁC MINH kèm ảnh
            UI->>PLC: Khóa chuyển động tủ, GIỮ NGUYÊN TẠI CHỖ
            UI->>U: Thông báo dừng phiên, yêu cầu Quản đốc xác minh
        end
    else Kết quả = KHÔNG XÁC ĐỊNH (Undetermined - Lỗi ảnh)
        UI->>AI: Thử chụp lại (tối đa 2 lần) với cân chỉnh ánh sáng
    end
```

---

## 3. Chi tiết Trình tự Chu trình Khay Dùng Chung (`WF-TRAY-CYCLE`)

Mọi giao dịch MƯỢN hay TRẢ đều dùng chung một chu trình vật lý khay khép kín gồm 8 bước tuần tự nghiêm ngặt:

1. **Nhận lệnh & Thẩm định an toàn:** Pi gửi lệnh `GOTO_TRAY(TrayID, Nonce)`. PLC thẩm định: Tiếp điểm hành trình cửa = ĐÓNG, Mạch E-STOP = BÌNH THƯỜNG, Servo = READY. Nếu không thỏa, từ chối lệnh ngay lập tức.
2. **Kích hoạt chuyển động an toàn:** PLC duy trì `Servo-ON`, cấp lệnh nhả phanh `BRK-OFF` trễ 100ms, phát xung điều khiển Servo chạy theo biên dạng gia tốc hình chữ S (S-curve).
3. **Dừng và Khóa cứng vị trí:** Khi chạm cữ định vị khay và tín hiệu `INP` tác động, PLC lập tức kích hoạt đóng phanh tĩnh `BRK`, sau đó gửi cờ `TRAY_READY` lên Pi.
4. **Chụp ảnh hiện trạng ban đầu (`IMG_PRE`):** Pi bật đèn LED thanh trong 200ms để ổn định quang học, Camera 2 chụp ảnh lòng khay, lưu file với tên theo cấu trúc: `session_{id}_tray_{id}_pre.jpg`.
5. **Mở cửa buồng thao tác:** Pi gửi lệnh `OPEN_DOOR`. PLC điều khiển động cơ bước kéo vít me cho đến khi công tắc hành trình mở chạm cữ. Trong suốt thời gian cửa mở, **PLC ngắt hoàn toàn mạch phát xung của Servo A5 (Hardware Motion Lock)**.
6. **Thao tác công nhân & Xác nhận hoàn tất:** Công nhân lấy/đặt dụng cụ. Quá trình chỉ kết thúc khi công nhân chủ động chạm `HOÀN TẤT` trên màn hình. Nếu hết 60s, còi tủ bip 3 tiếng nhắc nhở nhưng cửa không tự đóng.
7. **Đóng cửa & Giám sát an toàn kẹp:** Pi gửi lệnh `CLOSE_DOOR`. PLC quét liên tục mành quang an toàn. Nếu chùm tia bị ngắt, cửa lập tức dừng và lùi lại 50mm. Cửa đóng êm cho đến khi chạm công tắc hành trình đóng hết.
8. **Chụp ảnh đối soát (`IMG_POST`) & Bàn giao:** Pi kích hoạt Camera 2 chụp ảnh thứ hai, lưu tên `session_{id}_tray_{id}_post.jpg`. Module thị giác đối soát ảnh Pre và Post để đưa ra quyết định cập nhật CSDL.

---

## 4. Ma trận tham chiếu & Truy vết liên quan

| Luồng công việc | Ca sử dụng liên quan | Mã yêu cầu kỹ thuật | Ca kiểm chứng |
|:---:|---|---|---|
| `WF-MAIN-001` | `[UC-001]`, `[UC-002]` | `[REQ-FR-001]`, `[REQ-FR-002]` | `[TC-AUTH-001]` |
| `WF-TRAY-CYCLE` | `[UC-003]`, `[UC-004]` | `[REQ-FR-004]`, `[REQ-FR-005]`, `[REQ-FR-006]` | `[TC-MOV-001]`, `[TC-VIS-001]` |
| `WF-RECOVERY-001` | `[UC-007]`, `[UC-008]` | `[REQ-FR-008]`, `[REQ-NFR-002]` | `[TC-EXC-001]`, `[TC-SAF-001]` |
