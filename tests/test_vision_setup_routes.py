"""Geometry-focused checks for user-picked corner transfer (no sample images)."""

import hashlib
import json

import cv2
import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.system.app import vision_setup_routes
from src.system.app.vision_setup_identity import accepted_runs_for_tray
from src.system.app.vision_setup_routes import _transfer_corners
from src.ai_vision.các_mô_đun.đăng_ký_góc_khay import _corner_consensus


def test_rejected_interior_fit_cannot_veto_two_agreeing_reliable_fits():
    corners = np.array([[10, 10], [110, 10], [110, 90], [10, 90]], dtype=np.float32)
    near = {"name": "near_tray", "mapped": corners, "accepted": True,
            "inliers": 343, "inlier_ratio": 0.8}
    whole = {"name": "whole_scene", "mapped": corners + 2, "accepted": True,
             "inliers": 1136, "inlier_ratio": 0.9}
    interior = {"name": "tray_interior", "mapped": corners + 300,
                "accepted": False, "inliers": 45, "inlier_ratio": 0.45}

    gaps, consistent, agreeing = _corner_consensus(
        near, {item["name"]: item for item in (near, whole, interior)}, 8.0)

    assert consistent
    assert set(agreeing) == {"near_tray", "whole_scene"}
    assert gaps["tray_interior"] > 300


def test_reliable_corner_estimates_still_reject_conflicting_geometry():
    corners = np.array([[10, 10], [110, 10], [110, 90], [10, 90]], dtype=np.float32)
    near = {"name": "near_tray", "mapped": corners, "accepted": True,
            "inliers": 200, "inlier_ratio": 0.8}
    whole = {"name": "whole_scene", "mapped": corners + 30, "accepted": True,
             "inliers": 250, "inlier_ratio": 0.8}

    _, consistent, agreeing = _corner_consensus(
        near, {item["name"]: item for item in (near, whole)}, 8.0)

    assert not consistent
    assert agreeing == ["near_tray"]


def test_empty_tray_corners_transfer_to_full_frame_with_feature_homography():
    rng = np.random.default_rng(321)
    empty = rng.integers(0, 256, (480, 640, 3), dtype=np.uint8)
    corners = np.array([[90, 55], [550, 65], [570, 425], [75, 410]], dtype=np.float32)
    target_corners = np.array([[105, 68], [560, 49], [582, 409], [92, 427]], dtype=np.float32)
    transform = cv2.getPerspectiveTransform(corners, target_corners)
    occupied = cv2.warpPerspective(empty, transform, (640, 480))
    # An inserted object occludes tray texture, as it will in an occupied setup image.
    cv2.rectangle(occupied, (260, 170), (380, 330), (25, 45, 180), thickness=-1)

    transferred, metrics, _ = _transfer_corners(empty, occupied, corners)

    assert metrics["accepted"]
    assert metrics["ransac_inliers"] >= 10
    json.dumps(metrics)
    assert np.max(np.linalg.norm(transferred - target_corners, axis=1)) < 5.0


def test_corner_transfer_rejects_unrelated_low_texture_images():
    empty = np.zeros((320, 480, 3), dtype=np.uint8)
    occupied = np.full_like(empty, 127)
    corners = np.array([[30, 30], [450, 30], [450, 290], [30, 290]], dtype=np.float32)

    try:
        _transfer_corners(empty, occupied, corners)
    except ValueError as error:
        assert "đặc trưng" in str(error) or "tham chiếu" in str(error)
    else:
        raise AssertionError("Feature matching must not invent tray corners for textureless inputs.")


def test_bright_tray_boundary_corrects_feature_bias_from_inserted_objects():
    rng = np.random.default_rng(710)
    empty = rng.integers(20, 85, (480, 640, 3), dtype=np.uint8)
    corners = np.array([[140, 85], [455, 90], [555, 410], [75, 420]], dtype=np.float32)
    cv2.fillPoly(empty, [corners.astype(np.int32)], (190, 190, 190))
    destination = corners + np.array([14, -9], dtype=np.float32)
    transform = cv2.getPerspectiveTransform(corners, destination)
    occupied = cv2.warpPerspective(empty, transform, (640, 480))
    cv2.rectangle(occupied, (230, 155), (425, 320), (15, 20, 35), -1)

    transferred, metrics, _ = _transfer_corners(empty, occupied, corners)

    assert metrics["accepted"]
    json.dumps(metrics)
    assert np.max(np.linalg.norm(transferred - destination, axis=1)) < 8.0


