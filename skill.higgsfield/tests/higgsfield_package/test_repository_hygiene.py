"""Repository hygiene: printable ASCII and LF, no secret shapes, the structure limits and the
script budgets, only the expected files, no executable bit, Python 3.9 syntax, no assert, each
module's __main__ guard, neutral platform wording, the import discipline of every script, the
plugin-neutral shared vault module and the digests of the files shared byte-identical."""

from __future__ import annotations

import ast
import hashlib
import re
import stat
import sys
import unittest
from pathlib import Path

from higgsfield_harness import support as S
from higgsfield_harness.support import ROOT, SCRIPT_FILES, SKILL_DIR, normalized, read_text

# The files shared byte-identical by every carrier of os_vault.py (design 5.2), by name.
SHARED_DIGESTS = {
    "os_vault.py": "345a925e8a1395fc7acb9968eaf541c2079e0c43cc98896e588efa9ea4e27d4a",
    "__init__.py": hashlib.sha256(b"").hexdigest(),
    "test_script_os_vault.py": "c34b0cf7aa25579a723f4d33ae442e2e01420305cf8c7202e08cdc6b81b0daa1",
    "test_script_os_vault_native.py": "ccd7fec8b34bcfdb0cc46d05d3fb2914a2e87194bac85f629453a1e9922e0de0",
}
SHARED_FILES = {
    ("skills/higgsfield/" if name == "os_vault.py" else "tests/os_vault_shared/") + name: digest
    for name, digest in SHARED_DIGESTS.items()
}
BUDGETS = {"hf_model.py": 950, "hf_store.py": 950, "hf_rest.py": 900, "os_vault.py": 850}
BUDGETS.update({"hf_wire.py": 800, "hf_write.py": 700, "hf_terminal.py": 700})
BUDGETS.update({"hf_review.py": 450, "hf_results.py": 400, "hf_profiles.py": 300})
MODULES = ("hf_model.py", "hf_profiles.py", "hf_results.py", "hf_store.py", "hf_wire.py")
MODULES += ("os_vault.py",)
ENTRIES = ("hf_rest.py", "hf_review.py", "hf_write.py", "hf_terminal.py")
_TOP = {".gitignore", "AGENTS.md", "README.md", "catalog.json", "plugin.json", "pyproject.toml"}
_TOP |= {"skills", "tests"}
_CLIENT = ("args", "prefix", "transport", "vault_item", "signin", "reflection")
_MONEY = ("profiles", "estimate", "generate", "receipts", "caps", "resolve", "status", "cancel")
_RESULTS = ("download", "media", "save", "attach", "text", "folders")
TEST_FOLDERS = {
    "higgsfield_harness": {
        "__init__.py",
        "support.py",
        "fakes_net.py",
        "fakes_store.py",
        "fakes_media.py",
    },
    "higgsfield_client": {"__init__.py"} | {"test_script_" + n + ".py" for n in _CLIENT},
    "higgsfield_money": {"__init__.py"} | {"test_script_" + n + ".py" for n in _MONEY},
    "higgsfield_results": {"__init__.py"} | {"test_script_" + n + ".py" for n in _RESULTS},
    "higgsfield_package": {"__init__.py", "test_package.py", "test_document_facts.py"},
    "os_vault_shared": {"__init__.py", "test_script_os_vault.py", "test_script_os_vault_native.py"},
}
TEST_FOLDERS["higgsfield_package"] |= {"test_command_policy.py", "test_repository_hygiene.py"}
POSIX_ONLY = {"fcntl", "pwd", "termios", "grp", "resource", "msvcrt"}
# Modules that never load OpenSSL: the only ones an entry script imports before its self-check.
NO_OPENSSL = {
    "collections",
    "json",
    "os",
    "re",
    "sys",
    "time",
    "pwd",
    "importlib",
    "importlib.util",
}
NO_OPENSSL |= {"contextlib", "signal", "getpass", "select", "warnings"}
IO_MODULES = {"os", "socket", "ssl", "http", "io", "fcntl", "time", "urllib", "subprocess", "sys"}
IO_MODULES |= {"signal", "pwd", "importlib", "shutil", "tempfile", "pathlib", "select", "ctypes"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "input", "breakpoint", "open"}
FORBIDDEN_WORDS = ("pickle", "webbrowser", "os.system", "os.popen", "shell=True", "startfile")
FORBIDDEN_WORDS += ("marshal", "shelve", "urllib.request", "sys.path", "importlib.import_module")
_MAC = "m" + "ac"
_DEVICE_WORDING = re.compile(
    rf"(?i)\b(this|your|the user's|their|a|the) {_MAC}\b|\bon {_MAC}\b|\b{_MAC} users\b"
)
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "ey" + r"J[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
            "-" * 5 + "BEGIN",
            "sk" + r"-[A-Za-z0-9]{20,}",
            r"Key [A-Za-z0-9]{8,}:[A-Za-z0-9]{16,}",
        )
    )
)


