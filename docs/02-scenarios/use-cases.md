# Danh mục Ca sử dụng Chi tiết (Use Cases)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `02-scenarios` |
| **Phạm vi áp dụng** | Toàn bộ quy trình nghiệp vụ và điều khiển của Tủ Vertical Carousel |
| **Mã định danh liên quan** | `UC-001` đến `UC-008` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Sơ đồ Tổng quan Ca sử dụng (UML Use Case Diagram)

```mermaid
flowchart TD
    WORKER(("Công nhân cơ khí<br/>[ACT-001]"))
    SUPERVISOR(("Quản đốc phân xưởng<br/>[ACT-002]"))
    MAINT_ENG(("Kỹ sư cơ điện<br/>[ACT-003]"))
    PLC_ACT(("Phân hệ Ngoại vi Cơ điện tử<br/>[ACT-004]"))
    VIS_ACT(("Phân hệ Thị giác Quang học<br/>[ACT-005]"))

    subgraph SYSTEM_BOUNDARY["Ranh giới Hệ thống Tủ Vertical Carousel"]
        UC001["UC-001: Khởi động & Kiểm tra Ready/Home"]
        UC002["UC-002: Xác thực khuôn mặt & Phân quyền"]
        UC003["UC-003: Mượn vật tư"]
        UC004["UC-004: Trả vật tư"]
        UC005["UC-005: Đăng ký người dùng mới"]
        UC006["UC-006: Thu hồi quyền người dùng"]
        UC007["UC-007: Xử lý sai lệch theo Phương án A"]
        UC008["UC-008: Dừng khẩn cấp & Khôi phục sự cố"]
    end

    %% Tác nhân con người kích hoạt use-case chính
    MAINT_ENG --> UC001
    MAINT_ENG --> UC008
    WORKER --> UC002
    WORKER --> UC003
    WORKER --> UC004
    SUPERVISOR --> UC002
    SUPERVISOR --> UC005
    SUPERVISOR --> UC006
    SUPERVISOR --> UC007

    %% Hỗ trợ phối hợp từ các tác nhân phần cứng ngoại vi
    UC001 --- PLC_ACT
    UC002 --- VIS_ACT
    UC003 --- PLC_ACT
    UC003 --- VIS_ACT
    UC004 --- PLC_ACT
    UC004 --- VIS_ACT
    UC008 --- PLC_ACT

    %% Quan hệ mở rộng (extend) - chuẩn UML 2.5.1: chỉ kích hoạt khi có điều kiện ngoại lệ
    UC007 -.->|"«extend» [Kiểm đếm vi sai = MISMATCH]"| UC003
    UC007 -.->|"«extend» [Kiểm đếm vi sai = MISMATCH]"| UC004
    UC008 -.->|"«extend» [Nút E-STOP bị ấn]"| UC003
    UC008 -.->|"«extend» [Nút E-STOP bị ấn]"| UC004
```

---

## 2. Đặc tả Chi tiết từng Ca sử dụng

### `UC-001` · Khởi động hệ thống & Kiểm tra trạng thái sẵn sàng (System Ready & Homing)
* **Tác nhân:** Kỹ sư cơ điện (`ACT-003`) hoặc Công nhân vận hành (`ACT-001`).
* **Tiền điều kiện:** Nguồn điện 220VAC/380VAC và 24VDC đã được cấp; nút E-STOP ở trạng thái nhả; tủ điện đóng kín.
* **Kích hoạt:** Người vận hành nhấn nút vật lý `START` màu xanh trên bảng điều khiển.
* **Luồng chính (Happy Path):**
  1. PLC kích hoạt chu trình tự kiểm tra khởi động (Power-On Self-Test - POST): kiểm tra mạch dừng khẩn cấp E-STOP, trạng thái sẵn sàng của driver Servo A5, cảm biến hành trình cửa vít me.
  2. Raspberry Pi khởi động xong ứng dụng Kiosk Web UI, thiết lập kết nối truyền thông Modbus TCP với PLC.
  3. PLC kiểm tra cờ vị trí Home: Nếu cờ Home hợp lệ và cảm biến Home đang tích cực, PLC chuyển cờ trạng thái `SYSTEM_READY = 1`.
  4. Raspberry Pi nhận cờ `SYSTEM_READY`, hiển thị màn hình chờ xác thực: *"Hệ thống sẵn sàng - Vui lòng nhấn Bắt đầu để xác thực"*.
* **Nhánh rẽ & Ngoại lệ:**
  - *1a. Phát hiện lỗi phần cứng (Servo Alarm, hở mạch E-STOP, cửa chưa đóng hoàn toàn):* PLC từ chối bật `SYSTEM_READY`, phát còi cảnh báo ngắt quãng, gửi mã lỗi lên Pi để hiển thị nguyên nhân chi tiết.
  - *3a. Chưa xác lập vị trí Home (sau khi mất nguồn hoặc tắt máy):* PLC kiểm tra cửa đã đóng hết, kích hoạt chu trình tìm Home ở tốc độ JOG chậm theo chiều an toàn cho đến khi chạm cảm biến Home và bắt xung Z-phase của encoder; sau đó xác lập toạ độ gốc và chuyển sang `SYSTEM_READY`. Nếu quá timeout 30s mà không thấy Home, dừng khẩn cấp và báo lỗi `ERR_HOMING_TIMEOUT`.

