from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.kernel.domain.substrate.json_values import freeze_json_like

from erp_dml import handle
from erp_dml.language import DmlRejected, encode, parse
from erp_dml.operations import execute


class Service:
    def __init__(self, count=1):
        self.calls = []
        self.revision = 7
        self.people = [
            {
                "record_id": f"person-{index:04d}",
                "revision": 1,
                "lifecycle_state": "active",
                "document": {
                    "name": "Mr. Bean" if index == 0 else f"Person {index}",
                    "account_id": "account",
                    "score": index,
                    "notes": "Havirov / Ostrava",
                    "tags": ["client"],
                },
            }
            for index in range(count)
        ]
        self.account = {
            "record_id": "account",
            "revision": 1,
            "lifecycle_state": "active",
            "document": {"city": "Havířov"},
        }
        self.state = "created"

    def describe(self):
        return {
            "record_types": [
                {
                    "record_type_id": "person.v1",
                    "record_schema": {
                        "properties": {
                            name: {} for name in ("name", "account_id", "score", "notes", "tags")
                        }
                    },
                    "record_references": [
                        {"field": "account_id", "target_record_type_id": "account.v1"}
                    ],
                },
                {
                    "record_type_id": "account.v1",
                    "record_schema": {"properties": {"city": {}}},
                    "record_references": [],
                },
            ]
        }

    def query(self, **kwargs):
        self.calls.append(("query", kwargs))
        start = int(kwargs["cursor"] or 0)
        rows = self.people[start : start + kwargs["limit"]]
        end = start + len(rows)
        return {
            "records": rows,
            "corpus_revision": self.revision,
            "next_cursor": str(end) if end < len(self.people) else None,
        }

    def read(self, **kwargs):
        self.calls.append(("read", kwargs))
        row = (
            self.account
            if kwargs["record_id"] == "account"
            else next(row for row in self.people if row["record_id"] == kwargs["record_id"])
        )
        return row | {"corpus_revision": self.revision}

    def create(self, **kwargs):
        self.calls.append(("create", kwargs))
        return {"result_state": self.state, "record_id": "new", "revision": 1}

    def replace(self, **kwargs):
        self.calls.append(("replace", kwargs))
        return {
            "result_state": "revision_conflict",
            "record_id": kwargs["record_id"],
            "revision": 2,
        }

    def tombstone(self, **kwargs):
        self.calls.append(("tombstone", kwargs))
        return {
            "result_state": "tombstoned",
            "record_id": kwargs["record_id"],
            "revision": 2,
        }


def select(service, **kwargs):
    return execute(
        json.dumps({"operation": "select", "record_type_id": "person.v1"} | kwargs),
        service,
    )


