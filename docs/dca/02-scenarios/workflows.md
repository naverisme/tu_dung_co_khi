# Luồng Quy trình Hoạt động Toàn diện (Workflows)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo hoàn thiện (Ready for Review) |
| **Trụ cột DCA** | `02-scenarios` |
| **Phạm vi áp dụng** | Quy trình phối hợp đa tác nhân (Công nhân, Pi, PLC, Cơ cấu cơ khí, Camera AI) |
| **Mã định danh lưu đồ** | `LD-00` (Tổng thể), `LD-02` (Mượn), `LD-03` (Trả), `LD-04` (Chu trình khay), `LD-07` (Xử lý sai lệch) |
| **Người chịu trách nhiệm** | Tùng (Cơ điện & Quy trình), Vũ (Phần mềm & Dữ liệu), Hải (Chuẩn hóa sơ đồ) |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích Tài liệu & Nguyên tắc Chuẩn hóa Kỹ thuật

Tài liệu này đặc tả chi tiết các lưu đồ nghiệp vụ cốt lõi của hệ thống tủ xoay lưu trữ dụng cụ tự động Vertical Carousel, trọng tâm là **Lưu đồ MƯỢN (`LD-02`)** và **Lưu đồ TRẢ (`LD-03`)**.

Để khắc phục triệt để **6 lỗi thiết kế kinh điển** được chỉ ra trong tài liệu kỹ thuật phân xưởng (`Lưu đồ Note.docx`), hai sơ đồ `LD-02` và `LD-03` được chuẩn hóa theo các nguyên tắc kỹ nghệ khắt khe:

1. **Phân định rõ ranh giới cấp độ thiết kế (Separation of Concerns):** `LD-02` và `LD-03` là các lưu đồ nghiệp vụ mức hệ thống (Business Process Flowcharts). Mọi chi tiết điều khiển vật lý (phát xung servo, đóng/nhả phanh từ, công tắc hành trình cửa, đóng/mở mành quang) được trừu tượng hóa và ủy quyền cho **Chu trình Khay Dùng Chung (`LD-04`)**. Mọi quy trình tranh chấp kiểm đếm không giải quyết được tại chỗ được ủy quyền cho **Xử lý Sai lệch & Quản đốc Xác minh (`LD-07`)**.
2. **Minh bạch hóa điều kiện rẽ nhánh (Deterministic Decisions):** Mọi nút hình thoi đều gắn với các biểu thức toán học hoặc điều kiện logic định lượng ($Q_{\text{req}} \le Q_{\text{avail}}$, $1 \le Q_{\text{return}} \le Q_{\text{debt}}$, Lượt kiểm tra $= 1$ hay $2$), tuyệt đối không dùng câu hỏi cảm tính.
3. **Luồng đơn hướng & Chặn đứng vòng lặp vô hạn (No Deadlock/Infinite Loops):** Vòng lặp sửa sai tại buồng thao tác bị khống chế cứng $\le 1$ lượt sửa ($attempt \le 2$). Vòng lặp duyệt danh sách khay được giới hạn theo kích thước tập khay đích hữu hạn.
4. **Phân định chủ thể bằng Làn trách nhiệm (Swimlanes):** Tách bạch rõ 5 thực thể tham gia:
   - 🧑‍🔧 **Công nhân (Worker / User)**
   - 🖥️ **Ứng dụng Kiosk Web UI (Raspberry Pi - `MOD-APP`)**
   - 🗄️ **Cơ sở Dữ liệu (SQLite - `MOD-DATA`)**
   - ⚙️ **Chu trình Khay Dùng Chung `LD-04` (PLC Panasonic & Cơ cấu Cơ khí)**
   - 👁️ **Phân hệ Thị giác AI (Camera 2 - `MOD-VISION`)**
5. **Xử lý ngoại lệ toàn diện (Exhaustive Exception Handling):** Mọi nhánh rẽ đều có kịch bản xử lý: hết tồn kho, không có công nợ, nhập sai số lượng, timeout thao tác (60s cảnh báo, không tự đóng cửa), vướng mành quang an toàn, sai lệch kiểm đếm (áp dụng triệt để Phương án A), lỗi quang học / chói sáng (`UNDETERMINED`).
6. **Chuẩn hóa cú pháp:** Nút hành động dùng động từ xác định; nút quyết định có nhãn nhánh rõ ràng; ký hiệu đầu/cuối và điểm nối liên kết đúng quy chuẩn UML/Flowchart.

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

## 3. Lưu đồ Quy trình Nghiệp vụ MƯỢN Vật tư (`LD-02` / `WF-BORROW-001`)

### 3.1. Sơ đồ Đa làn Trách nhiệm (Swimlane Flowchart)

