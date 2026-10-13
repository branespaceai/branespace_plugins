import json
import unittest

from crm_dml.presentation import selection_presentation


def result(rows):
    return dict(
        status="completed",
        record_type_id="crm.contact.v2",
        rows=rows,
        corpus_revision=7,
        scanned=50,
        matched_in_window=len(rows),
        scan_complete=False,
        next={"continuation": "not-for-the-view"},
    )


def row(number, **document):
    return dict(record_id=f"00000000-0000-4000-8000-{number:012d}", revision=2, document=document)


class QueryPresentationTests(unittest.TestCase):
    def test_exact_returned_rows_with_partial_coverage_and_no_continuation(self):
        value = json.loads(
            selection_presentation(result([row(1, full_name="Zoë", lifecycle_stage="lead")]))
        )
        self.assertEqual(value["rows"][0]["values"], dict(full_name="Zoë", lifecycle_stage="lead"))
        self.assertEqual(value["selected_count"], 1)
        self.assertTrue(value["has_more"])
        self.assertFalse(value["scan_complete"])
        self.assertNotIn("not-for-the-view", json.dumps(value))

    def test_schema_mutation_rejection_and_unknown_operations_do_not_offer_results(self):
        for value in (
            {"status": "schema"},
            {"status": "mutation_result"},
            {"status": "rejected"},
            {"status": "unknown", "rows": []},
        ):
            self.assertEqual(selection_presentation(value), "")

    def test_long_structured_and_unsafe_integer_columns_are_explicitly_omitted(self):
        value = json.loads(
            selection_presentation(
                result(
                    [row(1, notes="n" * 257, relation={"id": "private"}, amount=2**60, name="A")]
                )
            )
        )
        self.assertEqual(value["columns"], ["name"])
        self.assertEqual(value["omitted_columns"], ["amount", "notes", "relation"])

    def test_size_limit_preserves_selected_count_and_marks_truncation(self):
        source = result(
            [row(i, **{f"field{field}": "界" * 256 for field in range(12)}) for i in range(50)]
        )
        raw = selection_presentation(source)
        value = json.loads(raw)
        self.assertLessEqual(len(raw.encode()), 24 * 1024)
        self.assertEqual(value["selected_count"], 50)
        self.assertLess(len(value["rows"]), 50)
        self.assertTrue(value["truncated"])

    def test_empty_complete_selection_is_displayable(self):
        source = result([])
        source.update(scanned=0, scan_complete=True, next=None)
        value = json.loads(selection_presentation(source))
        self.assertEqual(value["rows"], [])
        self.assertFalse(value["truncated"])
        self.assertTrue(value["scan_complete"])