def _walk(directory: Path):
    entries = sorted(entry for entry in directory.iterdir() if entry.name not in S.IGNORED_NAMES)
    yield directory, entries
    for entry in entries:
        if entry.is_dir() and not entry.is_symlink():
            yield from _walk(entry)


def _files() -> list[Path]:
    return [entry for _, entries in _walk(ROOT) for entry in entries if entry.is_file()]


def _tree(name: str) -> ast.Module:
    return ast.parse((SKILL_DIR / name).read_text(encoding="ascii"), filename=name)


def _guarded(tree: ast.Module) -> set[str]:
    """The modules imported inside a try with an ImportError handler."""
    names = set()
    for node in tree.body:
        if isinstance(node, ast.Try) and any(
            isinstance(h.type, ast.Name) and h.type.id == "ImportError" for h in node.handlers
        ):
            names |= _imported(node.body)
    return names


def _imported(nodes) -> set[str]:
    names = set()
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Import):
                names.update(alias.name for alias in inner.names)
            elif isinstance(inner, ast.ImportFrom):
                names.add(inner.module)
    return names


def _top(name: str) -> set[str]:
    return {item.split(".")[0] for item in _imported(_tree(name).body)}


class FileTests(unittest.TestCase):
    def test_every_file_is_printable_ascii_with_lf_endings(self) -> None:
        allowed = set(range(0x20, 0x7F)) | {0x0A}
        for path in _files():
            data, name = path.read_bytes(), path.relative_to(ROOT).as_posix()
            self.assertTrue(set(data) <= allowed, f"{name} has control, bidi or non-ASCII bytes")
            if data:
                self.assertTrue(data.endswith(b"\n"), name)
                self.assertNotRegex(data.decode("ascii"), r"[ ]\n", name)

    def test_no_secret_shaped_values(self) -> None:
        for path in _files():
            self.assertIsNone(
                _SECRET_SHAPES.search(read_text(path)), path.relative_to(ROOT).as_posix()
            )
        self.assertRegex("ey" + "J0eXAiOiJKV1QiLCJhbGciOi.eyJ1c2VyX2lkIjoiYWJj", _SECRET_SHAPES)
        self.assertRegex("Key " + "abcd1234:abcdefgh12345678", _SECRET_SHAPES)

    def test_directory_width_shape_and_file_length(self) -> None:
        for directory, entries in _walk(ROOT):
            name = directory.relative_to(ROOT).as_posix()
            self.assertLessEqual(len(entries), 15, name)
            self.assertFalse(any(entry.is_symlink() for entry in entries), name)
            if directory != ROOT:
                self.assertLessEqual(len({entry.is_dir() for entry in entries}), 1, name)
        for path in _files():
            self.assertLessEqual(
                read_text(path).count("\n"), 1000, path.relative_to(ROOT).as_posix()
            )

    def test_every_script_keeps_its_budget(self) -> None:
        self.assertEqual(sorted(BUDGETS), sorted(SCRIPT_FILES))
        for name, budget in BUDGETS.items():
            data = (SKILL_DIR / name).read_bytes()
            self.assertLessEqual(data.count(b"\n"), budget, name)
            self.assertLess(len(data), 64 * 1024, name)
            self.assertFalse(data.startswith(b"#!"), "no shebang: the scripts are never executable")

    def test_only_the_expected_files_exist_and_none_is_executable(self) -> None:
        self.assertEqual({entry.name for entry in ROOT.iterdir()} - S.IGNORED_NAMES, _TOP)
        self.assertEqual({entry.name for entry in (ROOT / "skills").iterdir()}, {"higgsfield"})
        self.assertEqual({entry.name for entry in SKILL_DIR.iterdir()}, set(S.SKILL_FILES))
        self.assertEqual(len(S.SKILL_FILES), 14)
        tests = ROOT / "tests"
        self.assertEqual({e.name for e in tests.iterdir()} - S.IGNORED_NAMES, set(TEST_FOLDERS))
        for folder, planned in TEST_FOLDERS.items():
            found = {entry.name for entry in (tests / folder).iterdir()} - S.IGNORED_NAMES
            self.assertEqual(found, planned, folder)
        for path in _files():
            mode = path.stat().st_mode
            self.assertFalse(mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH), path.name)

    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())
        for text in ("on this M" + "ac", "M" + "ac users"):
            self.assertRegex(text, _DEVICE_WORDING)
        for text in ("on macOS", "this computer", "the login Keychain on macOS"):
            self.assertNotRegex(text, _DEVICE_WORDING)

    def test_the_gitignore_is_the_designed_one(self) -> None:
        """Zoom's .gitignore (design 3.5) plus the build, results and part names, pinned here so
        that the suite never reads another plugin's files."""
        expected = (
            "__pycache__/\n"
            "*.py[cod]\n"
            ".ruff_cache/\n"
            ".venv/\n"
            ".DS_Store\n"
            "\n"
            "# Local development files and credentials\n"
            ".pytest_cache/\n"
            ".mypy_cache/\n"
            "venv/\n"
            "node_modules/\n"
            ".idea/\n"
            ".env\n"
            ".env.*\n"
            "!.env.example\n"
            "/.config/\n"
            "/.local/\n"
            "/.branespace/\n"
            "/credentials.json\n"
            "/token.json\n"
            "/tokens.json\n"
            "/client-secret*.json\n"
            "/build/\n"
            "/results/\n"
            "*.part\n"
        )
        self.assertEqual(read_text(ROOT / ".gitignore"), expected)