```mermaid
flowchart TD
    subgraph LANE_WORKER ["1. Người dùng (Công nhân Cơ khí)"]
        W_START(["Bắt đầu: Đã xác thực hợp lệ tại LD-01"])
        W_SELECT["Chọn danh mục vật tư và nhập số lượng cần mượn"]
        W_CONFIRM["Chạm nút xác nhận mượn"]
        W_TAKE["Thao tác lấy vật tư từ hộc khay theo hướng dẫn"]
        W_DONE["Chạm nút HOÀN TẤT trên màn hình Kiosk"]
        W_RETRY_ACTION["Kiểm tra lại hộc khay, lấy bù hoặc trả lại vật tư thừa"]
        W_DONE_RETRY["Chạm nút HOÀN TẤT LẠI trên màn hình"]
        W_SUMMARY["Xem bảng tổng kết vật tư mượn thành công và nhận đồ"]
        W_END(["Kết thúc phiên làm việc - Đăng xuất"])
    end

    subgraph LANE_APP ["2. Ứng dụng Kiosk Web UI (Raspberry Pi - MOD-APP)"]
        A_INIT_BORROW["Khởi tạo phiên mượn với session_id và user_id"]
        A_CHECK_STOCK{"Tồn kho khả dụng đủ cung ứng?<br/>(Q_req <= Q_avail?)"}
        A_WARN_STOCK["Cảnh báo thiếu hàng, hiển thị số lượng tối đa hiện có"]
        A_PLAN_TRAYS["Gom cụm vật tư theo khay và tối ưu hóa thứ tự gọi khay"]
        A_FETCH_TRAY["Lấy khay tiếp theo: Tray_ID (Khởi tạo attempt = 1)"]
        A_SHOW_GUIDE["Hiển thị trực quan: Tên vật tư, Ảnh hộc, Số lượng cần lấy"]
        A_CALL_LD04[["Gọi Subprocess LD-04: Chu trình Khay Dùng Chung<br/>(Gọi khay, Chụp IMG_PRE, Mở cửa, Đóng cửa, Chụp IMG_POST)"]]
        A_EVAL_RESULT{"Kết quả kiểm đếm vi sai<br/>từ Camera 2 / AI?"}
        A_CHECK_ATTEMPT{"Kiểm tra số lượt sửa sai<br/>(attempt == 1?)"}
        A_WARN_MISMATCH["Phát còi bip, hiển thị chi tiết sai lệch hộc và Mở lại cửa"]
        A_CALL_RETRY[["Gọi đóng cửa và Chụp IMG_POST_2 (Gán attempt = 2)"]]
        A_TRIGGER_OPTA["KÍCH HOẠT PHƯƠNG ÁN A:<br/>Dừng phiên ngay lập tức, Khóa cứng chuyển động tủ"]
        A_CALL_LD07[["Chuyển tiếp Subprocess LD-07:<br/>Xử lý Sai lệch và Quản đốc Xác minh"]]
        A_CHECK_REMAINING{"Còn khay tiếp theo<br/>trong danh sách?"}
        A_PARK_COMMAND["Gửi lệnh Modbus TCP yêu cầu PLC đưa tủ về vị trí đỗ an toàn"]
        A_COMPLETE_SESSION["Tổng hợp giao dịch hoàn tất, xuất log kiểm toán và logout sau 5s"]
    end

    subgraph LANE_DB ["3. Cơ sở Dữ liệu (SQLite - MOD-DATA)"]
        DB_QUERY_ITEMS[("Truy vấn ITEMS và COMPARTMENTS<br/>Lấy current_stock và default_tray_id")]
        DB_COMMIT_SUCCESS[("Atomic Transaction Commit:<br/>current_stock = current_stock - Q_req<br/>Ghi TRANSACTIONS: status = COMPLETED")]
        DB_LOG_PENDING[("Ghi TRANSACTIONS: status = PENDING_VERIFICATION<br/>Lưu liên kết IMG_PRE, IMG_POST_1, IMG_POST_2")]
    end

    %% Các liên kết luồng nghiệp vụ MƯỢN
    W_START --> W_SELECT
    W_SELECT --> W_CONFIRM
    W_CONFIRM --> A_INIT_BORROW
    A_INIT_BORROW --> DB_QUERY_ITEMS
    DB_QUERY_ITEMS --> A_CHECK_STOCK

    A_CHECK_STOCK -- "Không đủ hàng (Thiếu)" --> A_WARN_STOCK
    A_WARN_STOCK --> W_SELECT

    A_CHECK_STOCK -- "Đủ hàng khả dụng (Hợp lệ)" --> A_PLAN_TRAYS
    A_PLAN_TRAYS --> A_FETCH_TRAY
    A_FETCH_TRAY --> A_SHOW_GUIDE
    A_SHOW_GUIDE --> A_CALL_LD04

    A_CALL_LD04 -.->|"Cửa mở 100% an toàn"| W_TAKE
    W_TAKE --> W_DONE
    W_DONE -.->|"Chốt thao tác lấy đồ"| A_EVAL_RESULT

    A_EVAL_RESULT -- "KHỚP (MATCH)" --> DB_COMMIT_SUCCESS
    DB_COMMIT_SUCCESS --> A_CHECK_REMAINING

    A_EVAL_RESULT -- "SAI LỆCH (MISMATCH)" --> A_CHECK_ATTEMPT
    A_CHECK_ATTEMPT -- "Đúng: Lần 1 (attempt == 1)" --> A_WARN_MISMATCH
    A_WARN_MISMATCH -.->|"Mở lại cửa buồng khay"| W_RETRY_ACTION
    W_RETRY_ACTION --> W_DONE_RETRY
    W_DONE_RETRY -.->|"Chốt lượt sửa sai"| A_CALL_RETRY
    A_CALL_RETRY --> A_EVAL_RESULT

    A_CHECK_ATTEMPT -- "Sai: Lần 2 (Vẫn sai sau lượt sửa)" --> A_TRIGGER_OPTA
    A_TRIGGER_OPTA --> DB_LOG_PENDING
    DB_LOG_PENDING --> A_CALL_LD07
    A_CALL_LD07 --> W_END

    A_EVAL_RESULT -- "KHÔNG XÁC ĐỊNH (Lỗi quang học)" --> A_TRIGGER_OPTA

    A_CHECK_REMAINING -- "Còn khay chưa phục vụ" --> A_FETCH_TRAY
    A_CHECK_REMAINING -- "Đã phục vụ hết các khay" --> A_PARK_COMMAND
    A_PARK_COMMAND --> A_COMPLETE_SESSION
    A_COMPLETE_SESSION --> W_SUMMARY
    W_SUMMARY --> W_END
```

### 3.2. Bảng Đặc tả Các Nút Quyết định trong Quy trình MƯỢN

| Mã Nút | Tên Nút Quyết định | Biểu thức Logic / Ràng buộc Kỹ thuật | Nhánh Rẽ | Ý nghĩa & Hành động Tương ứng |
|:---:|---|---|:---:|---|
| **`DEC-M01`** | Kiểm tra Tồn kho Khả dụng | $\forall i \in \text{RequestedItems}: Q_{i,\text{req}} \le Q_{i,\text{avail}}$ | **Đủ hàng**<br>**Không đủ** | Chuyển sang bước lập kế hoạch khay.<br>Thông báo thiếu hàng, cho phép điều chỉnh số lượng hoặc hủy mặt hàng. |
| **`DEC-M02`** | Đánh giá Kết quả Kiểm đếm Lòng khay | Phân loại trạng thái vi sai giữa `IMG_PRE` và `IMG_POST` | **`MATCH`**<br>**`MISMATCH`**<br>**`UNDET`** | $\Delta N_j = -Q_{j,\text{req}}$ tại đúng hộc: Thành công.<br>$\Delta N_j \ne -Q_{j,\text{req}}$: Phát hiện thừa/thiếu, chuyển sang `DEC-M03`.<br>Ảnh mờ, lóa sáng chói gắt: Xử lý theo quy trình sự cố quang học. |
| **`DEC-M03`** | Kiểm tra Lượt Sửa sai | Biến đếm số lần thao tác trên khay hiện tại: $attempt$ | **$attempt = 1$**<br>**$attempt = 2$** | Cho phép sửa sai 1 lần: Mở cửa lại, tăng $attempt = 2$.<br>**Kích hoạt Phương án A:** Dừng phiên ngay lập tức, khóa chuyển động tủ, lưu `PENDING_VERIFICATION`, bàn giao `LD-07`. |
| **`DEC-M04`** | Kiểm tra Danh sách Khay Mục tiêu | Số lượng khay còn lại trong danh sách: $|List_{\text{trays}}| > 0$ | **Còn khay**<br>**Hết khay** | Lấy khay tiếp theo $T_{i+1}$, hiển thị hướng dẫn và gọi lại `LD-04`.<br>Đưa tủ về vị trí đỗ, tổng kết giao dịch thành công và kết thúc phiên. |