---

### `UC-002` · Xác thực khuôn mặt & Khởi tạo phiên làm việc (Face Authentication & Session)
* **Tác nhân:** Công nhân (`ACT-001`) hoặc Quản đốc (`ACT-002`).
* **Tiền điều kiện:** Hệ thống ở trạng thái `SYSTEM_READY`, buồng thao tác đóng.
* **Kích hoạt:** Người dùng chạm nút *"Bắt đầu xác thực"* trên màn hình Kiosk.
* **Luồng chính (Happy Path):**
  1. Raspberry Pi bật Camera 1 (CAM-01), thu nhận luồng hình ảnh khuôn mặt người đứng trước tủ.
  2. Phân hệ AI nhận diện khuôn mặt trích xuất vector đặc trưng, đối chiếu với cơ sở dữ liệu khuôn mặt đã đăng ký.
  3. Hệ thống xác thực danh tính thành công (độ tương đồng $> 0.85$), xác định vai trò của người dùng:
     - Nếu là **Công nhân (`WORKER`)**: Khởi tạo phiên làm việc, chuyển đến màn hình lựa chọn nghiệp vụ: [MƯỢN VẬT TƯ] hoặc [TRẢ VẬT TƯ].
     - Nếu là **Quản đốc (`SUPERVISOR`)**: Khởi tạo phiên làm việc quản trị, hiển thị menu 3 chức năng: [MƯỢN/TRẢ], [QUẢN TRỊ NGƯỜI DÙNG], [XÁC MINH SAI LỆCH].
* **Nhánh rẽ & Ngoại lệ:**
  - *1a. Không phát hiện khuôn mặt trong vòng 3.0 giây:* Pi tắt Camera 1, hiển thị thông báo *"Không phát hiện khuôn mặt người dùng"* và quay về màn hình chờ.
  - *2a. Khuôn mặt không khớp dữ liệu hoặc tài khoản bị vô hiệu hóa:* Hiển thị *"Xác thực không thành công - Vui lòng thử lại hoặc liên hệ Quản đốc"*; ghi nhận 1 lượt xác thực thất bại. Nếu thất bại liên tiếp 3 lần, khóa tạm thời xác thực trong 60 giây và chụp ảnh lưu nhật ký an ninh.

---

### `UC-003` · Mượn vật tư (Borrow Tools Workflow)
* **Tác nhân:** 
  - Tác nhân chính (Primary Actor): Công nhân cơ khí (`ACT-001`).
  - Tác nhân hỗ trợ (Secondary Actors): Phân hệ Ngoại vi Cơ điện tử PLC/Servo (`ACT-004`), Phân hệ Thị giác Quang học (`ACT-005`).
* **Tiền điều kiện:** Phiên làm việc hợp lệ; hệ thống ở trạng thái `SYSTEM_READY = 1`; cửa đóng 100%; người dùng chọn chức năng [MƯỢN VẬT TƯ].
* **Mục tiêu ca sử dụng:** Cung cấp chính xác vật tư cơ khí yêu cầu, điều khiển khay di chuyển an toàn, thu nhận ảnh hiện trạng trước/sau, kiểm đếm Poka-Yoke vi sai, tự động cập nhật tồn kho và công nợ.

#### 1. Sơ đồ Phân rã Ca sử dụng Chi tiết (UML Use Case Diagram cho UC-003)

```mermaid
flowchart TD
    subgraph ACTORS ["Tác nhân liên quan"]
        A_WORKER(("Công nhân cơ khí<br/>[ACT-001]"))
        A_PLC(("Phân hệ PLC / Cơ điện<br/>[ACT-004]"))
        A_VIS(("Phân hệ Thị giác AI<br/>[ACT-005]"))
    end

    subgraph UC003_DECOMP ["Phân rã Ca sử dụng UC-003: Mượn vật tư"]
        UC003_CORE(["UC-003: Mượn vật tư"])
        SUB_31["SUB-UC-3.1: Thẩm định giỏ & Tối ưu hành trình khay"]
        SUB_32["SUB-UC-3.2: Điều khiển quay Servo & Phanh giữ tải BRK"]
        SUB_33["SUB-UC-3.3: Điều khiển LED & Chụp ảnh vi sai buồng khay"]
        SUB_34["SUB-UC-3.4: Đóng/Mở cửa vít me & Giám sát mành quang"]
        SUB_35["SUB-UC-3.5: Đối soát vi sai hộc lòng khay (Poka-Yoke)"]
        SUB_36["SUB-UC-3.6: Atomic Commit CSDL & Ghi nhận công nợ"]

        UC_EXT_007["UC-007: Xử lý sai lệch theo Phương án A"]
        UC_EXT_008["UC-008: Dừng khẩn cấp E-STOP"]
    end

    A_WORKER --> UC003_CORE
    UC003_CORE --- A_PLC
    UC003_CORE --- A_VIS

    UC003_CORE -.->|"«include»"| SUB_31
    UC003_CORE -.->|"«include»"| SUB_32
    UC003_CORE -.->|"«include»"| SUB_33
    UC003_CORE -.->|"«include»"| SUB_34
    UC003_CORE -.->|"«include»"| SUB_35
    UC003_CORE -.->|"«include»"| SUB_36

    UC_EXT_007 -.->|"«extend» [attempt == 2 & result == MISMATCH]"| UC003_CORE
    UC_EXT_008 -.->|"«extend» [Nút E-STOP ngắt nguồn động lực]"| UC003_CORE
```

