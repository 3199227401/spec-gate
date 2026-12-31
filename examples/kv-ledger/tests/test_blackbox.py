"""Independent black-box unittest suite for kv_ledger."""

from __future__ import annotations

import json
import unittest

from kv_ledger import InvalidKeyError, Ledger, LedgerError, TransactionError, run_cli
from specgate import capability


class TestKVLedgerBlackBox(unittest.TestCase):
    # --- C01: Basic KV and Snapshot ---

    @capability("C01", kind="atomic")
    def test_put_and_get(self) -> None:
        ledger = Ledger()
        self.assertIsNone(ledger.get("missing"))
        self.assertEqual(ledger.get("missing", "fallback"), "fallback")
        ledger.put("acct.1", 250)
        ledger.put("label", "checking")
        self.assertEqual(ledger.get("acct.1"), 250)
        self.assertEqual(ledger.get("label"), "checking")

    @capability("C01", kind="atomic")
    def test_delete_and_exists(self) -> None:
        ledger = Ledger()
        self.assertFalse(ledger.exists("alpha"))
        self.assertFalse(ledger.delete("alpha"))
        ledger.put("alpha", 10)
        self.assertTrue(ledger.exists("alpha"))
        self.assertTrue(ledger.delete("alpha"))
        self.assertFalse(ledger.exists("alpha"))
        self.assertFalse(ledger.delete("alpha"))

    @capability("C01", kind="atomic")
    def test_snapshot_isolation(self) -> None:
        ledger = Ledger()
        ledger.put("k1", 1)
        snap = ledger.snapshot()
        self.assertEqual(snap, {"k1": 1})
        snap["k1"] = 999
        snap["injected"] = 42
        self.assertEqual(ledger.get("k1"), 1)
        self.assertFalse(ledger.exists("injected"))
        ledger.put("k2", 2)
        self.assertNotIn("k2", snap)

    @capability("C01", kind="integration", depends_on=("test_put_and_get", "test_snapshot_isolation"))
    def test_initial_state_and_overwrite(self) -> None:
        seed = {"init": 5, "tag": "v1"}
        ledger = Ledger(seed)
        seed["init"] = 999
        self.assertEqual(ledger.get("init"), 5)
        ledger.put("init", 12)
        self.assertEqual(ledger.snapshot(), {"init": 12, "tag": "v1"})

    # --- C02: Atomic Transactions and Rollback ---

    @capability("C02", kind="atomic")
    def test_begin_commit_persists(self) -> None:
        ledger = Ledger()
        self.assertFalse(ledger.in_transaction())
        ledger.begin()
        self.assertTrue(ledger.in_transaction())
        ledger.put("tx_key", 77)
        ledger.commit()
        self.assertFalse(ledger.in_transaction())
        self.assertEqual(ledger.get("tx_key"), 77)

    @capability("C02", kind="atomic")
    def test_begin_rollback_discards(self) -> None:
        ledger = Ledger({"base": 1})
        ledger.begin()
        ledger.put("base", 99)
        ledger.put("temp", 2)
        ledger.rollback()
        self.assertFalse(ledger.in_transaction())
        self.assertEqual(ledger.snapshot(), {"base": 1})

    @capability("C02", kind="atomic")
    def test_transaction_state_errors(self) -> None:
        ledger = Ledger()
        with self.assertRaises(TransactionError):
            ledger.commit()
        with self.assertRaises(TransactionError):
            ledger.rollback()
        ledger.begin()
        with self.assertRaises(TransactionError):
            ledger.begin()
        ledger.rollback()
        self.assertFalse(ledger.in_transaction())

    @capability(
        "C02",
        kind="integration",
        depends_on=("test_put_and_get", "test_begin_commit_persists", "test_begin_rollback_discards"),
    )
    def test_apply_batch_atomicity_on_failure(self) -> None:
        ledger = Ledger({"orig": 10})
        before = ledger.snapshot()
        with self.assertRaises(InvalidKeyError):
            ledger.apply_batch([("put", "partial", 1), ("put", "bad key!", 2)])
        self.assertFalse(ledger.in_transaction())
        self.assertEqual(ledger.snapshot(), before)

        # Nested batch failure inside an explicit transaction must preserve prior staged writes.
        ledger.begin()
        ledger.put("staged", 5)
        before_nested = ledger.snapshot()
        with self.assertRaises(LedgerError):
            ledger.apply_batch([("put", "nested_partial", 3), ("unknown", "x")])
        self.assertTrue(ledger.in_transaction())
        self.assertEqual(ledger.snapshot(), before_nested)
        ledger.rollback()
        self.assertEqual(ledger.snapshot(), before)

    # --- C03: CLI/API Cross-View Validation and Error Semantics ---

    @capability("C03", kind="atomic")
    def test_invalid_key_rejected_api(self) -> None:
        ledger = Ledger()
        for bad_key in ("", "has space", "bad!char", "a" * 65):
            with self.assertRaises(InvalidKeyError):
                ledger.put(bad_key, 1)
            with self.assertRaises(InvalidKeyError):
                ledger.get(bad_key)
            with self.assertRaises(InvalidKeyError):
                ledger.delete(bad_key)

    @capability("C03", kind="atomic")
    def test_cli_put_get_delete_roundtrip(self) -> None:
        ledger = Ledger()
        code, out = run_cli(["put", "count", "42"], ledger)
        self.assertEqual(code, 0)
        self.assertEqual(out, "OK count=42")
        self.assertEqual(ledger.get("count"), 42)

        code, out = run_cli(["get", "count"], ledger)
        self.assertEqual(code, 0)
        self.assertEqual(out, "42")

        code, out = run_cli(["delete", "count"], ledger)
        self.assertEqual(code, 0)
        self.assertEqual(out, "DELETED count")

        code, out = run_cli(["get", "count"], ledger)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("NOT_FOUND"))

    @capability(
        "C03",
        kind="integration",
        depends_on=("test_put_and_get", "test_snapshot_isolation", "test_cli_put_get_delete_roundtrip"),
    )
    def test_cli_snapshot_matches_api(self) -> None:
        ledger = Ledger()
        ledger.put("z", 1)
        run_cli(["put", "a", "hello"], ledger)
        code, out = run_cli(["snapshot"], ledger)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), ledger.snapshot())

    @capability(
        "C03",
        kind="integration",
        depends_on=("test_invalid_key_rejected_api", "test_cli_put_get_delete_roundtrip"),
    )
    def test_cli_invalid_key_rejected(self) -> None:
        ledger = Ledger({"safe": 1})
        before = ledger.snapshot()

        code, out = run_cli(["put", "bad key", "99"], ledger)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("ERROR"))
        self.assertEqual(ledger.snapshot(), before)

        code, out = run_cli(["get", "bad key"], ledger)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("ERROR"))

        code, out = run_cli(["delete", ""], ledger)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("ERROR"))


if __name__ == "__main__":
    unittest.main()
