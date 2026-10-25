"""The two write bodies: keys and their order, types, exact amounts, text, the marker, the
request ID, sizes and placeholders."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_body, check_text, classify
from tests.support import (
    CREATE_LINES,
    EXAMPLE_RID,
    MAX_BODY_BYTES,
    MAX_BODY_TEXT,
    MAX_LINES,
    MAX_TEXT,
    UPDATE_LINES,
    create_body,
    line,
    real,
    request,
    update_body,
)

_OTHER_RID = "1b4e28ba-2fa1-4d3b-a3f5-ef19b5a7633b"


def _update(body: str, rid: str = EXAMPLE_RID) -> str:
    return classify(real("UPDATE", RID=rid, body=body))


def _create(body: str, rid: str = EXAMPLE_RID) -> str:
    return classify(real("CREATE", RID=rid, body=body))


class UpdateTests(unittest.TestCase):
    def test_the_seven_documented_shapes_are_accepted(self) -> None:
        shapes = ({"memo": "Valid for 30 days."}, {"note": "Checked by phone"},
                  {"expiry": "2026-11-30"}, {"memo": "A", "note": "B"},
                  {"memo": "A", "expiry": "2026-11-30"}, {"note": "B", "expiry": "2026-11-30"},
                  {"memo": "A", "note": "B", "expiry": "2026-11-30"})
        self.assertEqual(len(shapes), len(UPDATE_LINES))
        for fields in shapes:
            self.assertEqual(_update(update_body(**fields)), "UPDATE", fields)
        for estimate, sync in (("1", "0"), ("9" * 20, "9" * 10), ("177", "12")):
            self.assertEqual(_update(update_body(estimate, sync, note="x")), "UPDATE")

    def test_keys_order_and_types_outside_the_lines_are_rejected(self) -> None:
        bad = (
            '{"Id":"177","SyncToken":"2","sparse":true}',
            '{"Id":"177","SyncToken":"2","sparse":false,"PrivateNote":"x"}',
            '{"Id":"177","SyncToken":"2","PrivateNote":"x"}',
            '{"Id":"177","SyncToken":"2","sparse":"true","PrivateNote":"x"}',
            '{"SyncToken":"2","Id":"177","sparse":true,"PrivateNote":"x"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"ExpirationDate":"2026-11-30",'
            '"PrivateNote":"x"}',
            '{"Id":177,"SyncToken":"2","sparse":true,"PrivateNote":"x"}',
            '{"Id":"177","SyncToken":2,"sparse":true,"PrivateNote":"x"}',
            '{"Id":"0177","SyncToken":"2","sparse":true,"PrivateNote":"x"}',
            '{"Id":"177","SyncToken":"02","sparse":true,"PrivateNote":"x"}',
            '{"Id":"177","SyncToken":"12345678901","sparse":true,"PrivateNote":"x"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"CustomerMemo":"x"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"CustomerMemo":{"value":"x","x":1}}',
            '{"Id":"177","SyncToken":"2","sparse":true,"CustomerMemo":{"value":5}}',
            '{"Id":"177","SyncToken":"2","sparse":true,"PrivateNote":5}',
            '{"Id":"177","SyncToken":"2","sparse":true,"ExpirationDate":"2026-02-30"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"ExpirationDate":20261130}',
            '{"Id":"177","SyncToken":"2","sparse":true,"TxnStatus":"Accepted"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"PrivateNote":"x","EmailStatus":'
            '"NeedToSend"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"BillEmail":{"Address":"a@b.example"}}',
            '{"Id":"177","SyncToken":"2","sparse":true,"DocNumber":"1002"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"PrivateNote":"x","PrivateNote":"y"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"PrivateNote":"x"}{}',
            '{"Id":"177", "SyncToken":"2","sparse":true,"PrivateNote":"x"}',
            '{"Id":"177","SyncToken":"2","sparse":true,"PrivateNote":"\\u0078"}',
            '[{"Id":"177","SyncToken":"2","sparse":true,"PrivateNote":"x"}]',
            '{"Id":"177","SyncToken":"2","sparse":true,"PrivateNote":"x"}\n',
        )
        for body in bad:
            with self.assertRaises(AssertionError, msg=body):
                _update(body)

    def test_placeholders_go_only_with_the_placeholder_config(self) -> None:
        for body in (*UPDATE_LINES, "UPDATE_BODY"):
            self.assertEqual(classify(request("UPDATE", body=body)), "UPDATE")
            self.assertEqual(check_body("UPDATE", body), "UPDATE")
            with self.assertRaisesRegex(AssertionError, "placeholder"):
                _update(body)
        for body in (*CREATE_LINES, "CREATE_BODY"):
            self.assertEqual(classify(request("CREATE", body=body)), "CREATE")
            with self.assertRaisesRegex(AssertionError, "placeholder"):
                _create(body)
            with self.assertRaises(AssertionError):
                check_body("UPDATE", body)


class CreateTests(unittest.TestCase):
    def test_documented_creates_are_accepted(self) -> None:
        two = [line(), line("20", "1.5", "80.00", "120.00", "Second visit")]
        for body in (
            create_body(),
            create_body(two, expiry="2026-11-30", memo="Thank you for asking.",
                        note="Survey estimate"),
            create_body(expiry="2026-10-15"),
            create_body(memo="Line one\nLine two"),
            create_body([line(description="Site survey")] * MAX_LINES),
            create_body([line("19", "9999.99", "10.00", "99999.90")]),
            create_body([line("19", "0.25", "0.04", "0.01")]),
            create_body([line("19", "1", "100000.00", "100000.00")]),
        ):
            self.assertEqual(_create(body), "CREATE", body)

    def test_amounts_are_exact_and_bounded(self) -> None:
        bad_lines = (
            line(amount="250.0"), line(amount="250"), line(amount="250.001"),
            line(amount="249.99"), line(amount="-250.00"), line(amount='"250.00"'),
            line(amount="2.5e2"), line(qty="2.0", amount="250.00"),
            line(qty="1.50", price="10.00", amount="15.00"), line(qty="0", amount="0.00"),
            line(qty="-2", amount="-250.00"), line(qty="10000", price="1.00", amount="10000.00"),
            line(qty="1.5", price="10.01", amount="15.02"), line(price="125", amount="250.00"),
            line(price="125.0", amount="250.00"), line(price="0.00", amount="0.00"),
            line(qty="1", price="100000.01", amount="100000.01"),
            line(qty='"2"'), line(item="019"), line(item="0"), line(item="19 "),
        )
        for bad in bad_lines:
            with self.assertRaises(AssertionError, msg=bad):
                _create(create_body([bad]))
        over = [line("19", "1", "60000.00", "60000.00"), line("20", "1", "40000.01", "40000.01")]
        with self.assertRaisesRegex(AssertionError, "add up"):
            _create(create_body(over))
        with self.assertRaises(AssertionError):
            _create(create_body([]))
        with self.assertRaises(AssertionError):
            _create(create_body([line()] * (MAX_LINES + 1)))

    def test_keys_order_and_values_outside_the_lines_are_rejected(self) -> None:
        good = create_body()
        bad = (
            good.replace('"TxnDate":"2026-10-15",', ""),
            good.replace('{"CustomerRef":{"value":"58"},"TxnDate":"2026-10-15"',
                         '{"TxnDate":"2026-10-15","CustomerRef":{"value":"58"}'),
            good.replace('"CustomerRef":{"value":"58"}', '"CustomerRef":{"value":58}'),
            good.replace('"CustomerRef":{"value":"58"}',
                         '"CustomerRef":{"value":"58","name":"Acme"}'),
            good.replace('"TxnDate":"2026-10-15"', '"TxnDate":"2026-13-01"'),
            create_body(expiry="2026-10-14"),
            good.replace('"DetailType":"SalesItemLineDetail"', '"DetailType":"GroupLineDetail"'),
            good.replace('"UnitPrice":125.00}', '"UnitPrice":125.00,"TaxCodeRef":{"value":"NON"}}'),
            good.replace(',"PrivateNote"', ',"EmailStatus":"NeedToSend","PrivateNote"'),
            good.replace(',"PrivateNote"', ',"BillEmail":{"Address":"a@b.example"},"PrivateNote"'),
            good.replace(',"PrivateNote"', ',"DocNumber":"1001","PrivateNote"'),
            good.replace(',"PrivateNote"', ',"TxnTaxDetail":{"TotalTax":0},"PrivateNote"'),
            good.replace(',"PrivateNote"', ',"CurrencyRef":{"value":"EUR"},"PrivateNote"'),
            good.replace(',"PrivateNote"', ',"ProjectRef":{"value":"1"},"PrivateNote"'),
            good.replace(',"PrivateNote"', ',"TotalAmt":250.00,"PrivateNote"'),
            good.replace('"Line":[', '"Line":[{"DetailType":"DiscountLineDetail","Amount":1.00},'),
            good.replace('"Qty":2,', '"Qty":2,"ServiceDate":"2026-10-15",'),
            good.replace('{"value":"19"}', '{"value":"19"},"ClassRef":{"value":"1"}'),
            create_body(rid=_OTHER_RID),
            create_body(note=""),
            good.replace(f"[brane {EXAMPLE_RID}]", f"[brane {EXAMPLE_RID}]x"),
            good.replace(f'"[brane {EXAMPLE_RID}]"', '"Survey estimate"'),
            good.replace(f"[brane {EXAMPLE_RID}]", f"[Brane {EXAMPLE_RID}]"),
            good.replace(f"[brane {EXAMPLE_RID}]", f" [brane {EXAMPLE_RID}]"),
            create_body(note=f"[brane {_OTHER_RID}]"),
            good.replace('"PrivateNote"', '"PrivateNote":"x","PrivateNote"'),
            good[:-1] + ',"PrivateNote":"y"}',
        )
        for body in bad:
            with self.assertRaises(AssertionError, msg=body):
                _create(body)
        # The marker carries the command's own request ID.
        self.assertEqual(_create(create_body(rid=_OTHER_RID), rid=_OTHER_RID), "CREATE")
        with self.assertRaises(AssertionError):
            _create(create_body(rid=_OTHER_RID), rid=EXAMPLE_RID)

    def test_request_ids_are_lower_case_uuids_of_version_4(self) -> None:
        for rid in (EXAMPLE_RID, _OTHER_RID, "00000000-0000-4000-8000-000000000000"):
            self.assertEqual(_update(update_body(note="x"), rid=rid), "UPDATE")
        for rid in (EXAMPLE_RID.upper(), EXAMPLE_RID.replace("-", ""), EXAMPLE_RID[:-1],
                    EXAMPLE_RID + "0", "9f3b6c2e-4d1a-3c8b-9e7f-2a1b3c4d5e6f",
                    "9f3b6c2e-4d1a-4c8b-7e7f-2a1b3c4d5e6f", "{" + EXAMPLE_RID + "}", "", "RID",
                    "x" * 50, EXAMPLE_RID + " "):
            with self.assertRaises(AssertionError, msg=rid):
                _update(update_body(note="x"), rid=rid)


class TextTests(unittest.TestCase):
    def test_texts_within_the_rules_are_accepted(self) -> None:
        for text in ("x", "t" * MAX_TEXT, "Valid for 30 days.", "Line one\nLine two",
                     "First\n\nThird", "Tom's & Jerry's <quote> 50% off: (a) [b] {c}",
                     "two  spaces", "  indented\nnot at the start"[2:], "#1 ~ ok `code`"):
            self.assertEqual(check_text(text), len(text))
            self.assertEqual(_update(update_body(memo=text)), "UPDATE", text)

    def test_texts_outside_the_rules_are_rejected(self) -> None:
        bad = ("", " ", "\n", " lead", "trail ", "\nlead", "trail\n", "a \nb", "a   b",
               "a\n\n\nb", 'say "hi"', '"', "a\\b", "a\tb", "a\rb", "a\r\nb", "a\x00b",
               "a\x7fb", "caf\u00e9", "\u201cquoted\u201d", "a\u200bb", "a\u202eb",
               "a\u00a0b", "t" * (MAX_TEXT + 1), "see [brane x]", "[BRANE x]",
               "Valid" + " " * 300 + "hidden", "Valid" + "\n" * 40 + "hidden", 5, None,
               ["x"], {"value": "x"})
        for text in bad:
            with self.assertRaises(AssertionError, msg=text):
                check_text(text)
            with self.assertRaises(AssertionError, msg=text):
                _update(json.dumps({"Id": "177", "SyncToken": "2", "sparse": True,
                                    "PrivateNote": text}, separators=(",", ":")))

    def test_a_quote_in_the_text_cannot_fake_the_body(self) -> None:
        faked = ('{"Id":"177","SyncToken":"2","sparse":true,"PrivateNote":"ok\\",\\"Expiration'
                 'Date\\":\\"2026-12-31"}')
        self.assertIn('"ExpirationDate":"2026-12-31', json.loads(faked)["PrivateNote"])
        with self.assertRaisesRegex(AssertionError, "double quote"):
            _update(faked)
        line_faked = create_body([line(description='Survey","Amount":1.00,"x":"')])
        with self.assertRaisesRegex(AssertionError, "double quote"):
            _create(line_faked)

    def test_total_text_and_body_size(self) -> None:
        third = "t" * MAX_TEXT
        self.assertEqual(_update(update_body(memo=third, note=third)), "UPDATE")
        full = create_body([line(description=third)], memo=third, note="n" * (MAX_TEXT - 45))
        self.assertEqual(_create(full), "CREATE")
        with self.assertRaisesRegex(AssertionError, f"at most {MAX_BODY_TEXT}"):
            _create(create_body([line(description=third), line("20", description=third)],
                                memo=third, note="x"))
        # An edit holds at most two texts of 1,000 characters, below the body's 3,000.
        self.assertLess(2 * MAX_TEXT, MAX_BODY_TEXT)
        with self.assertRaises(AssertionError):
            _create(create_body(note="n" * (MAX_TEXT - 44)))
        # The size cap is checked first; text within the rules keeps a body far below it.
        many = create_body([line(description="d" * 900)] * MAX_LINES)
        self.assertGreater(len(many.encode("ascii")), MAX_BODY_BYTES)
        with self.assertRaisesRegex(AssertionError, f"at most {MAX_BODY_BYTES} bytes"):
            check_body("CREATE", many, EXAMPLE_RID, False)
        widest = create_body([line(description="a\nb" * 100)] * 7, memo="t" * 100,
                             note="n" * 100)
        self.assertEqual(_create(widest), "CREATE")
        self.assertLess(len(widest.encode("ascii")), MAX_BODY_BYTES)


if __name__ == "__main__":
    unittest.main()