#### 2. Sơ đồ Hoạt động Chi tiết Chu trình Mượn (UML Activity Flowchart cho UC-003)

```mermaid
flowchart TD
    START(["Bắt đầu UC-003: Đã xác thực Công nhân"]) --> SELECT["Công nhân chọn vật tư & số lượng mượn trên Kiosk UI"]
    SELECT --> CHK_STOCK{"Tồn kho khả dụng?<br/>(Q_req <= Q_avail)"}

    CHK_STOCK -- "Không đủ" --> WARN_OUT["Cảnh báo thiếu hàng<br/>Cho phép chỉnh sửa số lượng"]
    WARN_OUT --> SELECT

    CHK_STOCK -- "Đủ hàng" --> OPT_ROUTE["Gom nhóm khay & Tối ưu lộ trình quay TSP"]
    OPT_ROUTE --> NEXT_TRAY["Lấy khay mục tiêu: REG_TARGET_TRAY_ID<br/>Gán attempt = 1, sinh REG_COMMAND_NONCE"]

    NEXT_TRAY --> INTERLOCK_CHECK{"Khóa liên động an toàn?<br/>DI_DOOR_FULLY_CLOSED == 1<br/>DI_ESTOP_OK == 1<br/>DI_SERVO_READY == 1"}
    
    INTERLOCK_CHECK -- "Không thỏa" --> ABORT_SAFE["Khóa servo, phát còi báo lỗi, dừng lệnh"]
    
    INTERLOCK_CHECK -- "Thỏa an toàn" --> DISPATCH_MOVE["Ghi DO_CMD_MOVE_TRAY = 1<br/>PLC nhả phanh BRK-OFF, quay Servo S-curve"]

    DISPATCH_MOVE --> WAIT_TRAY{"Tín hiệu đến đích?<br/>DI_SERVO_INP == 1<br/>DI_TRAY_ALIGNED == 1"}
    WAIT_TRAY -- "Đang quay" --> WAIT_TRAY
    WAIT_TRAY -- "Đã đến cữ" --> BRAKE_ENGAGE["PLC đóng phanh tĩnh BRK-ON giữ cứng rotor<br/>Báo TRAY_ARRIVED lên Pi"]

    BRAKE_ENGAGE --> LED_PRE["Bật đèn LED buồng khay (ổn định quang học 200ms)"]
    LED_PRE --> CAP_PRE["Camera 2 chụp ảnh IMG_PRE<br/>Lưu file session_{id}_tray_{id}_pre.jpg"]
    
    CAP_PRE --> MOTION_LOCK["Cắt hoàn toàn xung Servo (Hardware Interlock)<br/>Ghi DO_CMD_OPEN_DOOR = 1"]
    MOTION_LOCK --> WAIT_DOOR_OPEN{"DI_DOOR_FULLY_OPENED == 1?"}
    WAIT_DOOR_OPEN -- "Chưa" --> WAIT_DOOR_OPEN
    WAIT_DOOR_OPEN -- "Mở hết" --> SHOW_GUIDE["Kiosk UI highlight vị trí hộc cần lấy<br/>Hiển thị ảnh dao cụ & số lượng cần rút"]

    SHOW_GUIDE --> WORKER_PICK["Công nhân thao tác lấy vật tư trong hộc"]
    WORKER_PICK --> CONFIRM_BTN["Công nhân chạm nút HOÀN TẤT trên màn hình"]

    CONFIRM_BTN --> CURTAIN_CHK{"Mành quang an toàn thông suốt?<br/>DI_LIGHT_CURTAIN_OK == 1"}
    CURTAIN_CHK -- "Vật cản/Tay người" --> DOOR_REVERSE["Dừng động cơ bước ngay lập tức (<=50ms)<br/>Lùi mở lại 50mm, còi báo kẹp"]
    DOOR_REVERSE --> WORKER_PICK

    CURTAIN_CHK -- "An toàn" --> CLOSE_DOOR["Ghi DO_CMD_CLOSE_DOOR = 1<br/>Động cơ bước kéo đóng cửa vít me"]
    CLOSE_DOOR --> WAIT_DOOR_CLOSE{"DI_DOOR_FULLY_CLOSED == 1?"}
    WAIT_DOOR_CLOSE -- "Chưa" --> WAIT_DOOR_CLOSE
    WAIT_DOOR_CLOSE -- "Đóng kín" --> LED_POST["Bật LED buồng khay, ổn định quang học"]

    LED_POST --> CAP_POST["Camera 2 chụp ảnh IMG_POST<br/>Lưu file session_{id}_tray_{id}_post.jpg"]
    CAP_POST --> AI_DIFF["AI phân tích vi sai ROI từng hộc:<br/>Delta N_j = N_post - N_pre"]

    AI_DIFF --> EVAL_RESULT{"Đánh giá kết quả kiểm đếm?"}

    EVAL_RESULT -- "KHỚP (MATCH)<br/>Delta N_j == -Q_req<br/>Các hộc khác không đổi" --> DB_COMMIT["Atomic Commit CSDL:<br/>current_stock -= Q_req<br/>Tạo bản ghi borrow_records<br/>Ghi log TRANSACTIONS: COMPLETED"]

    DB_COMMIT --> HAS_MORE{"Còn khay tiếp theo<br/>trong giỏ mượn?"}
    HAS_MORE -- "Còn khay" --> NEXT_TRAY
    HAS_MORE -- "Hết khay" --> FINISH_SESSION["Hiển thị tóm tắt mượn thành công<br/>Đăng xuất sau 5s, chuyển về màn hình chờ"]

    EVAL_RESULT -- "SAI LỆCH (MISMATCH)<br/>attempt == 1" --> RETRY_1["Tăng attempt = 2<br/>Phát còi bip cảnh báo sai lệch hộc<br/>Mở lại cửa cho công nhân sửa sai"]
    RETRY_1 --> SHOW_GUIDE

    EVAL_RESULT -- "SAI LỆCH (MISMATCH)<br/>attempt == 2 (Vẫn sai sau lượt sửa)" --> OPTION_A["KÍCH HOẠT TRIỆT ĐỂ PHƯƠNG ÁN A:<br/>1. Dừng phiên mượn ngay lập tức<br/>2. Khóa cứng chuyển động tủ, giữ cửa đóng<br/>3. CẤM tự chuyển khay tiếp theo, CẤM về Home<br/>4. Ghi TRANSACTIONS: PENDING_VERIFICATION<br/>5. Lưu toàn bộ ảnh bằng chứng IMG_PRE, POST_1, POST_2<br/>6. Đăng xuất công nhân, chuyển giao UC-007 cho Quản đốc"]
```

