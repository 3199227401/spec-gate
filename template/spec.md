# `<System Name>` Specification

Replace bracketed placeholders with concrete, testable public facts. Verify with `python -m specgate lint <path/to/spec.md>`.

## Product Overview

`<System Name>` provides `<core capability summary>` through two public views: the programmatic `Service` API and the `run_cli` command-line entrypoint. Callers submit string identifiers and structured values, query persisted state, and receive deterministic return values or typed exceptions.

## Non-Goals

- This system does not provide authentication, authorization, or multi-tenant access control.
- This system does not persist data to remote network services or external databases.
- This system does not guarantee compatibility with upstream defaults when this specification declares different behavior.

## Example Workflows

### Workflow 1: Basic Create and Read

1. Initialize a fresh `Service` instance.
2. Call `put("item-1", "alpha")` to store a record.
3. Call `get("item-1")` and observe `"alpha"`.
4. Invoke `run_cli(["get", "item-1"], service)` and observe exit code `0` with stdout containing `"alpha"`.

### Workflow 2: Reject Invalid Input and Preserve State

1. Call `put("item-1", "alpha")` on a valid `Service` instance.
2. Call `put("", "beta")` with an empty key and observe `InvalidInputError`.
3. Call `get("item-1")` and observe `"alpha"`, confirming state remained intact.
4. Invoke `run_cli(["put", "", "beta"], service)` and observe a non-zero exit code with an error message on stderr.

## Capabilities

### C01: Record Storage and Retrieval

- When `put(key, value)` is called with a valid non-empty string key and non-null string value, the `Service` must store the mapping and returns `None`.
- When `put(key, value)` is called with an existing key, the `Service` shall overwrite the stored value with the new value and returns `None`.
- When `get(key)` is called for a present key, the `Service` returns the most recently stored string value.
- If `get(key)` is called for an absent key, the `Service` raises `KeyError`.
- When `snapshot()` is called, the `Service` returns a shallow copy dictionary equal to the current visible mappings; mutating the returned dictionary must not mutate `Service` state.

### C02: CLI View and Input Validation

- When `run_cli(argv, service)` receives `["put", key, value]` with valid arguments, it shall delegate to `service.put(key, value)` and returns exit code `0`.
- When `run_cli(argv, service)` receives `["get", key]` for an existing key, it shall print the value to stdout and returns exit code `0`.
- If `key` is empty, consists solely of whitespace, or is not a string, both `Service.put` and `Service.get` must raise `InvalidInputError`.
- If `run_cli(argv, service)` receives an invalid key, an unknown subcommand, or a missing argument count, it must not raise an unhandled exception and shall return exit code `2`.
- If `run_cli(argv, service)` requests a missing key, it must leave `service` state unchanged and shall return exit code `1`.

## State Model

- The `Service` maintains an initially empty key-value mapping from validated string keys to string values.
- A successful `put(key, value)` transitions the mapping state by inserting or replacing the single entry for `key`.
- A read operation (`get` or `snapshot`) must not alter the stored mapping state.
- Any failed operation raising `InvalidInputError` or `KeyError` must leave the mapping state identical to its state immediately before the call.

## Error Handling

- `ServiceError` is the base exception class for domain errors raised by this module.
- `InvalidInputError` (subclass of `ServiceError`) raises whenever `key` is not a `str`, is empty, or contains only whitespace, or when `value` is not a `str`.
- `KeyError` raises when `get(key)` targets a valid key that is absent from the current mapping.
- `run_cli(argv, service)` catches `InvalidInputError` and invalid command syntax and returns exit code `2`; it catches `KeyError` and returns exit code `1`.

## Cross-View Invariants

1. Every key accepted by `Service.put` must be accepted identically by `run_cli(["put", key, value], service)`.
2. Every key rejected with `InvalidInputError` by `Service` must cause `run_cli` to return exit code `2` without mutating state.
3. Calling `get(key)` via `Service` immediately after a successful `run_cli(["put", key, value], service)` must return `value`.
4. Calling `run_cli(["get", key], service)` immediately after a successful `Service.put(key, value)` must print `value` and return exit code `0`.
5. Failed operations across both views must never create partial writes or corrupt existing entries returned by `snapshot()`.

## Public API

```python
from service_pkg import (
    Service,
    ServiceError,
    InvalidInputError,
    run_cli,
)
```

- `Service()`: creates an empty service instance with methods `put(key: str, value: str) -> None`, `get(key: str) -> str`, and `snapshot() -> dict[str, str]`.
- `ServiceError(Exception)`: base domain exception.
- `InvalidInputError(ServiceError)`: raised on invalid key or value inputs.
- `run_cli(argv: list[str], service: Service) -> int`: CLI view returning process exit status (`0`, `1`, or `2`).
