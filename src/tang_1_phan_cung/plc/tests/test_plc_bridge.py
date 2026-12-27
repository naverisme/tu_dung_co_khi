"""Kiem thu khoa lien dong PLC (Watchdog, Nonce, Thru-Beam Z, Write-then-Readback)."""

from src.dung_chung.types import ReconciliationDecisionV2, ReconciliationStatus
from src.tang_1_phan_cung.plc.plc_bridge import (
    COIL_CAROUSEL_ROTATION,
    COIL_INSPECTION_DONE,
    REG_COMMAND_NONCE,
    REG_ERROR_CODE,
    InMemoryPlcTransport,
    PlcInterlockBridge,
)


def test_plc_bridge_enforces_calibration_thrubreak_watchdog_and_readback():
    now = [10.0]
    transport = InMemoryPlcTransport(thru_beam_clear=True)
    bridge = PlcInterlockBridge(transport, watchdog_seconds=0.5, clock=lambda: now[0])
    pass_dec = ReconciliationDecisionV2(
        status=ReconciliationStatus.PASS, transaction_id="T1", tray_id="TRAY_1", operator_id="OP_1",
        observed_borrowed=(), observed_returned=(), pre_open_discrepancies=(), undeclared_swaps=(),
        hazard_pockets=(), fod_count=0, review_pockets=(), door_close_allowed=True,
        carousel_rotation_allowed=True, ledger_committed=True, reasons=(), elapsed_ms=1.0,
    )

    # 1. Expired watchdog blocks publish & rotation.
    r_exp = bridge.publish_decision(pass_dec, calibration_status="CALIBRATED")
    assert not r_exp.published and not r_exp.authorized_rotation and r_exp.state == "WATCHDOG_EXPIRED"

    # 2. Alive heartbeat but uncalibrated profile -> rotation denied.
    bridge.send_heartbeat()
    r_uncal = bridge.publish_decision(pass_dec, calibration_status="EXPERIMENTAL_LOW_SAMPLE")
    assert r_uncal.published and not r_uncal.authorized_rotation and r_uncal.nonce == 1
    assert "UNVERIFIED_CALIBRATION" in r_uncal.reasons

    # 3. Thru-beam Z-axis obstruction -> rotation denied with error 104.
    r_z = bridge.publish_decision(pass_dec, calibration_status="CALIBRATED", thru_beam_clear=False)
    assert r_z.published and not r_z.authorized_rotation and r_z.error_code == 104 and r_z.nonce == 2

    # 4. All 4 gates OK -> rotation authorized & INSPECTION_DONE published.
    now[0] += 0.2
    r_ok = bridge.publish_decision(pass_dec, calibration_status="CALIBRATED", thru_beam_clear=True)
    assert r_ok.published and r_ok.authorized_rotation and r_ok.readback_verified and r_ok.error_code == 0
    assert transport.read_coil(COIL_CAROUSEL_ROTATION) is True
    assert transport.read_coil(COIL_INSPECTION_DONE) is True
    assert transport.read_register(REG_COMMAND_NONCE) == 3

    # 5. Readback mismatch -> INSPECTION_DONE stays False.
    bad_transport = InMemoryPlcTransport(thru_beam_clear=True, corrupt_readback_register=REG_ERROR_CODE)
    bad_bridge = PlcInterlockBridge(bad_transport, watchdog_seconds=0.5, clock=lambda: now[0])
    bad_bridge.send_heartbeat()
    r_bad = bad_bridge.publish_decision(pass_dec, calibration_status="CALIBRATED")
    assert not r_bad.published and not r_bad.readback_verified and r_bad.state == "READBACK_MISMATCH"
    assert bad_transport.read_coil(COIL_INSPECTION_DONE) is False