#### 3. Bảng Tham chiếu Tín hiệu, Ràng buộc Thời gian thực & Tiêu chí Nghiệm thu của UC-003

| Giai đoạn Thao tác | Tín hiệu Modbus / API Trao đổi | Ràng buộc An toàn & Vật lý | Tiêu chí Hoàn tất (DoD) |
|---|---|---|---|
| **Thẩm định & Khởi động** | `REG_TARGET_TRAY_ID`, `REG_COMMAND_NONCE`, `DO_CMD_MOVE_TRAY` | Kiểm tra đồng thời: `DI_DOOR_FULLY_CLOSED == 1`, `DI_ESTOP_OK == 1`, `DI_SERVO_READY == 1`. | Lệnh gửi kèm mã Nonce độc nhất; cửa hở $> 2\text{ mm}$ lập tức hủy lệnh. |
| **Quay & Giữ tải Khay** | `DI_SERVO_INP`, `DI_TRAY_ALIGNED`, Phanh `BRK` | Gia tốc S-curve; độ trễ đóng phanh tĩnh $\le 100\text{ ms}$; sai số cơ khí $\le \pm 2\text{ mm}$. | Thỏa mãn đồng thời tín hiệu `INP` của Servo A5 và cảm biến tiệm cận khay. |
| **Mở cửa & Hardware Lock** | `DO_CMD_OPEN_DOOR`, `DI_DOOR_FULLY_OPENED` | PLC ngắt hoàn toàn mạch phát xung Servo A5 (Hardware Pulse Cut-off) suốt thời gian mở cửa. | Cửa mở hết chạm công tắc hành trình trong $2.0 \pm 0.5\text{ s}$. |
| **Bảo vệ Chống kẹp Cửa** | `DI_LIGHT_CURTAIN_OK`, `DO_CMD_CLOSE_DOOR` | Mành quang ngắt tia $\rightarrow$ Dừng động cơ bước trong $\le 50\text{ ms}$, lùi mở 50mm, còi báo kẹp. | Không gây kẹp tay người; đóng kín chạm cữ hành trình `DI_DOOR_FULLY_CLOSED == 1`. |
| **Đối soát Thị giác Poka-Yoke** | `POST /api/vision/inspect`, `CTR-003` | Chiếu sáng tán xạ buồng khay $\ge 200\text{ ms}$ trước chụp; thời gian suy luận $\le 2.0\text{ s}$. | Độ tin cậy $\ge 0.90$; vi sai $\Delta N_j = -Q_{\text{req}}$ tại đúng hộc; các hộc khác $\Delta N_k = 0$. |
| **Xử lý Sai lệch (Phương án A)** | `DO_CMD_LOCK_CAROUSEL`, `CTR-004` | Khóa cứng tủ tại chỗ, cấm quay khay tiếp theo, cấm về Home; bảo toàn hiện trường vật lý. | Ghi CSDL trạng thái `PENDING_VERIFICATION`, lưu chuỗi ảnh vi sai, chuyển giao `UC-007`. |

---

### `UC-004` · Trả vật tư (Return Tools Workflow)
* **Tác nhân:** 
  - Tác nhân chính (Primary Actor): Công nhân cơ khí (`ACT-001`).
  - Tác nhân hỗ trợ (Secondary Actors): Phân hệ Ngoại vi Cơ điện tử PLC/Servo (`ACT-004`), Phân hệ Thị giác Quang học & Đo đạc Hình học (`ACT-005`).
