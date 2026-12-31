"""Interface-only stub for kv_ledger (raises NotImplementedError everywhere)."""

from __future__ import annotations

from typing import Any


class LedgerError(Exception):
    """Base exception for kv_ledger errors."""


class InvalidKeyError(LedgerError):
    """Raised when a key violates the key domain contract."""


class TransactionError(LedgerError):
    """Raised on invalid transaction lifecycle transitions."""


class Ledger:
    """Stub transactional key-value ledger."""

    def __init__(self, initial: dict[str, int | str] | None = None) -> None:
        raise NotImplementedError("stub")

    def put(self, key: str, value: int | str) -> None:
        raise NotImplementedError("stub")

    def get(self, key: str, default: int | str | None = None) -> int | str | None:
        raise NotImplementedError("stub")

    def delete(self, key: str) -> bool:
        raise NotImplementedError("stub")

    def exists(self, key: str) -> bool:
        raise NotImplementedError("stub")

    def snapshot(self) -> dict[str, int | str]:
        raise NotImplementedError("stub")

    def begin(self) -> None:
        raise NotImplementedError("stub")

    def commit(self) -> None:
        raise NotImplementedError("stub")

    def rollback(self) -> None:
        raise NotImplementedError("stub")

    def in_transaction(self) -> bool:
        raise NotImplementedError("stub")

    def apply_batch(self, ops: list[tuple[Any, ...]] | tuple[tuple[Any, ...], ...]) -> int:
        raise NotImplementedError("stub")


def run_cli(argv: list[str], ledger: Ledger | None = None) -> tuple[int, str]:
    raise NotImplementedError("stub")
