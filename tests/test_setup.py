"""The user's terminal lines, the session routine and the reviewed SQL in setup.md."""

from __future__ import annotations

import ast
import re
import shlex
import unittest

from tests.support import (
    CHECK_LINE,
    DOCUMENTS,
    INSTALL_LINES,
    PREFIX,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    USER_TERMINAL_LINES,
    classify,
    fenced_blocks,
    normalized,
    read_text,
    sh_lines,
)


def _routine() -> ast.Module:
    (block,) = fenced_blocks(read_text(SETUP_MD), "python")
    return ast.parse(block)


def _names(node: ast.AST) -> set[str]:
    return {child.id for child in ast.walk(node) if isinstance(child, ast.Name)}


def _calls(tree: ast.AST, dotted: str) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == dotted
    ]


class UserTerminalTests(unittest.TestCase):
    def test_user_lines_are_the_documented_setup_and_routine_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                self.assertNotRegex(
                    line.replace("command -v", "command"),
                    r"sb_secret|service_role|--insecure|(^| )-k( |$)|(^| )-v( |$)|--trace"
                    r"|(^| )-o( |$)|(^| )-L( |$)|eyJ|password=|refresh_token=",
                    (path.name, line),
                )

    def test_check_line_uses_the_fixed_prefix(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:-1])
        self.assertEqual(words[15], "~/.config/brane-supabase/REF.curl")
        self.assertEqual(
            words[16:],
            ["-G", "--url-query", "select=KEY", "--url-query", "limit=1",
             "https://REF.supabase.co/rest/v1/TABLE"],
        )

    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(len(steps), 8)
        allowlists = [
            [block for block in fenced_blocks(text, "text") if block.startswith("Supabase allowlist")]
            for text in (readme, setup)
        ]
        self.assertEqual(len(allowlists[0]), 1)
        self.assertEqual(allowlists[0], allowlists[1])
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "Authentication, Users",
                "Settings, API Keys",
                "`sb_secret_...`",
                "`service_role`",
                "CAPTCHA",
                "`secret-tool`",
                "`libsecret-tools`",
                "7.87.0",
                "mode 600",
                "`drwx------`",
                "`-rw-------`",
                "`(root)`",
                "`expected: expected_revision`",
                "instead of repeating it",
                "`aal1`",
                "`aal2`",
                "once-per-project part",
                "once-per-table part",
                "12.2.0",
                "`PGRST122`",
                "`PGRST106`",
                "exposed schemas",
                "row-level security is off",
                "zsh, the default shell on macOS",
                "never Always Allow",
                "table-wide `UPDATE`",
                # Supabase's multi-factor guide shows three policies and recommends none.
                "shows three restrictive ones without recommending any: they require `aal2` "
                "from every user, from users created after a chosen date, or only from users "
                "who have enrolled a factor.",
                "The first two also apply to the agent user, a new user without a factor; only "
                "the third leaves it unaffected.",
                "makes every update of that table fail, by anyone",
            ):
                self.assertIn(phrase, normal, phrase)
            for claim in ("recommended policy", "which has none, is unaffected"):
                self.assertNotIn(claim, normal, claim)

    def test_allowlist_example_matches_the_documented_requests(self) -> None:
        (allowlist,) = [
            block
            for block in fenced_blocks(read_text(SETUP_MD), "text")
            if block.startswith("Supabase allowlist")
        ]
        fields = dict(line.split(": ", 1) for line in allowlist.splitlines()[1:])
        self.assertEqual(
            list(fields),
            ["project", "curl", "config", "table", "schema", "columns", "key", "editable",
             "revision", "bucket", "folders"],
        )
        request = (
            fields["curl"], *PREFIX[1:-1], fields["config"],
            "-G", "--url-query", "select=" + fields["columns"].replace(", ", ","),
            "--url-query", f"order={fields['key']}.asc", "--url-query", "limit=51",
            "--url-query", "offset=0",
            f"https://{fields['project']}.supabase.co/rest/v1/{fields['table']}",
        )
        self.assertEqual(classify(request), "read rows")