* **Tiền điều kiện:** Phiên làm việc hợp lệ; người dùng chọn chức năng [TRẢ VẬT TƯ]; hệ thống có dữ liệu công nợ hợp lệ của công nhân.
* **Mục tiêu ca sử dụng:** Thu hồi chính xác vật tư công nhân đang mượn, xác thực hình học xác định chống gian lận/tráo đổi dụng cụ (Deterministic Geometric Ground Truth Verification), hoàn nhập số lượng tồn kho khả dụng và tất toán công nợ.

#### 1. Sơ đồ Phân rã Ca sử dụng Chi tiết (UML Use Case Diagram cho UC-004)

```mermaid
flowchart TD
    subgraph ACTORS_R ["Tác nhân liên quan"]
        A_WORKER_R(("Công nhân cơ khí<br/>[ACT-001]"))
        A_PLC_R(("Phân hệ PLC / Cơ điện<br/>[ACT-004]"))
        A_VIS_R(("Phân hệ Thị giác Quang học & Đo đạc<br/>[ACT-005]"))
    end

    subgraph UC004_DECOMP ["Phân rã Ca sử dụng UC-004: Trả vật tư"]
        UC004_CORE(["UC-004: Trả vật tư"])
        SUB_41["SUB-UC-4.1: Truy vấn sổ công nợ & Chọn vật tư hoàn trả"]
        SUB_42["SUB-UC-4.2: Ánh xạ khay & ngăn hộc định hình ban đầu"]
        SUB_43["SUB-UC-4.3: Điều khiển quay khay an toàn & Khóa phanh BRK"]
        SUB_44["SUB-UC-4.4: Mở cửa vít me & Hướng dẫn trực quan hộc đích"]
        SUB_45["SUB-UC-4.5: Xác thực hình học xác định chống tráo đổi (Geometric Ground Truth)"]
        SUB_46["SUB-UC-4.6: Hoàn nhập tồn kho CSDL & Tất toán công nợ"]

        UC_EXT_007R["UC-007: Xử lý sai lệch theo Phương án A"]
        UC_EXT_008R["UC-008: Dừng khẩn cấp E-STOP"]
    end

    A_WORKER_R --> UC004_CORE
    UC004_CORE --- A_PLC_R
    UC004_CORE --- A_VIS_R

    UC004_CORE -.->|"«include»"| SUB_41
    UC004_CORE -.->|"«include»"| SUB_42
    UC004_CORE -.->|"«include»"| SUB_43
    UC004_CORE -.->|"«include»"| SUB_44
    UC004_CORE -.->|"«include»"| SUB_45
    UC004_CORE -.->|"«include»"| SUB_46

    UC_EXT_007R -.->|"«extend» [attempt == 2 & (Sai hộc / Sai kích thước / Thiếu thừa)]"| UC004_CORE
    UC_EXT_008R -.->|"«extend» [Nút E-STOP ngắt nguồn động lực]"| UC004_CORE
```

#### 2. Sơ đồ Hoạt động Chi tiết & Xác thực Hình học Xác định (UML Activity Flowchart cho UC-004)

