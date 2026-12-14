"""Every document states the same exact command forms, and the query form locks before QUERY."""

from __future__ import annotations

import unittest

from tests.support import (
    COMMANDS_MD,
    DOCUMENTS,
    FORMS,
    LOCK,
    MAX_FILES,
    MAX_LIMIT,
    MAX_QUERY_BYTES,
    MAX_TOTAL_ARGUMENT_BYTES,
    QUERY_HEAD,
    QUERY_TAIL,
    README_MD,
    SAFE_MODE,
    SAFETY_MD,
    SETTINGS,
    SETUP_MD,
    SETUP_ONLY_LINES,
    SKILL_MD,
    USER_TERMINAL_LINES,
    classify,
    fenced_blocks,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    section,
    sh_lines,
)

_DUCKDB = "/opt/homebrew/bin/duckdb"
_CSV = "/Users/alice/Data/sales-2025.csv"
_LOAD = f"CREATE TABLE sales AS SELECT * FROM read_csv('{_CSV}');"
# Statements that the lock or safe mode makes fail; the documented examples never use them in QUERY.
_LOCKED_WORDS = ("COPY", "EXPORT", "IMPORT", "ATTACH", "CONNECT", "INSTALL", "LOAD ", "SET ", "RESET",
                 "FORMAT WEB")

# The three forms written out in full here, not built from support.py, so that a fixed argument
# dropped or changed in the documents and in support.py together still fails.
_EXACT_FORMS = {
    "check version": ["DUCKDB", "-no-init", "-version"],
    "list": ["/bin/ls", "-ln", "FOLDER"],
    "query": [
        "DUCKDB",
        "-no-init",
        "-no-agent",
        "-bail",
        "-cmd",
        "SET temp_directory=''; SET autoinstall_known_extensions=false; "
        "SET autoload_known_extensions=false; SET memory_limit='4GB'; SET max_execution_time=60000;",
        "-cmd",
        ".maxrows 40",
        "-cmd",
        ".maxwidth 200",
        "-cmd",
        ".highlight off",
        "-cmd",
        "CREATE TABLE TABLE_NAME AS SELECT * FROM READER('FILE');",
        "-cmd",
        "SET enable_external_access=false; SET disabled_filesystems='LocalFileSystem';",
        "-cmd",
        ".safe_mode",
        "-c",
        "QUERY",
    ],
}


def _query(*loads: str, query: str = "SELECT count(*) FROM sales", program: str = _DUCKDB,
           head: tuple[str, ...] = QUERY_HEAD, tail: tuple[str, ...] = QUERY_TAIL
           ) -> tuple[str, ...]:
    pairs = [part for load in (loads or (_LOAD,)) for part in ("-cmd", load)]
    return (program, *head, *pairs, *tail, query)


def _load(name: str, path: str, reader: str = "read_csv", limit: str = "") -> str:
    return f"CREATE TABLE {name} AS SELECT * FROM {reader}('{path}'){limit};"


