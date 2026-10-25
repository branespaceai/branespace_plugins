"""The query statements, their values, and the reports' dates, methods and columns."""

from __future__ import annotations

import unittest

from tests.policy import check_statement, classify
from tests.support import (
    EXAMPLE_RID,
    MAX_ITEM_IDS,
    MAX_NAME,
    MAX_POSITION,
    QUERY_ENTITIES,
    STATEMENTS,
    query,
    real,
    request,
)

_TEMPLATES = tuple(STATEMENTS)


def _fill(template: str, **values: str) -> str:
    """A template with the given placeholders replaced, the rest as concrete defaults."""
    defaults = {"ENTITY": "Customer", "TXN": "Invoice", "POSITION": "1", "NAME": "Acme",
                "ITEM_IDS": "'19', '20'", "START": "2026-07-01", "END": "2026-09-30",
                "DOC_NUMBER": "1001", "CUSTOMER_ID": "58", "VENDOR_ID": "41"}
    defaults.update(values)
    text = template
    # Longer names first, so that END does not cut into nothing and ITEM_IDS stays whole.
    for name in sorted(defaults, key=len, reverse=True):
        text = text.replace(f"'{name}'", f"'{defaults[name]}'").replace(f"%{name}%",
                                                                       f"%{defaults[name]}%")
        text = text.replace(f"({name})", f"({defaults[name]})")
        text = text.replace(f" {name} ", f" {defaults[name]} ")
        if text.endswith(f" {name}"):
            text = text[: -len(name)] + defaults[name]
    return text


def _txn_templates() -> list[str]:
    return [template for template in _TEMPLATES if " TXN " in template]