### 3.3. Sơ đồ Tuần tự Phối hợp Thời gian thực Chu trình MƯỢN (UML Sequence Diagram cho UC-003 / WF-BORROW-001)

```mermaid
sequenceDiagram
    autonumber
    actor W as Công nhân [ACT-001]
    participant UI as Kiosk Web App [MOD-APP]
    participant DB as SQLite DB [MOD-DATA]
    participant VIS as Thị giác AI [MOD-VISION]
    participant MB as Modbus Client [MOD-COMM]
    participant PLC as PLC Panasonic [ACT-004]
    participant MECH as Động cơ & Cảm biến [ACT-004]

    Note over W,MECH: GIAI ĐOẠN 1: THẨM ĐỊNH GIỎ & GỌI KHAY TỰ ĐỘNG
    W->>UI: Chọn vật tư & Số lượng cần mượn (Q_req)
    UI->>DB: Truy vấn SELECT current_stock FROM items WHERE item_code = :code
    DB-->>UI: Trả current_stock (>= Q_req: ĐỦ HÀNG)
    UI->>UI: Thuật toán TSP tối ưu hóa lộ trình xích tải ngắn nhất
    UI->>MB: Ghi Holding Reg: REG_TARGET_TRAY_ID, REG_COMMAND_NONCE
    UI->>MB: Ghi Coil: DO_CMD_MOVE_TRAY = 1
    MB->>PLC: Modbus TCP FC06 / FC05 (Port 502)
    PLC->>MECH: Kiểm tra DI_DOOR_FULLY_CLOSED == 1 & DI_ESTOP_OK == 1
    PLC->>MECH: Nhả phanh BRK-OFF (trễ 100ms), Servo quay S-curve
    MECH-->>PLC: Tín hiệu DI_SERVO_INP == 1 + DI_TRAY_ALIGNED == 1
    PLC->>MECH: Đóng phanh tĩnh BRK-ON khóa rotor
    PLC-->>MB: Trả Discrete Input: DI_MOTION_ACTIVE = 0
    MB-->>UI: Khay mục tiêu đã vào đúng vị trí cữ

    Note over W,MECH: GIAI ĐOẠN 2: CHỤP ẢNH PRE & MỞ CỬA BUỒNG THAO TÁC
    UI->>MECH: Bật LED bar tán xạ buồng khay (ổn định quang học 200ms)
    UI->>VIS: POST /api/vision/inspect (capture_type: PRE_OPERATION)
    VIS->>MECH: Camera 2 chụp snapshot lòng khay IMG_PRE
    VIS-->>UI: Snapshot IMG_PRE thành công
    UI->>MB: Ghi Coil: DO_CMD_OPEN_DOOR = 1
    MB->>PLC: Lệnh mở cửa
    PLC->>MECH: Ngắt hoàn toàn xung Servo (Hardware Pulse Cut-off)
    PLC->>MECH: Stepper quay vít me kéo mở cửa
    MECH-->>PLC: Công tắc hành trình DI_DOOR_FULLY_OPENED == 1
    PLC-->>UI: Báo cửa mở 100% an toàn

    Note over W,MECH: GIAI ĐOẠN 3: CÔNG NHÂN RÚT VẬT TƯ & ĐÓNG CỬA BẢO VỆ
    UI->>W: Highlight hộc j trên màn hình Kiosk, hiển thị số lượng rút
    W->>MECH: Rút vật tư từ hộc j
    W->>UI: Chạm nút "HOÀN TẤT" (Giới hạn 60s có còi bip, cấm tự đóng)
    UI->>MB: Ghi Coil: DO_CMD_CLOSE_DOOR = 1
    MB->>PLC: Lệnh đóng cửa
    PLC->>MECH: Quét liên tục chùm tia DI_LIGHT_CURTAIN_OK == 1
    alt Phát hiện vật cản / tay người vướng mành quang
        PLC->>MECH: Dừng Stepper ngay lập tức (<=50ms), lùi mở 50mm, còi báo kẹp
        PLC-->>UI: Cảnh báo vướng chướng ngại vật
    else Mành quang an toàn thông suốt
        PLC->>MECH: Stepper đóng cửa đến khi DI_DOOR_FULLY_CLOSED == 1
        PLC-->>UI: Cửa đã đóng hoàn toàn 100%
    end

    Note over W,MECH: GIAI ĐOẠN 4: ĐỐI SOÁT POKA-YOKE VI SAI & COMMIT CSDL
    UI->>MECH: Bật LED bar tán xạ buồng khay
    UI->>VIS: POST /api/vision/inspect (capture_type: POST_OPERATION)
    VIS->>MECH: Camera 2 chụp snapshot lòng khay IMG_POST
    VIS->>VIS: Trừ nền vi sai ROI hộc j: Delta N_j = -Q_req (PRESENT -> EMPTY)
    VIS->>VIS: Kiểm tra toàn vẹn các hộc khác: Delta N_k == 0

    alt Kết quả = KHỚP (MATCH, Confidence >= 0.90)
        VIS-->>UI: Status: COMPLETED, classification: MATCH
        UI->>DB: BEGIN TRANSACTION
        UI->>DB: UPDATE items SET current_stock = current_stock - Q_req
        UI->>DB: INSERT INTO borrow_records (worker_id, item_code, qty, status: 'BORROWED')
        UI->>DB: INSERT INTO transactions (type: 'BORROW', status: 'COMPLETED')
        UI->>DB: COMMIT TRANSACTION
        UI->>W: Báo mượn thành công, chuẩn bị khay kế tiếp hoặc đăng xuất sau 5s
    else Kết quả = SAI LỆCH (MISMATCH) - Lượt 1 (attempt == 1)
        VIS-->>UI: Status: COMPLETED, classification: MISMATCH
        UI->>W: Cảnh báo sai lệch hộc, phát còi bip, mở lại cửa cho sửa sai
        UI->>MB: Ghi Coil: DO_CMD_OPEN_DOOR = 1
        W->>MECH: Chỉnh lại vật tư trong khay
        W->>UI: Chạm "HOÀN TẤT LẠI" (Gán attempt = 2)
    else Vẫn SAI LỆCH sau lượt sửa (attempt == 2 - KÍCH HOẠT PHƯƠNG ÁN A)
        VIS-->>UI: Status: COMPLETED, classification: MISMATCH
        UI->>MB: Ghi Coil: DO_CMD_LOCK_CAROUSEL = 1
        MB->>PLC: Khóa cứng di chuyển tủ, giữ cửa đóng
        UI->>DB: INSERT INTO transactions (type: 'BORROW', status: 'PENDING_VERIFICATION', img_pre: '...', img_post: '...')
        UI->>W: DỪNG PHIÊN NGAY LẬP TỨC. Bàn giao UC-007 cho Quản đốc. Logout.
    end
```

