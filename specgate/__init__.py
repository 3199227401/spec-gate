"""spec-gate: Zero-dependency Spec-Driven Evaluation Gate."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, TypeVar

__version__ = "0.1.0"

VALID_KINDS = frozenset({"atomic", "integration"})

_F = TypeVar("_F", bound=Callable[..., Any])


def capability(
    cap_id: str,
    *,
    kind: str = "atomic",
    depends_on: Iterable[str] = (),
) -> Callable[[_F], _F]:
    """Tag a test function or method with SpecGate capability metadata.

    Attributes attached to the decorated callable:
        _specgate_capability: Capability identifier (e.g., "C01").
        _specgate_kind: Test kind, either "atomic" or "integration".
        _specgate_depends_on: Tuple of bare atomic test method names.
    """
    if not isinstance(cap_id, str) or not cap_id.strip():
        raise ValueError("capability cap_id must be a non-empty string")
    if kind not in VALID_KINDS:
        allowed = ", ".join(sorted(VALID_KINDS))
        raise ValueError(f"invalid capability kind {kind!r}; expected one of: {allowed}")
    deps = tuple(depends_on)
    if not all(isinstance(item, str) and item.strip() for item in deps):
        raise ValueError("depends_on entries must be non-empty strings")

    def decorator(func: _F) -> _F:
        setattr(func, "_specgate_capability", cap_id.strip())
        setattr(func, "_specgate_kind", kind)
        setattr(func, "_specgate_depends_on", deps)
        return func

    return decorator


__all__ = ["VALID_KINDS", "__version__", "capability"]
