"""Single image/profile service for UI and operational adapters; no PLC writes."""

from concurrent.futures import TimeoutError
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from time import perf_counter
import uuid

import numpy as np

from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import kiểm_tra_theo_setup
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.đo_hiệu_năng import byte_mảng_giữ_lại, rss_hiện_tại
from src.ai_vision.preprocessing import TrayRectifier
from src.system.app.vision_setup_identity import normalize_tray_id, tray_id_key
from .hàng_đợi import HàngĐợiGiớiHạn, HàngĐợiĐầy
from .kho_profile import KhoProfile
from .quan_sát import QuanSátHiệuNăng
from .sổ_yêu_cầu import SổYêuCầu
from .tệp_nguyên_tử import ghi_json
from .ảnh_tạm import KhoẢnhTạm
from src.ai_vision.các_mô_đun.điều_phối_kiểm_tra.nhánh_ai import chạy_ai_quan_sát
from .ngân_sách_bằng_chứng import NgânSáchBằngChứng
from .quan_sát_yêu_cầu import QuanSátYêuCầu
from .ngân_sách_ram import ước_lượng_ram_yêu_cầu, kiểm_tra_reservation
from src.ai_vision.preprocessing.giải_mã_ảnh import giải_mã_ảnh_an_toàn, kích_thước_ảnh_nén


class HếtHạnXửLý(RuntimeError):
    pass


