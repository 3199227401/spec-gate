# kv_ledger Specification

## Product Overview

`kv_ledger` is an in-memory transactional key-value ledger providing two synchronized views over the same state: a programmatic `Ledger` API and a deterministic `run_cli(argv, ledger)` command interface.

## Non-Goals

- On-disk persistence, write-ahead logging, or crash recovery across processes.
- Concurrent multi-thread or multi-process locking.
- Nested named savepoints exposed as public CLI commands.

## Example Workflows

### Workflow 1: Basic Key-Value Lifecycle

1. Create a `Ledger` instance and insert `"balance"` with value `100`.
2. Read `"balance"` via `Ledger.get("balance")` and via `run_cli(["get", "balance"], ledger)`.
3. Capture a snapshot dictionary and confirm mutations after the snapshot do not alter it.

### Workflow 2: Atomic Batch Update with Rollback

1. Begin an explicit transaction or submit a batch containing a valid write followed by an invalid key.
2. Observe that `InvalidKeyError` is raised and the committed snapshot remains unchanged.
3. Confirm the ledger is no longer inside an uncommitted implicit transaction.

## Capabilities

### C01: Basic KV and Snapshot

- `Ledger(initial)` must validate every initial entry before storing it and must copy the input mapping so external mutation has no effect.
- `Ledger.put(key, value)` must validate both `key` and `value` and store `value` under `key`.
- `Ledger.get(key, default=None)` must validate `key` and return the stored value when present or `default` when absent.
- `Ledger.delete(key)` must validate `key`, remove the entry if present, and return `True` when removed or `False` when absent.
- `Ledger.exists(key)` must validate `key` and return `True` when the key is stored or `False` otherwise.
- `Ledger.snapshot()` must return a fresh dictionary copy containing all currently visible committed entries (or staged entries when called inside an active transaction).

### C02: Atomic Transactions and Rollback

- `Ledger.begin()` must start a transaction; calling `begin()` while a transaction is active raises `TransactionError`.
- `Ledger.commit()` must persist all staged writes atomically and end the transaction; calling `commit()` with no active transaction raises `TransactionError`.
- `Ledger.rollback()` must discard all staged writes and end the transaction; calling `rollback()` with no active transaction raises `TransactionError`.
- `Ledger.in_transaction()` returns `True` while a transaction is active and `False` otherwise.
- `Ledger.apply_batch(ops)` must execute each `("put", key, value)` and `("delete", key)` tuple atomically and return the count of applied operations. If any operation fails, `apply_batch` must restore the state prior to the batch and raise the underlying `LedgerError`. If no transaction was active before the call, `in_transaction()` must be `False` after `apply_batch` exits.

### C03: CLI/API Cross-View Validation and Error Semantics

- `run_cli(argv, ledger)` must validate command structure and return a `(exit_code, message)` tuple.
- `["put", key, raw_value]` must coerce `raw_value` matching `^-?\d+$` to `int` and otherwise store it as `str`, returning `(0, "OK <key>=<value>")` on success or `(1, "ERROR <reason>")` on `LedgerError`.
- `["get", key]` must validate `key` through the ledger, returning `(0, "<value>")` when present, `(1, "NOT_FOUND <key>")` when absent, or `(1, "ERROR <reason>")` on `InvalidKeyError`.
- `["delete", key]` must validate `key` through the ledger, returning `(0, "DELETED <key>")` when deleted, `(1, "NOT_FOUND <key>")` when absent, or `(1, "ERROR <reason>")` on `InvalidKeyError`.
- `["snapshot"]` returns `(0, <canonical_json>)` sorted by key matching `Ledger.snapshot()`.
- `["batch", json_ops]` must parse a JSON list of operation arrays and execute `Ledger.apply_batch`, returning `(0, "OK <count>")` on success or `(1, "ERROR <reason>")` on invalid JSON or `LedgerError`.
- Unknown commands, empty `argv`, or wrong argument counts must return `(2, "USAGE ...")`.

## State Model

- Key domain: every key must be a `str` of length `1..64` matching `^[A-Za-z0-9_.-]+$`. Whitespace, empty strings, non-strings, and characters outside that pattern are invalid.
- Value domain: every value must be an `int` (excluding `bool`) or a `str`.
- Transaction state: the ledger holds either committed state only (`in_transaction() == False`) or committed state plus an active staged overlay (`in_transaction() == True`).
- Snapshot isolation: the dictionary returned by `snapshot()` is detached from future `put`, `delete`, `commit`, and `rollback` operations.

## Error Handling

- `LedgerError` is the base exception class for all domain errors.
- `InvalidKeyError` (subclass of `LedgerError`) raises whenever a key fails the key domain rules.
- `TransactionError` (subclass of `LedgerError`) raises on invalid transaction lifecycle transitions (`begin` while active, `commit` without active transaction, `rollback` without active transaction).
- Invalid value types, malformed operation tuples, and unknown batch opcodes raise `LedgerError`.
- `run_cli` catches `LedgerError` (including `InvalidKeyError` and `TransactionError`) and JSON parsing errors and maps them to exit code `1` with an `"ERROR "` message prefix.

## Cross-View Invariants

1. Every key accepted or rejected by `Ledger.put`, `Ledger.get`, and `Ledger.delete` must be identically accepted or rejected by `run_cli` for `put`, `get`, and `delete`.
2. After any successful `run_cli(["put", key, val], ledger)`, `Ledger.get(key)` must equal the stored value encoded in the CLI response.
3. `json.loads(run_cli(["snapshot"], ledger)[1])` must equal `ledger.snapshot()` at every quiescent point.
4. Any failing `Ledger.apply_batch` or `run_cli(["batch", ...], ledger)` call must leave `ledger.snapshot()` bit-for-bit identical to the snapshot taken immediately before the call.
5. Mutating the dictionary returned by `ledger.snapshot()` or passed to `Ledger(initial)` must never alter observable state in either `Ledger` or `run_cli`.
6. After any `run_cli` call returning exit code `1` due to validation or batch failure, `ledger.snapshot()` must remain unchanged.

## Public API

```python
from kv_ledger import Ledger, LedgerError, InvalidKeyError, TransactionError, run_cli
```

- `Ledger(initial=None)` — transactional key-value store supporting `put`, `get`, `delete`, `exists`, `snapshot`, `begin`, `commit`, `rollback`, `in_transaction`, and `apply_batch`.
- `LedgerError`, `InvalidKeyError`, `TransactionError` — public exception hierarchy.
- `run_cli(argv, ledger=None)` — deterministic CLI command dispatcher returning `(exit_code, output)`.
