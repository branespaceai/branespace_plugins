"""Static checks of the four scripts: Python 3.9 syntax, stdlib only, fixed routes and fields,
and which file may hold which power."""

from __future__ import annotations

import ast
import re
import unittest

from tests.support import (
    FETCH,
    MODEL,
    SCRIPT,
    SCRIPT_FILES,
    SIGNIN,
    SKILL_DIR,
    load_module,
    load_script,
)

IMPORTS = {
    SCRIPT: {
        "base64",
        "collections",
        "contextlib",
        "getpass",
        "hashlib",
        "hmac",
        "http",
        "importlib",
    }
    | {"json", "os", "pwd", "re", "ssl", "stat", "sys", "time", "urllib"},
    MODEL: {"hashlib", "json", "math", "re"},
    FETCH: {"http", "ipaddress", "re", "socket", "ssl", "urllib"},
    SIGNIN: {"base64", "hashlib", "json", "os", "urllib"},
}
# Modules that never load OpenSSL, so they may come before the prefix refusal; the modules that
# do (hashlib, hmac, http.client, ssl, urllib.request) come after it, as do the other scripts.
BEFORE_REFUSAL = {"collections", "contextlib", "json", "os", "pwd", "re", "stat", "sys", "time"}
AFTER_REFUSAL = {"base64", "getpass", "hashlib", "hmac", "http.client", "importlib.util", "ssl"}
AFTER_REFUSAL |= {"urllib.error", "urllib.parse", "urllib.request"}
OS_USE = {
    SCRIPT: {"O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK", "O_RDONLY", "close", "environ", "fstat"}
    | {"getuid", "isatty", "name", "open", "path", "read"},
    MODEL: set(),
    FETCH: set(),
    SIGNIN: {
        "O_CREAT",
        "O_EXCL",
        "O_NOFOLLOW",
        "O_WRONLY",
        "close",
        "open",
        "stat",
        "urandom",
        "write",
    },
}
BUDGETS = {SCRIPT: 900, MODEL: 450, FETCH: 200, SIGNIN: 150}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint"}
FORBIDDEN_WORDS = ("subprocess", "pickle", "webbrowser", "shelve", "marshal", "ctypes", "sleep")
FORBIDDEN_WORDS += (
    "getenv",
    "putenv",
    "DELETE",
    "PUT",
    "PATCH",
    "sys.path",
    "set_data",
    "__loader__",
)
FORBIDDEN_WORDS += ("html_text", "html_notes", "oauth_revoke", "permanent_url", "view_url")
FORBIDDEN_WORDS += ("asana_write", "os.system", "chmod", "unlink", "rename", "replace(TOKEN")
URLS = {
    "https://app.asana.com/api/1.0",
    "https://app.asana.com/-/token_info",
    "https://app.asana.com/-/oauth_token",
    "https://app.asana.com/-/oauth_authorize",
}
# Each field list, pinned. A change needs a review of the fields and of the egress text.
FIELDS = {
    "USER_FIELDS": "gid,resource_type,name",
    "WORKSPACE_FIELDS": "gid,resource_type,name,is_organization",
    "PROJECT_LIST_FIELDS": "gid,resource_type,name,archived,modified_at,workspace.gid,workspace.name,default_view",
    "PROJECT_FIELDS": "gid,resource_type,name,archived,modified_at,workspace.gid,workspace.name,default_view,notes",
    "PROJECT_ACCESS_FIELDS": "gid,resource_type,name,archived,workspace.gid",
    "SECTION_FIELDS": "gid,resource_type,name,project.gid,project.name",
    "TASK_LIST_FIELDS": "gid,resource_type,name,completed,due_on,due_at,modified_at,resource_subtype,"
    "workspace.gid,workspace.name,assignee.gid,assignee.name,parent.gid,parent.name,"
    "memberships.project.gid,memberships.project.name,memberships.section.gid,memberships.section.name",
    "STORY_FIELDS": "gid,resource_type,resource_subtype,text,created_at,created_by.gid,created_by.name,"
    "target.gid,target.resource_type",
    "ATTACHMENT_FIELDS": "gid,resource_type,name,resource_subtype,host,created_at,size,parent.gid,"
    "parent.resource_type",
}
FIELDS["TASK_FIELDS"] = FIELDS["TASK_LIST_FIELDS"] + ",notes,start_on,start_at,num_subtasks,"
FIELDS["TASK_FIELDS"] += "custom_fields.gid,custom_fields.name,custom_fields.resource_subtype,"
FIELDS["TASK_FIELDS"] += "custom_fields.display_value"
FIELDS["DOWNLOAD_FIELDS"] = FIELDS["ATTACHMENT_FIELDS"] + ",download_url"
ROUTES = ("/users/me", "/workspaces", "/workspaces/ID/projects", "/projects/ID")
ROUTES += ("/projects/ID/(sections|tasks)", "/tasks/ID", "/tasks/ID/(subtasks|stories)")
ROUTES += ("/attachments", "/attachments/ID")
QUERY_KEYS = ("opt_fields", "limit", "archived", "completed_since", "parent", "resource_subtype")
QUERY_KEYS += ("sort_ascending", "offset")
_URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s'\"`)]*")