class DịchVụThịGiác:
    def __init__(self, root: Path, policy: dict):
        self.root, self.policy = root.resolve(), policy
        if (type(policy["processing"].get("max_work_bytes", 1073741824)) is not int
                or policy["processing"].get("max_work_bytes", 1073741824) < 1):
            raise ValueError("Core memory admission budget must be a positive integer.")
        self.cache = KhoProfile(**policy["cache"])
        self.journal = SổYêuCầu(self.root / "_runtime.sqlite3")
        self.budget = NgânSáchBằngChứng(self.journal, self.root, policy["evidence"]["max_run_bytes"])
        for folder in self.root.iterdir():
            if folder.is_dir() and len(folder.name) == 32 and (folder / "result.json").is_file():
                try:
                    record = json.loads((folder / "result.json").read_text(encoding="utf-8"))
                    if record.get("setup_accepted"):
                        self.journal.bind_sources(folder.name, tray_id_key(record["setup_id"]), record.get("source_hashes", {}))
                except (OSError, ValueError, KeyError):
                    continue
        backend = policy["processing"].get("backend", "thread")
        if backend == "isolated_process":
            from .tiến_trình_cách_ly import HàngĐợiCáchLy
            if policy["processing"]["workers"] != 1:
                raise ValueError("Isolated core currently supports exactly one persistent worker.")
            self.processing = HàngĐợiCáchLy(self.root, policy, policy["processing"]["max_pending"])
        elif backend == "thread":
            self.processing = HàngĐợiGiớiHạn(policy["processing"]["workers"], policy["processing"]["max_pending"],
                                            policy["processing"].get("max_work_bytes", 1073741824))
        else:
            raise ValueError("Unknown processing backend.")
        debug = policy["diagnostics"]
        self.diagnostics = HàngĐợiGiớiHạn(debug["workers"], debug["max_pending"], debug["max_retained_bytes"])
        self.telemetry = QuanSátHiệuNăng()
        self.inputs = KhoẢnhTạm()
        ai_policy = policy.get("ai_shadow", {})
        self.ai_jobs = HàngĐợiGiớiHạn(ai_policy.get("workers", 1), ai_policy.get("max_pending", 2), ai_policy.get("max_retained_bytes", 402653184))
        self.ai_adapter = None
        self.ai_error = None
        if ai_policy.get("enabled") and ai_policy.get("model"):
            try:
                from src.ai_vision.inspection.ai_phan_loai_onnx import BộPhânLoạiONNX
                self.ai_adapter = BộPhânLoạiONNX(ai_policy["model"], Path(__file__).resolve().parents[3])
            except Exception as error:
                self.ai_error = str(error)
        observe = policy.get("observation", {})
        self.observations = QuanSátYêuCầu(self.inspect, policy["processing"]["workers"],
            policy["processing"]["max_pending"], **observe)
        self.setup_observations = None

    @staticmethod
    def _fingerprint(setup_root, tray_id, source, corners, profile_revision, diagnostics, camera_id, frame_id):
        digest = hashlib.sha256(source)
        digest.update(json.dumps({"run": setup_root.name, "tray": tray_id,
            "corners": np.asarray(corners).tolist(), "revision": profile_revision,
            "diagnostics": diagnostics, "camera_id": camera_id, "frame_id": frame_id},
            sort_keys=True, allow_nan=False).encode())
        return digest.hexdigest()

    def start_inspection(self, **arguments) -> dict:
        arguments["source"] = bytes(arguments["source"])
        if arguments.get("corners") is not None:
            arguments["corners"] = np.asarray(arguments["corners"], np.float32).copy()
        arguments["setup_root"] = Path(arguments["setup_root"]).resolve()
        root = arguments["setup_root"]
        if root.parent != self.root or len(root.name) != 32 or any(c not in "0123456789abcdef" for c in root.name):
            raise ValueError("Profile path outside configured store.")
        if not arguments["source"] or len(arguments["source"]) > self.policy["input"]["max_upload_bytes"]:
            raise ValueError("Ảnh rỗng hoặc vượt giới hạn upload.")
        kích_thước_ảnh_nén(arguments["source"], self.policy["input"]["max_decoded_pixels"])
        arguments["request_id"] = normalize_tray_id(arguments.get("request_id") or uuid.uuid4().hex)
        arguments["camera_id"] = normalize_tray_id(arguments.get("camera_id", "browser-upload"))
        arguments["frame_id"] = normalize_tray_id(arguments["frame_id"]) if arguments.get("frame_id") else None
        arguments.setdefault("profile_revision", None)
        arguments.setdefault("diagnostics", "background")
        if arguments["diagnostics"] not in {"none", "background"}:
            raise ValueError("Chế độ chẩn đoán phải là none hoặc background.")
        signature = self._fingerprint(*(arguments[key] for key in ("setup_root", "tray_id", "source", "corners",
            "profile_revision", "diagnostics", "camera_id", "frame_id")))
        return self.observations.start(arguments["request_id"], signature, arguments)

    def inspect(self, setup_root: Path, tray_id: str, source: bytes, corners: np.ndarray,
                source_name: str | None, request_id: str | None = None,
                profile_revision: str | None = None, diagnostics: str = "background",
                camera_id: str = "browser-upload", frame_id: str | None = None,
                on_core_ready=None) -> dict:
        received_timestamp = datetime.now(timezone.utc).isoformat()
        request_started = perf_counter()
        if diagnostics not in ("none", "background"):
            raise ValueError("Chế độ chẩn đoán phải là none hoặc background.")
        setup_root = setup_root.resolve()
        if (setup_root.parent != self.root or len(setup_root.name) != 32
                or any(c not in "0123456789abcdef" for c in setup_root.name)):
            raise ValueError("Profile path must stay inside the configured runtime store.")
        request_id = normalize_tray_id(request_id or uuid.uuid4().hex)
        camera_id = normalize_tray_id(camera_id)
        frame_id = normalize_tray_id(frame_id) if frame_id else None
        if not source or len(source) > self.policy["input"]["max_upload_bytes"]:
            raise ValueError("Ảnh rỗng hoặc vượt giới hạn upload.")
        source_sha = hashlib.sha256(source).hexdigest()
        source_runs = self.journal.source_runs(source_sha)
        if source_runs and setup_root.name not in source_runs:
            raise ValueError("Ảnh là tham chiếu của setup khay khác; hãy chọn đúng profile khay.")
        signature = self._fingerprint(setup_root, tray_id, source, corners, profile_revision,
                                      diagnostics, camera_id, frame_id)
        inspection_id = uuid.uuid4().hex
        previous = self.journal.begin(request_id, signature, inspection_id)
        if previous is not None:
            return {**previous, "idempotent_replay": True}
        reserved = False
        output_dir = setup_root / "inspections" / inspection_id
        try:
            reservation = ước_lượng_ram_yêu_cầu(setup_root / "setup_reference", source, self.policy)
            future = self.processing.submit(self._compute, setup_root, tray_id, source, corners,
                source_name, request_id, inspection_id, profile_revision, diagnostics, camera_id, frame_id,
                reservation, retained_bytes=reservation["estimated_work_bytes"])
            payload, evidence = future.result(timeout=self.policy["processing"]["deadline_seconds"])
            payload["report"]["received_timestamp"] = received_timestamp
            if on_core_ready is not None:
                on_core_ready(payload)
            auxiliary_started = perf_counter()
            minimum = len(source) + len(json.dumps(payload["report"], ensure_ascii=False).encode("utf-8")) + 262144
            amount = max(minimum, self.policy["evidence"]["max_inspection_bytes"]) if diagnostics == "background" else minimum
            self.budget.reserve(inspection_id, amount)
            reserved = True
            output_dir.mkdir(parents=True, exist_ok=False)
            # Keep original immutable bytes without recompression or rendered labels.
            (output_dir / "source_image.bin").write_bytes(source)
            ghi_json(output_dir / "result.json", payload["report"])
            ghi_json(output_dir / "core_preview.json", {"status": "PENDING" if diagnostics == "background" else "DISABLED", "images": []})
            prepared, result, image, rectified, used_corners = evidence
            ai_policy = self.policy.get("ai_shadow", {})
            if ai_policy.get("enabled"):
                ghi_json(output_dir / "ai_shadow.json", {"status": "PENDING", "used_for_verdict": False})
                try:
                    ai_future = self.ai_jobs.submit(self._run_ai, prepared.setup, result, output_dir,
                        retained_bytes=byte_mảng_giữ_lại((prepared, result)))
                    ai_future.add_done_callback(lambda task: ghi_json(output_dir / "ai_shadow.json",
                        {"status": "ABORTED_SHUTDOWN", "used_for_verdict": False}) if task.cancelled() else None)
                except HàngĐợiĐầy as error:
                    ghi_json(output_dir / "ai_shadow.json", {"status": "SKIPPED_BUDGET", "detail": str(error), "used_for_verdict": False})
            else:
                ghi_json(output_dir / "ai_shadow.json", {"status": "DISABLED", "used_for_verdict": False})
            if diagnostics == "background":
                retained = byte_mảng_giữ_lại(evidence)
                status = {"status": "PENDING", "inspection_id": inspection_id}
                ghi_json(output_dir / "diagnostics.json", status)
                try:
                    debug_future = self.diagnostics.submit(self._render, prepared.setup, result, image, used_corners,
                        rectified, output_dir, retained_bytes=retained)
                    debug_future.add_done_callback(lambda task: self._cancelled_debug(output_dir) if task.cancelled() else None)
                except HàngĐợiĐầy as error:
                    ghi_json(output_dir / "diagnostics.json", {**status, "status": "SKIPPED_BUDGET", "detail": str(error)})
                    ghi_json(output_dir / "core_preview.json", {"status": "SKIPPED_BUDGET", "images": []})
                    self.budget.finalize(inspection_id, output_dir)
            else:
                ghi_json(output_dir / "diagnostics.json", {"status": "DISABLED", "inspection_id": inspection_id})
                self.budget.finalize(inspection_id, output_dir)
            payload["diagnostics_status_url"] = payload["result_url"].replace("result.json", "diagnostics.json")
            payload["auxiliary_timing"] = {"persistence_and_dispatch_ms": (perf_counter() - auxiliary_started) * 1000,
                "request_to_evidence_ms": (perf_counter() - request_started) * 1000}
            self.telemetry.add(payload["auxiliary_timing"])
            self.journal.finish(request_id, "COMPLETED", payload)
            return payload
        except TimeoutError as error:
            self.journal.finish(request_id, "TIMED_OUT")
            # Do not release capacity early: native OpenCV continues until return.
            if hasattr(self.processing, "cancel_job"):
                self.processing.cancel_job(future)
            else:
                future.cancel()
            raise HếtHạnXửLý("Hết thời gian xử lý; kết quả đến muộn bị bỏ, không cấp quyền PLC.") from error
        except BaseException:
            self.journal.finish(request_id, "FAILED")
            if reserved:
                self.budget.finalize(inspection_id, output_dir)
            raise

    def _compute(self, setup_root, tray_id, source, corners, source_name,
                 request_id, inspection_id, expected_revision, diagnostics, camera_id, frame_id,
                 reservation=None,
                 queue_wait_ms: float = 0):
        started = perf_counter()
        stages = {"queue_wait": queue_wait_ms}

        @contextmanager
        def measure(name):
            before = perf_counter()
            try:
                yield
            finally:
                stages[name] = (perf_counter() - before) * 1000

        with measure("profile_load"):
            if reservation is not None:
                kiểm_tra_reservation(setup_root / "setup_reference", reservation)
            profile, hit = self.cache.load(setup_root / "setup_reference", tray_id, expected_revision)
            prepared = profile.prepared
            context = profile.manifest.get("capture_context", {})
            if context.get("camera_id") and context["camera_id"] != camera_id:
                raise ValueError("Camera ID không khớp camera đã dùng setup.")
            if context.get("frame_id") and context["frame_id"] != frame_id:
                raise ValueError("Frame ID không khớp khung đã dùng setup.")
            stored_reference = profile.manifest.get("registration_reference", {})
            reference_path = setup_root / "registration_reference.jpg"
            if stored_reference.get("sha256") and (
                    not reference_path.is_file() or hashlib.sha256(reference_path.read_bytes()).hexdigest() != stored_reference["sha256"]):
                raise ValueError("Ảnh tham chiếu đã thay đổi hoặc bị hỏng; không dùng góc từ revision cũ.")
        with measure("decode"):
            image = giải_mã_ảnh_an_toàn(source, self.policy["input"]["max_decoded_pixels"])
        with measure("rectify"):
            registration = {"method": "EXPLICIT_CORNERS"}
            if corners is None:
                from src.ai_vision.các_mô_đun.đăng_ký_góc_khay import tham_chiếu_bốn_góc
                setup_report = json.loads((setup_root / "result.json").read_text(encoding="utf-8"))
                sha = hashlib.sha256(source).hexdigest()
                saved = setup_report.get("source_hashes", {})
                key = next((name for name, value in (("occupied", saved.get("occupied_full")),
                    ("empty", saved.get("empty"))) if value == sha), None)
                if key is not None:
                    corners = np.asarray(setup_report["tray_corners_raw_tl_tr_br_bl"][key], np.float32)
                    registration = {"method": "EXACT_SETUP_IMAGE_HASH", "setup_replay": True}
                else:
                    ref_path = setup_root / "registration_reference.jpg"
                    if not ref_path.is_file():
                        raise ValueError("Thiếu ảnh tham chiếu sạch; cần setup mới, không dùng artifact có viền/chữ.")
                    reference = giải_mã_ảnh_an_toàn(ref_path.read_bytes(), self.policy["input"]["max_decoded_pixels"])
                    corners, registration = tham_chiếu_bốn_góc(reference, image,
                        np.asarray(setup_report["registration_reference"]["tray_corners_raw_tl_tr_br_bl"], np.float32),
                        self.policy.get("localization", {}).get("method", "SIFT"))
                    if not registration["accepted"]:
                        raise ValueError("Tự định vị chưa đủ bằng chứng: " + ", ".join(registration["rejection_reasons"]))
            shape = prepared.setup.nền.ảnh_nền.shape
            rectification_image, rectification_corners = (profile.camera_normalizer.apply(image, corners)
                if profile.camera_normalizer else (image, corners))
            rectified = TrayRectifier((shape[1], shape[0])).rectify(rectification_image, rectification_corners)
        with measure("core"):
            result = kiểm_tra_theo_setup(prepared.setup, rectified.rectified_bgr, prepared.setup.id_setup,
                "chan_doan" if diagnostics == "background" else "van_hanh", prepared)
        source_sha = hashlib.sha256(source).hexdigest()
        stages["compute_total"] = (perf_counter() - started) * 1000
        self.telemetry.add(stages)
        report = {**result.báo_cáo, "schema_version": "vision_runtime_result.v1",
            "inspection_id": inspection_id, "request_id": request_id, "setup_run_id": setup_root.name,
            "tray_id": prepared.setup.id_setup, "profile_revision": profile.revision,
            "policy_revision": profile.policy_revision, "algorithm_revision": self.policy["algorithm_revision"],
            "source_image_name": source_name, "source_image_sha256": source_sha,
            "reference_capture_replay": setup_root.name in self.journal.source_runs(source_sha),
            "source_kind": "UPLOAD_NOT_VERIFIED_CAMERA_CAPTURE", "camera_id": camera_id, "frame_id": frame_id,
            "processed_timestamp": datetime.now(timezone.utc).isoformat(),
            "camera_binding_verified": bool(context.get("camera_id")),
            "lens_correction": "CALIBRATED_SOFTWARE_UNDISTORT" if profile.camera_normalizer else "NOT_CONFIGURED",
            "ai_shadow": {"mode": "SHADOW_ONLY", "used_for_verdict": False, "status_file": "ai_shadow.json"},
            "tray_corners_raw_tl_tr_br_bl": np.asarray(corners).tolist(),
            "registration": registration,
            "rectified_size_wh": [shape[1], shape[0]],
            "trace": {"server_stage_ms": stages, "cache_hit": hit, "rss_snapshot_bytes": rss_hiện_tại(),
                      "memory_admission": reservation,
                      "includes_upload_or_browser_render": False},
            "operational_decision": {"authorized": False, "plc_written": False,
                "reason": "EXPERIMENTAL_NOT_CALIBRATED", "transaction_applied": False},
            "evidence": {"source_file": "source_image.bin", "result_immutable": True},
            "artifacts": {"status_file": "diagnostics.json"}}
        # Render-only results do not overwrite the numerical report.
        url = f"/vision-setup-runs/{setup_root.name}/inspections/{inspection_id}/result.json"
        payload = {"success": True, "inspection_id": inspection_id, "request_id": request_id,
                   "report": report, "images": [], "result_url": url,
                   "elapsed_ms": stages["compute_total"] + queue_wait_ms}
        return payload, (prepared, result, image, rectified, corners)

    def transaction(self, setup_root: Path, tray_id: str, action: str, pocket_id: str,
                    before_source: bytes, after_source: bytes, before_corners=None, after_corners=None,
                    request_id: str | None = None, profile_revision: str | None = None,
                    operator_id: str | None = None, camera_id: str = "browser-upload", frame_id: str | None = None) -> dict:
        from .nghiệp_vụ import đối_soát_giao_dịch
        request_id = normalize_tray_id(request_id or uuid.uuid4().hex)
        if len(request_id) > 72 or action not in ("BORROW", "RETURN"):
            raise ValueError("Transaction requires BORROW/RETURN and request ID up to 72 characters.")
        profile, _ = self.cache.load(setup_root / "setup_reference", tray_id, profile_revision)
        if pocket_id not in profile.prepared.setup.masks_hốc:
            raise ValueError("Hốc giao dịch không thuộc profile khay.")
        fingerprint = hashlib.sha256(json.dumps({"action": action, "pocket": pocket_id,
            "revision": profile.revision, "operator": operator_id,
            "before": hashlib.sha256(before_source).hexdigest(), "after": hashlib.sha256(after_source).hexdigest(),
            "before_corners": np.asarray(before_corners).tolist(), "after_corners": np.asarray(after_corners).tolist(),
            "camera_id": camera_id, "frame_id": frame_id}, sort_keys=True, allow_nan=False).encode()).hexdigest()
        previous = self.journal.begin("tx:" + request_id, fingerprint, uuid.uuid4().hex)
        if previous is not None:
            return {**previous, "idempotent_replay": True}
        try:
            before = self.inspect(setup_root, tray_id, before_source, before_corners, "before-image",
                request_id + ".before", profile.revision, "none", camera_id, frame_id)
            after = self.inspect(setup_root, tray_id, after_source, after_corners, "after-image",
                request_id + ".after", profile.revision, "none", camera_id, frame_id)
            decision = đối_soát_giao_dịch(before["report"], after["report"], action, pocket_id)
            response = {"success": True, "request_id": request_id, "before": before, "after": after,
                        "decision": decision, "operator_id": operator_id, "operator_authenticated": False}
            self.journal.finish("tx:" + request_id, "COMPLETED", response)
            return response
        except BaseException:
            self.journal.finish("tx:" + request_id, "FAILED")
            raise

    def _render(self, setup, result, image, corners, rectified, output_dir, queue_wait_ms: float = 0):
        from .xuất_ảnh import xuất_chẩn_đoán
        started = perf_counter()
        base = f"/vision-setup-runs/{output_dir.parents[1].name}/inspections/{output_dir.name}"

        def publish_preview(files):
            ghi_json(output_dir / "core_preview.json", {"status": "READY",
                "images": [{"name": filename, "url": f"{base}/{filename}"} for filename in files]})

        try:
            manifest = xuất_chẩn_đoán(setup, result, image, corners, rectified, output_dir,
                self.policy["diagnostics"]["png_compression"], max(1, self.policy["evidence"]["max_inspection_bytes"]
                    - (output_dir / "source_image.bin").stat().st_size - 262144), on_preview_ready=publish_preview)
            images = [{"name": p.relative_to(output_dir).as_posix(),
                       "url": f"{base}/{p.relative_to(output_dir).as_posix()}"}
                      for p in sorted(output_dir.rglob("*.png"))]
            state = {"status": "COMPLETED", "images": images, **manifest,
                     "render_ms": (perf_counter() - started) * 1000, "queue_wait_ms": queue_wait_ms}
        except Exception as error:
            state = {"status": "FAILED", "detail": str(error), "images": [],
                     "render_ms": (perf_counter() - started) * 1000}
            preview_path = output_dir / "core_preview.json"
            if json.loads(preview_path.read_text(encoding="utf-8"))["status"] == "PENDING":
                ghi_json(preview_path, {"status": "FAILED", "images": [], "detail": str(error)})
        ghi_json(output_dir / "diagnostics.json", state)
        self.budget.finalize(output_dir.name, output_dir)
        self.telemetry.add({"debug_render": state["render_ms"]})

    def _cancelled_debug(self, output_dir):
        ghi_json(output_dir / "diagnostics.json", {"status": "ABORTED_SHUTDOWN", "images": []})
        ghi_json(output_dir / "core_preview.json", {"status": "ABORTED_SHUTDOWN", "images": []})
        self.budget.finalize(output_dir.name, output_dir)

    def metrics(self) -> dict:
        from src.ai_vision.các_mô_đun.đăng_ký_góc_khay import metrics_reference_cache
        processing = self.processing.metrics()
        processing.update({"estimated_active_work_bytes": processing["retained_job_bytes"],
                           "max_estimated_work_bytes": self.policy["processing"].get("max_work_bytes", 1073741824),
                           "memory_accounting": "CONSERVATIVE_ESTIMATE_NOT_MEASURED_RSS"})
        return {"algorithm_revision": self.policy["algorithm_revision"], "cache": self.cache.metrics(),
                "processing": processing, "diagnostics": self.diagnostics.metrics(),
                "localization_cache": metrics_reference_cache(), "rss_snapshot_bytes": rss_hiện_tại(),
                "timing": self.telemetry.summary(), "requests": self.journal.summary(),
                "input_cache": self.inputs.metrics(),
                "ai_jobs": self.ai_jobs.metrics(),
                "evidence_budget": self.budget.metrics(),
                "observation": self.observations.metrics(),
                "setup_observation": self.setup_observations.metrics() if self.setup_observations else None,
                "production_ready": False}

    def close(self) -> None:
        if self.setup_observations is not None:
            self.setup_observations.close()
        self.observations.close()
        self.processing.close()
        self.diagnostics.close()
        self.ai_jobs.close()

    def _run_ai(self, setup, result, output_dir, queue_wait_ms: float = 0):
        policy = self.policy.get("ai_shadow", {})
        shadow = chạy_ai_quan_sát(result, setup.masks_hốc, policy, self.ai_adapter)
        if self.ai_error:
            shadow["adapter_load_error"] = self.ai_error
        if shadow.get("elapsed_ms", 0) / 1000 > policy.get("deadline_seconds", 2):
            shadow = {"status": "TIMED_OUT", "predictions": [], "used_for_verdict": False,
                      "detail": "Late AI output discarded; native inference is not interruptible by a thread."}
        shadow["queue_wait_ms"] = queue_wait_ms
        ghi_json(output_dir / "ai_shadow.json", shadow)