class StatementTests(unittest.TestCase):
    def test_every_statement_is_accepted_with_its_entities(self) -> None:
        self.assertEqual(len(_TEMPLATES), 12)
        for template in _TEMPLATES:
            self.assertEqual(classify(request("QUERY", STATEMENT=template)), "QUERY", template)
            entities = STATEMENTS[template] or (QUERY_ENTITIES if "ENTITY" in template else ())
            for entity in entities or ("Customer",):
                statement = _fill(template, ENTITY=entity, TXN=entity)
                self.assertEqual(check_statement(statement, False), template, statement)
                self.assertEqual(classify(query(statement)), "QUERY", statement)

    def test_entities_outside_a_statement_are_rejected(self) -> None:
        for template in _templates_with_entities():
            allowed = STATEMENTS[template] or QUERY_ENTITIES
            for entity in ("Employee", "JournalEntry", "Deposit", "Purchase", "SalesReceipt",
                           "CreditMemo", "Attachable", "TaxCode", "invoice", "INVOICE",
                           *(e for e in QUERY_ENTITIES if e not in allowed)):
                statement = _fill(template, ENTITY=entity, TXN=entity)
                with self.assertRaisesRegex(AssertionError, "takes the entities|documented",
                                            msg=statement):
                    classify(query(statement))
        # Fixed entities and fields cannot be swapped either.
        for statement in (
            "SELECT * FROM Customer WHERE Name LIKE '%Acme%' ORDERBY Name STARTPOSITION 1 "
            "MAXRESULTS 25",
            "SELECT * FROM Invoice WHERE VendorRef = '41' ORDERBY TxnDate DESC STARTPOSITION 1 "
            "MAXRESULTS 25",
            "SELECT * FROM Customer WHERE Id IN ('1') STARTPOSITION 1 MAXRESULTS 10",
        ):
            with self.assertRaises(AssertionError, msg=statement):
                classify(query(statement))

    def test_positions_and_page_sizes(self) -> None:
        template = _TEMPLATES[0]
        for position in ("1", "26", "51", "5", str(MAX_POSITION)):
            for page in ("25", "5"):
                statement = _fill(template, POSITION=position).replace("MAXRESULTS 25",
                                                                       "MAXRESULTS " + page)
                self.assertEqual(classify(query(statement)), "QUERY", statement)
        for position in ("0", "01", "10000", "-1", "1.5", "", "1 ", "POSITION", "\u0661"):
            statement = _fill(template, POSITION=position)
            with self.assertRaises(AssertionError, msg=statement):
                classify(query(statement))
        for page in ("100", "1000", "26", "0", "05", "10"):
            statement = _fill(template).replace("MAXRESULTS 25", "MAXRESULTS " + page)
            with self.assertRaises(AssertionError, msg=statement):
                classify(query(statement))
        # The item IDs statement has a fixed first row and page.
        items = _TEMPLATES[6]
        for changed in (items.replace("STARTPOSITION 1", "STARTPOSITION 11"),
                        items.replace("MAXRESULTS 10", "MAXRESULTS 25")):
            with self.assertRaises(AssertionError, msg=changed):
                classify(query(_fill(changed)))

    def test_names_to_look_for(self) -> None:
        names = [template for template in _TEMPLATES if "%NAME%" in template]
        self.assertEqual(len(names), 4)
        for value in ("A", "Acme", "Acme & Sons, Inc.", "Bob-Smith", "3M", "x" * MAX_NAME,
                      "Cool Cars", "a b c"):
            for template in names:
                self.assertEqual(classify(query(_fill(template, NAME=value))), "QUERY", value)
        for value in ("", " Acme", "Acme ", "Acme  Inc", "O'Brien", "100%", "a_b", "a\\b",
                      'a"b', "x" * (MAX_NAME + 1), "Caf\u00e9", "a\tb", "a\nb", "a@b", "a;b",
                      "a/b", "(a)"):
            for template in names:
                statement = _fill(template, NAME=value)
                with self.assertRaises(AssertionError, msg=statement):
                    classify(query(statement))

    def test_item_ids_dates_documents_and_references(self) -> None:
        items = _TEMPLATES[6]
        for ids in ("'1'", "'19', '20'", ", ".join(f"'{n}'" for n in range(1, 11))):
            self.assertEqual(classify(query(_fill(items, ITEM_IDS=ids))), "QUERY", ids)
        for ids in ("", "'19','20'", "'19',  '20'", "19, 20", "'19', '19'", "'0'", "'019'",
                    ", ".join(f"'{n}'" for n in range(1, MAX_ITEM_IDS + 2)), "'19', ''",
                    "'1' OR '1'", "ITEM_IDS"):
            statement = _fill(items, ITEM_IDS=ids)
            with self.assertRaises(AssertionError, msg=statement):
                classify(query(statement))
        dates = _txn_templates()[0]
        for start, end in (("2026-07-01", "2026-07-01"), ("2020-01-01", "2026-12-31")):
            self.assertEqual(classify(query(_fill(dates, START=start, END=end))), "QUERY")
        for start, end in (("2026-09-30", "2026-07-01"), ("2026-02-30", "2026-03-01"),
                           ("2026-7-1", "2026-09-30"), ("20260701", "20260930"),
                           ("2026-07-01T00:00:00", "2026-09-30"), ("START", "END"),
                           ("2026-07-01", "END")):
            statement = _fill(dates, START=start, END=end)
            with self.assertRaises(AssertionError, msg=statement):
                classify(query(statement))
        document = _txn_templates()[1]
        for value in ("1001", "INV-2026-0001", "a" * 21):
            self.assertEqual(classify(query(_fill(document, DOC_NUMBER=value))), "QUERY")
        for value in ("", "a" * 22, "10 01", "10'01", "10%", "#1001", "DOC_NUMBER"):
            with self.assertRaises(AssertionError, msg=value):
                classify(query(_fill(document, DOC_NUMBER=value)))
        for template, key in ((_txn_templates()[2], "CUSTOMER_ID"), (_TEMPLATES[10], "VENDOR_ID")):
            for value in ("1", "58", "9" * 20):
                self.assertEqual(classify(query(_fill(template, **{key: value}))), "QUERY")
            for value in ("0", "058", "9" * 21, "a", "", "58 ", key):
                with self.assertRaises(AssertionError, msg=(key, value)):
                    classify(query(_fill(template, **{key: value})))

    def test_statements_are_byte_exact(self) -> None:
        base = _fill(_TEMPLATES[0])
        for statement in (
            base.lower(), base.replace("SELECT *", "SELECT Id"), base.replace(" ", "  ", 1),
            base + " ", " " + base, base + ";", base.replace("MAXRESULTS", "MAXRESULT"),
            "SELECT * FROM Customer WHERE Active IN (true, false) STARTPOSITION 1 MAXRESULTS 25",
            "SELECT * FROM Customer STARTPOSITION 1 MAXRESULTS 25 ORDERBY Id",
            "SELECT * FROM Invoice WHERE TxnDate >= '2026-07-01' OR TxnDate <= '2026-09-30' "
            "ORDERBY TxnDate DESC STARTPOSITION 1 MAXRESULTS 25",
            "SELECT * FROM Invoice WHERE TxnDate >= '2026-07-01' AND TxnDate <= '2026-09-30' "
            "ORDERBY TxnDate STARTPOSITION 1 MAXRESULTS 25",
            "SELECT * FROM Invoice WHERE Balance > '1000' ORDERBY DueDate STARTPOSITION 1 "
            "MAXRESULTS 25",
            "SELECT * FROM Customer WHERE DisplayName LIKE '%Acme%' STARTPOSITION 1 "
            "MAXRESULTS 25",
            "SELECT * FROM Customer WHERE DisplayName LIKE 'Acme' ORDERBY DisplayName "
            "STARTPOSITION 1 MAXRESULTS 25",
            "STATEMENT", "", "SELECT * FROM Customer",
        ):
            with self.assertRaises(AssertionError, msg=statement):
                classify(query(statement))
        # The placeholder statement goes only with the placeholder config.
        self.assertEqual(classify(request("QUERY")), "QUERY")
        self.assertEqual(check_statement("STATEMENT", True), "STATEMENT")