class SyntaxTests(unittest.TestCase):
    def test_scripts_harness_and_script_tests_are_python_3_9(self) -> None:
        paths = [SKILL_DIR / name for name in SCRIPT_FILES]
        paths += sorted((ROOT / "tests" / "higgsfield_harness").glob("*.py"))
        scripts = sorted((ROOT / "tests").glob("*/test_script_*.py"))
        for path in paths + scripts:
            ast.parse(path.read_text(encoding="ascii"), str(path), feature_version=(3, 9))
        for path in scripts + sorted((ROOT / "tests" / "higgsfield_harness").glob("*.py")):
            text = path.read_text(encoding="ascii")
            self.assertNotIn("from branespace", text, path.name)
            self.assertNotIn("import branespace", text, path.name)
            self.assertNotIn("strict=True", text, path.name)

    def test_no_check_depends_on_an_assert(self) -> None:
        for name in SCRIPT_FILES:
            asserts = [n for n in ast.walk(_tree(name)) if isinstance(n, ast.Assert)]
            self.assertEqual(asserts, [], name)
            self.assertNotIn("__future__", (SKILL_DIR / name).read_text(encoding="ascii"), name)

    def test_each_module_does_nothing_when_run_directly(self) -> None:
        for name in MODULES:
            last = _tree(name).body[-1]
            self.assertEqual(
                ast.unparse(last), "if __name__ == '__main__':\n    raise SystemExit(2)", name
            )
        for name in ENTRIES:
            last = ast.unparse(_tree(name).body[-1])
            self.assertTrue(last.startswith("if __name__ == '__main__':"), name)
            self.assertIn("sys.exit(run(sys.argv[1:]", last, name)


