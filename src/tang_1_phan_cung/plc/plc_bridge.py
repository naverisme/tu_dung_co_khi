"""Fail-closed Modbus PLC interlock bridge (Nonce + Watchdog 500ms + Thru-beam + Readback)."""

from dataclasses import dataclass
import math
import time

from src.dung_chung.types import ReconciliationDecisionV2, ReconciliationStatus

COIL_INSPECTION_DONE = 1
COIL_DOOR_CLOSE_ALLOWED = 2
COIL_CAROUSEL_ROTATION = 3
DISCRETE_THRU_BEAM_CLEAR = 0
REG_ERROR_CODE = 1
REG_COMMAND_NONCE = 2
REG_HEARTBEAT = 3


@dataclass(frozen=True)
class PlcPublishReport:
    published: bool
    authorized_rotation: bool
    door_close_allowed: bool
    nonce: int
    error_code: int
    thru_beam_clear: bool
    calibration_status: str
    watchdog_ok: bool
    readback_verified: bool
    state: str
    reasons: tuple[str, ...]


class InMemoryPlcTransport:
    """Deterministic PLC memory map supporting fault injection for tests."""

    def __init__(
        self,
        thru_beam_clear: bool = True,
        fail_write: bool = False,
        corrupt_readback_register: int | None = None,
    ):
        self.coils: dict[int, bool] = {
            COIL_INSPECTION_DONE: False,
            COIL_DOOR_CLOSE_ALLOWED: True,
            COIL_CAROUSEL_ROTATION: False,
        }
        self.discrete_inputs: dict[int, bool] = {DISCRETE_THRU_BEAM_CLEAR: bool(thru_beam_clear)}
        self.registers: dict[int, int] = {
            REG_ERROR_CODE: 0,
            REG_COMMAND_NONCE: 0,
            REG_HEARTBEAT: 0,
        }
        self.fail_write = bool(fail_write)
        self.corrupt_readback_register = corrupt_readback_register

    def _guard(self) -> None:
        if self.fail_write:
            raise RuntimeError("Injected PLC write failure.")

    def write_coil(self, address: int, value: bool) -> None:
        self._guard()
        self.coils[int(address)] = bool(value)

    def read_coil(self, address: int) -> bool:
        return bool(self.coils.get(int(address), False))

    def read_discrete_input(self, address: int) -> bool:
        return bool(self.discrete_inputs.get(int(address), False))

    def write_register(self, address: int, value: int) -> None:
        self._guard()
        self.registers[int(address)] = int(value) & 0xFFFF

    def read_register(self, address: int) -> int:
        val = int(self.registers.get(int(address), 0))
        if self.corrupt_readback_register == address:
            return (val + 1) & 0xFFFF
        return val


class PyModbusPlcTransport:
    """Real Modbus TCP transport failing closed when pymodbus or PLC is unavailable."""

    def __init__(self, host: str, port: int = 502, timeout: float = 0.5):
        try:
            from pymodbus.client import ModbusTcpClient  # type: ignore
        except ImportError as error:
            raise RuntimeError("pymodbus is required for PyModbusPlcTransport.") from error
        self.client = ModbusTcpClient(host, port=port, timeout=timeout)
        if not self.client.connect():
            raise RuntimeError(f"Failed to connect to PLC Modbus TCP at {host}:{port}.")

    @staticmethod
    def _check(response, label: str):
        if response is None or response.isError():
            raise RuntimeError(f"Modbus TCP {label} failed.")
        return response

    def write_coil(self, address: int, value: bool) -> None:
        self._check(self.client.write_coil(address, bool(value)), f"write_coil({address})")

    def read_coil(self, address: int) -> bool:
        return bool(self._check(self.client.read_coils(address, count=1), f"read_coils({address})").bits[0])

    def read_discrete_input(self, address: int) -> bool:
        return bool(self._check(self.client.read_discrete_inputs(address, count=1), f"read_di({address})").bits[0])

    def write_register(self, address: int, value: int) -> None:
        self._check(self.client.write_register(address, int(value) & 0xFFFF), f"write_reg({address})")

    def read_register(self, address: int) -> int:
        return int(self._check(self.client.read_holding_registers(address, count=1), f"read_reg({address})").registers[0])


def _map_error_code(decision: ReconciliationDecisionV2, beam_ok: bool, cal_ok: bool) -> int:
    if not beam_ok or decision.status in (ReconciliationStatus.MECHANICAL_HAZARD, ReconciliationStatus.FOD_DETECTED):
        return 104
    if not cal_ok or decision.status == ReconciliationStatus.REVIEW_REQUIRED:
        return 105
    if decision.status == ReconciliationStatus.PASS:
        return 0
    return 103


