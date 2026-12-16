from __future__ import annotations

import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from branespace.kernel.domain.substrate.json_values import freeze_json_like
from branespace.plugin_api.runtime.agent_tool_contributions_v1 import AgentToolContractFamily

from crm_dml import handle
from crm_dml.contracts import PLUGIN_ID, declaration
from crm_dml.language import DmlRejected, encode, parse
from crm_dml.operations import execute
from crm_dml.presentation import selection_presentation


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
    def test_escaped_view_fits_remaining_sdk_response_without_losing_projected_rows(self):
        service = Service(50)
        for row in service.people:
            row["document"] = {"name": '"' * 50, "score": 5, "notes": "a" * 800}
        command = {"operation": "select", "record_type_id": "person.v1", "limit": 50}
        response = handle(
            SimpleNamespace(payload={"statement_json": json.dumps(command)}), ReportContext(service)
        )
        family = AgentToolContractFamily.from_declaration(
            declaration(), steward_plugin_id=PLUGIN_ID
        )
        self.assertEqual(
            family.response_projection.project_result(response),
            {"result_json": response["result_json"]},
        )
        self.assertEqual(len(json.loads(response["result_json"])["rows"]), 50)
        view = json.loads(response["presentation_json"])
        self.assertTrue(view["truncated"])
        self.assertEqual(view["selected_count"], 50)
        self.assertGreater(len(view["rows"]), 0)
        for row in service.people:
            row["document"] = {"name": "x", "status": "active", "notes": "L\n" * 128}
        raw = selection_presentation(select(service, limit=50))
        self.assertTrue(json.loads(raw)["truncated"])
        self.assertLessEqual(len(raw.replace("\\n", "\\u000a").encode()), 24 * 1024)

    def test_total_contacts_and_filtered_zero_keep_the_same_scan_but_different_cards(self):
        service = Service(2)
        catalog = service.describe()
        contact = catalog["record_types"][0]
        contact["record_type_id"] = "crm.contact.v2"
        contact["record_schema"]["properties"]["lifecycle_stage"] = {}
        contact["display"] = {"label_field": "/full_name"}
        for row, stage in zip(service.people, ("lead", "customer"), strict=True):
            row["label"] = row["document"]["name"]
            row["document"]["lifecycle_stage"] = stage
        service.describe = lambda: catalog
        query = {
            "operation": "select",
            "record_type_id": "crm.contact.v2",
            "fields": ["lifecycle_stage"],
            "limit": 50,
        }
        for extra, count in (
            ({}, 2),
            ({"where": {"field": "lifecycle_stage", "op": "eq", "value": "active"}}, 0),
        ):
            response = handle(
                SimpleNamespace(payload={"statement_json": json.dumps(query | extra)}),
                ReportContext(service),
            )
            card = json.loads(response["presentation_json"])
            self.assertEqual((card["scanned"], card["matched_in_window"]), (2, count))
            self.assertEqual(len(card["rows"]), count)
            self.assertEqual(len(json.loads(response["result_json"])["rows"]), count)
            self.assertNotIn("Mr. Bean", response["result_json"])

    def test_card_uses_the_declared_name_from_the_selected_revision_without_extra_reads(self):
        service = Service()
        catalog = service.describe()
        catalog["record_types"][0]["display"] = {"label_field": "/name"}
        service.people[0]["label"] = "Mr. Bean"
        command = {"operation": "select", "record_type_id": "person.v1", "fields": ["score"]}
        with patch.object(service, "describe", return_value=catalog):
            response = handle(
                SimpleNamespace(payload={"statement_json": json.dumps(command)}),
                ReportContext(service),
            )
        self.assertEqual(json.loads(response["result_json"])["rows"][0]["document"], {"score": 0})
        self.assertNotIn("Mr. Bean", response["result_json"])
        saved = json.loads(response["presentation_json"])["rows"][0]
        self.assertEqual(
            (saved["record_label"], saved["revision"], saved["values"]),
            ("Mr. Bean", 1, {"score": 0}),
        )
        baseline = Service()
        select(baseline, fields=["score"])
        self.assertEqual(service.calls, baseline.calls)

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
            patch("crm_dml.encode", side_effect=DmlRejected("encoding_failed")),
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
            ["schema", "select", "insert", "update", "delete", "report"],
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


REPORT_ROOT = Path(__file__).resolve().parents[1]
REPORT = "crm.query_report.v2"
CONTACT = "crm.contact.v2"


