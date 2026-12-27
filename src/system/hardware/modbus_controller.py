"""Modbus TCP Controller for PLC & Carousel Lead Screw Door Interlock.

Registers and Coils Specification:
- Coil 00001: Trigger Vision Inspection (PLC -> Vision)
- Coil 00002: Inspection Completed Flag (Vision -> PLC)
- Coil 00003: Lead Screw Door Lock Interlock (1=Allow Close / 0=Lock Door)
- Input/Holding Register 30001: Shelf Level (Tầng số 1 - 24)
- Input/Holding Register 30002: Error Code (0=OK, 101=Unknown, 102=Wrong Tray, 103=Wrong Size, 104=Tilted)
"""

from typing import Dict, Any
import logging

try:
    from pymodbus.client import ModbusTcpClient
    HAS_PYMODBUS = True
except ImportError:
    HAS_PYMODBUS = False

from src.core.types import TrayAuditResult

logger = logging.getLogger("ModbusController")


class ModbusController:
    """Bộ điều khiển giao tiếp Modbus TCP PLC công nghiệp."""

    # Địa chỉ thanh ghi & cuộn hút chuẩn hóa
    COIL_TRIGGER_INSPECTION = 0    # Coil 00001 (0-indexed: 0)
    COIL_INSPECTION_DONE = 1       # Coil 00002 (0-indexed: 1)
    COIL_DOOR_CLOSE_ALLOWED = 2    # Coil 00003 (0-indexed: 2): Cho phép đóng cửa Vitme
    COIL_CAROUSEL_ROTATION = 3     # Coil 00004 (0-indexed: 3): Cho phép quay trục chính tủ xoay

    REG_SHELF_LEVEL = 0            # Register 30001 (0-indexed: 0): Số tầng khay
    REG_ERROR_CODE = 1             # Register 30002 (0-indexed: 1): Mã lỗi kiểm định

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 502,
        timeout: float = 1.0,
        simulate: bool = False
    ):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.simulate = bool(simulate)
        self.last_fault = None
        self.client = None
        
        # Bộ đệm trạng thái mô phỏng
        self._sim_coils = {
            self.COIL_TRIGGER_INSPECTION: False,
            self.COIL_INSPECTION_DONE: False,
            self.COIL_DOOR_CLOSE_ALLOWED: True,
            self.COIL_CAROUSEL_ROTATION: True,
        }
        self._sim_registers = {
            self.REG_SHELF_LEVEL: 1,
            self.REG_ERROR_CODE: 0
        }

    def connect(self) -> bool:
        if self.simulate:
            return True
        if not HAS_PYMODBUS:
            self.last_fault = "MODBUS_DEPENDENCY_MISSING"
            return False
        try:
            self.client = ModbusTcpClient(self.host, port=self.port, timeout=self.timeout)
            connected = bool(self.client.connect())
            self.last_fault = None if connected else "MODBUS_CONNECTION_FAILED"
            return connected
        except Exception as e:
            logger.error(f"Không thể kết nối PLC Modbus TCP ({self.host}:{self.port}): {e}.")
            self.last_fault = "MODBUS_CONNECTION_FAILED"
            return False

    def disconnect(self):
        if self.client and not self.simulate:
            try:
                self.client.close()
            except Exception:
                pass

    def read_shelf_level(self) -> int:
        """Đọc tầng khay hiện tại do PLC cấp (Register 30001)."""
        if self.simulate:
            return self._sim_registers.get(self.REG_SHELF_LEVEL, 1)
        try:
            rr = self.client.read_holding_registers(self.REG_SHELF_LEVEL, count=1)
            if not rr.isError():
                return int(rr.registers[0])
        except Exception as e:
            logger.error(f"Lỗi đọc thanh ghi Shelf Level: {e}")
        self.last_fault = "MODBUS_SHELF_READ_FAILED"
        raise RuntimeError("Không đọc được ID tầng PLC; không dùng tầng mặc định.")

    def write_audit_result(self, result: TrayAuditResult) -> bool:
        """Ghi nhận kết quả kiểm định xuống PLC: Cửa vitme luôn được phép đóng cho lỗi quản lý để truy vết."""
        allow_close = bool(result.modbus_close_door_allowed)
        allow_rotation = bool(result.carousel_rotation_allowed)
        error_code = int(result.modbus_error_code)

        if self.simulate:
            self._sim_coils[self.COIL_DOOR_CLOSE_ALLOWED] = allow_close
            self._sim_coils[self.COIL_CAROUSEL_ROTATION] = allow_rotation
            self._sim_coils[self.COIL_INSPECTION_DONE] = True
            self._sim_registers[self.REG_ERROR_CODE] = error_code
            return True

        try:
            # 1. Ghi mã lỗi Register 30002
            self._checked_write(self.client.write_register(self.REG_ERROR_CODE, error_code))
            # 2. Ghi cờ an toàn cửa Vitme Coil 00003
            self._checked_write(self.client.write_coil(self.COIL_DOOR_CLOSE_ALLOWED, allow_close))
            # 3. Ghi cờ cho phép quay trục xoay Coil 00004
            self._checked_write(self.client.write_coil(self.COIL_CAROUSEL_ROTATION, allow_rotation))
            # 4. Ghi cờ hoàn tất kiểm định Coil 00002
            self._checked_write(self.client.write_coil(self.COIL_INSPECTION_DONE, True))
            self.last_fault = None
            return True
        except Exception as e:
            logger.error(f"Lỗi ghi kết quả Modbus TCP: {e}")
            self.last_fault = "MODBUS_WRITE_FAILED_OR_PARTIAL"
            return False

    @staticmethod
    def _checked_write(response) -> None:
        if response is None or response.isError():
            raise RuntimeError("PLC rejected a result write; done must not be published.")

    def get_telemetry_state(self) -> Dict[str, Any]:
        """Lấy toàn bộ trạng thái I/O của PLC Modbus TCP."""
        if self.simulate:
            return {
                "simulate_mode": True,
                "connected": True,
                "shelf_level": self._sim_registers[self.REG_SHELF_LEVEL],
                "error_code": self._sim_registers[self.REG_ERROR_CODE],
                "door_close_allowed": self._sim_coils[self.COIL_DOOR_CLOSE_ALLOWED],
                "carousel_rotation_allowed": self._sim_coils[self.COIL_CAROUSEL_ROTATION],
                "inspection_done": self._sim_coils[self.COIL_INSPECTION_DONE]
            }
        try:
            shelf = self.read_shelf_level()
        except RuntimeError:
            shelf = None
        return {
            "simulate_mode": False,
            "connected": self.client.is_socket_open() if self.client else False,
            "shelf_level": shelf,
            "door_close_allowed": None,
            "carousel_rotation_allowed": None,
            "communication_fault": self.last_fault,
            "permission_note": "Not read back from physical PLC; unknown, not simulated permissions."
        }