class DocumentedFormsTests(unittest.TestCase):
    def test_the_forms_are_exactly_these_arguments(self) -> None:
        self.assertEqual(json_blocks(SKILL_MD)[0], _EXACT_FORMS)
        self.assertEqual({label: list(form) for label, form in FORMS.items()}, _EXACT_FORMS)
        generic = [
            request["arguments"]
            for request in requests_in(COMMANDS_MD)
            if request["arguments"][0] == "DUCKDB" or "FOLDER" in request["arguments"]
        ]
        self.assertEqual(sorted(generic), sorted(_EXACT_FORMS.values()))
        # Every filled-in query keeps the fixed arguments word for word around its loads.
        exact = _EXACT_FORMS["query"]
        queries = 0
        for path in DOCUMENTS:
            for request in requests_in(path) if path.suffix == ".md" else ():
                arguments = request["arguments"]
                if arguments[0] == "/bin/ls" or arguments[1:] == _EXACT_FORMS["check version"][1:]:
                    continue
                queries += 1
                head = 1 + len(QUERY_HEAD)
                self.assertEqual(arguments[1:head], exact[1:head], path.name)
                self.assertEqual(arguments[-6:-1], exact[-6:-1], path.name)
        self.assertGreaterEqual(queries, 3)

    def test_skill_md_allowed_commands_are_the_forms(self) -> None:
        blocks = json_blocks(SKILL_MD)
        self.assertEqual(len(blocks), 1)
        self.assertEqual({label: tuple(form) for label, form in blocks[0].items()}, FORMS)
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        self.assertIn("These forms are the only commands you may run", allowed)

    def test_commands_md_shows_each_generic_form(self) -> None:
        generic = [
            tuple(request["arguments"])
            for request in requests_in(COMMANDS_MD)
            if request["arguments"][0] == "DUCKDB" or "FOLDER" in request["arguments"]
        ]
        self.assertEqual(sorted(generic), sorted(FORMS.values()))

    def test_every_documented_request_is_allowed(self) -> None:
        labels = []
        for path in DOCUMENTS:
            if path.suffix != ".md":
                continue
            for request in requests_in(path):
                self.assertEqual(set(request), {"executable", "arguments", "cwd"}, path.name)
                self.assertEqual(request["executable"], "/usr/bin/env", path.name)
                self.assertEqual(request["cwd"], "WORK_DIR", path.name)
                labels.append(classify(request["arguments"]))
        # Each form has its generic shape and at least one filled-in example in commands.md.
        examples = [classify(request["arguments"]) for request in requests_in(COMMANDS_MD)]
        for label in FORMS:
            self.assertGreaterEqual(examples.count(label), 2, label)
        self.assertGreaterEqual(labels.count("query"), 3)

    def test_documented_queries_use_only_loaded_tables(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD):
            for request in requests_in(path):
                arguments = request["arguments"]
                if classify(arguments) != "query" or arguments[-1] == "QUERY":
                    continue
                query = arguments[-1]
                self.assertNotIn("/", query)
                self.assertNotIn("'", query)
                for word in _LOCKED_WORDS:
                    self.assertNotIn(word, query.upper())

    def test_commands_md_explains_the_arguments_in_their_order(self) -> None:
        text = read_text(COMMANDS_MD)
        explained = section(text, "### What each argument does")
        markers = (
            "**DUCKDB, and no database file name.**",
            "**`-no-init`**",
            "**`-no-agent`**",
            "**`-bail`**",
            "**The settings.**",
            "**`.maxrows 40`, `.maxwidth 200` and `.highlight off`**",
            "**The loads.**",
            "**The lock.**",
            "**`.safe_mode`**",
            "**`-c QUERY`**",
        )
        positions = [explained.index(marker) for marker in markers]
        self.assertEqual(positions, sorted(positions))

    def test_the_fixed_arguments_are_in_the_safe_order(self) -> None:
        form = FORMS["query"]
        settings, lock, safe_mode = form.index(SETTINGS), form.index(LOCK), form.index(SAFE_MODE)
        loads = [index for index, argument in enumerate(form) if argument.startswith("CREATE")]
        self.assertTrue(settings < min(loads) and max(loads) < lock < safe_mode)
        self.assertEqual(form[-2:], ("-c", "QUERY"))
        self.assertEqual(form[safe_mode + 1], "-c")
        self.assertTrue(SETTINGS.startswith("SET temp_directory='';"))
        self.assertTrue(LOCK.index("enable_external_access") < LOCK.index("disabled_filesystems"))
        self.assertNotIn("-safe", form)
        self.assertNotIn("-readonly", form)