```mermaid
flowchart TD
    START_R(["Bắt đầu UC-004: Đã xác thực Công nhân"]) --> QUERY_DEBT["Pi truy vấn CSDL: Danh sách vật tư công nhân đang mượn<br/>SELECT * FROM borrow_records WHERE status = 'BORROWED'"]
    QUERY_DEBT --> HAS_DEBT{"Công nhân có đang nợ đồ?<br/>Total_Debt > 0"}

    HAS_DEBT -- "Không có nợ" --> NO_DEBT_MSG["Kiosk thông báo: Bạn hiện không có vật tư nào cần trả<br/>Tự động kết thúc sau 3s"]
    NO_DEBT_MSG --> END_R(["Kết thúc phiên"])

    HAS_DEBT -- "Có nợ" --> SELECT_R["Công nhân chọn món & nhập số lượng muốn trả<br/>(Hỗ trợ trả một phần hoặc trả toàn bộ)"]
    SELECT_R --> VAL_QTY{"Kiểm tra số lượng trả?<br/>1 <= Q_return <= Q_debt"}

    VAL_QTY -- "Sai số lượng" --> WARN_QTY["Báo lỗi: Số lượng trả vượt quá số lượng nợ hoặc <= 0"]
    WARN_QTY --> SELECT_R

    VAL_QTY -- "Hợp lệ" --> MAP_POCKET["Tra cứu CSDL: default_tray_id và compartment_id gốc<br/>Gom nhóm khay đích & tối ưu hóa thứ tự xoay"]

    MAP_POCKET --> FETCH_TRAY_R["Lấy khay tiếp theo: REG_TARGET_TRAY_ID<br/>Gán attempt = 1, sinh REG_COMMAND_NONCE"]
    FETCH_TRAY_R --> INTERLOCK_R{"Khóa liên động an toàn?<br/>DI_DOOR_FULLY_CLOSED == 1<br/>DI_ESTOP_OK == 1<br/>DI_SERVO_READY == 1"}

    INTERLOCK_R -- "Không thỏa" --> FAULT_STOP["Khóa tủ, còi báo lỗi an toàn, dừng lệnh"]
    INTERLOCK_R -- "Thỏa an toàn" --> DISPATCH_R["Ghi DO_CMD_MOVE_TRAY = 1<br/>PLC nhả phanh BRK-OFF, phát xung Servo quay"]

    DISPATCH_R --> WAIT_INP_R{"DI_SERVO_INP == 1 & DI_TRAY_ALIGNED == 1?"}
    WAIT_INP_R -- "Chưa" --> WAIT_INP_R
    WAIT_INP_R -- "Đến cữ" --> BRAKE_R["PLC đóng phanh từ BRK-ON khóa rotor<br/>Bật LED thanh buồng khay (ổn định 200ms)"]

    BRAKE_R --> CAP_PRE_R["Camera 2 chụp ảnh IMG_PRE<br/>Xác thực hộc đích dự kiến đang EMPTY"]
    CAP_PRE_R --> DOOR_OPEN_R["Hardware interlock: Cắt xung Servo<br/>Ghi DO_CMD_OPEN_DOOR = 1 -> Chờ DI_DOOR_FULLY_OPENED == 1"]

    DOOR_OPEN_R --> SHOW_GUIDE_R["Kiosk UI highlight chính xác vị trí hộc đích<br/>Hiển thị ảnh và thông số dao cụ cần đặt vào"]
    SHOW_GUIDE_R --> WORKER_PLACE["Công nhân đặt vật tư vào đúng hộc khay"]
    WORKER_PLACE --> PRESS_DONE_R["Công nhân chạm nút HOÀN TẤT trên màn hình<br/>(Timeout 60s còi bip nhắc, CẤM tự đóng)"]

    PRESS_DONE_R --> CURTAIN_R{"Mành quang an toàn thông suốt?<br/>DI_LIGHT_CURTAIN_OK == 1"}
    CURTAIN_R -- "Vướng vật cản/Tay người" --> REVERSE_R["Dừng lập tức (<=50ms), lùi mở 50mm, còi báo"]
    REVERSE_R --> WORKER_PLACE

    CURTAIN_R -- "An toàn" --> CLOSE_DOOR_R["Ghi DO_CMD_CLOSE_DOOR = 1<br/>Đóng cửa vít me -> Chờ DI_DOOR_FULLY_CLOSED == 1"]
    CLOSE_DOOR_R --> LED_POST_R["Bật LED buồng khay ổn định quang học"]
    LED_POST_R --> CAP_POST_R["Camera 2 chụp ảnh IMG_POST"]

    CAP_POST_R --> GEO_STEP1["BƯỚC 1: Trừ nền vi sai ROI hộc đích<br/>Xác nhận chuyển trạng thái: EMPTY -> PRESENT"]
    GEO_STEP1 --> GEO_STEP2["BƯỚC 2: Trích xuất biên dạng hình học (Canny/Contour)<br/>Đo chiều dài L = length * s_scale<br/>Đo đường kính cán D = width * s_scale"]
    GEO_STEP2 --> GEO_STEP3["BƯỚC 3: Đối chiếu Bảng định chuẩn dao cụ (Tool Catalog BOM)<br/>|L - L_nom| <= 0.5mm VÀ |D - D_nom| <= 0.5mm<br/>(Chống tráo đổi dao cùn/gãy hoặc phế liệu)"]
    GEO_STEP3 --> GEO_STEP4["BƯỚC 4: Kiểm tra chống xáo trộn đa hộc<br/>Tất cả hộc khác trong khay Delta N_k == 0"]

    GEO_STEP4 --> VERIFY_EVAL{"Kết quả xác thực hình học xác định?"}

    VERIFY_EVAL -- "KHỚP (MATCH)<br/>Đúng hộc + Đúng kích thước BOM + Đủ số lượng" --> DB_COMMIT_R["Atomic Commit CSDL:<br/>1. Giảm số lượng nợ công nhân<br/>2. Ghi borrow_records: status = 'RETURNED'<br/>3. Tăng tồn kho: current_stock += Q_return<br/>4. Ghi log TRANSACTIONS: COMPLETED"]

    DB_COMMIT_R --> MORE_RETURN{"Còn khay tiếp theo<br/>trong danh sách trả?"}
    MORE_RETURN -- "Còn khay" --> FETCH_TRAY_R
    MORE_RETURN -- "Hết khay" --> SUMMARY_R["Kiosk UI tổng kết giao dịch trả hoàn tất<br/>Hiển thị công nợ còn lại (nếu có)<br/>Logout sau 5s, trở về màn hình chờ"]

    VERIFY_EVAL -- "SAI LỆCH (MISMATCH)<br/>attempt == 1<br/>(Đặt sai hộc / Sai kích thước dao / Thiếu thừa)" --> RETRY_WARN_R["Tăng attempt = 2<br/>Phát còi bip, hiển thị cảnh báo sai lệch hộc/kích thước<br/>Mở lại cửa cho công nhân chỉnh lại vị trí"]
    RETRY_WARN_R --> SHOW_GUIDE_R

    VERIFY_EVAL -- "SAI LỆCH (MISMATCH)<br/>attempt == 2 (Vẫn sai sau lượt sửa)" --> OPT_A_R["KÍCH HOẠT TRIỆT ĐỂ PHƯƠNG ÁN A:<br/>1. Dừng phiên trả ngay lập tức<br/>2. Khóa cứng chuyển động tủ, giữ nguyên cửa đóng<br/>3. CẤM tự xoay khay tiếp theo, CẤM về Home<br/>4. Giữ nguyên công nợ công nhân (chưa tất toán)<br/>5. Ghi TRANSACTIONS: PENDING_VERIFICATION kèm ảnh<br/>6. Đăng xuất công nhân, chuyển giao UC-007 cho Quản đốc"]
```