class ReportService:
    def __init__(self, count=3):
        self.calls, self.revision, self.uncertain = [], 7, False
        self.records = [
            {
                "record_id": str(UUID(int=index + 1, version=4)),
                "revision": index + 1,
                "lifecycle_state": "active",
                "document": {
                    "full_name": "Mr. Bean" if index == 0 else f"Contact {index}",
                    "lifecycle_stage": ("lead", "qualified", "customer")[index % 3],
                    "job_title": "Analyst",
                    "notes": "Havířov / Ostrava",
                    "email": "not-persisted@example.invalid",
                },
            }
            for index in range(count)
        ]

    def describe(self):
        self.calls.append(("describe", {}))
        return {
            "record_types": [
                {
                    "record_type_id": CONTACT,
                    "record_schema": {
                        "properties": {
                            key: {}
                            for key in (
                                "full_name",
                                "lifecycle_stage",
                                "job_title",
                                "notes",
                                "email",
                            )
                        }
                    },
                    "record_references": [],
                },
                {
                    "record_type_id": REPORT,
                    "record_schema": {"properties": {}},
                    "record_references": [],
                },
            ]
        }

    def query(self, **kwargs):
        self.calls.append(("query", kwargs))
        count = kwargs["limit"]
        return {
            "records": self.records[:count],
            "corpus_revision": self.revision,
            "next_cursor": "private-cursor" if len(self.records) > count else None,
        }

    def read(self, **kwargs):
        self.calls.append(("read", kwargs))
        return next(row for row in self.records if row["record_id"] == kwargs["record_id"]) | {
            "corpus_revision": self.revision
        }

    def create(self, **kwargs):
        self.calls.append(("create", kwargs))
        if self.uncertain:
            raise RuntimeError("outcome unknown")
        return {
            "result_state": "created",
            "record_id": str(UUID(int=999, version=4)),
            "revision": 1,
        }


class ReportContext:
    def __init__(self, service):
        self.service, self.receipts = service, []

    def invoke(self, service_id, payload):
        values = dict(payload)
        operation = values.pop("operation")
        if operation == "query":
            values.setdefault("cursor", None)
        result = getattr(self.service, operation)(**values)
        return freeze_json_like({"record": result} if operation == "read" else result)

    def complete(self, receipt):
        self.receipts.append(receipt)


def report_command(**selection):
    return {
        "operation": "report",
        "title": "Ostrava contacts",
        "query_description": "Contact cohort",
        "select": {"record_type_id": CONTACT, **selection},
    }


def run_report(service, value=None):
    return execute(json.dumps(value or report_command()), service)


