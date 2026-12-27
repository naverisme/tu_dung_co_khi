"""Bounded observation jobs: publish core before evidence I/O or rendering."""

from collections import OrderedDict
from copy import deepcopy
import json
import threading
from time import perf_counter

from .hàng_đợi import HàngĐợiGiớiHạn, HàngĐợiĐầy
from .sổ_yêu_cầu import XungĐộtYêuCầu


class QuanSátYêuCầu:
    def __init__(self, runner, workers: int, max_pending: int,
                 max_records: int = 32, max_record_bytes: int = 33554432,
                 max_input_bytes: int = 134217728):
        if min(max_records, max_record_bytes, max_input_bytes) < 1:
            raise ValueError("Observation budgets must be positive.")
        self.runner = runner
        self.queue = HàngĐợiGiớiHạn(workers, max_pending, max_input_bytes)
        self.max_records, self.max_record_bytes = max_records, max_record_bytes
        self.records = OrderedDict()
        self.lock = threading.RLock()

    def _trim(self):
        while len(self.records) >= self.max_records:
            key = next((key for key, row in self.records.items()
                        if row["auxiliary"]["status"] in {"COMPLETED", "FAILED", "ABORTED_SHUTDOWN"}), None)
            if key is None:
                raise HàngĐợiĐầy("Kho trạng thái quan sát đầy; chờ yêu cầu hiện tại hoàn tất.")
            self.records.pop(key)

    def start(self, request_id: str, fingerprint: str, arguments: dict) -> dict:
        with self.lock:
            previous = self.records.get(request_id)
            if previous:
                if previous["fingerprint"] != fingerprint:
                    raise XungĐộtYêuCầu("Request ID đã dùng với input khác.")
                return {"request_id": request_id, "accepted": True, "observation_replay": True}
            self._trim()
            self.records[request_id] = {"request_id": request_id, "fingerprint": fingerprint,
                "core": {"status": "QUEUED", "result": None},
                "auxiliary": {"status": "WAITING_FOR_CORE"}, "created": perf_counter()}
            try:
                future = self.queue.submit(self._execute, request_id, arguments,
                                           retained_bytes=len(arguments["source"]) + len(arguments.get("empty_source", b"")))
            except BaseException:
                self.records.pop(request_id, None)
                raise
            future.add_done_callback(lambda job: self._cancel(request_id) if job.cancelled() else None)
        return {"request_id": request_id, "accepted": True, "observation_replay": False}

    def _publish(self, request_id: str, payload: dict):
        snapshot = deepcopy(payload)
        # This report is numeric only; native pixel buffers never enter this store.
        size = len(json.dumps(snapshot, ensure_ascii=False, allow_nan=False).encode("utf-8"))
        with self.lock:
            used = sum(row.get("bytes", 0) for row in self.records.values())
            for key in list(self.records):
                if used + size <= self.max_record_bytes:
                    break
                row = self.records[key]
                if key != request_id and row["auxiliary"]["status"] in {"COMPLETED", "FAILED", "ABORTED_SHUTDOWN"}:
                    used -= row.get("bytes", 0)
                    self.records.pop(key)
            if used + size > self.max_record_bytes:
                raise HàngĐợiĐầy("Kết quả vượt ngân sách RAM quan sát.")
            row = self.records[request_id]
            row["bytes"] = size
            row["core"] = {"status": "READY", "result": snapshot,
                           "ready_after_ms": (perf_counter() - row["created"]) * 1000}
            row["auxiliary"] = {"status": "PERSISTING", "evidence_saved": False}

    def _execute(self, request_id, arguments, queue_wait_ms=0):
        with self.lock:
            self.records[request_id]["core"]["status"] = "RUNNING"
        try:
            payload = self.runner(**arguments, on_core_ready=lambda result: self._publish(request_id, result))
            with self.lock:
                if self.records[request_id]["core"]["status"] != "READY":
                    self._publish(request_id, payload)  # Durable idempotent replay.
                self.records[request_id]["auxiliary"] = {"status": "COMPLETED", "evidence_saved": True,
                    "result_url": payload["result_url"],
                    "diagnostics_status_url": payload.get("diagnostics_status_url"),
                    "core_preview_url": payload["result_url"].replace("result.json", "core_preview.json"),
                    "ai_shadow_url": payload["result_url"].replace("result.json", "ai_shadow.json"),
                    "timing": payload.get("auxiliary_timing", {}),
                    "queue_wait_ms": queue_wait_ms}
                if payload.get("kind") == "setup":
                    self.records[request_id]["auxiliary"] = {"status": "COMPLETED", "evidence_saved": True,
                        "kind": "setup", "run_id": payload["run_id"], "result_url": payload["result_url"],
                        "images": payload["images"], "elapsed_ms": payload["elapsed_ms"],
                        "setup_accepted": payload["report"].get("setup_accepted", False)}
        except Exception as error:
            with self.lock:
                row = self.records[request_id]
                if row["core"]["status"] != "READY":
                    row["core"] = {"status": "FAILED", "result": None, "detail": str(error)}
                row["auxiliary"] = {"status": "FAILED", "evidence_saved": False, "detail": str(error)}

    def _cancel(self, request_id):
        with self.lock:
            row = self.records.get(request_id)
            if row:
                row["core"] = {"status": "ABORTED_SHUTDOWN", "result": None}
                row["auxiliary"] = {"status": "ABORTED_SHUTDOWN", "evidence_saved": False}

    def status(self, request_id: str, include_core: bool = True) -> dict | None:
        with self.lock:
            row = self.records.get(request_id)
            if row is None:
                return None
            result = {key: value for key, value in row.items() if key not in {"fingerprint", "created", "bytes"}}
            if not include_core:
                result["core"] = {key: value for key, value in row["core"].items() if key != "result"}
            return deepcopy(result)

    def metrics(self):
        with self.lock:
            return {**self.queue.metrics(), "records": len(self.records),
                    "retained_numeric_bytes": sum(row.get("bytes", 0) for row in self.records.values())}

    def close(self):
        self.queue.close()
