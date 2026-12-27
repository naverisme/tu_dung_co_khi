"""Optional persistent core process; terminate native work on a hard deadline."""

import multiprocessing
from pathlib import Path
import threading

from .hàng_đợi import HàngĐợiGiớiHạn


def _runtime_worker(connection, root: str, policy: dict):
    # No application/main import, inventory service, renderer or PLC in this process.
    from .dịch_vụ import DịchVụThịGiác
    from .kho_profile import KhoProfile
    from .quan_sát import QuanSátHiệuNăng
    from .sổ_yêu_cầu import SổYêuCầu
    runtime = object.__new__(DịchVụThịGiác)
    runtime.root, runtime.policy = Path(root), policy
    runtime.cache = KhoProfile(**policy["cache"])
    runtime.journal = SổYêuCầu(runtime.root / "_runtime.sqlite3")
    runtime.telemetry = QuanSátHiệuNăng()
    try:
        while True:
            message = connection.recv()
            if message is None:
                return
            job_id, args, wait_ms = message
            try:
                payload, evidence = runtime._compute(*args, queue_wait_ms=wait_ms)
                payload["report"]["trace"]["worker_cache"] = runtime.cache.metrics()
                connection.send((job_id, True, (payload, evidence)))
            except Exception as error:
                connection.send((job_id, False, str(error)))
    except (EOFError, BrokenPipeError, OSError):
        return
    finally:
        connection.close()


class HàngĐợiCáchLy:
    """One persistent process, bounded submissions and request-specific termination."""
    def __init__(self, root: Path, policy: dict, max_pending: int = 2, worker_target=None):
        self.root, self.policy = str(root), policy
        self.worker_target = worker_target or _runtime_worker
        self.queue = HàngĐợiGiớiHạn(1, max_pending, policy.get("processing", {}).get("max_work_bytes", 1073741824))
        self.context = multiprocessing.get_context("spawn")
        self.lock = threading.Lock()
        self.process = self.connection = None
        self.current_job = None
        self.next_job = 0
        self.closed = False

    def submit(self, function, *args, retained_bytes: int = 0):
        # The only production callable is the numerical runtime; no arbitrary remote function execution.
        with self.lock:
            if self.closed:
                raise RuntimeError("Isolated queue is closed.")
            self.next_job += 1
            job_id = self.next_job
        future = self.queue.submit(self._execute, job_id, args, retained_bytes=retained_bytes)
        future.vision_job_id = job_id
        return future

    def _execute(self, job_id, args, queue_wait_ms: float = 0):
        with self.lock:
            if self.closed:
                raise RuntimeError("Isolated queue is closed.")
            if self.process is None or not self.process.is_alive():
                self._stop_locked()
                parent, child = self.context.Pipe()
                self.process = self.context.Process(target=self.worker_target,
                    args=(child, self.root, self.policy), daemon=True, name="vision-numerical-core")
                self.process.start()
                child.close()
                self.connection = parent
            connection = self.connection
            self.current_job = job_id
        try:
            connection.send((job_id, args, queue_wait_ms))
            received_id, success, value = connection.recv()
            if received_id != job_id:
                raise RuntimeError("Isolated worker returned a stale job.")
            if not success:
                raise ValueError(value)
            return value
        except (EOFError, OSError) as error:
            raise RuntimeError("Core process was terminated or failed; no late result accepted.") from error
        finally:
            with self.lock:
                if self.current_job == job_id:
                    self.current_job = None

    def cancel_job(self, future) -> None:
        if future.cancel():
            return
        with self.lock:
            if self.current_job == getattr(future, "vision_job_id", None):
                self._stop_locked()

    def _stop_locked(self):
        if self.process is not None:
            if self.process.is_alive():
                self.process.terminate()
            self.process.join(timeout=2)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(timeout=2)
            self.process.close()
            self.process = None
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def metrics(self) -> dict:
        with self.lock:
            process_alive = self.process is not None and self.process.is_alive()
            pid = self.process.pid if process_alive else None
        worker_rss = None
        if pid:
            try:
                import psutil
            except ImportError:
                pass
            else:
                try:
                    worker_rss = int(psutil.Process(pid).memory_info().rss)
                except (OSError, psutil.Error):
                    pass
        return {**self.queue.metrics(), "backend": "isolated_process", "process_alive": process_alive,
                "worker_pid": pid, "worker_rss_snapshot_bytes": worker_rss}

    def close(self) -> None:
        with self.lock:
            self.closed = True
            self._stop_locked()
        self.queue.close()
