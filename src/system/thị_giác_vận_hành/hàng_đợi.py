"""Bounded CPU jobs; late jobs retain their slot until they actually finish."""

from concurrent.futures import ThreadPoolExecutor
import threading
from time import perf_counter


class HàngĐợiĐầy(RuntimeError):
    pass


class HàngĐợiGiớiHạn:
    def __init__(self, workers: int, max_pending: int, max_bytes: int = 0):
        if workers < 1 or max_pending < workers or max_bytes < 0:
            raise ValueError("Invalid bounded worker configuration.")
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="vision")
        self._slots = threading.BoundedSemaphore(max_pending)
        self._lock = threading.Lock()
        self._bytes = 0
        self._active = 0
        self._max_bytes = max_bytes

    def submit(self, function, *args, retained_bytes: int = 0):
        if retained_bytes < 0:
            raise ValueError("Invalid job memory size.")
        if not self._slots.acquire(blocking=False):
            raise HàngĐợiĐầy("Hàng đợi đầy; hãy thử lại sau khi yêu cầu trước hoàn tất.")
        with self._lock:
            if self._max_bytes and self._bytes + retained_bytes > self._max_bytes:
                self._slots.release()
                raise HàngĐợiĐầy("Vượt ngân sách RAM của hàng đợi; chờ yêu cầu đang chạy hoàn tất.")
            self._bytes += retained_bytes
            self._active += 1
        submitted = perf_counter()

        def release(_=None):
            with self._lock:
                self._bytes -= retained_bytes
                self._active -= 1
            self._slots.release()

        def execute():
            return function(*args, queue_wait_ms=(perf_counter() - submitted) * 1000)

        try:
            future = self._executor.submit(execute)
        except BaseException:
            release()
            raise
        future.add_done_callback(release)
        return future

    def metrics(self) -> dict:
        with self._lock:
            return {"pending_jobs": self._active, "retained_job_bytes": self._bytes}

    def close(self) -> None:
        self._executor.shutdown(wait=True, cancel_futures=True)