class PlcInterlockBridge:
    """Enforces watchdog, calibration status, Z-axis thru-beam, nonce, and write-then-readback."""

    def __init__(self, transport, watchdog_seconds: float = 0.5, clock=time.monotonic):
        if not math.isfinite(watchdog_seconds) or watchdog_seconds <= 0:
            raise ValueError("watchdog_seconds must be finite and positive.")
        self.transport = transport
        self.watchdog_seconds = float(watchdog_seconds)
        self.clock = clock
        self.nonce = 0
        self._heartbeat_bit = 0
        self.last_heartbeat_at: float | None = None

    def send_heartbeat(self) -> bool:
        self._heartbeat_bit ^= 1
        self.transport.write_register(REG_HEARTBEAT, self._heartbeat_bit)
        self.last_heartbeat_at = self.clock()
        return True

    def is_watchdog_alive(self, now: float | None = None) -> bool:
        if self.last_heartbeat_at is None:
            return False
        current = self.clock() if now is None else now
        delta = current - self.last_heartbeat_at
        return 0.0 <= delta <= self.watchdog_seconds

    def publish_decision(
        self,
        decision: ReconciliationDecisionV2,
        calibration_status: str,
        thru_beam_clear: bool | None = None,
    ) -> PlcPublishReport:
        reasons: list[str] = []
        watchdog_ok = self.is_watchdog_alive()
        if not watchdog_ok:
            reasons.append("WATCHDOG_EXPIRED")
        cal_ok = calibration_status == "CALIBRATED"
        if not cal_ok:
            reasons.append("UNVERIFIED_CALIBRATION")
        beam_ok = (
            bool(thru_beam_clear)
            if thru_beam_clear is not None
            else bool(self.transport.read_discrete_input(DISCRETE_THRU_BEAM_CLEAR))
        )
        if not beam_ok:
            reasons.append("THRU_BEAM_Z_BLOCKED")
        if not decision.carousel_rotation_allowed:
            reasons.append(f"VISION_ROTATION_DENIED:{decision.status.value}")

        authorized_rotation = watchdog_ok and cal_ok and beam_ok and bool(decision.carousel_rotation_allowed)
        door_ok = bool(decision.door_close_allowed)
        error_code = _map_error_code(decision, beam_ok, cal_ok)

        if not watchdog_ok:
            return PlcPublishReport(
                published=False, authorized_rotation=False, door_close_allowed=door_ok,
                nonce=self.nonce, error_code=error_code, thru_beam_clear=beam_ok,
                calibration_status=calibration_status, watchdog_ok=False, readback_verified=False,
                state="WATCHDOG_EXPIRED", reasons=tuple(reasons),
            )

        self.nonce = (self.nonce + 1) & 0xFFFF or 1
        self.transport.write_register(REG_COMMAND_NONCE, self.nonce)
        self.transport.write_register(REG_ERROR_CODE, error_code)
        self.transport.write_coil(COIL_DOOR_CLOSE_ALLOWED, door_ok)
        self.transport.write_coil(COIL_CAROUSEL_ROTATION, authorized_rotation)

        # Write-then-readback verification BEFORE publishing INSPECTION_DONE.
        rb_nonce = self.transport.read_register(REG_COMMAND_NONCE)
        rb_err = self.transport.read_register(REG_ERROR_CODE)
        rb_door = self.transport.read_coil(COIL_DOOR_CLOSE_ALLOWED)
        rb_rot = self.transport.read_coil(COIL_CAROUSEL_ROTATION)
        readback_ok = (
            rb_nonce == self.nonce
            and rb_err == error_code
            and rb_door == door_ok
            and rb_rot == authorized_rotation
        )
        if not readback_ok:
            reasons.append("READBACK_MISMATCH")
            return PlcPublishReport(
                published=False, authorized_rotation=False, door_close_allowed=door_ok,
                nonce=self.nonce, error_code=error_code, thru_beam_clear=beam_ok,
                calibration_status=calibration_status, watchdog_ok=True, readback_verified=False,
                state="READBACK_MISMATCH", reasons=tuple(reasons),
            )

        self.transport.write_coil(COIL_INSPECTION_DONE, True)
        return PlcPublishReport(
            published=True, authorized_rotation=authorized_rotation, door_close_allowed=door_ok,
            nonce=self.nonce, error_code=error_code, thru_beam_clear=beam_ok,
            calibration_status=calibration_status, watchdog_ok=True, readback_verified=True,
            state="PUBLISHED", reasons=tuple(reasons),
        )