---

## 4. Lưu đồ Quy trình Nghiệp vụ TRẢ Vật tư (`LD-03` / `WF-RETURN-001`)

### 4.1. Đặc thù Nghiệp vụ & Kỹ thuật của Quy trình TRẢ

Khác với quy trình MƯỢN (vốn chỉ kiểm tra tồn kho khoang tủ), quy trình TRẢ có các yêu cầu kỹ thuật và nghiệp vụ phức tạp hơn đáng kể:
1. **Kiểm soát Công nợ Ba bên (Three-Way Debt Verification):** Hệ thống chỉ cho phép trả các vật tư mà chính công nhân đó đang mượn ($Q_{\text{return}} \le Q_{\text{debt}}$). Nghiêm cấm nhận các vật tư không rõ nguồn gốc hoặc trả vượt số lượng đã mượn.
2. **Hỗ trợ Trả một phần (Partial Return):** Công nhân có thể giữ lại một phần công cụ để làm việc ca sau và chỉ hoàn trả những món đã hoàn thành ($1 \le Q_{\text{return}} \le Q_{\text{debt}}$).
3. **Ánh xạ Hộc Lưu trữ Gốc (Compartment Mapping):** Hệ thống phải chỉ định chính xác khay đích và hộc định hình ban đầu của vật tư.
4. **Hướng dẫn trực quan tiền thao tác:** Hiển thị sơ đồ hộc khay đích trước khi cửa mở để công nhân cầm sẵn vật tư trên tay, giảm thiểu tối đa thời gian buồng khay mở (tăng an toàn và năng suất).
5. **Toán học Thị giác Poka-Yoke Vi sai:** Phân hệ AI tính toán độ biến thiên dương: $\Delta N_j = N_{\text{post}} - N_{\text{pre}} = +Q_{\text{return}}$ tại đúng vùng ROI của hộc chỉ định.

### 4.2. Sơ đồ Đa làn Trách nhiệm (Swimlane Flowchart)

