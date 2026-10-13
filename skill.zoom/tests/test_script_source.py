"""Static checks of the seven scripts: Python 3.9 syntax, stdlib imports, module boundaries."""

from __future__ import annotations

import ast
import re
import unittest

from tests.support import SCRIPT_FILES, SKILL_DIR, load

# Top-level modules each script may import; anything else fails the test.
IMPORTS = {
    "zoom_rest.py": {"collections", "contextlib", "json", "os", "re", "sys", "time", "pwd"}
    | {"base64", "hashlib", "http", "importlib", "ssl", "urllib"},
    "zoom_review.py": {"importlib", "os", "sys", "unicodedata"},
    "zoom_write.py": {"contextlib", "importlib", "os", "signal", "sys"},
    "zoom_model.py": {"base64", "calendar", "email", "hashlib", "hmac", "json", "math", "re"}
    | {"unicodedata", "urllib", "datetime"},
    "zoom_store.py": {"calendar", "collections", "contextlib", "fcntl", "hashlib", "json", "math"}
    | {"os", "re", "stat", "sys", "time"},
    "zoom_fetch.py": {"contextlib", "http", "ipaddress", "re", "socket", "ssl", "urllib"},
    "zoom_signin.py": {"base64", "contextlib", "hashlib", "hmac", "json", "secrets", "socket"}
    | {"urllib"},
}
# Modules that never load OpenSSL: the only ones an entry script imports before its self-check.
NO_OPENSSL = {"collections", "contextlib", "json", "os", "re", "sys", "time", "pwd", "importlib"}
NO_OPENSSL |= {"importlib.util", "unicodedata", "signal"}
BUDGETS = {"zoom_rest.py": 900, "zoom_review.py": 600, "zoom_write.py": 700}
BUDGETS.update({"zoom_model.py": 950, "zoom_store.py": 700, "zoom_fetch.py": 250})
BUDGETS["zoom_signin.py"] = 250
FILE_CALLS = {"open", "write", "replace", "rename", "unlink", "remove", "mkdir", "makedirs"}
FILE_CALLS |= {"rmdir", "chmod", "fchmod", "link", "symlink", "truncate", "fdopen", "listdir"}
FILE_CALLS |= {"scandir", "lstat", "stat", "fstat", "read", "close", "fsync"}
FORBIDDEN_NAMES = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint"}
FORBIDDEN_WORDS = ("subprocess", "pickle", "webbrowser", "urllib.request", "shelve", "marshal")
FORBIDDEN_WORDS += ("ctypes", "sleep", "getenv", "putenv", "sys.path", "set_data", "os.system")
FORBIDDEN_WORDS += ("os.popen", "os.exec", "os.spawn", "startfile", "DELETE", "PUT")
_URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s'\"`)]*")


def tree(name):
    return ast.parse((SKILL_DIR / name).read_text(encoding="ascii"))


def strings(node):
    """Every string constant except docstrings."""
    docs = {
        id(item.body[0].value)
        for item in ast.walk(node)
        if isinstance(item, (ast.Module, ast.FunctionDef, ast.ClassDef))
        and item.body
        and isinstance(item.body[0], ast.Expr)
        and isinstance(item.body[0].value, ast.Constant)
    }
    found = (n for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str))
    return [n.value for n in found if id(n) not in docs]


def imported(nodes):
    names = set()
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Import):
                names.update(alias.name for alias in inner.names)
            elif isinstance(inner, ast.ImportFrom):
                names.add(inner.module)
    return names


def attribute_calls(node, owner):
    """The attribute names called on a module name, such as os.open -> open."""
    return {
        item.func.attr
        for item in ast.walk(node)
        if isinstance(item, ast.Call)
        and isinstance(item.func, ast.Attribute)
        and isinstance(item.func.value, ast.Name)
        and item.func.value.id == owner
    }