class ReportTests(unittest.TestCase):
    def test_typed_query_preserves_boolean_structure_and_literal_types(self):
        import math

        from crm_dml.report_query import snapshot

        query = snapshot(
            {
                "where": {
                    "and": [
                        {"field": "notes", "op": "in", "value": [None, False, 3, -0.0, 0.1, "3"]},
                        {"not": {"field": "full_name", "op": "eq", "value": "Excluded"}},
                    ]
                }
            }
        )
        terms = query["conditions"]
        self.assertEqual([item["kind"] for item in terms], ["predicate", "predicate", "not", "and"])
        self.assertEqual([item["operand_count"] for item in terms[2:]], [1, 2])
        values = terms[0]["values"]
        self.assertEqual(
            [item["kind"] for item in values],
            ["null", "boolean", "integer", "float", "float", "string"],
        )
        self.assertTrue(values[3]["float_negative"])
        self.assertEqual(
            math.ldexp(values[4]["float_coefficient"], values[4]["float_exponent"]), 0.1
        )
        self.assertEqual(values[5]["string_value"], "3")

    def test_saved_report_matches_its_real_inert_declaration(self):
        from branespace.kernel.domain.extensions.domain_records import (
            parse_domain_record_type_declarations,
            validate_domain_record_document,
        )

        manifest = json.loads((REPORT_ROOT / "plugin.json").read_text())
        declarations = parse_domain_record_type_declarations(
            manifest["domain_record_types"],
            brane_types=manifest["brane_types"],
            relation_types=manifest["relation_types"],
            event_types=manifest["event_types"],
        )
        declaration = next(item for item in declarations if item.record_type_id == REPORT)
        service = ReportService()
        run_report(
            service, report_command(where={"field": "notes", "op": "contains", "value": "Ostrava"})
        )
        document = service.calls[-1][1]["document"]
        validate_domain_record_document(declaration, document)
        self.assertEqual(
            declaration.record_references[0].record_id_path, ("rows", None, "record_id")
        )
        self.assertEqual(declaration.record_references[0].revision_path, ("rows", None, "revision"))

    def test_unrepresentable_report_literal_fails_before_query_or_write(self):
        for value in ({"hidden": "object"}, ["nested"], 2**53, -(2**53)):
            service = ReportService()
            code = "integer_out_of_range" if type(value) is int else "unsupported_report_literal"
            with self.subTest(value=value), self.assertRaisesRegex(DmlRejected, code):
                run_report(
                    service, report_command(where={"field": "notes", "op": "in", "value": [value]})
                )
            self.assertEqual(
                [name for name, _ in service.calls], [] if type(value) is int else ["describe"]
            )

    def test_explicit_report_saves_minimal_canonical_snapshot_with_coverage(self):
        service = ReportService()
        result = run_report(service)
        self.assertEqual(result["status"], "mutation_result")
        self.assertEqual([name for name, _ in service.calls].count("create"), 1)
        create = service.calls[-1][1]
        self.assertEqual(create["record_type_id"], REPORT)
        doc = create["document"]
        self.assertEqual(doc["source_corpus_revision"], 7)
        self.assertEqual(doc["rows"][0]["record_id"], str(UUID(int=1, version=4)))
        self.assertEqual(doc["rows"][1]["revision"], 2)
        self.assertEqual(
            (doc["scanned"], doc["matched_in_window"], doc["returned_count"]), (3, 3, 3)
        )
        self.assertTrue(doc["complete"])
        self.assertFalse(doc["has_more"])
        self.assertNotIn("email", json.dumps(doc))
        self.assertNotIn("private-cursor", json.dumps(doc))
        self.assertNotIn("query_json", doc)
        self.assertEqual(doc["schema_version"], 2)
        self.assertEqual(doc["query"], {"conditions": [], "order_by": []})
        self.assertEqual(doc["row_projection"], "crm.contact.summary.v1")

    def test_plain_selection_stays_read_only_and_report_receipt_is_confirmed(self):
        for value, certainty in (
            ({"operation": "select", "record_type_id": CONTACT}, "no_effect"),
            (report_command(), "confirmed"),
        ):
            service = ReportService()
            context = ReportContext(service)
            response = handle(
                SimpleNamespace(payload={"statement_json": json.dumps(value)}), context
            )
            self.assertNotEqual(json.loads(response["result_json"])["status"], "rejected")
            self.assertEqual(context.receipts[0]["effect_certainty"], certainty)
            self.assertEqual(
                any(name == "create" for name, _ in service.calls), certainty == "confirmed"
            )

    def test_limit_and_scan_windows_both_mark_partial_results(self):
        for count, limit, scan_complete, captured in ((3, 2, True, 2), (60, 50, False, 50)):
            service = ReportService(count)
            run_report(service, report_command(limit=limit))
            doc = service.calls[-1][1]["document"]
            self.assertEqual(doc["scan_complete"], scan_complete)
            self.assertFalse(doc["complete"])
            self.assertTrue(doc["has_more"])
            self.assertEqual(doc["returned_count"], captured)
            self.assertLessEqual(len(service.calls), 64)
            self.assertNotIn("cursor", doc)

    def test_query_filters_and_ordering_are_captured_without_extra_contact_fields(self):
        service = ReportService()
        run_report(
            service,
            report_command(
                where={"field": "notes", "op": "contains", "value": "havirov", "text": "folded"},
                order_by=[{"field": "full_name", "direction": "desc"}],
            ),
        )
        doc = service.calls[-1][1]["document"]
        self.assertEqual(doc["rows"][0]["full_name"], "Mr. Bean")
        self.assertEqual(doc["returned_count"], 3)
        self.assertEqual(
            doc["query"]["conditions"],
            [
                {
                    "kind": "predicate",
                    "field": "notes",
                    "operator": "contains",
                    "text_mode": "folded",
                    "values": [{"kind": "string", "string_value": "havirov"}],
                }
            ],
        )
        self.assertEqual(doc["query"]["order_by"], [{"field": "full_name", "direction": "desc"}])
        self.assertNotIn("notes", doc["rows"][0])

    def test_report_grammar_rejects_continuations_arbitrary_fields_and_other_types(self):
        for extra in (
            {"cursor": "x"},
            {"offset": 1},
            {"fields": ["email"]},
            {"record_type_id": "crm.account.v1"},
            {"limit": True},
            {"limit": 51},
        ):
            with self.subTest(extra=extra), self.assertRaises(DmlRejected):
                parse(json.dumps(report_command(**extra)))
        for value in (report_command() | {"title": " "}, report_command() | {"unexpected": 1}):
            with self.assertRaises(DmlRejected):
                parse(json.dumps(value))

    def test_direct_report_insert_update_are_rejected_before_effect(self):
        for op in ("insert", "update"):
            service = ReportService()
            value = {"operation": op, "record_type_id": REPORT, "document": {}}
            if op == "update":
                value.update(record_id=str(UUID(int=999, version=4)), expected_revision=1)
            with self.assertRaisesRegex(DmlRejected, "reports_require_explicit"):
                run_report(service, value)
            self.assertEqual(
                [name for name, _ in service.calls], [] if type(value) is int else ["describe"]
            )

    def test_unknown_create_is_never_retried_or_completed(self):
        service = ReportService()
        service.uncertain = True
        context = ReportContext(service)
        with self.assertRaisesRegex(RuntimeError, "outcome unknown"):
            handle(
                SimpleNamespace(payload={"statement_json": json.dumps(report_command())}), context
            )
        self.assertEqual(context.receipts, [])
        self.assertEqual([name for name, _ in service.calls].count("create"), 1)

    def test_oversized_snapshot_rejects_before_create(self):
        service = ReportService(50)
        for row in service.records:
            row["document"]["full_name"] = "界" * 160
            row["document"]["job_title"] = "界" * 160
        with self.assertRaisesRegex(DmlRejected, "report_too_large"):
            run_report(service)
        self.assertFalse(any(name == "create" for name, _ in service.calls))

    def test_invalid_source_ids_and_duplicate_rows_fail_before_create(self):
        for bad in ("malformed", str(UUID(int=2, version=4))):
            service = ReportService()
            service.records[0]["record_id"] = bad
            with self.assertRaises(DmlRejected):
                run_report(service)
            self.assertFalse(any(name == "create" for name, _ in service.calls))

    def test_changed_corpus_rejects_before_snapshot_save(self):
        service = ReportService()
        query = service.query

        def changed(**kwargs):
            if kwargs["limit"] == 1:
                service.revision += 1
            return query(**kwargs)

        service.query = changed
        with self.assertRaisesRegex(DmlRejected, "corpus_changed"):
            run_report(service)
        self.assertFalse(any(name == "create" for name, _ in service.calls))

    def test_empty_report_retains_truthful_zero_coverage(self):
        service = ReportService(0)
        run_report(service)
        doc = service.calls[-1][1]["document"]
        self.assertEqual(doc["rows"], [])
        self.assertEqual(doc["scanned"], 0)
        self.assertEqual(doc["matched_in_window"], 0)
        self.assertTrue(doc["complete"])
        self.assertFalse(doc["has_more"])

    def test_unicode_summary_preserves_partial_coverage_before_truncation(self):
        service = ReportService()
        value = report_command(limit=2) | {"title": "界" * 160, "query_description": "界" * 512}
        run_report(service, value)
        summary = service.calls[-1][1]["document"]["semantic_summary"]
        self.assertTrue(
            summary.startswith(
                "Historical contact report: 2 captured, 3 matched among 3 scanned. Partial selection."
            )
        )
        self.assertLessEqual(len(summary.encode("utf-8")), 1800)

    def test_report_has_read_only_contextual_view_and_delete_only_crud(self):
        manifest = json.loads((REPORT_ROOT / "plugin.json").read_text())
        view = next(
            item
            for item in manifest["view_types"]
            if item["view_type_id"] == "crm.simple.query_report.contextual.v1"
        )
        self.assertEqual(view["bridge_version"], 3)
        self.assertEqual(
            view["subject_access"], [{"kind": "domain_record", "record_type_id": REPORT}]
        )
        self.assertEqual(
            view["record_access"], [{"record_type_id": REPORT, "operations": ["read"]}]
        )
        forms = [
            item
            for item in manifest["domain_record_presentations"]
            if item["domain_record_type_id"] == REPORT
        ]
        self.assertEqual([item["operation"] for item in forms], ["delete"])
        facet = next(
            item
            for item in manifest["semantic_facets"]
            if item["facet_id"] == "crm.query_report.summary.text.v2"
        )
        self.assertEqual(facet["material_selector"], "/semantic_summary")
        self.assertIn(view["script_path"], manifest["runtime_artifacts"])
        self.assertIn(view["style_path"], manifest["runtime_artifacts"])
