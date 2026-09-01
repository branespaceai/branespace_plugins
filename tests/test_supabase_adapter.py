from __future__ import annotations

import unittest
from types import SimpleNamespace

from erp_supabase_adapter import (
    ERP_PLUGIN_ID,
    ERP_SUPABASE_SECRET_REQUIREMENT,
    ErpSupabaseAdapter,
    ErpSupabaseAdapterRejected,
    ErpSupabaseAuthorityUnavailable,
)
from erp_supabase_transport import SupabaseMutationOutcomeUnknown

CONTRACT_DIGEST = "sha256:" + "1" * 64
AUTHORITY_DIGEST = "sha256:" + "2" * 64
DECLARATION_SET_DIGEST = "sha256:" + "3" * 64
DECLARATIONS = (
    {
        "record_type_id": "erp.business_partner.v1",
        "declaration_digest": "sha256:" + "4" * 64,
    },
    {
        "record_type_id": "erp.item.v1",
        "declaration_digest": "sha256:" + "5" * 64,
    },
)
ACTION_ID = "00000000-0000-4000-8000-000000000001"
RECORD_ID = "00000000-0000-4000-8000-000000000002"
REQUEST_DIGEST = "sha256:" + "6" * 64


class _FakeTransport:
    instances = []
    responses = []

    def __init__(self, **kwargs) -> None:  # noqa: ANN003
        self.kwargs = kwargs
        self.calls = []
        self.__class__.instances.append(self)

    def post_rpc(self, function_name, payload, *, mutation):  # noqa: ANN001
        self.calls.append((function_name, payload, mutation))
        outcome = self.__class__.responses.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def _status(**changes) -> dict[str, object]:  # noqa: ANN003
    value: dict[str, object] = {
        "schema_version": 1,
        "ready": True,
        "contract_id": "domain.records.external_authority.v1",
        "contract_digest": CONTRACT_DIGEST,
        "plugin_id": ERP_PLUGIN_ID,
        "authority_declaration_digest": AUTHORITY_DIGEST,
        "record_declaration_set_digest": DECLARATION_SET_DIGEST,
        "record_declarations": list(DECLARATIONS),
        "corpus_revision": 1,
    }
    value.update(changes)
    return value


def _context(**changes):  # noqa: ANN003
    captured = []

    def require_secret(name: str) -> str:
        captured.append(name)
        return "sb_secret_test"

    value = {
        "authority_coordinate": {
            "authority_declaration_digest": AUTHORITY_DIGEST,
            "record_declaration_set_digest": DECLARATION_SET_DIGEST,
            "unrelated_sealed_coordinate": "not-visible-to-remote",
        },
        "record_declarations": DECLARATIONS,
        "connection_settings": {"project_url": "https://example.supabase.co"},
        "require_secret": require_secret,
        "captured_secret_names": captured,
    }
    value.update(changes)
    return SimpleNamespace(**value)


def _payload(operation: str) -> dict[str, object]:
    base: dict[str, object] = {"schema_version": 1, "operation": operation}
    if operation in {"read", "create", "replace", "tombstone"}:
        base.update(DECLARATIONS[0])
    if operation == "read":
        base["record_id"] = RECORD_ID
    elif operation == "create":
        base.update(
            action_id=ACTION_ID,
            request_digest=REQUEST_DIGEST,
            document_json='{"name":"Example"}',
        )
    elif operation == "replace":
        base.update(
            action_id=ACTION_ID,
            request_digest=REQUEST_DIGEST,
            record_id=RECORD_ID,
            expected_revision=1,
            document_json='{"name":"Example"}',
        )
    elif operation == "tombstone":
        base.update(
            action_id=ACTION_ID,
            request_digest=REQUEST_DIGEST,
            record_id=RECORD_ID,
            expected_revision=1,
        )
    return base


class ErpSupabaseAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        _FakeTransport.instances.clear()
        _FakeTransport.responses.clear()
        self.adapter = ErpSupabaseAdapter(
            contract_digest=CONTRACT_DIGEST,
            transport_factory=_FakeTransport,
        )

    def test_query_checks_exact_remote_fence_then_calls_closed_rpc(self) -> None:
        response = {"schema_version": 1, "operation": "query"}
        _FakeTransport.responses.extend((_status(), response))
        context = _context()
        payload = {
            "schema_version": 1,
            "operation": "query",
            "record_type_id": "erp.business_partner.v1",
            "declaration_digest": DECLARATIONS[0]["declaration_digest"],
            "limit": 12,
        }

        self.assertIs(self.adapter.execute(payload=payload, context=context), response)
        (client,) = _FakeTransport.instances
        self.assertEqual(
            client.kwargs,
            {
                "project_url": "https://example.supabase.co",
                "secret_key": "sb_secret_test",
            },
        )
        self.assertEqual(context.captured_secret_names, [ERP_SUPABASE_SECRET_REQUIREMENT])
        fence = {
            "p_authority_declaration_digest": AUTHORITY_DIGEST,
            "p_record_declaration_set_digest": DECLARATION_SET_DIGEST,
        }
        self.assertEqual(client.calls[0], ("authority_status", fence, False))
        self.assertEqual(
            client.calls[1],
            ("query_records", {**fence, "p_request": payload}, False),
        )

    def test_all_mutations_share_one_atomic_rpc_and_are_marked_mutating(self) -> None:
        for operation in ("create", "replace", "tombstone"):
            with self.subTest(operation=operation):
                _FakeTransport.responses.extend(
                    (_status(), {"schema_version": 1, "operation": operation})
                )
                self.adapter.execute(
                    payload=_payload(operation),
                    context=_context(),
                )
                self.assertEqual(
                    _FakeTransport.instances[-1].calls[-1][::2],
                    ("apply_record_command", True),
                )

    def test_mutation_unknown_is_not_downgraded_or_retried(self) -> None:
        unknown = SupabaseMutationOutcomeUnknown("The remote mutation outcome is unknown.")
        _FakeTransport.responses.extend((_status(), unknown))

        with self.assertRaises(SupabaseMutationOutcomeUnknown):
            self.adapter.execute(
                payload=_payload("create"),
                context=_context(),
            )
        self.assertEqual(len(_FakeTransport.instances[0].calls), 2)

    def test_remote_contract_or_declaration_drift_fails_before_operation(self) -> None:
        drifted = list(DECLARATIONS)
        drifted[0] = {**drifted[0], "declaration_digest": "sha256:" + "9" * 64}
        for status in (
            _status(contract_digest="sha256:" + "8" * 64),
            _status(record_declarations=drifted),
            _status(corpus_revision=0),
            _status(corpus_revision=9_007_199_254_740_992),
        ):
            with self.subTest(status=status):
                _FakeTransport.responses.append(status)
                with self.assertRaisesRegex(
                    ErpSupabaseAuthorityUnavailable,
                    "unavailable or incompatible",
                ):
                    self.adapter.execute(
                        payload=_payload("read"),
                        context=_context(),
                    )
                self.assertEqual(len(_FakeTransport.instances[-1].calls), 1)

    def test_connection_settings_are_closed_and_secret_is_never_a_setting(self) -> None:
        with self.assertRaises(ErpSupabaseAdapterRejected):
            self.adapter.execute(
                payload=_payload("read"),
                context=_context(
                    connection_settings={
                        "project_url": "https://example.supabase.co",
                        "secret_key": "forbidden",
                    }
                ),
            )
        self.assertEqual(_FakeTransport.instances, [])

    def test_unknown_operation_and_malformed_coordinates_fail_pre_dispatch(self) -> None:
        cases = (
            (
                {"schema_version": 1, "operation": "execute_sql"},
                _context(),
            ),
            (
                _payload("read"),
                _context(authority_coordinate={}),
            ),
        )
        for payload, context in cases:
            with self.subTest(payload=payload), self.assertRaises(ErpSupabaseAdapterRejected):
                self.adapter.execute(payload=payload, context=context)
        self.assertEqual(_FakeTransport.instances, [])


if __name__ == "__main__":
    unittest.main()
