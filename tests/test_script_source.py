"""Static checks of the bundled script: Python 3.9 syntax, stdlib only, no effects beyond its job."""

from __future__ import annotations

import ast
import re
import unittest

from tests.support import SCRIPT, SCRIPT_FILES, SKILL_DIR, load_script

ALLOWED_IMPORTS = {
    "contextlib",
    "hashlib",
    "http",
    "json",
    "math",
    "os",
    "re",
    "ssl",
    "stat",
    "struct",
    "sys",
    "time",
    "urllib",
    "zlib",
}
# Modules that never load OpenSSL, so they may be imported before the prefix refusal; the
# modules that do (hashlib, http.client, ssl, urllib.request) come after it.
BEFORE_REFUSAL = {
    "contextlib",
    "json",
    "math",
    "os",
    "re",
    "stat",
    "struct",
    "sys",
    "time",
    "urllib.error",
    "urllib.parse",
    "zlib",
}
AFTER_REFUSAL = {"hashlib", "http.client", "ssl", "urllib.request"}
# Every os and os.path attribute the script may use; anything new needs a review.
ALLOWED_OS = {
    "O_CREAT",
    "O_DIRECTORY",
    "O_EXCL",
    "O_NOFOLLOW",
    "O_NONBLOCK",
    "O_RDONLY",
    "O_WRONLY",
    "close",
    "environ",
    "fstat",
    "fsync",
    "getcwd",
    "getuid",
    "listdir",
    "lstat",
    "open",
    "path",
    "read",
    "sep",
    "stat",
    "unlink",
    "write",
}
ALLOWED_OS_PATH = {"abspath", "basename", "dirname", "join", "lexists", "realpath"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint"}
FORBIDDEN_TEXT = (
    "subprocess",
    "pickle",
    "webbrowser",
    "shelve",
    "marshal",
    "ctypes",
    "socket",
    "sleep",
    "DELETE",
    "POST",
    "PUT",
    "PATCH",
    "reactions",
    "comment-token",
    "Authorization",
    "Bearer",
    "getenv",
)
_URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s'\"`)]+")
_HOST = re.compile(r"\A[a-z0-9-]+(\.[a-z0-9-]+)*\.(com|net|org|io|dev|app)\Z")


def _tree():
    return ast.parse(SCRIPT.read_text(encoding="ascii"))


def _constants(tree):
    return [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)]


