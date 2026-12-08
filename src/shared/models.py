from __future__ import annotations

from dataclasses import dataclass

VALID_KEY_SIZES = frozenset((32, 64))
MAX_KEY_ID_LENGTH = 1024


@dataclass(frozen=True)
class KeyResponse:
    file_id: str
    key: str
    key_size: int


@dataclass(frozen=True)
class SharedKeyResponse:
    key_name: str
    key: str
    key_size: int
