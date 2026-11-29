"""Requests outside the six allowed forms stay refused, however close they come."""

from __future__ import annotations

import unittest

from tests.support import (
    BOB_QUERY,
    DRIVE_SKILL_LIST_FIELDS,
    LIST_FIELDS,
    RAW_INPUT,
    READ_PREFIX,
    RECENT_QUERY,
    TAILS,
    WRITE_PREFIX,
    classify,
)


class RejectedRequestTests(unittest.TestCase):
    def test_rejected_shapes_stay_rejected(self) -> None:
        metadata = ("sheets", "metadata", "SPREADSHEET_ID")
        name = "--query=mimeType = 'application/vnd.google-apps.spreadsheet' and name contains '{}'"
        name += " and trashed = false"
        good_append = ("sheets", "append", "SPREADSHEET_ID", "'Expenses'!A1")
        values = '--values-json=[["2026-11-27","Coffee",3.5]]'
        i, j = READ_PREFIX.index("--readonly"), READ_PREFIX.index("--wrap-untrusted")
        bad = {
            "clear": READ_PREFIX + ("sheets", "clear", "SPREADSHEET_ID", "'Sheet1'!A1:B2"),
            "delete tab": WRITE_PREFIX + ("sheets", "delete-tab", "SPREADSHEET_ID", "--tab=X"),
            "batch request": WRITE_PREFIX
            + ("sheets", "batch-request", "SPREADSHEET_ID", "--requests-json=[]"),
            "batch update": WRITE_PREFIX + ("sheets", "batch-update", "SPREADSHEET_ID"),
            "batch alias": WRITE_PREFIX + ("sheets", "batch", "SPREADSHEET_ID"),
            "find replace": WRITE_PREFIX + ("sheets", "find-replace", "SPREADSHEET_ID", "a", "b"),
            "rename tab": WRITE_PREFIX + ("sheets", "rename-tab", "SPREADSHEET_ID"),
            "export": READ_PREFIX + ("sheets", "export", "SPREADSHEET_ID", "--format=csv"),
            "raw": READ_PREFIX + ("sheets", "raw", "SPREADSHEET_ID"),
            "info alias": READ_PREFIX + ("sheets", "info", "SPREADSHEET_ID"),
            "read alias": READ_PREFIX + ("sheets", "read", "SPREADSHEET_ID", "'Sheet1'!A1:B2"),
            "set alias": WRITE_PREFIX
            + ("sheets", "set", "SPREADSHEET_ID", "'Sheet1'!A1:A1", '--values-json=[["x"]]'),
            "add alias": WRITE_PREFIX + ("sheets", "add", "SPREADSHEET_ID", "'Sheet1'!A1", values),
            "sheet alias": READ_PREFIX + ("sheet", "metadata", "SPREADSHEET_ID"),
            "drive share": READ_PREFIX + ("drive", "share", "SPREADSHEET_ID", "--to=anyone"),
            "drive get": READ_PREFIX + ("drive", "get", "SPREADSHEET_ID"),
            "drive download": READ_PREFIX + ("drive", "download", "SPREADSHEET_ID", "--out=-"),
            "top-level ls": READ_PREFIX + ("ls", "--max=10"),
            "drive search": READ_PREFIX + ("drive", "search", "budget"),
            "metadata without readonly": WRITE_PREFIX + metadata,
            "append with readonly": READ_PREFIX
            + good_append
            + (values, "--insert=INSERT_ROWS", RAW_INPUT),
            "append without raw": WRITE_PREFIX + good_append + (values, "--insert=INSERT_ROWS"),
            "append user entered": WRITE_PREFIX
            + good_append
            + (values, "--insert=INSERT_ROWS", "--input=USER_ENTERED"),
            "append raw first": WRITE_PREFIX
            + good_append
            + (RAW_INPUT, values, "--insert=INSERT_ROWS"),
            "append overwrite": WRITE_PREFIX
            + good_append
            + (values, "--insert=OVERWRITE", RAW_INPUT),
            "append no insert": WRITE_PREFIX + good_append + (values, RAW_INPUT),
            "append second raw": WRITE_PREFIX
            + good_append
            + (values, "--insert=INSERT_ROWS", RAW_INPUT, "--input=USER_ENTERED"),
            "append at B7": WRITE_PREFIX
            + ("sheets", "append", "SPREADSHEET_ID", "'Expenses'!B7", values)
            + ("--insert=INSERT_ROWS", RAW_INPUT),
            "append sheet only": WRITE_PREFIX
            + ("sheets", "append", "SPREADSHEET_ID", "'Expenses'", values)
            + ("--insert=INSERT_ROWS", RAW_INPUT),
            "append values file": WRITE_PREFIX
            + good_append
            + ("--values-json=@/etc/hosts", "--insert=INSERT_ROWS", RAW_INPUT),
            "append values stdin": WRITE_PREFIX
            + good_append
            + ("--values-json=-", "--insert=INSERT_ROWS", RAW_INPUT),
            "append positional": WRITE_PREFIX
            + good_append
            + ("a|b,c|d", "--insert=INSERT_ROWS", RAW_INPUT),
            "append copy validation": WRITE_PREFIX
            + good_append
            + (values, "--copy-validation-from=Sheet1!A2:D2", "--insert=INSERT_ROWS", RAW_INPUT),
            "update named range": WRITE_PREFIX
            + ("sheets", "update", "SPREADSHEET_ID", "Totals", '--values-json=[["x"]]', RAW_INPUT),
            "update whole columns": WRITE_PREFIX
            + ("sheets", "update", "SPREADSHEET_ID", "'Sheet1'!A:B", '--values-json=[["x","y"]]')
            + (RAW_INPUT,),
            "update without raw": WRITE_PREFIX
            + ("sheets", "update", "SPREADSHEET_ID", "'Sheet1'!A1:A1", '--values-json=[["x"]]'),
            "update formula check": WRITE_PREFIX
            + ("sheets", "update", "SPREADSHEET_ID", "'Sheet1'!A1:A1", '--values-json=[["x"]]')
            + ("--fail-on-formula-error", RAW_INPUT),
            "get formulas": READ_PREFIX
            + ("sheets", "get", "SPREADSHEET_ID", "'Sheet1'!A1:B2", "--render=FORMULA"),
            "get columns": READ_PREFIX
            + ("sheets", "get", "SPREADSHEET_ID", "'Sheet1'!A1:B2", "--dimension=COLUMNS"),
            "get unquoted title": READ_PREFIX + ("sheets", "get", "SPREADSHEET_ID", "Sheet1!A1:B2"),
            "get whole sheet": READ_PREFIX + ("sheets", "get", "SPREADSHEET_ID", "'Sheet1'"),
            "get 101 rows": READ_PREFIX + ("sheets", "get", "SPREADSHEET_ID", "'Sheet1'!A1:A101"),
            "get 501 cells": READ_PREFIX + ("sheets", "get", "SPREADSHEET_ID", "'Sheet1'!A1:Z20"),
            "get reversed": READ_PREFIX + ("sheets", "get", "SPREADSHEET_ID", "'Sheet1'!B2:A1"),
            "get lone quote": READ_PREFIX + ("sheets", "get", "SPREADSHEET_ID", "'Bob's'!A1:B2"),
            "get three letters": READ_PREFIX
            + ("sheets", "get", "SPREADSHEET_ID", "'Sheet1'!AAA1:AAA2"),
            "get row zero": READ_PREFIX + ("sheets", "get", "SPREADSHEET_ID", "'Sheet1'!A0:B2"),
            "url id": READ_PREFIX
            + ("sheets", "metadata", "https://docs.google.com/spreadsheets/d/1Ab/edit"),
            "id dash": READ_PREFIX + ("sheets", "metadata", "-x"),
            "list without all": READ_PREFIX
            + ("drive", "ls", RECENT_QUERY, "--max=10", LIST_FIELDS),
            "list parent": READ_PREFIX + ("drive", "ls", "--parent=root", "--max=10", LIST_FIELDS),
            "any file query": READ_PREFIX
            + ("drive", "ls", "--all", "--query=trashed = false", "--max=10", LIST_FIELDS),
            "drive skill mask": READ_PREFIX
            + ("drive", "ls", "--all", RECENT_QUERY, "--max=10", DRIVE_SKILL_LIST_FIELDS),
            "no fields": READ_PREFIX + ("drive", "ls", "--all", RECENT_QUERY, "--max=10"),
            "fields star": READ_PREFIX
            + ("drive", "ls", "--all", RECENT_QUERY, "--max=10", "--fields=*"),
            "or injection": READ_PREFIX
            + (
                "drive",
                "ls",
                "--all",
                name.format("a' or trashed = true or name contains 'b"),
                "--max=10",
                LIST_FIELDS,
            ),
            "unescaped quote": READ_PREFIX
            + ("drive", "ls", "--all", name.format("Bob's"), "--max=10", LIST_FIELDS),
            "newline": READ_PREFIX
            + ("drive", "ls", "--all", name.format("a\nb"), "--max=10", LIST_FIELDS),
            "long name": READ_PREFIX
            + ("drive", "ls", "--all", name.format("a" * 201), "--max=10", LIST_FIELDS),
            "bidi in name": READ_PREFIX
            + ("drive", "ls", "--all", name.format("a\u202eb"), "--max=10", LIST_FIELDS),
            "max 500": READ_PREFIX
            + ("drive", "ls", "--all", RECENT_QUERY, "--max=500", LIST_FIELDS),
            "limit": READ_PREFIX
            + ("drive", "ls", "--all", RECENT_QUERY, "--limit=10", LIST_FIELDS),
            "page empty": READ_PREFIX + TAILS["list recent spreadsheets"] + ("--page=",),
            "two pages": READ_PREFIX + TAILS["list recent spreadsheets"] + ("--page=a", "--page=b"),
            "page on metadata": READ_PREFIX + metadata + ("--page=abc",),
            "select": READ_PREFIX + ("--select=sheets.0.properties",) + metadata,
            "results-only": READ_PREFIX + metadata + ("--results-only",),
            "env GOG_JSON": ("GOG_JSON=1",) + READ_PREFIX + metadata,
            "env api base": ("GOG_GOOGLE_API_BASE_URL=https://x",) + READ_PREFIX + metadata,
            "readonly false": READ_PREFIX[:i]
            + ("--readonly=false",)
            + READ_PREFIX[i + 1 :]
            + metadata,
            "wrap false": READ_PREFIX[:j]
            + ("--wrap-untrusted=false",)
            + READ_PREFIX[j + 1 :]
            + metadata,
            "home": READ_PREFIX + ("--home=/private/tmp/empty",) + metadata,
            "client": READ_PREFIX + ("--client=sheets",) + metadata,
            "access token": READ_PREFIX + ("--access-token=x",) + metadata,
            "shell": ("/bin/sh", "-c", "command -v gog"),
            "auth": ("GOG", "auth", "list"),
            "short json": ("GOG", "--account=ACCOUNT", "-j", "sheets", "metadata", "X"),
            "trailing exact all": READ_PREFIX + metadata + ("--enable-commands-exact=all",),
            "trailing enable sheets": READ_PREFIX + metadata + ("--enable-commands=sheets",),
            "trailing acct": READ_PREFIX + metadata + ("--acct=other@example.com",),
            "trailing -a": READ_PREFIX + metadata + ("-a", "other@example.com"),
            "second account": READ_PREFIX + ("--account=other@example.com",) + metadata,
            "repeated readonly": READ_PREFIX + metadata + ("--readonly",),
            "machine alias": READ_PREFIX + metadata + ("--machine",),
            "noninteractive": READ_PREFIX + ("--noninteractive",) + metadata,
            "dry run": WRITE_PREFIX + TAILS["append rows"] + ("--dry-run",),
            "force": WRITE_PREFIX + TAILS["update range"] + ("--force",),
            "docs cat": READ_PREFIX + ("docs", "cat", "FILE_ID"),
            "gog send": READ_PREFIX + ("send", "--to=someone@example.com"),
        }
        self.assertEqual(len(bad), 89)
        for label, arguments in bad.items():
            with self.assertRaises(AssertionError, msg=label):
                classify(arguments)

    def test_name_queries_are_escaped_literals(self) -> None:
        def find(text: str) -> tuple[str, ...]:
            query = (
                "--query=mimeType = 'application/vnd.google-apps.spreadsheet' and name contains"
                f" '{text}' and trashed = false"
            )
            return READ_PREFIX + ("drive", "ls", "--all", query, "--max=10", LIST_FIELDS)

        for text in ("Bob\\'s budget", "a \\\\ b", "Rozpo\u010det", "x" * 200):
            self.assertEqual(classify(find(text)), "drive.ls", text)
        self.assertEqual(
            classify(READ_PREFIX + TAILS["find by name"][:3] + (BOB_QUERY, "--max=5", LIST_FIELDS)),
            "drive.ls",
        )
        for text in ("Bob's", "a' or name contains 'b", "a\nb", "a\tb", "a\u202eb", "x" * 201):
            with self.assertRaises(AssertionError, msg=repr(text)):
                classify(find(text))


if __name__ == "__main__":
    unittest.main()