#### 3. Bảng Tham chiếu Kỹ thuật Chống Gian lận Hình học & Ràng buộc Đo đạc của UC-004

| Hạng mục Kiểm tra Hình học | Phương pháp Toán học / Thuật toán Xác định | Ngưỡng Sai số Dung sai | Tác dụng Ngăn chặn Rủi ro |
|---|---|---|---|
| **1. Biến thiên ROI Hộc đích** | Trừ nền vi sai $\Delta I(x, y) = \|I_{\text{post}} - I_{\text{pre}}\|$ trên mặt nạ nhị phân hộc đích. | Ngưỡng diện tích biến thiên: $S_{\text{diff}} \ge 15\%$ diện tích hộc; trạng thái: `EMPTY` $\rightarrow$ `PRESENT`. | Xác nhận công nhân có đặt vật thể vào hộc, không nhấn `HOÀN TẤT` khống. |
| **2. Đo Chiều dài Vật lý ($L$)** | Trích xuất đường bao biên (Contour) $\rightarrow$ MinAreaRect $\rightarrow$ Chiều dài cạnh lớn nhất: $L = \text{length}_{\text{px}} \times s_{\text{scale}}$. | Dung sai cho phép: $\|L - L_{\text{BOM}}\| \le \pm 0.5\text{ mm}$ (dựa trên bảng định chuẩn dao cụ). | **Chống tráo đổi dao:** Phát hiện ngay trường hợp công nhân trả mũi khoan gãy ngọn hoặc dao tiện bị cụt cán. |
| **3. Đo Đường kính Cán ($D$)** | Chiều rộng cạnh nhỏ nhất của MinAreaRect: $D = \text{width}_{\text{px}} \times s_{\text{scale}}$. | Dung sai cho phép: $\|D - D_{\text{BOM}}\| \le \pm 0.3\text{ mm}$. | **Chống nhầm lẫn kích thước:** Phát hiện trường hợp mượn dao phay D12 nhưng trả lại dao phay D6 hoặc thanh sắt tròn phế liệu. |
| **4. Kiểm tra Toàn vẹn Lân cận** | Tính toán $\Delta I$ trên toàn bộ các hộc còn lại $k \ne \text{target}$ trong khay $T$. | Độ biến thiên tại các hộc khác: $S_{\text{diff}, k} < 3\%$ (nằm trong ngưỡng nhiễu quang học). | **Chống mất cắp chéo:** Ngăn chặn việc nhân lúc mở cửa trả đồ, công nhân tiện tay rút trộm dao ở các hộc bên cạnh. |
| **5. Quang học Chống Lóa Crôm** | Chiếu sáng tán xạ gián tiếp (Diffused Dome/Darkfield LED), góc chiếu $45^\circ$, loại bỏ đốm gương (specular highlight). | Thời gian ổn định phơi sáng cảm biến CMOS: $t_{\text{settle}} \ge 200\text{ ms}$; độ phân giải $\ge 1080\text{p}$. | Đảm bảo biên dạng dao kim loại bóng loáng không bị vỡ đường bao quang học, loại trừ báo động giả. |

---

### `UC-005` · Đăng ký người dùng mới (Register New User)
* **Tác nhân:** Quản đốc phân xưởng (`ACT-002`).
* **Tiền điều kiện:** Quản đốc đã đăng nhập phiên quản trị.
* **Luồng chính:**
  1. Quản đốc chọn [ĐĂNG KÝ NGƯỜI DÙNG MỚI] trên giao diện Kiosk.
  2. Camera 1 kích hoạt, hiển thị khung căn chỉnh khuôn mặt nhân viên mới trên màn hình.
  3. Hệ thống chụp 3-5 frame ảnh đạt chuẩn ánh sáng và góc nghiêng, trích xuất vector embedding khuôn mặt 128D/512D.
  4. Quản đốc nhập Mã nhân viên, Họ tên, Bộ phận và phân quyền (`WORKER` hoặc `SUPERVISOR`).
  5. Quản đốc xác nhận lưu dữ liệu; Pi ghi thông tin vào database và hiển thị đăng ký thành công.

---

### `UC-006` · Thu hồi quyền người dùng (Revoke User Access)
* **Tác nhân:** Quản đốc phân xưởng (`ACT-002`).
* **Tiền điều kiện:** Quản đốc đã đăng nhập phiên quản trị.
* **Luồng chính:**
  1. Quản đốc xem danh sách nhân sự trên giao diện Kiosk, chọn tài khoản cần thu hồi.
  2. Quản đốc chọn [VÔ HIỆU HÓA QUYỀN], nhập lý do và xác nhận.
  3. Hệ thống cập nhật trường `is_active = FALSE` trong bảng người dùng; **tuyệt đối không xóa bản ghi vật lý để bảo toàn lịch sử mượn trả**.
  4. Ghi log sự kiện thu hồi quyền gồm ID Quản đốc, thời điểm và mã nhân viên bị thu hồi.

