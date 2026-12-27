"""Short-lived bounded upload cache; tokens are bound to the selected tray/run."""

from collections import OrderedDict
import threading
from time import monotonic
import uuid

from src.system.app.vision_setup_identity import tray_id_key


class KhoẢnhTạm:
    def __init__(self, max_bytes: int = 128 * 1024 * 1024, ttl_seconds: float = 120):
        self.max_bytes, self.ttl_seconds = max_bytes, ttl_seconds
        self.items = OrderedDict()
        self.lock = threading.Lock()

    def _expire(self):
        now = monotonic()
        expired = [key for key, row in self.items.items() if row[0] <= now]
        for key in expired:
            self.items.pop(key)

    def put(self, source: bytes, name: str | None, run_id: str, tray_id: str) -> str | None:
        if len(source) > self.max_bytes:
            return None
        with self.lock:
            self._expire()
            while self.items and sum(len(row[1]) for row in self.items.values()) + len(source) > self.max_bytes:
                self.items.popitem(last=False)
            token = uuid.uuid4().hex
            self.items[token] = (monotonic() + self.ttl_seconds, source, name, run_id, tray_id_key(tray_id))
            return token

    def get(self, token: str, run_id: str, tray_id: str) -> tuple[bytes, str | None]:
        with self.lock:
            self._expire()
            row = self.items.get(token)
            if row is None:
                raise ValueError("Ảnh tạm hết hạn hoặc server đã khởi động lại; hãy tải lại ảnh kiểm tra.")
            if row[3] != run_id or row[4] != tray_id_key(tray_id):
                raise ValueError("Ảnh tạm không thuộc profile khay đang chọn.")
            return row[1], row[2]

    def metrics(self) -> dict:
        with self.lock:
            self._expire()
            return {"images": len(self.items), "retained_bytes": sum(len(row[1]) for row in self.items.values())}
