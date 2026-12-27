"""Conservative work reservations, not an RSS limit or accuracy threshold."""

import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np

from src.ai_vision.preprocessing.giải_mã_ảnh import kích_thước_ảnh_nén, kích_thước_ảnh_trên_đĩa


def _profile_metadata(directory: Path) -> dict:
    manifest_path, arrays_path = directory / "setup.json", directory / "setup_arrays.npz"
    if manifest_path.stat().st_size > 1024 * 1024:
        raise ValueError("Metadata profile vượt giới hạn an toàn.")
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    with zipfile.ZipFile(arrays_path) as archive, archive.open("baseline.npy") as baseline:
        version = np.lib.format.read_magic(baseline)
        readers = {(1, 0): np.lib.format.read_array_header_1_0,
                   (2, 0): np.lib.format.read_array_header_2_0}
        if version not in readers:
            raise ValueError("Unsupported profile array header.")
        shape, _, dtype = readers[version](baseline, max_header_size=4096)
    if len(shape) != 3 or shape[2] != 3 or min(shape) < 1 or dtype != np.dtype(np.uint8):
        raise ValueError("Invalid profile baseline header.")
    pockets = manifest["pockets"]
    return {"profile_revision": hashlib.sha256(manifest_bytes).hexdigest(),
            "array_signature": [arrays_path.stat().st_mtime_ns, arrays_path.stat().st_size],
            "rectified_shape": list(shape), "pocket_count": len(pockets),
            "reference_count": sum(row.get("reference") is not None for row in pockets)}


def ước_lượng_ram_yêu_cầu(directory: Path, source: bytes, policy: dict) -> dict:
    """Inspect image/NPZ headers without decoding an image or loading profile arrays."""
    width, height = kích_thước_ảnh_nén(source, policy["input"]["max_decoded_pixels"])
    metadata = _profile_metadata(directory)
    h, w, _ = metadata["rectified_shape"]
    if h * w > policy["input"]["max_decoded_pixels"]:
        raise ValueError("Profile vượt giới hạn số pixel xử lý.")
    settings = policy["processing"]
    raw_factor = settings.get("estimated_bytes_per_raw_pixel", 32)
    rectified_factor = settings.get("estimated_bytes_per_rectified_pixel", 128)
    if (type(raw_factor) is not int or type(rectified_factor) is not int
            or raw_factor < 1 or rectified_factor < 1):
        raise ValueError("Memory estimation factors must be positive.")
    # Include transient raw buffers/features, core workspace and an estimated
    # cold prepared profile. Persistent cache/debug have separate budgets.
    raw_bytes = width * height * raw_factor
    reference_path = directory.parent / "registration_reference.jpg"
    reference_bytes = 0
    if reference_path.is_file():
        reference_size = kích_thước_ảnh_trên_đĩa(reference_path, policy["input"]["max_decoded_pixels"])
        reference_bytes = reference_size[0] * reference_size[1] * raw_factor + reference_path.stat().st_size
    workspace = h * w * rectified_factor
    profile_bytes = h * w * (22 + 2 * metadata["pocket_count"] + 2 * metadata["reference_count"])
    return {**metadata, "raw_size_wh": [width, height],
            "estimated_reference_bytes": reference_bytes,
            "estimated_work_bytes": len(source) + raw_bytes + workspace + profile_bytes + reference_bytes,
            "accounting": "CONSERVATIVE_ESTIMATE_NOT_MEASURED_RSS"}


def kiểm_tra_reservation(directory: Path, reservation: dict) -> None:
    current = _profile_metadata(directory)
    if any(current[key] != reservation[key] for key in current):
        raise ValueError("Profile thay đổi sau khi đặt ngân sách RAM; hãy chạy lại yêu cầu.")