---

### `UC-007` · Xử lý sai lệch kiểm đếm theo Phương án A (Option A Exception Handling)
* **Tác nhân:** Công nhân (`ACT-001`), Quản đốc (`ACT-002`).
* **Tiền điều kiện:** Kết quả kiểm đếm Camera 2 trả về `SAI LỆCH (MISMATCH)` trong chu trình mượn (`UC-003`) hoặc trả (`UC-004`).
* **Luồng chính:**
  1. Pi hiển thị màn hình cảnh báo sai lệch: hiển thị ảnh chụp hiện trạng, danh sách vật tư nghi ngờ bị lấy thừa/thiếu, phát còi cảnh báo ngắn.
  2. Hệ thống cho phép công nhân thực hiện **01 lượt sửa sai**:
     - Pi gửi lệnh mở lại cửa buồng khay.
     - Công nhân kiểm tra, điều chỉnh lại vật tư trong khay cho đúng số lượng đã đăng ký.
     - Công nhân nhấn nút `HOÀN TẤT LẠI`.
     - Cửa đóng lại hoàn toàn.
     - Camera 2 chụp ảnh sau sửa sai và AI tiến hành đối soát lại lần 2.
  3. *Trường hợp sửa sai thành công:* Kết quả là `KHỚP` $\rightarrow$ Tiếp tục giao dịch bình thường như luồng chính `UC-003`/`UC-004`.
  4. *Trường hợp sau lượt sửa vẫn `SAI LỆCH` (Kích hoạt triệt để Phương án A):*
     - Hệ thống **DỪNG PHIÊN NGAY LẬP TỨC**.
     - Cửa giữ nguyên trạng thái đóng an toàn; **KHÔNG tự động quay khay tiếp theo**, **KHÔNG tự động đưa tủ về Home**.
     - Giao dịch của khay hiện tại được ghi vào database ở trạng thái `CHỜ XÁC MINH (PENDING_VERIFICATION)`, lưu đính kèm ảnh `IMG_PRE`, ảnh `IMG_POST` lần 1, ảnh lần 2 và danh mục sai lệch.
     - Hệ thống hiển thị thông báo: *"Phiên làm việc tạm dừng do sai lệch vật tư. Vui lòng liên hệ Quản đốc để đối soát"*. Đăng xuất tài khoản công nhân.
  5. *Quản đốc can thiệp đối soát:*
     - Quản đốc đăng nhập vào giao diện quản trị, mở mục [XÁC MINH SAI LỆCH].
     - Quản đốc xem lại chuỗi ảnh bằng chứng, kiểm tra thực tế tại khay nếu cần.
     - Quản đốc chọn phê duyệt: Hoặc ghi nhận số lượng thực tế đã lấy/trả, hoặc hủy giao dịch sai và cập nhật lại tồn kho khoang tủ.
     - Sau khi Quản đốc ký duyệt xác minh, tủ mới được giải phóng để phục vụ các phiên làm việc tiếp theo.

---

### `UC-008` · Xử lý dừng khẩn cấp & Khôi phục sự cố cơ điện (E-STOP & Fault Recovery)
* **Tác nhân:** Bất kỳ ai tại hiện trường (`ACT-001`, `ACT-002`, `ACT-003`).
* **Tiền điều kiện:** Hệ thống đang ở bất kỳ trạng thái nào (đang xoay khay, đóng mở cửa hoặc chờ).
* **Kích hoạt:** Nút `E-STOP` vật lý bị ấn, hoặc rơ le an toàn nhảy.
* **Luồng chính:**
  1. Mạch an toàn ngắt trực tiếp nguồn cấp động lực cho Servo Driver A5 và động cơ bước cửa vít me.
  2. Phanh từ của Servo lập tức đóng cứng, mạch Dynamic Brake kích hoạt chống trôi xích tải.
  3. PLC phát hiện tiếp điểm phụ E-STOP hở mạch, chuyển sang trạng thái `ESTOP_TRIPPED`, còi báo động liên tục, bật đèn tháp màu đỏ.
  4. Pi hiển thị màn hình cảnh báo đỏ rực: *"DỪNG KHẨN CẤP - NGUỒN ĐỘNG LỰC ĐÃ NGẮT"*. Lưu snapshot phiên giao dịch hiện thời vào file phục hồi sự cố.
  5. *Quy trình khôi phục:*
     - Kỹ sư cơ điện kiểm tra và loại bỏ hoàn toàn chướng ngại vật hoặc nguy cơ kẹt cơ khí.
     - Xoay nhả nút `E-STOP`.
     - Nhấn nút `RESET` mạch an toàn trên tủ điện.
     - PLC kiểm tra lại toàn bộ tín hiệu; nếu an toàn, cho phép thực hiện quy trình Homing tái xác lập vị trí gốc theo `UC-001`.
