"""Software sequence/watchdog contract, independent of any PLC register map."""

import math


class PhiênLiênĐộng:
    def __init__(self, watchdog_seconds: float = 5):
        if not math.isfinite(watchdog_seconds) or watchdog_seconds <= 0:
            raise ValueError("Invalid watchdog.")
        self.watchdog_seconds = watchdog_seconds
        self.sequence = -1
        self.pending = None
        self.last_heartbeat = None
        self.last_time = None

    def _time(self, now):
        if not math.isfinite(now) or (self.last_time is not None and now < self.last_time):
            raise ValueError("Monotonic time required.")
        self.last_time = now

    def heartbeat(self, now: float):
        self._time(now)
        self.last_heartbeat = now

    def request(self, sequence: int, now: float):
        self._time(now)
        if not isinstance(sequence, int) or isinstance(sequence, bool) or self.pending is not None or sequence <= self.sequence:
            raise ValueError("Pending or stale PLC request.")
        self.sequence, self.pending = sequence, {"sequence": sequence, "requested": now, "published": False}

    def publish(self, sequence: int, result: dict, now: float):
        self._time(now)
        if not self.pending or sequence != self.pending["sequence"] or self.pending["published"]:
            raise ValueError("No matching pending result.")
        if (self.last_heartbeat is None or now - self.last_heartbeat > self.watchdog_seconds
                or now - self.pending["requested"] > self.watchdog_seconds):
            return {"authorized": False, "state": "WATCHDOG_EXPIRED"}
        if result.get("production_ready") is not True or result.get("authorized") is not True:
            return {"authorized": False, "state": "RESULT_NOT_AUTHORIZED"}
        self.pending["published"] = True
        return {"authorized": True, "sequence": sequence, "state": "WAIT_ACK"}

    def acknowledge(self, sequence: int, now: float):
        self._time(now)
        if not self.pending or not self.pending["published"] or sequence != self.pending["sequence"]:
            raise ValueError("Stale/mismatched PLC acknowledgement.")
        if now - self.pending["requested"] > self.watchdog_seconds:
            self.pending = None
            return {"authorized": False, "state": "ACK_TIMEOUT"}
        self.pending = None
        return {"state": "ACKNOWLEDGED", "sequence": sequence}

    def expire(self, now: float) -> dict:
        self._time(now)
        failed = (self.last_heartbeat is None or now - self.last_heartbeat > self.watchdog_seconds
                  or self.pending is not None and now - self.pending["requested"] > self.watchdog_seconds)
        if failed:
            self.pending = None
        return {"authorized": False, "state": "WATCHDOG_EXPIRED" if failed else "WAITING"}