class ImportTests(unittest.TestCase):
    def test_standard_library_only_and_no_unconditional_posix_import(self) -> None:
        for name in SCRIPT_FILES:
            tree = _tree(name)
            for module in _imported(tree.body):
                self.assertIn(module.split(".")[0], sys.stdlib_module_names, (name, module))
            unconditional = _imported(tree.body) - _guarded(tree)
            self.assertEqual(unconditional & POSIX_ONLY, set(), name)

    def test_the_native_modules_stay_in_their_files(self) -> None:
        for name in SCRIPT_FILES:
            top = _top(name)
            self.assertEqual("subprocess" in top, name == "os_vault.py", name)
            self.assertEqual("socket" in top, name == "hf_wire.py", name)
            self.assertEqual("http" in top, name == "hf_wire.py", name)
            self.assertEqual("ssl" in top, name == "hf_wire.py", name)
            self.assertEqual("ctypes" in top, name in ("os_vault.py", "hf_store.py"), name)
            self.assertEqual("fcntl" in top or "msvcrt" in top, name == "hf_store.py", name)

    def test_the_pure_modules_import_no_io_module_and_read_no_clock(self) -> None:
        for name in ("hf_model.py", "hf_profiles.py"):
            tree = _tree(name)
            self.assertEqual(_top(name) & IO_MODULES, set(), name)
            attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
            self.assertEqual(
                attributes & {"now", "utcnow", "today", "monotonic", "time"}, set(), name
            )

    def test_no_import_above_the_self_check_loads_openssl(self) -> None:
        body = _tree("hf_rest.py").body
        guards = [
            index
            for index, node in enumerate(body)
            if isinstance(node, ast.If) and "PROGRAM is not None" in ast.unparse(node.test)
        ]
        self.assertEqual(len(guards), 1)
        guard = guards[0]
        self.assertLessEqual(_imported(body[:guard]), NO_OPENSSL)
        self.assertLessEqual({"hashlib", "importlib.util"}, _imported(body[guard + 1 :]))
        self.assertIn("PROGRAM = globals().get('PROGRAM')", ast.unparse(body[guard - 1]))
        self.assertIn("self_check(", ast.unparse(body[guard]))
        self.assertIn("refuse(", ast.unparse(body[guard]))
        for name in ("hf_review.py", "hf_write.py", "hf_terminal.py"):
            body = _tree(name).body
            (index,) = [i for i, node in enumerate(body) if "REST = _rest(" in ast.unparse(node)]
            self.assertLessEqual(_imported(body), NO_OPENSSL, name)
            self.assertEqual(_imported(body[index:]), set(), name)
            self.assertIn("if __name__ == '__main__' else None", ast.unparse(body[index]), name)
            (loader,) = [n for n in body if isinstance(n, ast.FunctionDef) and n.name == "_rest"]
            text = ast.unparse(loader)
            self.assertLess(text.index("module.PROGRAM = program"), text.index("exec_module"))

    def test_modules_load_by_explicit_path_never_the_import_path(self) -> None:
        for name in ENTRIES:
            self.assertIn("spec_from_file_location", (SKILL_DIR / name).read_text(encoding="ascii"))
        for name in SCRIPT_FILES:
            self.assertFalse(
                any(m.startswith(("hf_", "os_vault")) for m in _imported(_tree(name).body)), name
            )

    def test_no_dangerous_calls_or_words(self) -> None:
        for name in SCRIPT_FILES:
            tree = _tree(name)
            called = {
                n.func.id
                for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            }
            self.assertEqual(called & FORBIDDEN_CALLS, set(), name)
            source = (SKILL_DIR / name).read_text(encoding="ascii")
            for word in FORBIDDEN_WORDS:
                self.assertNotIn(word, source, (name, word))

    def test_no_script_reads_xdg_or_local_app_data_variables(self) -> None:
        for name in SCRIPT_FILES:
            source = (SKILL_DIR / name).read_text(encoding="ascii")
            self.assertNotIn("XDG_", source.replace("xdg:schema", ""), name)
            self.assertNotIn("LOCALAPPDATA", source, name)
        for name in ("hf_model.py", "hf_profiles.py", "hf_results.py", "hf_store.py", "hf_wire.py"):
            self.assertNotIn("environ", (SKILL_DIR / name).read_text(encoding="ascii"), name)


class SharedVaultTests(unittest.TestCase):
    def test_the_shared_module_names_no_plugin(self) -> None:
        source = (SKILL_DIR / "os_vault.py").read_text(encoding="ascii").lower()
        for word in ("higgsfield", "hf_", "activecampaign"):
            self.assertNotIn(word, source)
        for name in ("test_script_os_vault.py", "test_script_os_vault_native.py"):
            test = (ROOT / "tests" / "os_vault_shared" / name).read_text(encoding="ascii").lower()
            for word in ("higgsfield", "hf_", "activecampaign"):
                self.assertNotIn(word, test, name)

    def test_the_shared_files_are_the_pinned_copies(self) -> None:
        for path, digest in SHARED_FILES.items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest, path)

    def test_agents_md_states_the_byte_identity_rule(self) -> None:
        text = normalized(read_text(S.AGENTS_MD))
        self.assertIn(
            "Change every copy together and compare their SHA-256 hashes; never let one copy diverge.",
            text,
        )
        for path in SHARED_FILES:
            self.assertIn(
                path.split("/", 1)[1] if path.startswith("skills/") else path,
                text.replace("<skill>", "higgsfield"),
            )


if __name__ == "__main__":
    unittest.main()