class RoutineTests(unittest.TestCase):
    def test_routine_is_documented_once_and_never_shipped(self) -> None:
        for path in DOCUMENTS:
            expected = 1 if path == SETUP_MD else 0
            self.assertEqual(len(fenced_blocks(read_text(path), "python")), expected, path.name)
        compile(_routine(), "session.py", "exec")

    def test_routine_uses_only_the_standard_library_it_names(self) -> None:
        tree = _routine()
        imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                    for alias in node.names}
        self.assertEqual(imported, {"fcntl", "getpass", "json", "os", "re", "subprocess", "sys"})
        self.assertFalse([node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)])
        constants = {
            node.targets[0].id: node.value.value
            for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
        }
        self.assertEqual(constants, {"CURL": "/usr/bin/curl", "SERVICE": "brane-supabase"})
        source = ast.unparse(tree)
        for forbidden in ("os.system", "os.popen", "shell=", "eval(", "exec(", "print(session",
                          "sb_secret"):
            self.assertNotIn(forbidden, source)

    def test_secrets_never_reach_an_argument_or_the_terminal(self) -> None:
        tree = _routine()
        for node in ast.walk(tree):
            if isinstance(node, ast.List):
                self.assertLessEqual(_names(node), {"CURL", "SERVICE", "ref", "key", "grant"},
                                     ast.unparse(node))
        for call in _calls(tree, "print"):
            self.assertLessEqual(_names(call), {"print", "path", "minutes"}, ast.unparse(call))
        for call in _calls(tree, "sys.exit"):
            self.assertLessEqual(_names(call), {"sys", "reply"}, ast.unparse(call))
            attributes = {
                node.attr for node in ast.walk(call)
                if isinstance(node, ast.Attribute) and ast.unparse(node.value) == "reply"
            }
            self.assertLessEqual(attributes, {"returncode", "stderr"}, ast.unparse(call))
        runs = _calls(tree, "subprocess.run")
        # keyring read, macOS delete before a sign-in, macOS write, Linux write, and curl.
        self.assertEqual(len(runs), 5)
        for call in runs:
            self.assertEqual({keyword.arg for keyword in call.keywords} - {"input", "check"},
                             {"capture_output", "text"}, ast.unparse(call))

    def test_routine_signs_in_and_refreshes_with_the_fixed_curl_shape(self) -> None:
        tree = _routine()
        (curl,) = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.List) and node.elts and ast.unparse(node.elts[0]) == "CURL"
        ]
        words = [ast.unparse(element) for element in curl.elts]
        self.assertEqual(
            words,
            ["CURL", "'-q'", "'--proto'", "'=https'", "'--proto-redir'", "'=https'",
             "'--max-redirs'", "'0'", "'-sS'", "'--fail-with-body'", "'--max-time'", "'60'",
             "'-H'", "'apikey: ' + key", "'--json'", "'@-'",
             "f'https://{ref}.supabase.co/auth/v1/token?grant_type={grant}'"],
        )
        source = ast.unparse(tree)
        for phrase in (
            "fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)",
            "os.makedirs(folder, mode=448, exist_ok=True)",
            "os.chmod(folder, 448)",
            "os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 384)",
            "os.fchmod(handle, 384)",
            "os.replace(path + '.new', path)",
            "getpass.getpass(",
            "input=json.dumps(body)",
            "['/usr/bin/security', '-i'], input=line",
            "input=token",
            "if keyring_read(ref) != token:",
            "re.fullmatch('sb_publishable_[A-Za-z0-9_-]+', key)",
            "re.fullmatch('[a-z0-9]{20}', ref)",
            # The Keychain item trusts no app, and a sign-in drops an older item's access list.
            """f'add-generic-password -U -T "" -s {SERVICE} -a {ref} -w {token}\\n'""",
            "['/usr/bin/security', 'delete-generic-password', '-s', SERVICE, '-a', ref]",
            "keyring_write(ref, refresh, mode == 'sign-in')",
            # Each mode takes an exact number of arguments, checked before the lock.
            "len(sys.argv) != (5 if mode == 'sign-in' else 4)",
            "ref, key = sys.argv[2:4]",
        ):
            self.assertIn(phrase, source)
        self.assertLess(source.index("len(sys.argv) !="), source.index("fcntl.flock("))
        (write,) = _calls(tree, "config.write")
        self.assertEqual(
            [part.value if isinstance(part, ast.Constant) else ast.unparse(part.value)
             for part in write.args[0].values],
            ['header = "apikey: ', "key", '"\nheader = "Authorization: Bearer ', "access", '"\n'],
        )


