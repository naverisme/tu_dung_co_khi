"""Legacy services initialize only when their explicitly legacy APIs are used."""

import threading


class ThànhPhầnTrìHoãn:
    def __init__(self, factory):
        self._factory = factory
        self._instance = None
        self._lock = threading.Lock()

    def __getattr__(self, name):
        with self._lock:
            if self._instance is None:
                self._instance = self._factory()
            instance = self._instance
        return getattr(instance, name)