class SyntaxTests(unittest.TestCase):
    def test_every_script_parses_as_python_3_9_and_keeps_its_budget(self):
        self.assertEqual(sorted(p.name for p in SKILL_DIR.glob("*.py")), sorted(SCRIPT_FILES))
        for name in SCRIPT_FILES:
            data = (SKILL_DIR / name).read_bytes()
            source = data.decode("ascii")
            ast.parse(source, filename=name, feature_version=(3, 9))
            compile(source, name, "exec", dont_inherit=True)
            self.assertNotIn("__future__", source)
            self.assertLess(len(data), 64 * 1024, name)
            self.assertLessEqual(data.count(b"\n"), BUDGETS[name], name)
            self.assertFalse(data.startswith(b"#!"), "no shebang: the scripts are never executable")

    def test_every_script_carries_the_plugin_version(self):
        for name in ("zoom_rest.py",):
            self.assertIn('VERSION, SCHEMA, NAME = "0.1.0"', (SKILL_DIR / name).read_text())
        self.assertEqual(load("rest").USER_AGENT, "branespace-skill-zoom/0.1.0")
        for name in ("review", "write"):
            self.assertEqual(load(name).REST.VERSION, load("rest").VERSION)


class ImportTests(unittest.TestCase):
    def test_standard_library_imports_only_at_module_level(self):
        for name, allowed in IMPORTS.items():
            body = tree(name)
            self.assertEqual({item.split(".")[0] for item in imported(body.body)}, allowed, name)
            nested = [
                node
                for function in ast.walk(body)
                if isinstance(function, (ast.FunctionDef, ast.ClassDef))
                for node in ast.walk(function)
                if isinstance(node, (ast.Import, ast.ImportFrom))
            ]
            self.assertEqual(nested, [], name)

    def test_no_import_above_the_self_check_loads_openssl(self):
        body = tree("zoom_rest.py").body
        guards = [
            index
            for index, node in enumerate(body)
            if isinstance(node, ast.If) and "PROGRAM is not None" in ast.unparse(node.test)
        ]
        self.assertEqual(len(guards), 1)
        guard = guards[0]
        self.assertLessEqual(imported(body[:guard]), NO_OPENSSL)
        self.assertIn("hashlib", imported(body[guard + 1 :]))
        self.assertIn("self_check(", ast.unparse(body[guard]))
        self.assertIn("refuse(", ast.unparse(body[guard]))
        for name in ("zoom_review.py", "zoom_write.py"):
            body = tree(name).body
            (index,) = [i for i, node in enumerate(body) if "REST = _rest(" in ast.unparse(node)]
            self.assertLessEqual(imported(body), NO_OPENSSL, name)
            self.assertEqual(imported(body[index:]), set(), name)
            self.assertIn("if __name__ == '__main__' else None", ast.unparse(body[index]), name)

    def test_the_model_imports_no_io_module(self):
        names = {item.split(".")[0] for item in imported(tree("zoom_model.py").body)}
        self.assertEqual(names & {"os", "socket", "ssl", "http", "io", "fcntl", "time"}, set())

    def test_modules_load_by_explicit_path_never_the_import_path(self):
        for name in ("zoom_rest.py", "zoom_review.py", "zoom_write.py"):
            source = (SKILL_DIR / name).read_text()
            self.assertIn("spec_from_file_location", source)
            self.assertNotIn("import zoom_", source)


