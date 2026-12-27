"""Revision-keyed LRU cache; no profile reloading/deepcopy on cache hits."""

from collections import OrderedDict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import threading

from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.chuẩn_bị_setup import chuẩn_bị_setup, SetupĐãChuẩnBị
from src.ai_vision.lưu_trữ.hồ_sơ_setup import đọc_setup
from src.system.app.vision_setup_identity import tray_id_key
from src.ai_vision.preprocessing.chuẩn_hóa_camera import BộKhửMéoCamera


@dataclass(frozen=True)
class ProfileĐãNạp:
    prepared: SetupĐãChuẩnBị
    revision: str
    policy_revision: str
    manifest: dict
    camera_normalizer: BộKhửMéoCamera | None = None

    @property
    def retained_bytes(self) -> int:
        return self.prepared.retained_array_bytes + (self.camera_normalizer.retained_bytes if self.camera_normalizer else 0)


class KhoProfile:
    def __init__(self, max_profiles: int = 4, max_bytes: int = 512 * 1024 * 1024):
        if max_profiles < 1 or max_bytes < 1:
            raise ValueError("Cache limits must be positive.")
        self._items = OrderedDict()
        self._lock = threading.Lock()
        self.max_profiles, self.max_bytes = max_profiles, max_bytes
        self.hits = self.misses = 0

    def load(self, directory: Path, tray_id: str, expected_revision: str | None = None):
        directory = directory.resolve()
        paths = [directory / name for name in ("setup.json", "setup_arrays.npz")]
        signature = tuple((p.stat().st_mtime_ns, p.stat().st_size) for p in paths)
        key = str(directory)
        with self._lock:
            entry = self._items.get(key)
            hit = entry is not None and entry[0] == signature
            if hit:
                profile = entry[1]
                self._items.move_to_end(key)
                self.hits += 1
            else:
                # A deleted/changed profile must never fall back to a stale snapshot.
                self._items.pop(key, None)
                manifest_bytes = paths[0].read_bytes()
                manifest = json.loads(manifest_bytes)
                prepared = chuẩn_bị_setup(đọc_setup(directory))
                signature_after = tuple((p.stat().st_mtime_ns, p.stat().st_size) for p in paths)
                if signature_after != signature:
                    raise ValueError("Profile thay đổi trong lúc nạp; hãy thử lại.")
                revision = hashlib.sha256(manifest_bytes).hexdigest()
                policy_revision = hashlib.sha256(json.dumps(prepared.setup.chính_sách,
                    sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
                camera = BộKhửMéoCamera(manifest["camera_calibration"]) if manifest.get("camera_calibration") else None
                profile = ProfileĐãNạp(prepared, revision, policy_revision, manifest, camera)
                if profile.retained_bytes <= self.max_bytes:
                    self._items[key] = (signature, profile)
                while self._items and (len(self._items) > self.max_profiles or
                        sum(p.retained_bytes for _, p in self._items.values()) > self.max_bytes):
                    self._items.popitem(last=False)
                self.misses += 1
            if tray_id_key(profile.prepared.setup.id_setup) != tray_id_key(tray_id):
                raise ValueError("ID khay trong profile không khớp yêu cầu.")
            if expected_revision and expected_revision != profile.revision:
                raise ValueError("Profile revision đã đổi; hãy nạp lại trước khi kiểm tra.")
            return profile, hit

    def metrics(self) -> dict:
        with self._lock:
            return {"profiles": len(self._items), "hits": self.hits, "misses": self.misses,
                    "retained_array_bytes": sum(p.retained_bytes for _, p in self._items.values())}