class HostileRequestTests(unittest.TestCase):
    def test_valid_shapes_are_accepted(self) -> None:
        eight = [_load(f"t{index}", f"/Users/alice/Data/part-{index}.csv") for index in range(8)]
        for arguments in (
            _query(),
            _query(*eight),
            _query(_load("sales", _CSV, limit=" LIMIT 1000000")),
            _query(_load("events", "/home/alice/logs/events.ndjson.gz", "read_json")),
            _query(_load("orders", "/home/alice/exports/orders.parquet", "read_parquet")),
            _query(_load("raw", "/Users/alice/Data/EXPORT.CSV")),
            _query(_load("a" * 32, _CSV)),
            _query(query="SELECT 1;\n\tSELECT 2"),
            _query(program="/Users/alice/.duckdb/cli/latest/duckdb"),
            ("/bin/ls", "-ln", "/Users/alice/Data", "/Users/alice/Data/sales-2025.csv"),
            (_DUCKDB, "-no-init", "-version"),
        ):
            classify(arguments)

    def test_lock_and_safe_mode_cannot_be_moved_or_dropped(self) -> None:
        lock, safe = ("-cmd", LOCK), ("-cmd", SAFE_MODE)
        for arguments in (
            (_DUCKDB, *QUERY_HEAD, "-cmd", _LOAD, "-c", "SELECT 1", *lock, *safe),
            (_DUCKDB, *QUERY_HEAD, "-cmd", _LOAD, *safe, "-c", "SELECT 1"),
            (_DUCKDB, *QUERY_HEAD, "-cmd", _LOAD, *lock, "-c", "SELECT 1"),
            (_DUCKDB, *QUERY_HEAD, "-cmd", _LOAD, *safe, *lock, "-c", "SELECT 1"),
            (_DUCKDB, *QUERY_HEAD, *lock, "-cmd", _LOAD, *safe, "-c", "SELECT 1"),
            _query(tail=("-cmd", "SET disabled_filesystems='LocalFileSystem'; "
                         "SET enable_external_access=false;", *safe, "-c")),
            _query(tail=("-cmd", "SET enable_external_access=false;", *safe, "-c")),
            _query(head=tuple(a.replace("SET temp_directory=''; ", "") for a in QUERY_HEAD)),
            _query(head=tuple(a.replace("autoinstall_known_extensions=false", "x=1")
                              for a in QUERY_HEAD)),
            _query(head=tuple(a.replace(".maxrows 40", ".maxrows 100000") for a in QUERY_HEAD)),
            _query(head=tuple(a.replace(".maxwidth 200", ".maxwidth 0") for a in QUERY_HEAD)),
            _query(head=tuple(a.replace(".highlight off", ".highlight on") for a in QUERY_HEAD)),
            _query(head=QUERY_HEAD[:-2]),
            _query(head=QUERY_HEAD[1:]),
            _query(head=tuple(a for a in QUERY_HEAD if a != "-bail")),
        ):
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_other_options_and_extra_arguments_are_refused(self) -> None:
        for extra in ("-safe", "-readonly", "-unsigned", "-unredacted", "-csv", "-json", "-agent",
                      "-ui", "/Users/alice/Data/new.duckdb"):
            with self.assertRaises(AssertionError, msg=extra):
                classify(_query(head=(*QUERY_HEAD[:3], extra, *QUERY_HEAD[3:])))
        for arguments in (
            (*_query(), "-c", "SELECT 2"),
            (*_query(), "SELECT 2"),
            _query(head=(*QUERY_HEAD, "-init", "/Users/alice/evil.sql")),
            _query(head=(*QUERY_HEAD, "-cmd", ".shell rm -rf ~")),
            _query("-cmd"),
            _query(_LOAD, ".read /Users/alice/x.sql"),
            ("PATH=/tmp", _DUCKDB, "-no-init", "-version"),
            ("/bin/sh", "-c", f"{_DUCKDB} -version"),
            ("/usr/bin/sqlite3", "/Users/alice/Data/x.db"),
            (_DUCKDB, "-version"),
            (_DUCKDB, "-no-init", "-version", "-safe"),
            (_DUCKDB, "-no-init", "-c", "SELECT 1"),
        ):
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_loads_are_exactly_one_statement_reading_one_named_file(self) -> None:
        nine = [_load(f"t{index}", f"/Users/alice/Data/part-{index}.csv") for index in range(9)]
        for loads in (
            nine,
            [_LOAD, _LOAD],
            [f"{_LOAD[:-1]} COPY sales TO '/Users/alice/out.csv';"],
            [_LOAD.replace(";", "; COPY sales TO '/Users/alice/out.csv';")],
            [_LOAD.replace("CREATE TABLE", "CREATE OR REPLACE TABLE")],
            [_LOAD.replace("SELECT *", "SELECT * EXCLUDE (id)")],
            [_load("select", _CSV)],
            [_load("Sales", _CSV)],
            [_load("a" * 33, _CSV)],
            [_load("2025", _CSV)],
            [_load("sales", _CSV, "read_parquet")],
            [_load("sales", _CSV, "read_text")],
            [_load("sales", "/Users/alice/Data/x.parquet.gz", "read_parquet")],
            [_load("sales", "/Users/alice/Data/x.xlsx")],
            [_load("sales", _CSV, limit=" LIMIT 0")],
            [_load("sales", _CSV, limit=" LIMIT 1000001")],
            [_load("sales", _CSV, limit=" LIMIT 007")],
            [_load("sales", _CSV, limit=" LIMIT 10 OFFSET 5")],
            [_load("sales", _CSV, limit=" LIMIT -1")],
        ):
            with self.assertRaises(AssertionError, msg=loads):
                classify(_query(*loads))

    def test_load_paths_follow_the_path_rules(self) -> None:
        for path in (
            "/Users/alice/Data/it's.csv",
            "/Users/alice/Data/*.csv",
            "/Users/alice/Data/sales-202?.csv",
            "/Users/alice/Data/[ab].csv",
            "/Users/alice/Data/{a,b}.csv",
            "/Users/alice/Data/a\\b.csv",
            '/Users/alice/Data/a"b.csv',
            "/tmp/sales.csv",
            "/private/tmp/sales.csv",
            "/VOLUMES/Disk/sales.csv",
            "/mnt/share/sales.csv",
            "/proc/self/environ.csv",
            "/.vol/1/2/sales.csv",
            "/Users/alice/.ssh/id_rsa.csv",
            "/Users/alice/Data/.hidden.csv",
            "/Users/alice/Data/../secret/sales.csv",
            "/Users/alice/./Data/sales.csv",
            "/Users/alice//Data/sales.csv",
            "Data/sales.csv",
            "~/Data/sales.csv",
            "https://example.com/sales.csv",
            "s3://bucket/sales.csv",
            "/Users/alice/Data/sales" + chr(0x202E) + "vsc.csv",
            "/Users/alice/Data/sales" + chr(0x200B) + ".csv",
            "/Users/alice/Data/a\n.csv",
        ):
            with self.assertRaises(AssertionError, msg=path):
                classify(_query(_load("sales", path)))

    def test_all_arguments_together_stay_within_core_limit(self) -> None:
        self.assertEqual(MAX_TOTAL_ARGUMENT_BYTES, 65_536)
        folder = "/Users/alice/" + "d" * 7_900
        loads = [_load(f"t{index}", f"{folder}/part-{index}.csv") for index in range(8)]
        classify(_query(*loads[:7]))
        with self.assertRaises(AssertionError):
            classify(_query(*loads, query="SELECT 1" + " " * 7_900))

    def test_query_rules(self) -> None:
        for query in (
            ".shell rm -rf ~",
            ".read /Users/alice/x.sql",
            "",
            "   ",
            "SELECT 1" + " " * MAX_QUERY_BYTES,
            "SELECT 1\r",
            "SELECT 1" + chr(0x00),
            "SELECT " + chr(0x202E) + "1",
            "SELECT " + chr(0x201C) + "x" + chr(0x201D),
        ):
            with self.assertRaises(AssertionError, msg=repr(query)):
                classify(_query(query=query))

    def test_program_and_listing_rules(self) -> None:
        for arguments in (
            ("duckdb", "-no-init", "-version"),
            ("/opt/homebrew/bin/duckdb2", "-no-init", "-version"),
            ("/opt/homebrew/bin/../bin/duckdb", "-no-init", "-version"),
            ("/tmp/duckdb", "-no-init", "-version"),
            ("/Volumes/USB/duckdb", "-no-init", "-version"),
            ("/Users/alice/my tools/duckdb", "-no-init", "-version"),
            ("/bin/ls", "-la", "/Users/alice/Data"),
            ("/bin/ls", "-ln", "-a", "/Users/alice/Data"),
            ("/bin/ls", "-ln"),
            ("/bin/ls", "-ln", *(f"/Users/alice/D{index}" for index in range(5))),
            ("/bin/ls", "-ln", "/Users/alice/Data", "/Users/alice/Data"),
            ("/bin/ls", "-ln", "/tmp"),
            ("/bin/ls", "-ln", "/Users/alice/.aws"),
            ("ls", "-ln", "/Users/alice/Data"),
        ):
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)