```mermaid
flowchart TD
    subgraph LANE_WORKER ["1. Người dùng (Công nhân Cơ khí)"]
        W_START(["Bắt đầu: Đã xác thực hợp lệ tại LD-01"])
        W_SELECT_ITEMS["Xem danh sách vật tư đang nợ, chọn món và nhập số lượng muốn trả"]
        W_CONFIRM_RETURN["Chạm nút xác nhận trả"]
        W_PREPARE["Xem hướng dẫn hộc khay, cầm sẵn vật tư trên tay trước khi cửa mở"]
        W_PLACE["Đặt vật tư vào đúng hộc khay định hình theo sơ đồ trực quan"]
        W_DONE["Chạm nút HOÀN TẤT trên màn hình Kiosk"]
        W_RETRY_ACTION["Chỉnh lại vị trí vật tư, xếp đúng hộc hoặc lấy bớt đồ đặt nhầm"]
        W_DONE_RETRY["Chạm nút HOÀN TẤT LẠI trên màn hình"]
        W_SUMMARY["Xem bảng tổng kết trả vật tư và số lượng còn nợ (nếu có)"]
        W_END(["Kết thúc phiên làm việc - Đăng xuất"])
    end

    subgraph LANE_APP ["2. Ứng dụng Kiosk Web UI (Raspberry Pi - MOD-APP)"]
        A_INIT_RETURN["Khởi tạo phiên trả với session_id và user_id"]
        A_CHECK_HAS_DEBT{"Công nhân có đang nợ<br/>vật tư nào không?<br/>(Total_Debt > 0?)"}
        A_NOTIFY_NO_DEBT["Thông báo: Bạn hiện không có vật tư nào cần hoàn trả"]
        A_VALIDATE_QTY{"Số lượng đăng ký hợp lệ?<br/>(1 <= Q_return <= Q_debt?)"}
        A_WARN_QTY["Cảnh báo: Số lượng trả không được vượt quá số lượng nợ"]
        A_MAP_TRAYS["Tra cứu khay đích, gom nhóm vật tư và tối ưu hóa thứ tự gọi khay"]
        A_FETCH_TRAY["Lấy khay tiếp theo: Tray_ID (Khởi tạo attempt = 1)"]
        A_SHOW_GUIDE["Hiển thị sơ đồ hộc đích: Đánh dấu vị trí hộc, Tên vật tư, Số lượng cần đặt"]
        A_CALL_LD04[["Gọi Subprocess LD-04: Chu trình Khay Dùng Chung<br/>(Gọi khay, Chụp IMG_PRE, Mở cửa, Đóng cửa, Chụp IMG_POST)"]]
        A_EVAL_RETURN{"Kết quả đối soát vi sai tăng trưởng<br/>(Delta = +Q_return tại đúng hộc?)"}
        A_CHECK_ATTEMPT{"Kiểm tra số lượt sửa sai<br/>(attempt == 1?)"}
        A_WARN_MISMATCH["Phát còi bip, cảnh báo sai lệch hộc/số lượng và Mở lại cửa"]
        A_CALL_RETRY[["Gọi đóng cửa và Chụp IMG_POST_2 (Gán attempt = 2)"]]
        A_TRIGGER_OPTA["KÍCH HOẠT PHƯƠNG ÁN A:<br/>Dừng phiên ngay lập tức, Khóa cứng chuyển động tủ"]
        A_CALL_LD07[["Chuyển tiếp Subprocess LD-07:<br/>Xử lý Sai lệch và Quản đốc Xác minh"]]
        A_CHECK_REMAINING{"Còn khay tiếp theo<br/>trong danh sách?"}
        A_PARK_COMMAND["Gửi lệnh Modbus TCP yêu cầu PLC đưa tủ về vị trí đỗ an toàn"]
        A_COMPLETE_SESSION["Tổng hợp giao dịch hoàn trả, xuất log kiểm toán và logout sau 5s"]
    end

    subgraph LANE_DB ["3. Cơ sở Dữ liệu (SQLite - MOD-DATA)"]
        DB_QUERY_DEBT[("Truy vấn TRANSACTIONS & ITEMS<br/>Lấy danh mục vật tư công nhân đang mượn")]
        DB_QUERY_MAP[("Tra cứu default_tray_id và bounding_box_json của hộc lưu trữ")]
        DB_COMMIT_RETURN[("Atomic Transaction Commit:<br/>current_stock = current_stock + Q_return<br/>Giảm công nợ công nhân (hoàn tất một phần hoặc toàn bộ)<br/>Ghi TRANSACTIONS (loại RETURN): status = COMPLETED")]
        DB_LOG_PENDING[("Ghi TRANSACTIONS: status = PENDING_VERIFICATION<br/>Lưu liên kết IMG_PRE, IMG_POST_1, IMG_POST_2<br/>Bảo toàn công nợ chưa trừ")]
    end

    %% Các liên kết luồng nghiệp vụ TRẢ
    W_START --> A_INIT_RETURN
    A_INIT_RETURN --> DB_QUERY_DEBT
    DB_QUERY_DEBT --> A_CHECK_HAS_DEBT

    A_CHECK_HAS_DEBT -- "Không có nợ (Debt = 0)" --> A_NOTIFY_NO_DEBT
    A_NOTIFY_NO_DEBT --> W_END

    A_CHECK_HAS_DEBT -- "Có vật tư nợ" --> W_SELECT_ITEMS
    W_SELECT_ITEMS --> W_CONFIRM_RETURN
    W_CONFIRM_RETURN --> A_VALIDATE_QTY

    A_VALIDATE_QTY -- "Sai số lượng (Vượt nợ / <= 0)" --> A_WARN_QTY
    A_WARN_QTY --> W_SELECT_ITEMS

    A_VALIDATE_QTY -- "Hợp lệ" --> DB_QUERY_MAP
    DB_QUERY_MAP --> A_MAP_TRAYS
    A_MAP_TRAYS --> A_FETCH_TRAY
    A_FETCH_TRAY --> A_SHOW_GUIDE
    A_SHOW_GUIDE --> W_PREPARE
    W_PREPARE --> A_CALL_LD04

    A_CALL_LD04 -.->|"Cửa mở 100% an toàn"| W_PLACE
    W_PLACE --> W_DONE
    W_DONE -.->|"Chốt thao tác đặt đồ"| A_EVAL_RETURN

    A_EVAL_RETURN -- "KHỚP (MATCH - Tăng đúng số lượng tại hộc)" --> DB_COMMIT_RETURN
    DB_COMMIT_RETURN --> A_CHECK_REMAINING

    A_EVAL_RETURN -- "SAI LỆCH (MISMATCH - Đặt sai hộc / Thiếu thừa)" --> A_CHECK_ATTEMPT
    A_CHECK_ATTEMPT -- "Đúng: Lần 1 (attempt == 1)" --> A_WARN_MISMATCH
    A_WARN_MISMATCH -.->|"Mở lại cửa buồng khay"| W_RETRY_ACTION
    W_RETRY_ACTION --> W_DONE_RETRY
    W_DONE_RETRY -.->|"Chốt lượt sửa sai"| A_CALL_RETRY
    A_CALL_RETRY --> A_EVAL_RETURN

    A_CHECK_ATTEMPT -- "Sai: Lần 2 (Vẫn sai sau lượt sửa)" --> A_TRIGGER_OPTA
    A_TRIGGER_OPTA --> DB_LOG_PENDING
    DB_LOG_PENDING --> A_CALL_LD07
    A_CALL_LD07 --> W_END

    A_EVAL_RETURN -- "KHÔNG XÁC ĐỊNH (Lỗi quang học)" --> A_TRIGGER_OPTA

    A_CHECK_REMAINING -- "Còn khay chưa trả" --> A_FETCH_TRAY
    A_CHECK_REMAINING -- "Đã hoàn tất mọi khay trả" --> A_PARK_COMMAND
    A_PARK_COMMAND --> A_COMPLETE_SESSION
    A_COMPLETE_SESSION --> W_SUMMARY
    W_SUMMARY --> W_END
```

### 4.3. Bảng Đặc tả Các Nút Quyết định trong Quy trình TRẢ

