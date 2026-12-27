# Đặc tả con: `W1 Operational Session FSM` (`quy_trinh/`)

> Thiết kế mức cài đặt cho máy trạng thái mượn/trả dụng cụ bổ sung cho [`quy_trinh/README.md`](README.md).

---

## 1. Cấu trúc Ngữ cảnh Phiên (`SessionContext`)

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class SessionContext:
    op_session_id: str
    user_id: str
    tray_id: str | None
    intent: str                    # "BORROW" | "RETURN" | "INSPECT_ONLY"
    state: str                     # Mot trong 11 trang thai FSM
    retry_fix_count: int           # Toi da 2 luot
    retry_capture_used: bool       # Retry-Once moi pha chup
    before_evidence_id: str | None
    plc_nonce: int
    deadline_utc: str
```

- **Tất cả Timer chuẩn:** `AUTH_IDLE = 45 s` · `MOVE_TRAY = 15 s` · `DOOR_OPEN = 120 s` · `RETRY_SETTLE = 300 ms` · `AUTO_LOGOUT_PASS = 3 s`.

## 2. Giả mã Cốt lõi (Deterministic Transitions)

```text
ham boot_recovery():
  row = SELECT * FROM active_sessions WHERE lock_id = 1
  neu khong co row: return "IDLE"
  neu row.state in {"AUTHENTICATED", "POSITIONING_TRAY", "PRE_OPEN_CHECK"}:
    BEGIN IMMEDIATE:
      DELETE FROM active_sessions WHERE lock_id = 1
      INSERT audit_logs(action="SESSION_ABORTED_ON_BOOT", target=row.op_session_id)
    COMMIT
    return "IDLE"
  nguoc lai:   # Cua da tung mo -> KHONG DUOC tu ve IDLE
    BEGIN IMMEDIATE:
      UPDATE trays SET status='LOCKED_DISCREPANCY' WHERE tray_id=row.tray_id
      INSERT discrepancies(type='POWER_LOSS_MID_SESSION', severity='BLOCK_ROTATION',
                           culprit_user_id=row.user_id, status='OPEN')
      DELETE FROM active_sessions WHERE lock_id = 1
      INSERT audit_logs(action="BOOT_LOCKED_MID_SESSION", target=row.tray_id)
    COMMIT
    plc.lock_all_safe()
    return "LOCKED_DISCREPANCY"

ham on_door_closed(ctx):
  neu E_STOP == 0 hoac LIGHT_CURTAIN == 0:
    return pre_empt_safety_freeze(ctx)
  neu THRU_BEAM_Z_CLEAR == 0:
    return stay_in_state("DOOR_OPEN", reason="E206_THRU_BEAM_BLOCKED")
  after = capture_with_retry_once("AFTER")
  neu after loi sau Retry-Once:
    return lock_tray_with_discrepancy(ctx, "REVIEW_REQUIRED", E105)
  decision = quantity_service.evaluate(before=ctx.before, after=after)
  neu decision.status == "PASS":
    commit_pass_atomic(ctx, after, decision)     # 1 BEGIN IMMEDIATE duy nhat
    plc.publish_decision(decision)               # Readback truoc COIL1
    return "COMMIT_PASS"
  neu decision.status in {"MECHANICAL_HAZARD", "FOD_DETECTED"} va ctx.retry_fix_count < 2:
    tang ctx.retry_fix_count += 1
    ghi evidence(after, retention="PASS_30D")
    plc.publish_decision(decision)               # COIL3 = 0 (khoa xoay)
    return "SELF_FIX_LOOP"
  return lock_tray_with_discrepancy(ctx, decision.status, code_of(decision))
```

## 3. Quy tắc Ngắt Khẩn cấp (`E-Stop Preemption`)
- Từ **mọi trạng thái hoạt động** (`POSITIONING_TRAY`, `PRE_OPEN_CHECK`, `DOOR_OPEN`, `DOOR_TIMEOUT`, `POST_CAPTURE`, `VISION_RECONCILE`, `SELF_FIX_LOOP`):
  - Sự kiện `ESTOP_TRIPPED` (`DI1: 1→0`) lập tức cắt mọi lệnh đang chờ, giữ nguyên `active_sessions`, chuyển đèn đỏ cố định + còi, ghi `audit_logs(action="ESTOP_TRIPPED")`.
  - Khi nhả E-Stop và PLC báo `PLC_READY=1`, **không tự chạy tiếp** — yêu cầu xác nhận an toàn của Supervisor hoặc chạy lại `boot_recovery()`.

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-W1-*`)
| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-W1-01` | Mượn `1` món sạch (`BORROW`) | `IDLE → ... → COMMIT_PASS → IDLE` sau `3s`, `active_sessions` rỗng |
| `TC-W1-02` | Trả `1` món sạch (`RETURN`) | Chạy Tầng 2 trên hốc vừa trả, cập nhật `OCCUPIED`, `COIL3=1` |
| `TC-W1-03` | Mở cửa `121s` chưa đóng | Chuyển `DOOR_TIMEOUT`, bật đèn vàng + còi mỗi `5s` |
| `TC-W1-04` | Đặt kênh viền lần `1` → sửa lại đúng ở lần `2` | Vào `SELF_FIX_LOOP` (`count=1`), lần `2` `PASS` |
| `TC-W1-05` | Đặt kênh viền `3` lần liên tiếp | Lần `3` chuyển `LOCKED_DISCREPANCY`, khóa khay, `INCIDENT_180D` |
| `TC-W1-06` | Vật giả bìa carton (`MATERIAL_SPOOF`) | **Không** vào `SELF_FIX_LOOP`; khóa ngay đẩy lên W3 |
| `TC-W1-07` | Sập nguồn khi đang `PRE_OPEN_CHECK` | `boot_recovery()` tự dọn phiên về `IDLE` |
| `TC-W1-08` | Sập nguồn khi đang `DOOR_OPEN` | `boot_recovery()` khóa khay, sinh `POWER_LOSS_MID_SESSION` |
| `TC-W1-09` | Hai luồng gọi `start_session` cùng lúc | Đúng `1` thành công, `1` bị chặn `E401` bởi `lock_id=1` |
| `TC-W1-10` | `ESTOP_TRIPPED` giữa `POSITIONING_TRAY` | Dừng ngay, không tự chạy tiếp khi nhả E-Stop |