def _tree(path):
    return ast.parse(path.read_text(encoding="ascii"))


def _strings(tree):
    """Every string constant except docstrings."""
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


def _imported(nodes):
    names = set()
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Import):
                names.update(alias.name for alias in inner.names)
            elif isinstance(inner, ast.ImportFrom):
                names.add(inner.module)
    return names


def _function(tree, name):
    (function,) = [
        node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == name
    ]
    return ast.unparse(function)


class SourceTests(unittest.TestCase):
    def test_the_scripts_parse_as_python_3_9(self):
        self.assertEqual(sorted(p.name for p in SKILL_DIR.glob("*.py")), sorted(SCRIPT_FILES))
        for name in SCRIPT_FILES:
            source = (SKILL_DIR / name).read_text(encoding="ascii")
            ast.parse(source, filename=name, feature_version=(3, 9))
            compile(source, name, "exec", dont_inherit=True)
            self.assertNotIn("__future__", source)

    def test_size_budgets(self):
        for path, lines in BUDGETS.items():
            data = path.read_bytes()
            self.assertLess(len(data), 64 * 1024, path.name)
            self.assertLessEqual(data.count(b"\n"), lines, path.name)
            self.assertFalse(data.startswith(b"#!"), "no shebang: the scripts are never executable")

    def test_standard_library_imports_only_at_module_level(self):
        for path, allowed in IMPORTS.items():
            tree = _tree(path)
            self.assertEqual(
                {name.split(".")[0] for name in _imported(tree.body)}, allowed, path.name
            )
            nested = [
                node
                for function in ast.walk(tree)
                if isinstance(function, (ast.FunctionDef, ast.ClassDef))
                for node in ast.walk(function)
                if isinstance(node, (ast.Import, ast.ImportFrom))
            ]
            self.assertEqual(nested, [], path.name)

    def test_no_dangerous_calls_or_words(self):
        for path in IMPORTS:
            tree = _tree(path)
            called = {
                node.func.id
                for node in ast.walk(tree)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            }
            self.assertEqual(called & FORBIDDEN_CALLS, set(), path.name)
            named = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
            self.assertEqual(named & FORBIDDEN_CALLS, set(), (path.name, "not even as a value"))
            source = path.read_text(encoding="ascii")
            for word in FORBIDDEN_WORDS:
                self.assertNotRegex(
                    source, rf"(?<![A-Za-z_]){re.escape(word)}(?![A-Za-z_])", (path.name, word)
                )

    def test_os_use_is_limited_per_file(self):
        for path, allowed in OS_USE.items():
            used, used_path = set(), set()
            for node in ast.walk(_tree(path)):
                if (
                    isinstance(node, ast.Attribute)
                    and isinstance(node.value, ast.Name)
                    and node.value.id == "os"
                ):
                    used.add(node.attr)
                if isinstance(node, ast.Attribute) and ast.unparse(node.value) == "os.path":
                    used_path.add(node.attr)
            self.assertLessEqual(used, allowed, path.name)
            self.assertLessEqual(used_path, {"abspath", "dirname", "join"}, path.name)
        self.assertNotIn(
            "O_CREAT", SCRIPT.read_text(encoding="ascii"), "only sign-in creates a file"
        )

    def test_the_environment_is_read_only_for_home_and_variable_names(self):
        tree = _tree(SCRIPT)
        uses = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and node.attr in ("environ", "environb")
        ]
        calls = [
            ast.unparse(node)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and any(node.func.value is use for use in uses)
        ]
        self.assertEqual(len(uses), 3)
        self.assertEqual(sorted(calls), ["os.environ.get('HOME')"] * 2 + ["os.environ.keys()"])
        for path in (MODEL, FETCH, SIGNIN):
            self.assertNotIn("environ", path.read_text(encoding="ascii"), path.name)

    def test_url_literals_and_methods(self):
        found = set()
        for path in IMPORTS:
            for value in _strings(_tree(path)):
                found.update(url.rstrip("?") for url in _URL.findall(value))
        self.assertEqual(found, URLS)
        methods = set()
        for path in IMPORTS:
            for node in ast.walk(_tree(path)):
                if isinstance(node, ast.Constant) and node.value in (
                    "GET",
                    "POST",
                    "PUT",
                    "DELETE",
                    "PATCH",
                    "HEAD",
                ):
                    methods.add((path.name, node.value))
        self.assertEqual(
            methods,
            {("asana_rest.py", "GET"), ("asana_rest.py", "POST"), ("asana_fetch.py", "GET")},
        )
        asana = load_script()
        self.assertEqual(
            _function(_tree(SCRIPT), "_form_post").count("TOKEN_INFO_URL, OAUTH_TOKEN_URL"), 1
        )
        self.assertEqual(asana.API_ROOT, "https://app.asana.com/api/1.0")
        self.assertEqual(asana.CONFIG_FOLDER, (".config", "branespace-asana"))
        self.assertEqual((asana.TOKEN_FILE, asana.POLICY_FILE), ("token.json", "policy.json"))
        self.assertEqual(asana.USER_AGENT, "branespace-skill-asana/0.1.0")

    def test_only_whoami_and_oauth_send_the_token_check(self):
        tree = _tree(SCRIPT)
        callers = sorted(
            node.name
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef)
            and any(
                isinstance(n, ast.Call) and ast.unparse(n.func) == "token_info"
                for n in ast.walk(node)
            )
        )
        self.assertEqual(callers, ["_exchange", "authorize", "command_whoami"])
        self.assertIn("info or token_info(ctx, False)", _function(tree, "command_whoami"))
        self.assertIn(
            "if credential.kind == 'personal_access_token':", _function(tree, "authorize")
        )

    def test_the_fields_routes_and_query_keys_are_pinned(self):
        model = load_script().MODEL
        for name, value in FIELDS.items():
            self.assertEqual(getattr(model, name), value, name)
        self.assertEqual(set(model.FIELD_LISTS), set(FIELDS.values()))
        self.assertEqual((model.ROUTES, model.QUERY_KEYS), (ROUTES, QUERY_KEYS))
        self.assertEqual(
            model.FIXED_QUERY,
            {
                "limit": "25",
                "archived": "false",
                "completed_since": "now",
                "resource_subtype": "comment_added",
                "sort_ascending": "false",
            },
        )
        for name, value in FIELDS.items():
            self.assertNotIn("email", value)
            self.assertNotIn("html", value)
            self.assertEqual("download_url" in value, name == "DOWNLOAD_FIELDS", name)

    def test_the_downloader_never_holds_the_credential(self):
        source = FETCH.read_text(encoding="ascii")
        for word in (
            "Authorization",
            "token",
            "Token",
            "TOKEN",
            "Bearer",
            "branespace-asana",
            "credential_",
            "secret",
        ):
            self.assertNotIn(word, source)
        fetch = load_module(FETCH)
        self.assertEqual(fetch.DOWNLOAD_HOSTS, frozenset())
        self.assertIn("DOWNLOAD_HOSTS = frozenset()\n", source)
        tree = _tree(SCRIPT)
        self.assertEqual(_function(tree, "command_attachment_text").count("_module(FETCH_SPEC)"), 1)
        self.assertEqual(_function(tree, "command_sign_in").count("_module(SIGNIN_SPEC)"), 1)
        uses = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Name) and node.id in ("FETCH_SPEC", "SIGNIN_SPEC")
        ]
        self.assertEqual(len(uses), 6, "one in each command, four where the specs are set")

    def test_a_run_as_a_program_refuses_before_openssl_and_the_other_scripts_load(self):
        body = _tree(SCRIPT).body
        blocks = [
            (index, ast.unparse(node))
            for index, node in enumerate(body)
            if isinstance(node, ast.If) and "__name__ == '__main__'" in ast.unparse(node.test)
        ]
        self.assertEqual(
            [text for _, text in blocks],
            [
                "if __name__ == '__main__':\n    _REFUSAL = self_check()\n"
                "    if _REFUSAL is not None:\n        sys.exit(run(sys.argv[1:], refusal=_REFUSAL))",
                "if __name__ == '__main__':\n    sys.exit(run(sys.argv[1:], home=os.environ.get('HOME')))",
            ],
        )
        refusal = blocks[0][0]
        self.assertEqual(blocks[-1][0], len(body) - 1)
        self.assertEqual(_imported(body[:refusal]), BEFORE_REFUSAL)
        self.assertEqual(_imported(body[refusal + 1 :]), AFTER_REFUSAL)
        loader = [
            index for index, node in enumerate(body) if "_load(os.path.dirname" in ast.unparse(node)
        ]
        self.assertTrue(loader and loader[0] > refusal)
        self.assertIn("spec_from_file_location", ast.unparse(_tree(SCRIPT)))


if __name__ == "__main__":
    unittest.main()