| Mã Nút | Tên Nút Quyết định | Biểu thức Logic / Ràng buộc Kỹ thuật | Nhánh Rẽ | Ý nghĩa & Hành động Tương ứng |
|:---:|---|---|:---:|---|
| **`DEC-R01`** | Kiểm tra Công nợ Khả dụng | $\sum Q_{\text{borrowed}} > 0$ của `user_id` hiện tại | **Có nợ**<br>**Không nợ** | Hiển thị danh sách vật tư nợ để chọn món trả.<br>Thông báo người dùng không có vật tư nợ, kết thúc luồng trả. |
| **`DEC-R02`** | Kiểm tra Hợp lệ Số lượng Hoàn trả | $\forall k: 1 \le Q_{k,\text{return}} \le Q_{k,\text{debt}}$ | **Hợp lệ**<br>**Không hợp lệ** | Chấp nhận đơn trả (cho phép trả một phần hoặc toàn bộ).<br>Cảnh báo nhập sai (trả số âm hoặc trả vượt quá số lượng nợ). |
| **`DEC-R03`** | Đánh giá Tăng trưởng Vi sai (Poka-Yoke) | Kiểm tra $\Delta N = N_{\text{post}} - N_{\text{pre}} = +Q_{\text{return}}$ tại đúng ROI hộc khay | **`MATCH`**<br>**`MISMATCH`**<br>**`UNDET`** | Khớp 100%: Tăng tồn kho, giảm nợ, ghi giao dịch thành công.<br>Sai lệch: Thiếu, thừa, hoặc đặt nhầm sang hộc khác $\rightarrow$ Chuyển `DEC-R04`.<br>Lỗi ảnh: Thử lại hoặc chuyển Phương án A. |
| **`DEC-R04`** | Kiểm tra Lượt Sửa sai khi Trả | Biến đếm số lần thao tác: $attempt$ | **$attempt = 1$**<br>**$attempt = 2$** | Mở cửa lại cho công nhân sắp xếp lại vật tư đúng hộc.<br>**Kích hoạt Phương án A:** Dừng phiên, khóa tủ, giữ cửa đóng, lưu `PENDING_VERIFICATION`, bàn giao `LD-07`. |
| **`DEC-R05`** | Kiểm tra Danh sách Khay Trả | Số lượng khay trả còn lại: $|List_{\text{return\_trays}}| > 0$ | **Còn khay**<br>**Hết khay** | Lấy khay tiếp theo, hiển thị hướng dẫn hộc và gọi `LD-04`.<br>Đưa tủ về vị trí đỗ, hiển thị tóm tắt công nợ còn lại và kết thúc. |

### 4.4. Sơ đồ Tuần tự Phối hợp & Xác thực Đo đạc Chu trình TRẢ (UML Sequence Diagram cho UC-004 / WF-RETURN-001)

```mermaid
sequenceDiagram
    autonumber
    actor W as Công nhân [ACT-001]
    participant UI as Kiosk Web App [MOD-APP]
    participant DB as SQLite DB [MOD-DATA]
    participant VIS as Thị giác AI & Đo đạc [MOD-VISION]
    participant MB as Modbus Client [MOD-COMM]
    participant PLC as PLC Panasonic [ACT-004]
    participant MECH as Động cơ & Cảm biến [ACT-004]

    Note over W,MECH: GIAI ĐOẠN 1: TRUY VẤN CÔNG NỢ & ĐỊNH VỊ KHAY GỐC
    W->>UI: Chạm chức năng [TRẢ VẬT TƯ]
    UI->>DB: SELECT * FROM borrow_records WHERE worker_id = :uid AND status = 'BORROWED'
    DB-->>UI: Trả danh mục công cụ đang nợ (kèm số lượng nợ)
    UI->>W: Hiển thị bảng danh mục công nợ
    W->>UI: Chọn vật tư & nhập số lượng muốn trả (1 <= Q_return <= Q_debt)
    UI->>DB: Tra cứu default_tray_id và compartment_id gốc
    DB-->>UI: Trả Tray_ID và ROI hộc đích j
    UI->>MB: Ghi REG_TARGET_TRAY_ID, REG_COMMAND_NONCE, DO_CMD_MOVE_TRAY=1
    MB->>PLC: Gửi lệnh xoay khay qua Modbus TCP
    PLC->>MECH: Thẩm định cửa đóng kín, nhả phanh, phát xung Servo
    MECH-->>PLC: Báo đến đích (DI_SERVO_INP == 1 + DI_TRAY_ALIGNED == 1)
    PLC->>MECH: Đóng phanh từ BRK-ON giữ cứng khay
    PLC-->>MB: Báo khay đã sẵn sàng (DI_MOTION_ACTIVE = 0)

    Note over W,MECH: GIAI ĐOẠN 2: CHỤP ẢNH PRE & MỞ CỬA HƯỚNG DẪN HỘC
    UI->>MECH: Bật LED bar tán xạ buồng khay (ổn định 200ms)
    UI->>VIS: POST /api/vision/inspect (capture_type: PRE_OPERATION)
    VIS->>MECH: Camera 2 chụp snapshot lòng khay IMG_PRE
    VIS->>VIS: Xác thực hộc đích j đang EMPTY (Sẵn sàng nhận dao)
    VIS-->>UI: Snapshot IMG_PRE hợp lệ
    UI->>MB: Ghi Coil: DO_CMD_OPEN_DOOR = 1
    MB->>PLC: Lệnh mở cửa vít me
    PLC->>MECH: Cắt hoàn toàn xung Servo (Hardware Motion Lock)
    PLC->>MECH: Stepper quay mở cửa đến khi chạm DI_DOOR_FULLY_OPENED == 1
    PLC-->>UI: Báo cửa mở 100% an toàn

    Note over W,MECH: GIAI ĐOẠN 3: ĐẶT VẬT TƯ & ĐÓNG CỬA AN TOÀN
    UI->>W: Highlight hộc đích j trên màn hình, hiển thị ảnh mẫu & thông số dao
    W->>MECH: Đặt dao cụ vào hộc định hình j
    W->>UI: Chạm nút "HOÀN TẤT" (Giới hạn 60s có còi bip, cấm tự đóng)
    UI->>MB: Ghi Coil: DO_CMD_CLOSE_DOOR = 1
    MB->>PLC: Lệnh đóng cửa vít me
    PLC->>MECH: Quét mành quang DI_LIGHT_CURTAIN_OK -> Kéo đóng cửa kín 100%
    MECH-->>PLC: DI_DOOR_FULLY_CLOSED == 1
    PLC-->>UI: Báo cửa đã đóng hoàn toàn

    Note over W,MECH: GIAI ĐOẠN 4: XÁC THỰC HÌNH HỌC 4 BƯỚC CHỐNG GIAN LẬN
    UI->>MECH: Bật LED bar buồng khay
    UI->>VIS: POST /api/vision/inspect (capture_type: POST_OPERATION, verify_geometric: true)
    VIS->>MECH: Camera 2 chụp snapshot sau thao tác IMG_POST
    VIS->>VIS: Bước 1: Trừ nền ROI hộc j (EMPTY -> PRESENT, S_diff >= 15%)
    VIS->>VIS: Bước 2: Đo kích thước hình học L = length * s_scale, D = width * s_scale
    VIS->>VIS: Bước 3: Đối chiếu BOM (|L - L_BOM| <= 0.5mm, |D - D_BOM| <= 0.3mm)
    VIS->>VIS: Bước 4: Kiểm tra chống xáo trộn đa hộc (Delta N_k == 0)

    alt Kết quả = KHỚP (MATCH, Đúng hộc + Đúng kích thước + Đủ số lượng)
        VIS-->>UI: Status: COMPLETED, classification: MATCH, confidence >= 0.90
        UI->>DB: BEGIN TRANSACTION
        UI->>DB: UPDATE items SET current_stock = current_stock + Q_return
        UI->>DB: UPDATE borrow_records SET status = 'RETURNED' (hoặc giảm số lượng nợ)
        UI->>DB: INSERT INTO transactions (type: 'RETURN', status: 'COMPLETED')
        UI->>DB: COMMIT TRANSACTION
        UI->>W: Báo trả thành công, hiển thị công nợ còn lại (nếu có), logout sau 5s
    else Kết quả = SAI LỆCH (MISMATCH) - Lượt 1 (attempt == 1)
        VIS-->>UI: Status: COMPLETED, classification: MISMATCH (Sai hộc / Kích thước không khớp BOM)
        UI->>W: Cảnh báo sai lệch, phát còi bip, mở lại cửa cho sửa sai
        UI->>MB: Ghi Coil: DO_CMD_OPEN_DOOR = 1
        W->>MECH: Điều chỉnh lại dao cụ đúng hộc
        W->>UI: Chạm "HOÀN TẤT LẠI" (Gán attempt = 2)
    else Vẫn SAI LỆCH sau lượt sửa (attempt == 2 - KÍCH HOẠT PHƯƠNG ÁN A)
        VIS-->>UI: Status: COMPLETED, classification: MISMATCH
        UI->>MB: Ghi Coil: DO_CMD_LOCK_CAROUSEL = 1
        MB->>PLC: Khóa cứng tủ, cấm quay khay, giữ cửa đóng
        UI->>DB: INSERT INTO transactions (type: 'RETURN', status: 'PENDING_VERIFICATION', img_pre: '...', img_post: '...')
        UI->>W: DỪNG PHIÊN NGAY LẬP TỨC. Giữ nguyên công nợ chưa trừ. Bàn giao UC-007 cho Quản đốc. Logout.
    end
```