class DmlTests(unittest.TestCase):
    def test_generic_sdk_completion_matches_reads_writes_and_uncertainty(self):
        class Context:
            def __init__(self, service):
                self.service, self.receipts = service, []

            def invoke(self, service_id, payload):
                self.assert_service_id = service_id
                values = dict(payload)
                operation = values.pop("operation")
                if operation == "query":
                    values.setdefault("cursor", None)
                result = getattr(self.service, operation)(**values)
                return freeze_json_like({"record": result} if operation == "read" else result)

            def complete(self, receipt):
                self.receipts.append(receipt)

        for operation, state, certainty in (
            ("schema", "created", "no_effect"),
            ("select", "created", "no_effect"),
            ("insert", "created", "confirmed"),
            ("insert", "revision_conflict", "no_effect"),
        ):
            service = Service()
            service.state = state
            context = Context(service)
            command = {"operation": operation}
            if operation == "select":
                command.update(
                    record_type_id="person.v1",
                    where={"field": "tags", "op": "contains", "value": "client"},
                )
            if operation == "insert":
                command.update(record_type_id="person.v1", document={"name": "New"})
            response = handle(
                SimpleNamespace(payload={"statement_json": json.dumps(command)}), context
            )
            self.assertEqual(response["schema_version"], 1)
            if operation == "select":
                self.assertEqual(len(json.loads(response["result_json"])["rows"]), 1)
            self.assertEqual(context.assert_service_id, "domain.records.service.v1")
            self.assertEqual(len(context.receipts), 1)
            self.assertEqual(context.receipts[0]["effect_certainty"], certainty)
        service = Service()
        service.state = "outcome_unknown"
        context = Context(service)
        with self.assertRaises(RuntimeError):
            handle(
                SimpleNamespace(
                    payload={
                        "statement_json": '{"operation":"insert","record_type_id":"person.v1","document":{}}'
                    }
                ),
                context,
            )
        self.assertEqual(context.receipts, [])
        self.assertEqual(len(service.calls), 1)

        service = Service()
        context = Context(service)
        with (
            patch("erp_dml.encode", side_effect=DmlRejected("encoding_failed")),
            self.assertRaises(DmlRejected),
        ):
            handle(
                SimpleNamespace(
                    payload={
                        "statement_json": '{"operation":"insert","record_type_id":"person.v1","document":{}}'
                    }
                ),
                context,
            )
        self.assertEqual(context.receipts, [])
        self.assertEqual([call[0] for call in service.calls], ["create"])

    def test_reference_window_stays_within_64_host_calls(self):
        service = Service(50)
        original = service.read
        for index, person in enumerate(service.people):
            person["document"]["account_id"] = f"account-{index}"

        def referenced(**kwargs):
            if kwargs["record_type_id"] == "account.v1":
                service.calls.append(("read", kwargs))
                return service.account | {
                    "record_id": kwargs["record_id"],
                    "corpus_revision": service.revision,
                }
            return original(**kwargs)

        service.read = referenced
        result = select(service, fields=["name", "account_id.city"])
        self.assertEqual(result["scanned"], 30)
        self.assertFalse(result["scan_complete"])
        self.assertLessEqual(len(service.calls) + 1, 64)

    def test_schema_is_current_authorized_metadata_and_general_language(self):
        result = execute('{"operation":"schema"}', Service())
        self.assertEqual(len(result["record_types"]), 2)
        self.assertEqual(
            result["dml"]["operations"],
            ["schema", "select", "insert", "update", "delete"],
        )

    def test_contact_query_traverses_declared_account_reference_and_folds_city(self):
        service = Service()
        result = select(
            service,
            where={
                "field": "account_id.city",
                "op": "eq",
                "value": "HAVIROV",
                "text": "folded",
            },
            fields=["name", "account_id.city"],
        )
        self.assertEqual(
            result["rows"][0]["document"],
            {"name": "Mr. Bean", "account_id.city": "Havířov"},
        )
        self.assertTrue(result["scan_complete"])
        self.assertIsNone(result["next"])
        self.assertEqual(len([call for call in service.calls if call[0] == "read"]), 2)

    def test_boolean_predicates_numeric_types_and_array_contains(self):
        result = select(
            Service(4),
            where={
                "and": [
                    {"field": "score", "op": "ge", "value": 1},
                    {
                        "or": [
                            {"field": "tags", "op": "contains", "value": "client"},
                            {"field": "name", "op": "eq", "value": "none"},
                        ]
                    },
                    {"not": {"field": "score", "op": "eq", "value": 2}},
                ]
            },
            order_by=[{"field": "score", "direction": "desc"}],
        )
        self.assertEqual([row["document"]["score"] for row in result["rows"]], [3, 1])
        self.assertEqual(
            select(Service(), where={"field": "score", "op": "eq", "value": False})["rows"],
            [],
        )

    def test_unknown_fields_and_untyped_joins_fail_before_read(self):
        for field in (
            "city",
            "name.city",
            "account_id.private",
            "account_id.city.private",
        ):
            service = Service()
            with self.subTest(field=field), self.assertRaises(DmlRejected):
                select(service, fields=[field])
            self.assertEqual(service.calls, [])

    def test_missing_reference_is_explicit_null_and_ne_does_not_match_missing(self):
        service = Service()
        del service.people[0]["document"]["account_id"]
        self.assertEqual(
            select(service, fields=["account_id.city"])["rows"][0]["document"],
            {"account_id.city": None},
        )
        self.assertEqual(
            select(
                service,
                where={"field": "account_id.city", "op": "ne", "value": "Havirov"},
            )["rows"],
            [],
        )

    def test_scan_and_result_pagination_never_imply_false_exhaustiveness(self):
        service = Service(55)
        first = select(service, where={"field": "score", "op": "ge", "value": 48}, limit=1)
        self.assertFalse(first["scan_complete"])
        self.assertEqual(first["scanned"], 50)
        self.assertEqual(first["matched_in_window"], 2)
        self.assertEqual(first["next"], {"cursor": None, "offset": 1, "corpus_revision": 7})
        second = select(
            service,
            where={"field": "score", "op": "ge", "value": 48},
            limit=1,
            **first["next"],
        )
        self.assertEqual(second["rows"][0]["document"]["score"], 49)
        self.assertEqual(second["next"], {"cursor": "50", "offset": 0, "corpus_revision": 7})
        last = select(service, where={"field": "score", "op": "ge", "value": 48}, **second["next"])
        self.assertEqual(len(last["rows"]), 5)
        self.assertTrue(last["scan_complete"])
        self.assertIsNone(last["next"])

    def test_corpus_drift_requires_restart_not_combined_results(self):
        with self.assertRaisesRegex(DmlRejected, "corpus_changed"):
            select(Service(), corpus_revision=6)
        service = Service()
        original = service.read

        def changed(**kwargs):
            return original(**kwargs) | {"corpus_revision": 8}

        service.read = changed
        with self.assertRaisesRegex(DmlRejected, "corpus_changed"):
            select(service)

    def test_mutations_are_single_authority_calls_with_exact_revisions(self):
        for operation, method in (
            ("insert", "create"),
            ("update", "replace"),
            ("delete", "tombstone"),
        ):
            service = Service()
            statement = {"operation": operation, "record_type_id": "person.v1"}
            if operation != "delete":
                statement["document"] = {"name": "Mr. Bean"}
            if operation != "insert":
                statement.update(record_id="person-0000", expected_revision=1)
            result = execute(json.dumps(statement), service)
            self.assertEqual(result["status"], "mutation_result")
            self.assertEqual(
                service.calls,
                [
                    (
                        method,
                        {key: value for key, value in statement.items() if key != "operation"},
                    )
                ],
            )

    def test_service_uncertainty_propagates_without_retry(self):
        service = Service()

        def uncertain(**kwargs):
            service.calls.append(("uncertain", kwargs))
            raise RuntimeError("outcome_unknown")

        service.create = uncertain
        with self.assertRaisesRegex(RuntimeError, "outcome_unknown"):
            execute(
                '{"operation":"insert","record_type_id":"person.v1","document":{}}',
                service,
            )
        self.assertEqual(len(service.calls), 1)

    def test_parser_rejects_unknown_authority_sql_and_ambiguous_json(self):
        statements = [
            "SELECT * FROM contacts",
            '{"operation":"schema","operation":"delete"}',
            '{"operation":"schema","authority_id":"other"}',
            '{"operation":"select","record_type_id":"person.v1","limit":true}',
            '{"operation":"select","record_type_id":"person.v1","offset":1}',
            '{"operation":"insert","record_type_id":"person.v1","document":{"score":NaN}}',
            '{"operation":"delete","record_type_id":"person.v1","record_id":"one","expected_revision":true}',
            '{"operation":"schema","record_type_id":"\\ud800"}',
        ]
        for statement in statements:
            with self.subTest(statement=statement), self.assertRaises(DmlRejected):
                parse(statement)

    def test_limits_bound_input_predicate_depth_and_output(self):
        with self.assertRaises(DmlRejected):
            parse(" " * 32_769)
        predicate = {"field": "name", "op": "eq", "value": "Mr. Bean"}
        for _ in range(8):
            predicate = {"not": predicate}
        with self.assertRaises(DmlRejected):
            select(Service(), where=predicate)
        with self.assertRaisesRegex(DmlRejected, "result_too_large"):
            encode({"text": "x" * 65_537})