class SourceTests(unittest.TestCase):
    def test_skill_folder_scripts_parse_as_python_3_9(self):
        self.assertEqual(sorted(p.name for p in SKILL_DIR.glob("*.py")), sorted(SCRIPT_FILES))
        for name in SCRIPT_FILES:
            source = (SKILL_DIR / name).read_text(encoding="ascii")
            ast.parse(source, filename=name, feature_version=(3, 9))
            compile(source, name, "exec", dont_inherit=True)

    def test_size_budget(self):
        data = SCRIPT.read_bytes()
        self.assertLess(len(data), 64 * 1024)
        self.assertLessEqual(data.count(b"\n"), 900)
        self.assertFalse(data.startswith(b"#!"), "no shebang: the script is never executable")

    def test_standard_library_imports_only_at_module_level(self):
        tree = _tree()
        top = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                top.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                top.add(node.module.split(".")[0])
        self.assertEqual(top, ALLOWED_IMPORTS)
        nested = [
            node
            for function in ast.walk(tree)
            if isinstance(function, (ast.FunctionDef, ast.ClassDef))
            for node in ast.walk(function)
            if isinstance(node, (ast.Import, ast.ImportFrom))
        ]
        self.assertEqual(nested, [])

    def test_no_dangerous_calls_or_words(self):
        tree = _tree()
        called = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        self.assertEqual(called & FORBIDDEN_CALLS, set())
        source = SCRIPT.read_text(encoding="ascii")
        for word in FORBIDDEN_TEXT:
            self.assertNotRegex(source, rf"(?<![A-Za-z_]){re.escape(word)}(?![A-Za-z_])", word)

    def test_os_use_is_limited_to_the_reviewed_set(self):
        tree = _tree()
        used, used_path = set(), set()
        for node in ast.walk(tree):
            name = node.value if isinstance(node, ast.Attribute) else None
            if isinstance(name, ast.Name) and name.id == "os":
                used.add(node.attr)
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Attribute)
                and isinstance(node.value.value, ast.Name)
                and (node.value.value.id, node.value.attr) == ("os", "path")
            ):
                used_path.add(node.attr)
        self.assertLessEqual(used, ALLOWED_OS)
        self.assertLessEqual(used_path, ALLOWED_OS_PATH)

    def test_environment_is_read_only_for_home_and_openssl_presence(self):
        """HOME is the only value read; OpenSSL variables are only tested for presence."""
        tree = _tree()
        uses = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and node.attr in ("environ", "environb")
        ]
        self.assertEqual(len(uses), 2)
        calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and any(node.func.value is use for use in uses)
        ]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].func.attr, "get")
        self.assertEqual([arg.value for arg in calls[0].args], ["HOME"])
        presence = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Compare)
            and [type(op) for op in node.ops] == [ast.In]
            and any(node.comparators[0] is use for use in uses)
        ]
        self.assertEqual(len(presence), 1)
        self.assertEqual(
            load_script()._OPENSSL_ENV,
            ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_MODULES", "OPENSSL_ENGINES"),
        )

    def test_url_and_host_literals(self):
        figma = load_script()
        urls, hosts = set(), set()
        for value in _constants(_tree()):
            if isinstance(value, str):
                urls.update(_URL.findall(value))
                if _HOST.match(value):
                    hosts.add(value)
        self.assertEqual(urls, {"https://api.figma.com"})
        allowed = set(figma.RENDER_HOSTS) | {"api.figma.com", "figma.com", "www.figma.com"}
        self.assertLessEqual(hosts, allowed)
        self.assertEqual(
            set(figma.RENDER_HOSTS),
            {
                "figma-alpha-api.s3.us-west-2.amazonaws.com",
                "figma-alpha-api.s3-us-west-2.amazonaws.com",
                "figma-alpha-api.s3.amazonaws.com",
                "s3-alpha-sig.figma.com",
                "s3-alpha.figma.com",
            },
        )
        self.assertEqual(figma.API, "https://api.figma.com")

    def test_only_get_and_only_the_read_token(self):
        figma = load_script()
        self.assertEqual(figma.ALLOWED_METHODS, frozenset({"GET"}))
        self.assertEqual(
            (figma.TOKEN_FOLDER, figma.TOKEN_FILE), ((".config", "branespace-figma"), "read-token")
        )
        for node in ast.walk(_tree()):
            if isinstance(node, ast.keyword) and node.arg == "method":
                self.assertTrue(
                    isinstance(node.value, ast.Name)
                    and node.value.id == "method"
                    or isinstance(node.value, ast.Constant)
                    and node.value.value == "GET",
                    ast.dump(node),
                )

    def test_a_run_as_a_program_checks_the_prefix_first(self):
        """The first __main__ block refuses; the last runs the command with the same check."""
        blocks = [
            (index, ast.unparse(node))
            for index, node in enumerate(_tree().body)
            if isinstance(node, ast.If) and "__name__ == '__main__'" in ast.unparse(node.test)
        ]
        self.assertEqual(
            [text for _, text in blocks],
            [
                "if __name__ == '__main__' and (not sealed_prefix()):\n"
                "    sys.exit(run(sys.argv[1:], prefix=False))",
                "if __name__ == '__main__':\n"
                "    sys.exit(run(sys.argv[1:], prefix=sealed_prefix()))",
            ],
        )
        self.assertEqual(blocks[-1][0], len(_tree().body) - 1)
        sealed = next(
            node
            for node in _tree().body
            if isinstance(node, ast.FunctionDef) and node.name == "sealed_prefix"
        )
        self.assertEqual(
            [ast.unparse(node) for node in sealed.body[1:]],
            [
                "prefix = prefix_ok(sys.flags, sys.dont_write_bytecode, sys.version_info)",
                "return prefix and (not any((name in os.environ for name in _OPENSSL_ENV)))",
            ],
        )
        source = SCRIPT.read_text(encoding="ascii")
        for flag in ('"isolated"', '"no_site"', "dont_write_bytecode is True", "(3, 9)"):
            self.assertIn(flag, source)

    def test_openssl_loads_only_after_the_prefix_refusal(self):
        """OpenSSL 3 reads OPENSSL_CONF when ssl or hashlib loads, so nothing before the
        refusal may import them, and nothing may need a newer Python to reach it."""
        body = _tree().body
        refusal = next(
            index
            for index, node in enumerate(body)
            if isinstance(node, ast.If) and "sealed_prefix()" in ast.unparse(node.test)
        )

        def imported(nodes):
            names = set()
            for node in nodes:
                for inner in ast.walk(node):
                    if isinstance(inner, ast.Import):
                        names.update(alias.name for alias in inner.names)
                    elif isinstance(inner, ast.ImportFrom):
                        names.add(inner.module)
            return names

        self.assertEqual(imported(body[:refusal]), BEFORE_REFUSAL)
        self.assertEqual(imported(body[refusal + 1 :]), AFTER_REFUSAL)
        # A __future__ import would stop Python 3.6 from compiling the script at all.
        self.assertNotIn("__future__", SCRIPT.read_text(encoding="ascii"))


if __name__ == "__main__":
    unittest.main()