_REVIEWED = "Reviewed example, not a migration. Not run against a live project."
_TABLE_GUARD = (
    "do $$ begin if not ( select relrowsecurity from pg_class where oid = "
    "'public.brane_workbench_items'::regclass ) then raise exception 'turn on row-level "
    "security for public.brane_workbench_items first'; end if; end $$;"
)
_STORAGE_GUARD = (
    "do $$ begin if not ( select relrowsecurity from pg_class where oid = "
    "'storage.objects'::regclass ) then raise exception 'turn on row-level security for "
    "storage.objects first'; end if; end $$;"
)
_FUNCTION = re.compile(r"create\s+(?:or\s+replace\s+)?function\s(.*?)\$\$;", re.DOTALL)


def _code(block: str) -> str:
    """The block in lower case without its comment lines."""
    return "\n".join(
        line for line in block.lower().splitlines() if not line.lstrip().startswith("--")
    )


class SqlTests(unittest.TestCase):
    def setUp(self) -> None:
        self.blocks = fenced_blocks(read_text(SETUP_MD), "sql")
        self.checks = [block for block in self.blocks if "\nbegin;\n" not in block]
        self.changes = [block for block in self.blocks if "\nbegin;\n" in block]

    def test_setup_has_the_checks_and_the_reviewed_parts(self) -> None:
        self.assertEqual(len(self.blocks), 7)
        self.assertEqual([self.blocks.index(check) for check in self.checks], [0, 3])
        for check, count in zip(self.checks, (3, 3), strict=True):
            self.assertEqual(
                [statement.split()[0] for statement in check.split(";") if statement.strip()],
                ["select"] * count,
            )
        self.assertEqual(
            [re.findall(r"^-- (Once per (?:project|table))", block, re.MULTILINE)
             for block in self.changes],
            [["Once per project"], ["Once per table"], ["Once per project"], ["Once per table"],
             ["Once per table"]],
        )
        for block in self.changes:
            self.assertIn(_REVIEWED, block)
            self.assertIn("\nbegin;\n", block)
            self.assertTrue(block.rstrip().endswith("commit;"), block)
        for path in DOCUMENTS:
            if path != SETUP_MD:
                self.assertEqual(fenced_blocks(read_text(path), "sql"), [], path.name)

    def test_sql_refuses_to_run_while_row_level_security_is_off(self) -> None:
        storage, reads, private, updates, expected = self.changes
        for block, guard in ((storage, _STORAGE_GUARD), (reads, _TABLE_GUARD),
                             (updates, _TABLE_GUARD), (expected, _TABLE_GUARD)):
            code = normalized(_code(block))
            self.assertTrue(code.startswith("begin; " + guard), code)
        # The private schema's part changes no table, and grants nothing to anyone.
        self.assertNotIn("relrowsecurity", private)
        self.assertNotRegex(_code(private), r"\bgrant\b")
        for block in self.changes:
            code = normalized(_code(block))
            for statement in ("grant ", "create policy", "drop policy", "create trigger",
                              "alter table"):
                if statement in code:
                    self.assertIn("relrowsecurity", code[: code.index(statement)], statement)

    def test_sql_never_widens_access(self) -> None:
        dropped: list[str] = []
        for block in self.blocks:
            code = _code(block)
            for forbidden in (
                "security definer", "grant all", "disable row level security", "service_role",
                "bypassrls", " to anon", "to public", "drop table", "delete from", "truncate",
                "insert into", "alter role", "create role", "set role", "storage.buckets",
                "auth.users", "grant insert", "grant delete", "for all", "create or replace",
                "alter policy", "grant update on ", "grant usage on schema brane_agent_private",
                "grant execute on function brane_agent_private",
            ):
                self.assertNotIn(forbidden, code, forbidden)
            dropped += re.findall(r"drop policy\s+(\w+)", code)
        self.assertEqual(dropped, ["brane_agent_no_update"])

    def test_sql_states_every_layer(self) -> None:
        storage, reads, private, updates, expected = self.changes
        for operation in ("select", "insert", "update", "delete"):
            self.assertIn(
                f"on public.brane_workbench_items as restrictive for {operation} to authenticated",
                reads,
            )
        for operation in ("select", "insert", "update", "delete"):
            self.assertIn(f"on storage.objects as restrictive for {operation} to authenticated",
                          storage)
        self.assertNotIn("brane_workbench_items", storage)
        self.assertNotIn("storage.objects", reads)
        for phrase in (
            "create schema brane_agent_private;",
            "revoke all on schema brane_agent_private from public, anon, authenticated;",
            # The revision column is a trigger argument, never a fixed name.
            "new := jsonb_populate_record(new, jsonb_build_object(\n"
            "    tg_argv[0], (to_jsonb(old) ->> tg_argv[0])::bigint + 1\n  ));",
            "(select count(*) from changed_rows) > 1",
            "if (select auth.uid()) is distinct from 'AGENT_UUID'::uuid then\n    return new;",
            # Stored generated columns are null in NEW of a before trigger, and virtual
            # ones are never computed in triggers, so the comparison leaves all of them out.
            "ignored := tg_argv || array(\n    select attname::text\n"
            "    from pg_catalog.pg_attribute\n"
            "    where attrelid = tg_relid and attgenerated <> ''\n  );",
            "if (to_jsonb(new) - ignored) is distinct from (to_jsonb(old) - ignored) then",
            "raise exception 'the agent user may change only the editable columns'",
            "and new.expected_revision\n"
            "         is distinct from (to_jsonb(old) ->> tg_argv[0])::bigint then",
            "new.expected_revision := null;",
        ):
            self.assertIn(phrase, private)
        # Both functions that read the revision column refuse a trigger that names none
        # or a column the table lacks, instead of leaving the revision unchanged.
        self.assertEqual(
            private.count("if tg_nargs <> 1 or not (to_jsonb(old) ? tg_argv[0]) then\n"
                          "    raise exception 'the trigger must name the revision column';"),
            2,
        )
        self.assertNotRegex(_code(private), r"\b(?:new|old)\.revision\b")
        self.assertNotIn("brane_workbench_items", _code(private))
        for function in ("bump_revision", "one_row_for_agent", "editable_columns_only",
                         "check_expected_revision"):
            self.assertIn(
                f"revoke all on function brane_agent_private.{function}()\n"
                "from public, anon, authenticated;",
                private,
            )
        for phrase in (
            "grant update (title, status, priority, notes)",
            "drop policy brane_agent_no_update",
            "as restrictive for update to authenticated",
            "create trigger brane_agent_a_editable_columns\nbefore update",
            "brane_agent_private.editable_columns_only(\n"
            "  'title', 'status', 'priority', 'notes', 'revision', 'expected_revision'\n);",
            "referencing new table as changed_rows",
            "for each statement execute function brane_agent_private.one_row_for_agent();",
        ):
            self.assertIn(phrase, updates)
        self.assertIn("add column expected_revision bigint", expected)
        # The trigger lists the allowlist example's editable columns and the revision column.
        (allowlist,) = fenced_blocks(read_text(SETUP_MD), "text")
        fields = dict(line.split(": ", 1) for line in allowlist.splitlines()[1:])
        listed = re.search(r"editable_columns_only\(\n  (.*?)\n\);", updates)[1]
        self.assertEqual(
            [name.strip("'") for name in listed.split(", ")],
            [*fields["editable"].split(", "), fields["revision"], "expected_revision"],
        )
        # The revision triggers name the allowlist example's revision column.
        for block, function in ((updates, "bump_revision"), (expected, "check_expected_revision")):
            self.assertEqual(
                re.findall(rf"execute function brane_agent_private\.{function}\((.*?)\);", block),
                [f"'{fields['revision']}'"],
            )
        for block in self.changes:
            for policy in re.findall(r"create policy (\w+)", block):
                self.assertTrue(policy.startswith("brane_agent_"), policy)
            functions = _FUNCTION.findall(block)
            self.assertEqual(
                len(functions), len(re.findall(r"create\s+(?:or\s+replace\s+)?function", block))
            )
            for function in functions:
                self.assertIn("security invoker", function)
                self.assertIn("set search_path = ''", function)
        self.assertEqual(len(_FUNCTION.findall(private)), 4)

    def test_setup_explains_generated_columns_and_the_revision_argument(self) -> None:
        text = normalized(read_text(SETUP_MD))
        for phrase in (
            "It leaves the table's generated columns out of its comparison by itself",
            "no update can write them directly",
            "name the allowlist's `revision:` column as their argument",
            "`revision` (the revision column, the name its step 4 triggers take)",
        ):
            self.assertIn(phrase, text, phrase)

    def test_documents_state_the_column_limit_with_its_condition(self) -> None:
        for path in (SAFETY_MD, README_MD):
            text = normalized(read_text(path))
            self.assertNotIn("only allowlisted columns can be updated", text, path.name)
            self.assertIn("outside the allowlisted columns, even where `authenticated` holds "
                          "table-wide `UPDATE`", text, path.name)


if __name__ == "__main__":
    unittest.main()
