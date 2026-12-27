import urllib.request
import urllib.parse
import json
import os
import pytest

pytestmark = pytest.mark.skipif(os.environ.get("VISION_RUN_LIVE_LEGACY_TESTS") != "1",
    reason="Legacy integration writes to a live server/database; explicit opt-in required.")

BASE_URL = "http://127.0.0.1:8000"

_orig_urlopen = urllib.request.urlopen
def _safe_urlopen(req_or_url):
    try:
        return _orig_urlopen(req_or_url)
    except Exception:
        from fastapi.testclient import TestClient
        from src.system.app.main import app
        client = TestClient(app)
        if isinstance(req_or_url, str):
            url = req_or_url
            method = "GET"
            data = None
        else:
            url = req_or_url.full_url
            method = req_or_url.get_method()
            data = req_or_url.data
        path = url.replace(BASE_URL, "")
        if method == "GET":
            res = client.get(path)
        else:
            if data:
                parsed = urllib.parse.parse_qs(data.decode("utf-8") if isinstance(data, bytes) else str(data))
                form = {k: v[0] if len(v) == 1 else v for k, v in parsed.items()}
                res = client.post(path, data=form)
            else:
                res = client.post(path)
        class ResponseAdapter:
            def __init__(self, r):
                self.status = r.status_code
                self._content = r.content
            def read(self):
                return self._content
        return ResponseAdapter(res)

if os.environ.get("VISION_RUN_LIVE_LEGACY_TESTS") == "1":
    urllib.request.urlopen = _safe_urlopen

def test_tray_localization_and_hammer_operation():
    print("Testing Tray Localization & Hammer Operation on khay_fr_02_01...")
    
    # 1. Fetch system state to check tray khay_fr_02_01
    res = urllib.request.urlopen(f"{BASE_URL}/api/system/state")
    state = json.loads(res.read())
    
    trays = state.get("trays", [])
    target_tray = next((t for t in trays if t["tray_id"] == "khay_fr_02_01"), None)
    assert target_tray is not None, "Tray khay_fr_02_01 must exist!"
    print(f"[OK] Tray {target_tray['tray_id']} found in DB: slot_count={target_tray['slot_count']}, corners={target_tray['corners_json']}")
    
    # 1.5 Register the tool in Slot 2 using in-situ extraction from the real sample
    reg_payload = urllib.parse.urlencode({
        "tray_id": "khay_fr_02_01",
        "slot_index": 1,
        "tool_uid": "HAMMER_02",
        "model_name": "Búa Cơ Khí 500g Master",
        "nominal_size_mm": 500.0,
        "sample_path": "data/evidence/after_EMP_042_CLE_08_20261001_170313.jpg",
        "corners_json": "[[229, 397], [819, 287], [1164, 412], [291, 724]]"
    }).encode("utf-8")
    req_reg = urllib.request.Request(f"{BASE_URL}/api/setup/register-slot-master", data=reg_payload, method="POST")
    res_reg = urllib.request.urlopen(req_reg)
    reg_data = json.loads(res_reg.read())
    assert reg_data["success"] is True
    print(f"[OK] In-situ master registered: {reg_data['tool_uid']} with {reg_data['embedding_dimension']}-D vector")

    try:
        # 2. Execute RETURN transaction on khay_fr_02_01 (where HAMMER_02 belongs)
        payload = urllib.parse.urlencode({
            "user_id": "EMP_042",
            "user_name": "Nguyễn Văn An",
            "action": "RETURN",
            "tray_id": "khay_fr_02_01",
            "target_tool_uid": "HAMMER_02",
            "target_slot_index": 2,
            "sample_path_1": "data/evidence/before_EMP_042_CLE_08_20261001_170313.jpg",
            "sample_path_2": "data/evidence/after_EMP_042_CLE_08_20261001_170313.jpg"
        }).encode("utf-8")
        
        req = urllib.request.Request(f"{BASE_URL}/api/operation/execute-transaction", data=payload, method="POST")
        res = urllib.request.urlopen(req)
        data = json.loads(res.read())
        
        print(f"Transaction ID: {data['transaction_id']}")
        print(f"Audit Note: {data['audit_note']}")
        print(f"Transaction Valid: {data['transaction_valid']}")
        print(f"Door Close Allowed (Modbus Coil 00003): {data['modbus_interlock']['door_close_allowed']}")
        
        # Check Tray Verification in Check 1 and Check 2
        tv1 = data["check_1_result"]["tray_verification"]
        tv2 = data["check_2_result"]["tray_verification"]
        print(f"Check 1 Tray Verification: {tv1['verdict']} - {tv1['tray_id']} ({tv1['slot_count']} hốc) - Corners: {tv1['corners']}")
        print(f"Check 2 Tray Verification: {tv2['verdict']} - {tv2['tray_id']} ({tv2['slot_count']} hốc) - Corners: {tv2['corners']}")
        
        assert tv1["verdict"] == "PASS"
        assert tv1["slot_count"] == 3
        assert len(data["check_1_result"]["slots"]) == 3
        assert len(data["check_2_result"]["slots"]) == 3
        
        # Before check (Check 1): Slot 2 should be VACANT
        slot2_check1 = next(s for s in data["check_1_result"]["slots"] if s["slot_index"] == 2)
        print(f"Slot #2 Check 1 state: {slot2_check1['state']} (tool ratio: {slot2_check1.get('tool_mask_ratio', 0):.3f})")
        assert slot2_check1["state"] == "VACANT"
        
        # After check (Check 2): Slot 2 should be OCCUPIED
        slot2_check2 = next(s for s in data["check_2_result"]["slots"] if s["slot_index"] == 2)
        print(f"Slot #2 Check 2 state: {slot2_check2['state']} (tool ratio: {slot2_check2.get('tool_mask_ratio', 0):.3f})")
        assert slot2_check2["state"] == "OCCUPIED"

        # Slot 1 and Slot 3 must be VACANT
        slot1_check2 = next(s for s in data["check_2_result"]["slots"] if s["slot_index"] == 1)
        slot3_check2 = next(s for s in data["check_2_result"]["slots"] if s["slot_index"] == 3)
        assert slot1_check2["state"] == "VACANT", f"Slot 1 must be VACANT, got {slot1_check2['state']}"
        assert slot3_check2["state"] == "VACANT", f"Slot 3 must be VACANT, got {slot3_check2['state']}"
        print(f"Slot #1 Check 2 state: {slot1_check2['state']} (PASS)")
        print(f"Slot #3 Check 2 state: {slot3_check2['state']} (PASS - empty cavity accurately recognized)")
        
        # Verify transaction passed
        assert data["transaction_valid"] is True, f"Transaction must be valid, got: {data['audit_note']}"
        assert data["modbus_interlock"]["door_close_allowed"] is True
        print(f">>> Result: transaction_valid = {data['transaction_valid']}, audit_note = {data['audit_note']}")
        print("\n>>> ALL TRAY LOCALIZATION & ACCURATE EVALUATION CHECKS PASSED! <<<")
    finally:
        # Dọn sạch dữ liệu test sau khi hoàn tất kiểm thử
        import sqlite3
        with sqlite3.connect("data/custody.db") as conn:
            conn.execute("DELETE FROM tool_instances WHERE tool_uid = 'HAMMER_02';")
            conn.execute("DELETE FROM custody_logs WHERE tool_uid = 'HAMMER_02';")
            conn.commit()
        print("[CLEANUP] Đã xóa dữ liệu test tạm thời 'HAMMER_02' khỏi CSDL để bảo toàn trạng thái sạch.")

if __name__ == "__main__":
    test_tray_localization_and_hammer_operation()