def test_setup_stages_uploaded_images_in_writable_workspace_and_cleans_up(monkeypatch, tmp_path):
    monkeypatch.setattr(vision_setup_routes, "RUNS_DIR", tmp_path)
    image = np.full((120, 180, 3), 130, np.uint8)
    ok, encoded = cv2.imencode(".png", image)
    assert ok
    corners = [[15, 15], [165, 15], [165, 105], [15, 105]]
    staged = []

    def inspect_staged_inputs(manifest_path, output_dir, policy_path):
        staged.append(manifest_path.parent)
        assert manifest_path.parent.parent == vision_setup_routes.RUNS_DIR
        assert (manifest_path.parent / "empty.jpg").read_bytes() == encoded.tobytes()
        assert (manifest_path.parent / "occupied.jpg").read_bytes() == encoded.tobytes()
        assert json.loads(manifest_path.read_text(encoding="utf-8"))["setup_id"] == "pytest_staging"
        raise ValueError("staging verified")

    monkeypatch.setattr(vision_setup_routes, "accepted_runs_for_tray", lambda *_: [])
    monkeypatch.setattr(vision_setup_routes, "run_setup_pipeline", inspect_staged_inputs)
    app = FastAPI()
    app.include_router(vision_setup_routes.router)
    response = TestClient(app).post("/api/vision-setup/run", data={
        "setup_id": "pytest_staging", "empty_corners_json": json.dumps(corners),
        "occupied_corners_json": json.dumps(corners),
        "pockets_json": json.dumps([{"id": "hoc_1", "polygon_uv": [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8]]}]),
    }, files={"empty_image": ("empty.png", encoded.tobytes(), "image/png"),
              "occupied_image": ("full.png", encoded.tobytes(), "image/png")})
    assert response.status_code == 400
    assert response.json()["detail"] == "staging verified"
    assert len(staged) == 1
    assert not staged[0].exists()


def test_accepted_tray_id_is_unique_but_rejected_attempt_can_be_retried(tmp_path, monkeypatch):
    accepted = tmp_path / ("a" * 32)
    accepted.mkdir()
    (accepted / "result.json").write_text(json.dumps({"setup_id": "Khay Búa", "setup_accepted": True}), encoding="utf-8")
    rejected = tmp_path / ("b" * 32)
    rejected.mkdir()
    (rejected / "result.json").write_text(json.dumps({"setup_id": "khay khác", "setup_accepted": False}), encoding="utf-8")
    monkeypatch.setattr(vision_setup_routes, "RUNS_DIR", tmp_path)

    assert accepted_runs_for_tray(tmp_path, "khay búa") == [accepted.name]
    assert accepted_runs_for_tray(tmp_path, "khay khác") == []
    app = FastAPI()
    app.include_router(vision_setup_routes.router)
    response = TestClient(app).post("/api/vision-setup/run", data={
        "setup_id": "  KHAY BÚA  ", "empty_corners_json": "[]", "occupied_corners_json": "[]", "pockets_json": "[]",
    }, files={"empty_image": ("empty.jpg", b"x"), "occupied_image": ("full.jpg", b"x")})
    assert response.status_code == 409
    assert "đã được dùng" in response.json()["detail"]


def test_reupload_exact_setup_photo_recovers_corners_without_saved_reference(tmp_path, monkeypatch):
    run_id = "c" * 32
    folder = tmp_path / run_id
    folder.mkdir()
    image = np.full((180, 240, 3), 75, np.uint8)
    ok, encoded = cv2.imencode(".png", image)
    assert ok
    source_bytes = encoded.tobytes()
    corners = [[20, 20], [220, 20], [220, 160], [20, 160]]
    report = {"setup_id": "khay_01", "setup_accepted": True,
              "source_hashes": {"occupied_full": hashlib.sha256(source_bytes).hexdigest()},
              "tray_corners_raw_tl_tr_br_bl": {"occupied": corners}}
    (folder / "result.json").write_text(json.dumps(report), encoding="utf-8")
    monkeypatch.setattr(vision_setup_routes, "RUNS_DIR", tmp_path)
    app = FastAPI()
    app.include_router(vision_setup_routes.router)
    client = TestClient(app)
    response = client.post("/api/vision-setup/reference-corners", data={"run_id": run_id, "tray_id": "khay_01"},
                           files={"inspection_image": ("same.png", source_bytes, "image/png")})
    assert response.status_code == 200
    assert response.json()["inspection_corners"] == corners
    assert response.json()["metrics"]["method"] == "EXACT_SETUP_IMAGE_HASH"
    wrong = client.post("/api/vision-setup/reference-corners", data={"run_id": run_id, "tray_id": "khay_02"},
                        files={"inspection_image": ("same.png", source_bytes, "image/png")})
    assert wrong.status_code == 400
    assert "không khớp" in wrong.json()["detail"]

    other_run_id = "d" * 32
    other_folder = tmp_path / other_run_id
    other_folder.mkdir()
    (other_folder / "result.json").write_text(json.dumps({"setup_id": "khay_02", "setup_accepted": True}), encoding="utf-8")
    mixed = client.post("/api/vision-setup/reference-corners", data={"run_id": other_run_id, "tray_id": "khay_02"},
                        files={"inspection_image": ("same.png", source_bytes, "image/png")})
    assert mixed.status_code == 400
    assert "khay_01" in mixed.json()["detail"]
    assert run_id[:8] in mixed.json()["detail"]