---

## 5. Chu trình Truy xuất Khay Dùng Chung (`LD-04` / `WF-TRAY-CYCLE`)

Mọi giao dịch MƯỢN (`LD-02`) hay TRẢ (`LD-03`) đều dùng chung một chu trình vật lý khay khép kín gồm 8 bước tuần tự nghiêm ngặt:

1. **Nhận lệnh & Thẩm định an toàn:** Pi gửi lệnh `GOTO_TRAY(TrayID, Nonce)`. PLC thẩm định: Tiếp điểm hành trình cửa = ĐÓNG, Mạch E-STOP = BÌNH THƯỜNG, Servo = READY. Nếu không thỏa, từ chối lệnh ngay lập tức.
2. **Kích hoạt chuyển động an toàn:** PLC duy trì `Servo-ON`, cấp lệnh nhả phanh `BRK-OFF` trễ 100ms, phát xung điều khiển Servo chạy theo biên dạng gia tốc hình chữ S (S-curve).
3. **Dừng và Khóa cứng vị trí:** Khi chạm cữ định vị khay và tín hiệu `INP` tác động, PLC lập tức kích hoạt đóng phanh tĩnh `BRK`, sau đó gửi cờ `TRAY_READY` lên Pi.
4. **Chụp ảnh hiện trạng ban đầu (`IMG_PRE`):** Pi bật đèn LED thanh trong 200ms để ổn định quang học, Camera 2 chụp ảnh lòng khay, lưu file với tên theo cấu trúc: `session_{id}_tray_{id}_pre.jpg`.
5. **Mở cửa buồng thao tác:** Pi gửi lệnh `OPEN_DOOR`. PLC điều khiển động cơ bước kéo vít me cho đến khi công tắc hành trình mở chạm cữ. Trong suốt thời gian cửa mở, **PLC ngắt hoàn toàn mạch phát xung của Servo A5 (Hardware Motion Lock)**.
6. **Thao tác công nhân & Xác nhận hoàn tất:** Công nhân lấy/đặt dụng cụ. Quá trình chỉ kết thúc khi công nhân chủ động chạm `HOÀN TẤT` trên màn hình. Nếu hết 60s, còi tủ bip 3 tiếng nhắc nhở nhưng cửa không tự đóng.
7. **Đóng cửa & Giám sát an toàn kẹp:** Pi gửi lệnh `CLOSE_DOOR`. PLC quét liên tục mành quang an toàn. Nếu chùm tia bị ngắt, cửa lập tức dừng và lùi lại 50mm. Cửa đóng êm cho đến khi chạm công tắc hành trình đóng hết.
8. **Chụp ảnh đối soát (`IMG_POST`) & Bàn giao:** Pi kích hoạt Camera 2 chụp ảnh thứ hai, lưu tên `session_{id}_tray_{id}_post.jpg`. Module thị giác đối soát ảnh Pre và Post để đưa ra quyết định cập nhật CSDL.

---

## 6. So sánh Kỹ thuật Đối chiếu giữa Quy trình MƯỢN và TRẢ

