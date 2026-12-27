"""Identity hardware adapter placeholder (RFID / QR / PIN primary, optional sequential Face AI)."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class IdentityCredentials:
    """Normalized credential payload emitted by RFID, QR, or PIN input hardware."""

    method: str
    identifier: str
    pin: str | None = None


class IdentityReader(Protocol):
    """Contract for hardware readers added in Stage 1 of docs/LO_TRINH.md."""

    def read_credentials(self, timeout_s: float = 10.0) -> IdentityCredentials | None:
        ...
