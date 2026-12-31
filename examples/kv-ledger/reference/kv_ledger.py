"""Reference implementation of kv_ledger."""

from __future__ import annotations

import json
import re
from typing import Any

_KEY_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_INT_RE = re.compile(r"^-?\d+$")


class LedgerError(Exception):
    """Base exception for kv_ledger errors."""


class InvalidKeyError(LedgerError):
    """Raised when a key violates the key domain contract."""


class TransactionError(LedgerError):
    """Raised on invalid transaction lifecycle transitions."""


def _validate_key(key: Any) -> str:
    if not isinstance(key, str) or not _KEY_RE.match(key):
        raise InvalidKeyError(f"invalid key: {key!r}")
    return key


def _validate_value(value: Any) -> int | str:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise LedgerError(f"invalid value type: {type(value).__name__}")
    return value


class Ledger:
    """In-memory transactional key-value ledger."""

    def __init__(self, initial: dict[str, int | str] | None = None) -> None:
        self._store: dict[str, int | str] = {}
        self._tx_backup: dict[str, int | str] | None = None
        if initial is not None:
            validated: dict[str, int | str] = {}
            for k, v in initial.items():
                validated[_validate_key(k)] = _validate_value(v)
            self._store = validated

    def put(self, key: str, value: int | str) -> None:
        k = _validate_key(key)
        v = _validate_value(value)
        self._store[k] = v

    def get(self, key: str, default: int | str | None = None) -> int | str | None:
        k = _validate_key(key)
        return self._store.get(k, default)

    def delete(self, key: str) -> bool:
        k = _validate_key(key)
        if k in self._store:
            del self._store[k]
            return True
        return False

    def exists(self, key: str) -> bool:
        k = _validate_key(key)
        return k in self._store

    def snapshot(self) -> dict[str, int | str]:
        return dict(self._store)

    def begin(self) -> None:
        if self._tx_backup is not None:
            raise TransactionError("transaction already active")
        self._tx_backup = dict(self._store)

    def commit(self) -> None:
        if self._tx_backup is None:
            raise TransactionError("no active transaction to commit")
        self._tx_backup = None

    def rollback(self) -> None:
        if self._tx_backup is None:
            raise TransactionError("no active transaction to rollback")
        self._store = self._tx_backup
        self._tx_backup = None

    def in_transaction(self) -> bool:
        return self._tx_backup is not None

    def apply_batch(self, ops: list[tuple[Any, ...]] | tuple[tuple[Any, ...], ...]) -> int:
        started_tx = False
        savepoint = dict(self._store)
        if not self.in_transaction():
            self.begin()
            started_tx = True

        count = 0
        try:
            for op in ops:
                if not isinstance(op, (tuple, list)) or not op:
                    raise LedgerError(f"invalid batch operation: {op!r}")
                opcode = op[0]
                if opcode == "put":
                    if len(op) != 3:
                        raise LedgerError(f"put operation expects 3 elements, got {len(op)}")
                    self.put(op[1], op[2])
                elif opcode == "delete":
                    if len(op) != 2:
                        raise LedgerError(f"delete operation expects 2 elements, got {len(op)}")
                    self.delete(op[1])
                else:
                    raise LedgerError(f"unknown batch opcode: {opcode!r}")
                count += 1
        except Exception:
            if started_tx:
                self.rollback()
            else:
                self._store = savepoint
            raise

        if started_tx:
            self.commit()
        return count


def _parse_cli_value(raw: str) -> int | str:
    if _INT_RE.match(raw):
        return int(raw)
    return raw


def run_cli(argv: list[str], ledger: Ledger | None = None) -> tuple[int, str]:
    """Execute a CLI command against the given Ledger."""
    target = ledger if ledger is not None else Ledger()
    if not argv:
        return (2, "USAGE: put <k> <v> | get <k> | delete <k> | snapshot | batch <json>")

    cmd = argv[0]
    try:
        if cmd == "put":
            if len(argv) != 3:
                return (2, "USAGE: put <key> <value>")
            value = _parse_cli_value(argv[2])
            target.put(argv[1], value)
            return (0, f"OK {argv[1]}={value}")

        if cmd == "get":
            if len(argv) != 2:
                return (2, "USAGE: get <key>")
            sentinel = object()
            value = target.get(argv[1], sentinel)  # type: ignore[arg-type]
            if value is sentinel:
                return (1, f"NOT_FOUND {argv[1]}")
            return (0, str(value))

        if cmd == "delete":
            if len(argv) != 2:
                return (2, "USAGE: delete <key>")
            if target.delete(argv[1]):
                return (0, f"DELETED {argv[1]}")
            return (1, f"NOT_FOUND {argv[1]}")

        if cmd == "snapshot":
            if len(argv) != 1:
                return (2, "USAGE: snapshot")
            return (0, json.dumps(target.snapshot(), sort_keys=True))

        if cmd == "batch":
            if len(argv) != 2:
                return (2, "USAGE: batch <json_ops>")
            ops = json.loads(argv[1])
            if not isinstance(ops, list):
                return (1, "ERROR batch payload must be a JSON list")
            count = target.apply_batch(ops)
            return (0, f"OK {count}")

        return (2, f"USAGE: unknown command {cmd!r}")
    except (LedgerError, json.JSONDecodeError) as exc:
        return (1, f"ERROR {exc}")
