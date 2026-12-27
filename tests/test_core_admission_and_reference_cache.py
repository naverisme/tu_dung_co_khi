"""No real camera, database or evidence mutations outside tmp_path."""

from copy import deepcopy
from io import BytesIO
import json
import struct
import threading
import zlib

import cv2
import numpy as np
from PIL import Image
import pytest

from tests.test_vision_runtime_service import runtime_scene
from src.ai_vision.preprocessing import RectificationError, TrayRectifier
from src.ai_vision.preprocessing.giải_mã_ảnh import giải_mã_ảnh_an_toàn, kích_thước_ảnh_nén
from src.ai_vision.các_mô_đun import đăng_ký_góc_khay as locator
from src.system.thị_giác_vận_hành.dịch_vụ import DịchVụThịGiác, HếtHạnXửLý
from src.system.thị_giác_vận_hành.hàng_đợi import HàngĐợiGiớiHạn, HàngĐợiĐầy
from src.system.thị_giác_vận_hành.ngân_sách_ram import ước_lượng_ram_yêu_cầu, kiểm_tra_reservation
from src.system.thị_giác_vận_hành.tiến_trình_cách_ly import HàngĐợiCáchLy
from tests.test_software_upgrades import _blocked_worker


@pytest.mark.parametrize("extension", [".png", ".jpg", ".bmp", ".webp", ".tiff"])
def test_header_preflight_preserves_opencv_pixels(extension):
    image = np.random.default_rng(85).integers(0, 255, (35, 61, 3), np.uint8)
    encoded = cv2.imencode(extension, image)[1].tobytes()
    assert kích_thước_ảnh_nén(encoded, 35 * 61) == (61, 35)
    assert np.array_equal(giải_mã_ảnh_an_toàn(encoded, 35 * 61), cv2.imdecode(np.frombuffer(encoded, np.uint8), 1))


def test_exif_rotation_can_exchange_dimensions_without_rejecting_pixels():
    image = Image.new("RGB", (40, 20), "red")
    metadata = Image.Exif()
    metadata[274] = 6
    output = BytesIO()
    image.save(output, format="JPEG", exif=metadata)
    decoded = giải_mã_ảnh_an_toàn(output.getvalue(), 800)
    assert decoded.shape == (40, 20, 3)


def _oversize_png():
    original = cv2.imencode(".png", np.zeros((1, 1, 3), np.uint8))[1].tobytes()
    header = b"IHDR" + struct.pack(">IIBBBBB", 6000, 5000, 8, 2, 0, 0, 0)
    return original[:8] + struct.pack(">I", 13) + header + struct.pack(">I", zlib.crc32(header)) + original[33:]


def test_oversize_header_is_rejected_before_opencv_decode(monkeypatch):
    def forbidden(*args):
        pytest.fail("Oversized inputs must not reach imdecode.")
    monkeypatch.setattr(cv2, "imdecode", forbidden)
    with pytest.raises(ValueError, match="trước cấp phát"):
        giải_mã_ảnh_an_toàn(_oversize_png(), 20_000_000)


@pytest.mark.parametrize("source", [b"", b"not an image", b"\xff\xd8\xff", b"\x89PNG\r\n"])
def test_invalid_header_never_produces_an_image(source):
    with pytest.raises(ValueError):
        giải_mã_ảnh_an_toàn(source, 1000)


def test_decoder_cannot_silently_change_header_pixel_count(monkeypatch):
    source = cv2.imencode(".png", np.zeros((10, 20, 3), np.uint8))[1].tobytes()
    monkeypatch.setattr(cv2, "imdecode", lambda *args: np.zeros((11, 20, 3), np.uint8))
    with pytest.raises(ValueError, match="header"):
        giải_mã_ảnh_an_toàn(source, 1000)


def test_transform_validation_does_not_warp_pixels(monkeypatch):
    frame = np.zeros((100, 160, 3), np.uint8)
    corners = np.float32([[20, 15], [140, 20], [135, 85], [15, 80]])
    rectifier = TrayRectifier((200, 120))
    old = rectifier.rectify(frame, corners)
    monkeypatch.setattr(cv2, "warpPerspective", lambda *args, **kw: pytest.fail("Unused warp"))
    points, matrix, inverse = rectifier.validate_transform(frame, corners)
    assert np.array_equal(matrix, old.homography) and np.array_equal(inverse, old.inverse_homography)
    assert np.array_equal(points, corners)
    with pytest.raises(RectificationError):
        rectifier.validate_transform(frame, corners + 1000)


def test_region_cache_keys_include_pixels_corners_scale_and_are_readonly():
    image = np.zeros((120, 180, 3), np.uint8)
    corners = np.float32([[15, 15], [165, 15], [165, 105], [15, 105]])
    locator._REFERENCE_REGIONS.clear()
    first, hit = locator._reference_regions(image, corners, 1., image.shape[:2])
    second, cached = locator._reference_regions(image.copy(), corners.copy(), 1., image.shape[:2])
    assert not hit and cached and first is second
    assert not first[0].flags.writeable and not first[1].flags.writeable
    _, hit = locator._reference_regions(image, corners + 1, 1., image.shape[:2])
    assert not hit
    image[0, 0] = 1
    _, hit = locator._reference_regions(image, corners, 1., image.shape[:2])
    assert not hit and len(locator._REFERENCE_REGIONS) <= 2
    _, hit = locator._reference_regions(image, corners, .5, (60, 90))
    assert not hit
    assert locator.metrics_reference_cache()["retained_array_bytes"] <= 80 * 1024 * 1024