class BoundaryTests(unittest.TestCase):
    def test_no_dangerous_calls_or_words(self):
        for name in SCRIPT_FILES:
            body = tree(name)
            called = {
                n.func.id
                for n in ast.walk(body)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            }
            self.assertEqual(called & FORBIDDEN_NAMES, set(), name)
            source = (SKILL_DIR / name).read_text()
            for word in FORBIDDEN_WORDS:
                self.assertNotRegex(
                    source, rf"(?<![A-Za-z_]){re.escape(word)}(?![A-Za-z_])", (name, word)
                )

    def test_only_the_store_touches_files_and_locks(self):
        for name in SCRIPT_FILES:
            body = tree(name)
            calls = attribute_calls(body, "os") & FILE_CALLS
            if name == "zoom_store.py":
                self.assertIn("replace", calls)
                self.assertIn("fcntl", imported(body.body))
                continue
            self.assertEqual(calls, set(), name)
            self.assertNotIn("fcntl", {item.split(".")[0] for item in imported(body.body)}, name)
            self.assertEqual(attribute_calls(body, "fcntl"), set(), name)

    def test_only_fetch_resolves_or_connects_and_only_signin_binds(self):
        for name in SCRIPT_FILES:
            source = (SKILL_DIR / name).read_text()
            for word in ("getaddrinfo", "create_connection"):
                self.assertEqual(word in source, name == "zoom_fetch.py", (name, word))
            self.assertEqual(".bind(" in source, name == "zoom_signin.py", name)
            self.assertEqual("socket.socket(" in source, name == "zoom_signin.py", name)

    def test_only_the_write_script_holds_write_routes(self):
        for name in SCRIPT_FILES:
            source = (SKILL_DIR / name).read_text()
            self.assertEqual('"PATCH"' in source, name == "zoom_write.py", name)
        read_routes = load("rest").READ_ROUTES
        self.assertEqual(sorted(read_routes), ["A1", "A2", "A3", "A4", "A5", "A6", "T1", "T2"])
        for key, (method, host, _, _) in read_routes.items():
            self.assertEqual(
                (method, host), ("POST", "zoom.us") if key[0] == "T" else ("GET", "api.zoom.us")
            )
        write_routes = load("write").ROUTES
        self.assertEqual(sorted(write_routes), ["A1", "A3", "T1", "W1", "W2"])
        self.assertEqual(
            write_routes["W1"][:3], ("POST", "api.zoom.us", "/v2/users/{user}/meetings")
        )
        self.assertEqual(
            write_routes["W2"][:3], ("PATCH", "api.zoom.us", "/v2/meetings/{meetingId}")
        )
        self.assertFalse(hasattr(load("review"), "ROUTES"))
        for name in ("zoom_review.py",):
            for node in ast.walk(tree(name)):
                if isinstance(node, ast.Call) and ast.unparse(node.func).endswith("exchange"):
                    self.fail("zoom_review.py sends no request of its own")

    def test_reads_and_reviews_never_use_the_write_app(self):
        for name in ("zoom_rest.py", "zoom_review.py"):
            for node in ast.walk(tree(name)):
                if isinstance(node, ast.Call):
                    values = [a.value for a in node.args if isinstance(a, ast.Constant)]
                    self.assertNotIn("write", values, (name, ast.unparse(node)))

    def test_url_host_and_path_literals_are_the_fixed_ones(self):
        urls, hosts, paths = set(), set(), set()
        for name in SCRIPT_FILES:
            for value in strings(tree(name)):
                urls.update(_URL.findall(value))
                if re.fullmatch(r"[a-z0-9.-]+\.(us|com)|127\.0\.0\.1", value):
                    hosts.add(value)
                if (value.startswith("/v2/") and value != "/v2/") or value == "/oauth/token":
                    paths.add(value)
        # The api_url patterns only classify the token reply's value; that URL is never contacted.
        patterns = {
            r"https://api-[a-z]{2}\.zoom\.us/?",
            "https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9]",
        }
        expected_urls = {"https://zoom.us/oauth/authorize", "http://", "https://api.zoom.us"}
        self.assertEqual(urls, expected_urls | patterns)
        self.assertEqual(hosts, {"zoom.us", "api.zoom.us", "ssrweb.zoom.us", "127.0.0.1"})
        expected = {"/oauth/token", "/v2/users/{user}", "/v2/users/{user}/meetings"}
        expected |= {"/v2/meetings/{meetingId}", "/v2/past_meetings/{meetingId}/instances"}
        expected |= {"/v2/users/{user}/recordings", "/v2/meetings/{meetingUUID}/recordings"}
        self.assertEqual(paths, expected)

    def test_the_environment_is_read_only_for_home_pwd_and_variable_names(self):
        for name in SCRIPT_FILES:
            body = tree(name)
            uses = [
                n
                for n in ast.walk(body)
                if isinstance(n, ast.Attribute) and n.attr in ("environ", "environb")
            ]
            calls = sorted(
                ast.unparse(node)
                for node in ast.walk(body)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and any(node.func.value is use for use in uses)
            )
            rest = ["os.environ.get('HOME')"] * 2 + ["os.environ.get('PWD')"] * 2
            expected = {"zoom_rest.py": rest + ["os.environ.keys()"]}
            expected.update(
                dict.fromkeys(("zoom_review.py", "zoom_write.py"), ["os.environ.get('HOME')"])
            )
            self.assertEqual(calls, expected.get(name, []), name)
            self.assertEqual(len(uses), len(calls), name)


if __name__ == "__main__":
    unittest.main()
