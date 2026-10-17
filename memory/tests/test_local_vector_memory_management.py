"""Manager behavior over a captured, typed selected-store transaction."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from branespace.plugin_api.memory.management_v1 import (
    MemoryForgetState,
    MemoryManagedItem,
    MemoryManagerTransaction,
)

from memory_runtime import management, runtime


def item(number, *, text=None):
    return MemoryManagedItem(
        f"memory-{number:04}",
        "tests.scope",
        1,
        number,
        text or f"Synthetic fact {number}",
    )


class LocalVectorMemoryManagementTests(unittest.TestCase):
    def setUp(self):
        self.view = Mock(spec=MemoryManagerTransaction)
        self.transactions = 0
        self.items = [item(n) for n in range(60, 0, -1)]
        self.view.query_items.side_effect = self.rows
        self.view.record_forget.side_effect = lambda *, outcome: outcome
        self.context = SimpleNamespace(
            provider_database=SimpleNamespace(with_transaction=self.work)
        )

    def work(self, callback):
        self.transactions += 1
        return callback(self.view)

    def rows(self, *, before=None, limit=51):
        return tuple(
            v
            for v in self.items
            if before is None or (v.retained_sequence, v.memory_id) < before
        )[:limit]

    def query(self, **kwargs):
        return runtime.handle_items_query(
            SimpleNamespace(payload={"schema_version": 1, "limit": 25, **kwargs}),
            self.context,
        )

    def forget_request(self, **kwargs):
        return SimpleNamespace(
            payload={
                "schema_version": 1,
                "action_id": str(uuid4()),
                "memory_id": "memory-0001",
                "memory_scope_id": "tests.scope",
                "expected_revision": 1,
                **kwargs,
            }
        )

    def forget(self, state, **kwargs):
        self.view.forget_state.return_value = state
        return runtime.handle_item_forget(self.forget_request(**kwargs), self.context)[
            "outcome"
        ]

    def test_newest_first_keyset_pages_preserve_all_items(self):
        found, cursor = [], None
        while True:
            response = self.query(**({"cursor": cursor} if cursor else {}), limit=7)
            found.extend(v["memory_id"] for v in response["items"])
            cursor = response.get("next_cursor")
            if cursor is None:
                break
        self.assertEqual(found, [v.memory_id for v in self.items])
        self.assertEqual(len(set(found)), 60)
        self.assertTrue(
            all(
                call.kwargs["limit"] == 8
                for call in self.view.query_items.call_args_list
            )
        )

    def test_casefold_search_uses_a_bounded_scan_and_continuation(self):
        self.items = [item(n) for n in range(300, 0, -1)]
        first = self.query(search="not present")
        self.assertEqual(first["items"], [])
        self.assertIn("next_cursor", first)
        self.view.query_items.assert_called_once_with(before=None, limit=256)
        second = self.query(search="not present", cursor=first["next_cursor"])
        self.assertEqual(second["items"], [])
        self.assertNotIn("next_cursor", second)
        match = self.query(search="SYNTHETIC FACT 299")
        self.assertEqual([v["text"] for v in match["items"]], ["Synthetic fact 299"])

    def test_unicode_byte_budget_pages_whole_items_without_loss(self):
        self.items = [item(n, text="🪶" * 8192) for n in range(50, 0, -1)]
        found, cursor = [], None
        while True:
            response = self.query(limit=50, **({"cursor": cursor} if cursor else {}))
            encoded = json.dumps(
                response, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode()
            self.assertLessEqual(len(encoded), management.MAX_QUERY_RESPONSE_BYTES)
            self.assertTrue(all(len(v["text"]) == 8192 for v in response["items"]))
            found.extend(v["memory_id"] for v in response["items"])
            cursor = response.get("next_cursor")
            if cursor is None:
                break
        self.assertEqual(found, [v.memory_id for v in self.items])
        self.assertGreater(self.transactions, 1)

    def test_invalid_query_inputs_never_open_a_transaction(self):
        for values in (
            {"limit": 0},
            {"limit": 51},
            {"limit": True},
            {"limit": 1.0},
            {"schema_version": True},
            {"search": ""},
            {"search": "x" * 257},
            {"search": "\ud800"},
            {"unknown": 1},
        ):
            with (
                self.subTest(values=values),
                self.assertRaises(management.LocalVectorMemoryManagementError),
            ):
                self.query(**values)
        self.assertEqual(self.transactions, 0)

    def test_malformed_cursors_are_rejected(self):
        for bad in ("", "!!!", "e30", "x" * 513, True):
            with (
                self.subTest(cursor=bad),
                self.assertRaises(management.LocalVectorMemoryManagementError),
            ):
                self.query(cursor=bad)
        self.assertEqual(self.transactions, 0)

    def test_malformed_selected_rows_and_integer_bounds_fail_closed(self):
        invalid = [
            item(0),
            item(9007199254740992),
            MemoryManagedItem("id", "scope", True, 1, "fact"),
            item(1, text="x" * 8193),
        ]
        for row in invalid:
            with self.subTest(row=row):
                self.items = [row]
                with self.assertRaises(management.LocalVectorMemoryManagementError):
                    self.query()
        self.view.query_items.side_effect = None
        for result in ([], tuple(item(n + 1) for n in range(27))):
            self.view.query_items.return_value = result
            with self.assertRaises(management.LocalVectorMemoryManagementError):
                self.query()

    def test_forget_decision_uses_captured_revision_and_records_exact_outcome(self):
        cases = [
            (None, None, "not_found"),
            (2, None, "revision_conflict"),
            (1, 1, "already_forgotten"),
            (1, None, "forgotten"),
        ]
        for current, forgotten, expected in cases:
            with self.subTest(expected=expected):
                self.view.record_forget.reset_mock()
                self.assertEqual(
                    self.forget(MemoryForgetState(None, current, forgotten, None)),
                    expected,
                )
                self.view.record_forget.assert_called_once_with(outcome=expected)

    def test_replayed_forget_keeps_original_outcome_even_during_rebuild(self):
        for outcome in (
            "not_found",
            "revision_conflict",
            "already_forgotten",
            "forgotten",
        ):
            with self.subTest(outcome=outcome):
                self.assertEqual(
                    self.forget(MemoryForgetState(outcome, 99, None, "building")),
                    outcome,
                )
        self.view.record_forget.assert_not_called()
        with self.assertRaises(management.LocalVectorMemoryManagementError):
            self.forget(MemoryForgetState("unrecognized", 1, None, None))

    def test_rebuild_defers_forget_without_a_stable_receipt(self):
        for phase in ("building", "ready"):
            self.assertEqual(
                self.forget(MemoryForgetState(None, 1, None, phase)),
                "revectorization_in_progress",
            )
        self.view.record_forget.assert_not_called()
        self.assertEqual(
            self.forget(MemoryForgetState(None, 1, None, None)), "forgotten"
        )
        self.view.record_forget.assert_called_once_with(outcome="forgotten")

    def test_invalid_forget_inputs_never_open_a_transaction(self):
        for kwargs in (
            {"action_id": "bad"},
            {"expected_revision": True},
            {"expected_revision": 0},
            {"expected_revision": 9007199254740992},
            {"memory_id": ""},
            {"memory_scope_id": ""},
            {"extra": 1},
        ):
            with (
                self.subTest(kwargs=kwargs),
                self.assertRaises(management.LocalVectorMemoryManagementError),
            ):
                runtime.handle_item_forget(self.forget_request(**kwargs), self.context)
        self.assertEqual(self.transactions, 0)

    def test_uncertain_storage_failure_is_sanitized_without_retry(self):
        self.view.record_forget.side_effect = RuntimeError(
            "private selected database detail"
        )
        with self.assertRaisesRegex(
            management.LocalVectorMemoryManagementError,
            "^local vector Memory manager operation failed$",
        ):
            self.forget(MemoryForgetState(None, 1, None, None))
        self.view.record_forget.assert_called_once_with(outcome="forgotten")
        self.assertEqual(self.transactions, 1)