def _templates_with_entities() -> list[str]:
    return [template for template in _TEMPLATES if "ENTITY" in template or " TXN " in template]


class ReportTests(unittest.TestCase):
    def test_reports_take_dates_from_one_to_184_days(self) -> None:
        for form in ("PROFIT_LOSS", "BALANCE_SHEET", "TRIAL_BALANCE"):
            for method in ("Accrual", "Cash"):
                for start, end in (("2026-07-01", "2026-07-01"), ("2026-01-01", "2026-07-03"),
                                   ("2025-12-31", "2026-01-31")):
                    arguments = real(form, START=start, END=end, METHOD=method)
                    self.assertEqual(classify(arguments), form, arguments)
        self.assertEqual(classify(real("CASH_FLOW", START="2026-01-01", END="2026-07-03")),
                         "CASH_FLOW")
        for start, end in (("2026-01-01", "2026-07-04"), ("2026-07-02", "2026-07-01"),
                           ("2025-01-01", "2026-01-01"), ("2026-02-29", "2026-03-31"),
                           ("2026-7-1", "2026-07-31"), ("START", "END"), ("", "2026-07-01")):
            for form in ("PROFIT_LOSS", "CASH_FLOW"):
                values = {"START": start, "END": end}
                if form == "PROFIT_LOSS":
                    values["METHOD"] = "Accrual"
                with self.assertRaises(AssertionError, msg=(form, start, end)):
                    classify(real(form, **values))

    def test_methods_columns_and_parameters(self) -> None:
        for method in ("accrual", "CASH", "Accrual ", "", "METHOD", "Both"):
            with self.assertRaises(AssertionError, msg=method):
                classify(real("PROFIT_LOSS", START="2026-07-01", END="2026-07-31",
                              METHOD=method))
        good = real("PROFIT_LOSS", START="2026-07-01", END="2026-07-31", METHOD="Accrual")
        index = good.index("summarize_column_by=Total")
        for column in ("Month", "Customers", "Total ", "total"):
            changed = (*good[:index], "summarize_column_by=" + column, *good[index + 1 :])
            with self.assertRaises(AssertionError, msg=column):
                classify(changed)
        start = good.index("start_date=2026-07-01")
        for extra in (("--url-query", "date_macro=This Fiscal Year"),
                      ("--url-query", "qzurl=true"), ("--url-query", "customer=58"),
                      ("--url-query", "sort_order=descend")):
            with self.assertRaises(AssertionError, msg=extra):
                classify((*good[: start - 1], *extra, *good[start - 1 :]))
        # The parameters keep their order, and the cash flow report takes no method.
        swapped = list(good)
        swapped[start], swapped[start + 2] = swapped[start + 2], swapped[start]
        with self.assertRaises(AssertionError):
            classify(tuple(swapped))
        cash_flow_with_method = (*good[:-1], good[-1].replace("ProfitAndLoss", "CashFlow"))
        with self.assertRaises(AssertionError):
            classify(cash_flow_with_method)
        profit_without_method = real("CASH_FLOW", START="2026-07-01", END="2026-07-31")
        with self.assertRaises(AssertionError):
            classify((*profit_without_method[:-1],
                      profit_without_method[-1].replace("CashFlow", "ProfitAndLoss")))

    def test_writes_are_not_reports_or_queries(self) -> None:
        # A request ID never goes with a read, and a read's values never go with a write.
        report = real("PROFIT_LOSS", START="2026-07-01", END="2026-07-31", METHOD="Cash")
        with self.assertRaises(AssertionError):
            classify((*report[:-3], "--url-query", "requestid=" + EXAMPLE_RID, *report[-2:]))
        with self.assertRaises(AssertionError):
            classify(real("UPDATE", RID=EXAMPLE_RID, body="UPDATE_BODY"))


if __name__ == "__main__":
    unittest.main()