class UserTerminalTests(unittest.TestCase):
    def test_setup_and_readme_show_only_the_known_terminal_lines(self) -> None:
        setup, readme = set(sh_lines(SETUP_MD)), set(sh_lines(README_MD))
        self.assertEqual(setup, set(USER_TERMINAL_LINES))
        self.assertEqual(readme, set(USER_TERMINAL_LINES - SETUP_ONLY_LINES))

    def test_the_lock_check_uses_the_skill_settings_in_order(self) -> None:
        (line,) = SETUP_ONLY_LINES - {"ls -l ~/duckdb-lock-test.csv"}
        order = [line.index(part) for part in (SETTINGS, "CREATE TABLE", LOCK, SAFE_MODE, "COPY")]
        self.assertEqual(order, sorted(order))

    def test_readme_console_lines_only_manage_this_plugin(self) -> None:
        lines = " ".join(fenced_blocks(read_text(README_MD), "console")).replace("\\\n", " ")
        commands = [normalized(line) for line in lines.split("\n") if line.strip()]
        self.assertEqual([command.split()[:3] for command in commands], [
            ["branespace", "plugins", "install"],
            ["branespace", "plugins", "enable"],
            ["branespace", "plugins", "activate"],
        ])
        for command in commands:
            self.assertEqual(command.split()[3], "ai.branespace.skill.duckdb")