| Tiêu chí So sánh | Quy trình MƯỢN (`LD-02`) | Quy trình TRẢ (`LD-03`) | Ý nghĩa Ràng buộc Kỹ thuật & An toàn |
|---|---|---|---|
| **Điều kiện tiên quyết CSDL** | Kiểm tra Tồn kho khả dụng: $\forall i: Q_{i,\text{req}} \le Q_{i,\text{avail}}$ | Kiểm tra Sổ Công nợ: $\sum Q_{\text{borrowed}} > 0$ và $1 \le Q_{\text{return}} \le Q_{\text{debt}}$ | Ngăn chặn xuất âm kho trong `LD-02`; ngăn chặn gian lận hoặc trả nhầm đồ lạ trong `LD-03`. |
| **Quy tắc Gom cụm Khay** | Nhóm các vật tư có cùng khay lưu trữ chứa hàng khả dụng. | Tra cứu `default_tray_id` và `compartment_id` gốc của vật tư trong CSDL. | Đảm bảo dụng cụ trả về đúng vị trí định danh ban đầu để phục vụ các phiên sau. |
| **Hướng dẫn Tiền thao tác** | Hiển thị ảnh vật tư, hộc cần rút và số lượng cần lấy. | Hiển thị sơ đồ hộc đích, mã hộc và số lượng cần đặt vào. | Công nhân chuẩn bị sẵn đồ trên tay trước khi cửa mở, rút ngắn thời gian mở buồng khay. |
| **Toán học Kiểm đếm AI** | Vi sai giảm: $\Delta N_j = -Q_{j,\text{req}}$ tại hộc chỉ định. | Vi sai tăng: $\Delta N_j = +Q_{j,\text{return}}$ tại hộc chỉ định. | Đo đạc biến thiên hình học thực tế, không phỏng đoán bằng mô hình AI không chắc chắn. |
| **Atomic Transaction CSDL** | Giảm tồn kho, ghi nhận vật tư vào danh sách nợ của công nhân. | Tăng tồn kho, trừ dần công nợ (hỗ trợ tất toán một phần hoặc toàn bộ). | Đảm bảo tính toàn vẹn dữ liệu ACID theo tiêu chuẩn `BR-009`. |
| **Cơ chế Kích hoạt Phương án A** | Sai lệch sau 1 lượt sửa $\rightarrow$ Dừng phiên, khóa tủ, chuyển `LD-07`. | Sai lệch sau 1 lượt sửa $\rightarrow$ Dừng phiên, khóa tủ, chuyển `LD-07`. | Giữ nguyên hiện trường vật lý cho Quản đốc, không tự ý chuyển khay hay về Home. |

---

## 7. Bảng Xử lý Ngoại lệ & Gián đoạn Quy trình (`Exception Handling Matrix`)

| Mã Ngoại lệ | Tình huống Phát sinh | Nguồn Phát hiện | Hành vi Can thiệp của Hệ thống | Trạng thái Dữ liệu CSDL | Cơ chế Khôi phục |
|:---:|---|---|---|---|---|
| **`EXC-001`** | Không đủ số lượng mượn | `MOD-APP` tra cứu CSDL | Hiển thị thông báo số lượng thiếu; cho phép giảm số lượng hoặc hủy chọn. | Không phát sinh giao dịch | Công nhân điều chỉnh lựa chọn trên màn hình |
| **`EXC-002`** | Quá 60s chưa nhấn HOÀN TẤT | Timer phần mềm `MOD-APP` | Báo còi bip nhắc nhở, nhấp nháy màn hình; **TUYỆT ĐỐI KHÔNG TỰ ĐÓNG CỬA**. | Giữ nguyên trạng thái phiên | Chờ công nhân thao tác xong và nhấn nút |
| **`EXC-003`** | Tay người vướng chùm tia mành quang | Mành quang an toàn $\rightarrow$ PLC | Động cơ bước lập tức dừng và đảo chiều mở cửa lại 50mm, còi báo kẹp. | Giữ nguyên trạng thái phiên | Người rút tay khỏi vùng nguy hiểm và bấm đóng lại |
| **`EXC-004`** | Sai lệch kiểm đếm Lần 1 | Phân hệ Thị giác `MOD-VISION` | Phát còi bip, cảnh báo sai lệch hộc/số lượng; PLC mở lại cửa cho sửa sai. | Ghi nhận `attempt = 1` | Công nhân chỉnh lại vật tư, bấm HOÀN TẤT LẠI |
| **`EXC-005`** | Vẫn sai lệch sau lượt sửa (Lần 2) | Phân hệ Thị giác `MOD-VISION` | **Phương án A:** Dừng phiên, giữ cửa đóng, khóa di chuyển, còi báo, logout. | Ghi `TRANSACTIONS`: `PENDING_VERIFICATION` | Chuyển giao `LD-07` cho Quản đốc xác minh |
| **`EXC-006`** | Ảnh mờ / chói sáng (`UNDET`) | Phân hệ Thị giác `MOD-VISION` | Bật đèn LED tán xạ, chụp lại tối đa 2 lần. Nếu vẫn hỏng $\rightarrow$ áp dụng Phương án A. | Ghi log sự cố quang học | Kỹ sư kiểm tra camera / Quản đốc đối soát thủ công |
| **`EXC-007`** | Nút Dừng khẩn cấp E-STOP bị ấn | Tiếp điểm cứng NC $\rightarrow$ PLC | Cắt trực tiếp nguồn động lực servo & cửa, phanh từ khóa cứng rotor, đèn đỏ. | Snapshot khẩn cấp phiên hiện tại | Khắc phục cơ khí, nhả E-STOP, chạy chu trình Home |

---

## 8. Ma trận Tham chiếu & Truy vết Liên quan (DCA Traceability Matrix)

| Lưu đồ Quy trình | Ca Sử dụng Tương ứng | Mã Yêu cầu Kỹ thuật Đáp ứng | Bảng Quyết định & Quy tắc | Ca Kiểm chứng Chấp nhận |
|:---:|---|---|---|---|
| **`LD-00`** | `[UC-001]`, `[UC-002]` | `[REQ-FR-001]`, `[REQ-FR-002]` | `BR-001`, `BR-010` | `[TC-AUTH-001]`, `[TC-SAF-002]` |
| **`LD-02`** (Mượn) | `[UC-003]`, `[UC-007]` | `[REQ-FR-003]`, `[REQ-FR-007]`, `[REQ-FR-008]` | `BR-006`, `BR-007`, `DMN-001` | `[TC-MOV-001]`, `[TC-VIS-001]`, `[TC-EXC-001]` |
| **`LD-03`** (Trả) | `[UC-004]`, `[UC-007]` | `[REQ-FR-003]`, `[REQ-FR-007]`, `[REQ-FR-008]` | `BR-006`, `BR-007`, `BR-009`, `DMN-001` | `[TC-MOV-001]`, `[TC-VIS-001]`, `[TC-EXC-001]` |
| **`LD-04`** (Khay) | `[UC-003]`, `[UC-004]` | `[REQ-FR-004]`, `[REQ-FR-005]`, `[REQ-FR-006]` | `BR-002`, `BR-003`, `BR-004`, `BR-005` | `[TC-MOV-001]`, `[TC-SAF-001]` |
| **`LD-07`** (Sai lệch)| `[UC-007]` | `[REQ-FR-008]`, `[REQ-NFR-002]` | `BR-007`, `BR-009` | `[TC-EXC-001]` |