def test_brightness_cache_does_not_cache_or_invent_target_evidence():
    source = np.zeros((180, 240, 3), np.uint8)
    corners = np.float32([[40, 30], [200, 30], [200, 150], [40, 150]])
    cv2.fillPoly(source, [corners.astype(np.int32)], (190, 190, 190))
    locator._REFERENCE_BRIGHTNESS.clear()
    first = locator._reference_brightness(source, corners)
    first["threshold"] = 0
    assert locator._reference_brightness(source.copy(), corners)["threshold"] == 195
    _, metrics = locator._bright_tray_corners(source, np.zeros_like(source), corners, corners)
    assert metrics["reason"] == "NO_CONSISTENT_BRIGHT_TRAY_CONTOUR"
    target = source.copy()
    target[target > 0] = 200
    mapped, metrics = locator._bright_tray_corners(source, target, corners, corners)
    assert mapped is not None and metrics["reason"] == "BRIGHT_TRAY_CONTOUR"
    source[:] = 0
    assert locator._reference_brightness(source, corners)["reason"] == "TRAY_NOT_DISTINCTLY_BRIGHT"


def test_preflight_reads_only_npz_header_without_decoding_or_loading_arrays(runtime_scene, monkeypatch):
    service, folder, _, source, setup, _ = runtime_scene
    monkeypatch.setattr(cv2, "imdecode", lambda *args: pytest.fail("No decoded buffers at admission"))
    monkeypatch.setattr(np, "load", lambda *args, **kw: pytest.fail("No full arrays at admission"))
    plan = ước_lượng_ram_yêu_cầu(folder / "setup_reference", source, service.policy)
    assert plan["rectified_shape"] == list(setup.nền.ảnh_nền.shape)
    assert plan["estimated_work_bytes"] > 128 * 240 * 360
    kiểm_tra_reservation(folder / "setup_reference", plan)
    manifest = folder / "setup_reference/setup.json"
    record = json.loads(manifest.read_text(encoding="utf-8"))
    record["status"] = "modified"
    manifest.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="Profile thay đổi"):
        kiểm_tra_reservation(folder / "setup_reference", plan)


def test_service_rejects_work_over_memory_budget_before_decode(runtime_scene, monkeypatch):
    service, folder, corners, source, _, _ = runtime_scene
    settings = deepcopy(service.policy)
    settings["processing"]["max_work_bytes"] = 1
    limited = DịchVụThịGiác(folder.parent, settings)
    monkeypatch.setattr(cv2, "imdecode", lambda *args: pytest.fail("No allocation on over budget"))
    try:
        with pytest.raises(HàngĐợiĐầy, match="RAM"):
            limited.inspect(folder, "Khay A", source, corners, "input.png", "budget-rejected")
        assert limited.processing.metrics()["retained_job_bytes"] == 0
        assert not (folder / "inspections").exists()
    finally:
        limited.close()


def test_running_native_job_keeps_reservation_after_http_timeout(runtime_scene, monkeypatch):
    service, folder, corners, source, _, _ = runtime_scene
    service.policy["processing"]["deadline_seconds"] = .02
    started, release = threading.Event(), threading.Event()
    def blocked(*args, **kw):
        started.set()
        assert release.wait(5)
        return {}, None
    monkeypatch.setattr(service, "_compute", blocked)
    try:
        with pytest.raises(HếtHạnXửLý):
            service.inspect(folder, "Khay A", source, corners, "input.png", "reserved-timeout")
        assert started.is_set()
        assert service.metrics()["processing"]["estimated_active_work_bytes"] > 0
    finally:
        release.set()
        service.processing.close()
    assert service.processing.metrics()["retained_job_bytes"] == 0


def test_memory_budget_releases_failed_and_cancelled_queued_jobs():
    queue = HàngĐợiGiớiHạn(1, 3, 30)
    release, entered = threading.Event(), threading.Event()
    def blocked(**kw):
        entered.set()
        assert release.wait(5)
    try:
        first = queue.submit(blocked, retained_bytes=10)
        assert entered.wait(1)
        second = queue.submit(lambda **kw: None, retained_bytes=20)
        with pytest.raises(HàngĐợiĐầy):
            queue.submit(lambda **kw: None, retained_bytes=1)
        assert second.cancel()
        assert queue.metrics()["retained_job_bytes"] == 10
        release.set()
        first.result(timeout=2)
        failed = queue.submit(lambda **kw: 1 / 0, retained_bytes=30)
        with pytest.raises(ZeroDivisionError):
            failed.result(timeout=2)
    finally:
        release.set()
        queue.close()
    assert queue.metrics()["retained_job_bytes"] == 0


def test_async_inspection_rejects_oversize_header_before_queuing(runtime_scene):
    service, folder, corners, _, _, _ = runtime_scene
    with pytest.raises(ValueError, match="trước cấp phát"):
        service.start_inspection(setup_root=folder, tray_id="Khay A", source=_oversize_png(),
            corners=corners, source_name="giant.png")
    assert service.observations.metrics()["pending_jobs"] == 0


def test_isolated_queue_also_holds_and_releases_memory_budget(tmp_path):
    queue = HàngĐợiCáchLy(tmp_path, {"processing": {"max_work_bytes": 10}},
                         max_pending=2, worker_target=_blocked_worker)
    try:
        future = queue.submit(None, retained_bytes=10)
        with pytest.raises(HàngĐợiĐầy):
            queue.submit(None, retained_bytes=1)
        with pytest.raises(TimeoutError):
            future.result(timeout=.3)
        assert queue.metrics()["retained_job_bytes"] == 10
        queue.cancel_job(future)
        with pytest.raises(RuntimeError):
            future.result(timeout=5)
    finally:
        queue.close()
    assert queue.metrics()["retained_job_bytes"] == 0