class ApprovalChecklistTests(unittest.TestCase):
    def test_readme_and_safety_list_every_fixed_part(self) -> None:
        for path, heading in (
            (README_MD, "## Approving each command"),
            (SAFETY_MD, "## What the user checks before approving"),
        ):
            text = normalized(section(read_text(path), heading))
            for part in (
                "`/usr/bin/env`",
                "`/bin/ls`",
                "`-ln`",
                "`-no-init`",
                "`-version`",
                "`-no-agent`",
                "`-bail`",
                "`SET temp_directory=''`",
                "`.maxrows 40`",
                "`.maxwidth 200`",
                "`.highlight off`",
                f"`{LOCK}`",
                "`.safe_mode`",
                "`-c`",
                "`/tmp`",
                "`NAME=value`",
                "`/bin/sh`",
                "**Approve once**",
                "**Allow for this request**",
                "**Deny**",
            ):
                self.assertIn(part, text, f"{path.name}: {part}")

    def test_skill_md_forbids_the_dangerous_forms(self) -> None:
        text = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for part in (
            "`/bin/sh`", "`-safe`", "`-readonly`", "`-init`", "`-f`", "`-unsigned`",
            "`-unredacted`", "`-ui`", "`-serve`", "`-connect`", "`-agent`", "`-csv`", "`-s`",
            "a second `-c`", "any argument after QUERY", "a database file name", "`COPY`",
            "`EXPORT DATABASE`", "`ATTACH`", "`CONNECT`", "`INSTALL`", "`LOAD`", "`SET`",
            "`RESET`", "`NAME=value`", "`curl`", "`brew`", "`pip`", "`sudo`",
        ):
            self.assertIn(part, text, part)

    def test_files_per_command_and_limit_are_stated(self) -> None:
        text = normalized(read_text(SKILL_MD))
        self.assertEqual((MAX_FILES, MAX_LIMIT, MAX_QUERY_BYTES), (8, 1_000_000, 8000))
        self.assertIn("one to eight files", text)
        self.assertIn("from 1 to 1000000", text)
        self.assertIn("at most 8,000 bytes", text)


if __name__ == "__main__":
    unittest.main()
