"""The manifest, catalog and skill package pass Core's real validators; repository hygiene; and
static checks of the nine scripts: syntax, imports, module boundaries, literals and patterns."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import ipaddress
import json
import re
import stat
import sys
import unittest
from pathlib import Path, PurePosixPath

from mailopoly_harness import support as S
from mailopoly_harness.support import ROOT, SCRIPT_FILES, SKILL_DIR, load, normalized, read_text

from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata
from branespace.app.services.extensions.management.skills.packages import (
    skill_metadata,
    validate_skill_artifacts,
    wrap_skill_files,
)
from branespace.kernel.domain.extensions._plugin_manifest_shape import is_skill_only_manifest
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.kernel.domain.extensions.runtime_artifacts import validate_runtime_artifact_path
from branespace.kernel.domain.extensions.skills import parse_skill_declarations

HAVE_YAML = importlib.util.find_spec("yaml") is not None
NEEDS_YAML = unittest.skipUnless(HAVE_YAML, "Core's frontmatter parser needs PyYAML")
_LINK = re.compile(r"\]\(([^)\s]+)\)")
# Built from fragments so that this file does not match its own scans: a JWT, a private key, and
# a quoted credential value that is not an obvious placeholder.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "ey" + r"J[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
            "-" * 5 + "BEGIN",
            r"\"(client_secret|refresh_token|access_token|client_id)\"\s*:\s*\"(?!fake-)(?![A-Z_]+\")"
            r"(?!%s)[^\"]{12,}\"",
        )
    )
)
_MAC = "m" + "ac"
_DEVICE_WORDING = re.compile(
    rf"(?i)\b(this|your|the user's|their|a|the) {_MAC}\b|\bon {_MAC}\b|\b{_MAC} users\b"
)
_OS = _MAC + "OS"
_SINGLE_PLATFORM = re.compile(
    rf"(?i)\b{_OS}[- ]only\b|\bonly on {_OS}\b(?! (and|or) Linux)|\bonly when [^.]* {_OS}\b"
)
_TOP = {".gitignore", "AGENTS.md", "README.md", "catalog.json", "plugin.json", "pyproject.toml"}
_TOP |= {"skills", "tests"}
_CLIENT = ("args", "files", "tokens", "signin", "wire", "mcp")
_GOVERNANCE = ("admission", "refusals", "schema", "bounds", "reads", "scrub", "review", "drafts")
_GOVERNANCE += ("guards",)
# design 15.1: the harness and this folder exactly; the script-test folders within their plan.
TEST_FOLDERS = {
    "mailopoly_harness": {"__init__.py", "support.py", "fakes_net.py", "fakes_data.py"},
    "mailopoly_package": {"__init__.py", "test_package.py", "test_command_policy.py"},
    "mailopoly_client": {"__init__.py"} | {"test_script_" + n + ".py" for n in _CLIENT},
    "mailopoly_governance": {"__init__.py"} | {"test_script_" + n + ".py" for n in _GOVERNANCE},
}
TEST_FOLDERS["mailopoly_package"].add("test_document_facts.py")
EXACT_FOLDERS = ("mailopoly_harness", "mailopoly_package")
BUDGETS = {"mailopoly_read.py": 950, "mailopoly_store.py": 950, "mailopoly_model.py": 900}
BUDGETS.update({"mailopoly_wire.py": 900, "mailopoly_schema.py": 800, "mailopoly_draft.py": 750})
BUDGETS.update({"mailopoly_admit.py": 750, "mailopoly_review.py": 650, "mailopoly_signin.py": 650})
DOCUMENT_BUDGETS = {S.AGENTS_MD: 250, S.README_MD: 680, S.SKILL_MD: 400, S.COMMANDS_MD: 720}
DOCUMENT_BUDGETS.update({S.SAFETY_MD: 280, S.SETUP_MD: 300})
DESCRIPTION = (
    "Read the user's own Mailopoly inbox through Mailopoly's MCP server, and save one email draft"
    " after an agreed review, with the skill's bundled Python scripts run as approved computer"
    " commands. Use when the user asks to search or read their mail, catch-up, tasks, events or"
    " invoices as Mailopoly shows them, or asks to save a new email or a reply as a draft in"
    " Mailopoly. Calls only the tools the user activated in their own terminal: read tools, and"
    " draft tools after a review in an earlier turn. Never sends, deletes, hides, archives or moves"
    " mail, never manages mailboxes or agents, and never runs scripts or opens links that Mailopoly"
    " provides. Requires the user's own Mailopoly account, signed in by the user in their own"
    " terminal without the send permission, and /usr/bin/python3 3.9 or later."
)
# The summary as the owner's catalog rewrite of 2026-11-30 gives it.
SUMMARY = "Read your Mailopoly inbox and save a draft for review."
# The catalog description's statements, in the order design 15.2 gives them.
CATALOG_ORDER = (
    "A skill that teaches a Branespace Agent to read your own Mailopoly inbox",
    "It never sends, deletes, hides, archives or moves mail, never manages mailboxes or agents",
    S.D3_STATEMENTS[3],
    "You sign in from your own terminal, without the send permission, through a public client",
    "A tool is callable only after you activate it in your terminal as a read or a draft tool;",
    "the scripts refuse tools whose words, as fixed lists read them, say they send, delete, hide,",
    "a read tool that secretly writes is caught only by its wording and schema.",
    "The token file is plain text in ~/.config/branespace-mailopoly.",
    "Branespace Core does not store it; any program running as you, and your backups, can read it.",
    "The scripts contact only fastapi.prod.aws.mailopoly.com and never retry.",
    S.D3_STATEMENTS[4],
    "That includes other people's mail, and it can reach any web search, image generation,",
    "so a separate Mailopoly Profile without them is recommended.",
    *S.D3_STATEMENTS[:3],
    S.PLATFORM_PHRASES[0],
    S.D3_STATEMENTS[5],
)
IMPORTS = {
    "mailopoly_read.py": "collections contextlib json os re sys time pwd hashlib importlib.util ssl",
    "mailopoly_review.py": "importlib.util json os sys",
    "mailopoly_draft.py": "contextlib importlib.util os signal sys",
    "mailopoly_model.py": "base64 email.utils hashlib hmac json math re unicodedata datetime",
    "mailopoly_admit.py": "collections hashlib json re unicodedata",
    "mailopoly_schema.py": "json re fractions",
    "mailopoly_store.py": "contextlib fcntl hashlib json math os re stat sys time",
    "mailopoly_wire.py": "collections contextlib http.client ipaddress re socket ssl urllib.parse",
    "mailopoly_signin.py": "base64 contextlib hashlib hmac json secrets socket urllib.parse",
}
PURE = ("mailopoly_model.py", "mailopoly_admit.py", "mailopoly_schema.py")
IO_MODULES = {"os", "socket", "ssl", "http", "io", "fcntl", "time", "urllib", "subprocess", "sys"}
IO_MODULES |= {"signal", "pwd", "importlib", "secrets", "shutil", "tempfile", "pathlib", "select"}
# Modules that never load OpenSSL: the only ones an entry script imports before its self-check.
NO_OPENSSL = {"collections", "contextlib", "json", "os", "re", "sys", "time", "pwd", "importlib"}
NO_OPENSSL |= {"importlib.util", "signal"}
FILE_CALLS = {"open", "write", "replace", "rename", "unlink", "remove", "mkdir", "makedirs"}
FILE_CALLS |= {"rmdir", "chmod", "fchmod", "link", "symlink", "truncate", "fdopen", "listdir"}
FILE_CALLS |= {"scandir", "lstat", "stat", "fstat", "read", "close", "fsync", "urandom"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint"}
FORBIDDEN_CALLS |= {"getattr", "setattr", "vars"} - {"getattr"}
FORBIDDEN_NAMES = {"subprocess", "pickle", "webbrowser", "jsonschema", "marshal", "shelve"}
FORBIDDEN_NAMES |= {"ctypes", "system", "popen", "startfile", "sleep", "getenv", "putenv"}
FORBIDDEN_NAMES |= {"environb", "fork", "kill", "execv", "execve", "spawnv", "unsetenv"}
FORBIDDEN_WORDS = ("subprocess", "pickle", "webbrowser", "urllib.request", "sys.path", "os.system")
FORBIDDEN_WORDS += ("os.popen", "startfile", "set_data", "__import__", "importlib.import_module")
ORIGIN = "https://fastapi.prod.aws.mailopoly.com"
_KNOWN = "/.well-known/oauth-"
_WIRE_PATHS = {"/mcp-server/", "/mcp/oauth/token", "/mcp/oauth/register"}
_WIRE_PATHS |= {_KNOWN + "protected-resource/mcp-server", _KNOWN + "authorization-server"}
_DRAFTS = ("https://json-schema.org/draft/2020-12/schema",)
_DRAFTS += (
    "https://json-schema.org/draft/2019-09/schema",
    "http://json-schema.org/draft-07/schema#",
)
URLS = {"mailopoly_wire.py": {ORIGIN + path for path in ("", "/mcp-server/", "/mcp-server")}}
URLS["mailopoly_wire.py"] |= {ORIGIN + "/mcp/oauth/" + end for end in ("authorize", "token")}
URLS["mailopoly_wire.py"] |= {ORIGIN + "/mcp/oauth/register", "http://127.0.0.1:41735/callback"}
URLS["mailopoly_schema.py"] = set(_DRAFTS)
PATHS = {"mailopoly_wire.py": _WIRE_PATHS, "mailopoly_signin.py": {"/callback"}}
HOSTS = {"mailopoly_wire.py": {ORIGIN[len("https://") :]}, "mailopoly_signin.py": {"127.0.0.1"}}
NETWORKS = {"192.88.99.0/24", "100.64.0.0/10", "64:ff9b::/96", "64:ff9b:1::/48", "2000::/3"}
_URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s'\"`)]*")
_HOST = re.compile(
    r"[a-z0-9-]+(\.[a-z0-9-]+)*\.(com|org|net|io|ai|app|dev)|[0-9]{1,3}(\.[0-9]{1,3}){3}"
)
_STOPS = "\u061b\u061f\u06d4\u0589\u0964\u0965\u1362\u1803\u203d\u2e2e\u3002"
_UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_UTC = "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
_ISO = "([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})Z"
# Every pattern the scripts compile, by name: (pattern, flags, the methods called on it) (9.5).
FULL = {"fullmatch"}
PATTERNS = {
    "mailopoly_read.py": {
        "_OPTION": ("--([a-z][a-z-]{0,15})=(.*)", ("re.DOTALL",), FULL),
        "_SPLIT": ("--([a-z][a-z-]{0,15})", (), FULL),
        "_VARIABLE": ("[A-Za-z0-9_]{1,64}", (), FULL),
        "_TURN": (_UUID, (), FULL),
        "_SKILL": ("skill-[0-9a-f]{32}", (), FULL),
    },
    "mailopoly_admit.py": {
        "_SEPARATE": ("[^A-Za-z0-9]+", (), {"split"}),
        "_CAMEL": ("[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+", (), {"findall"}),
        "_CLAUSE": ("[.;:!?\r\n" + _STOPS + "]+", (), {"split"}),
        "_BREAKS": ("[,()\\[\\]{}\u060c\u2013\u2014\u2015\u3001]+", (), {"split"}),
        "_NAME": ("[A-Za-z0-9_.-]{1,128}", (), FULL),
    },
    "mailopoly_model.py": {
        "_SHAPES": ("pattern of SHAPES.items()", (), FULL | {"in"}),
        "_WORD": (r"[^\w]+", (), {"split"}),
        "_RUN": (r"(\s+)", (), {"split"}),
        "_JSON_ESCAPE": (rb'\\(u[0-9A-Fa-f]{4}|["\\/bfnrt])', (), {"sub"}),
        "_PERCENT": (rb"%([0-9A-Fa-f]{2})", (), {"sub"}),
        "_ENTITY": (rb"&#(?:[xX]([0-9A-Fa-f]{1,6})|([0-9]{1,7}));", (), {"sub"}),
        "_SECONDS": ("[0-9]{1,10}", (), FULL),
        "_ISO_UTC": (_ISO, (), FULL),
    },
    "mailopoly_schema.py": {
        "_REF": ("#/([$]defs|definitions)/([A-Za-z0-9_.-]{1,128})", (), FULL),
        "_KEYWORD": ("[A-Za-z$_]{1,32}", (), FULL),
        "_PART": ("[A-Za-z0-9_.-]{1,64}", (), FULL),
    },
    "mailopoly_store.py": {
        "_HEX": ("[0-9a-f]{64}", (), FULL),
        "_GENERATION": ("[0-9a-f]{16}", (), FULL),
        "_UTC": (_UTC, (), FULL),
        "_TOOL": ("[A-Za-z0-9_.-]{1,128}", (), FULL),
        "_CODE": ("[a-z_]{1,32}", (), FULL),
        "_NAME": ("([0-9a-f]{16})[.]json", (), FULL),
        "_TEMPORARY": ("[.][0-9a-f]{16}[.]tmp", (), FULL),
        "_NOTE": ("([0-9]{8}T[0-9]{6}Z)-([0-9a-f]{16})[.]json", (), FULL),
    },
    "mailopoly_wire.py": {
        "_LENGTH": ("[0-9]{1,16}", (), FULL),
        "_DATE": ("[0-9]{4}-[0-9]{2}-[0-9]{2}", (), FULL),
    },
}
DIRECT_RE = {"mailopoly_store.py": [("fullmatch", b"[0-9a-f]{64}\n")]}
RE_ATTRIBUTES = {"mailopoly_read.py": {"compile", "DOTALL"}}
RE_ATTRIBUTES["mailopoly_store.py"] = {"compile", "fullmatch"}
SCRUB = ("scrub", "secret_shape", "_jwt", "_label", "_labelled", "_private_key", "_tail", "_found")
SCRUB += ("_wrapped_link",)


def _contents() -> dict[str, bytes]:
    return {path: (ROOT / path).read_bytes() for path in S.load_manifest()["runtime_artifacts"]}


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


def _strings(node: ast.AST) -> list[str]:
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


def _imported(nodes) -> set[str]:
    names = set()
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Import):
                names.update(alias.name for alias in inner.names)
            elif isinstance(inner, ast.ImportFrom):
                names.add(inner.module)
    return names


def _on(node: ast.AST, owner: str):
    """The attribute name of owner.attribute, such as os.open -> open, else None."""
    good = isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
    return node.attr if good and node.value.id == owner else None


def _calls_on(tree: ast.AST, owner: str) -> set[str]:
    return {_on(n.func, owner) for n in ast.walk(tree) if isinstance(n, ast.Call)} - {None}


def _is_re(node: ast.AST, function: str) -> bool:
    return isinstance(node, ast.Call) and _on(node.func, "re") == function


def _text(node: ast.AST, constants: dict) -> str:
    """A pattern's text: a constant, a module string constant, or their concatenation."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _text(node.left, constants) + _text(node.right, constants)
    return constants[node.id] if isinstance(node, ast.Name) else node.value


def _compiled(tree: ast.AST) -> dict[str, tuple]:
    """{name: (pattern, flags)} of every re.compile result assigned to a plain name, the option
    shapes' dict comprehension included."""
    found, constants = {}, {}
    for node in tree.body:
        name = getattr(node, "targets", [None])[0]
        value = getattr(getattr(node, "value", None), "value", None)
        if isinstance(name, ast.Name) and isinstance(value, str):
            constants[name.id] = value
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        names = [
            t.id if isinstance(t, ast.Name) else None for t in getattr(target, "elts", [target])
        ]
        values = (
            getattr(node.value, "elts", None) if isinstance(target, ast.Tuple) else [node.value]
        )
        for name, item in zip(names, values, strict=True) if values else ():
            if isinstance(item, ast.DictComp) and _is_re(item.value, "compile"):
                shown = (
                    ast.unparse(item.value.args[0]) + " of " + ast.unparse(item.generators[0].iter)
                )
                found[name] = (shown, ())
            elif _is_re(item, "compile"):
                flags = tuple(ast.unparse(argument) for argument in item.args[1:])
                found[name] = (_text(item.args[0], constants), flags)
    return found


def _uses(tree: ast.AST, names) -> dict[str, set[str]]:
    """The methods called on each compiled pattern; any other use of one counts as "<other>"."""
    parents = {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    found = {name: set() for name in names}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Name) and node.id in found and isinstance(node.ctx, ast.Load)):
            continue
        holder = parents[id(node)]
        if isinstance(holder, ast.Compare) and node in holder.comparators:
            found[node.id].add("in" if isinstance(holder.ops[0], ast.In) else "<other>")
            continue
        if isinstance(holder, ast.Subscript) and holder.value is node:
            holder = parents[id(holder)]
        call = parents.get(id(holder))
        method = isinstance(holder, ast.Attribute) and isinstance(call, ast.Call)
        found[node.id].add(holder.attr if method and call.func is holder else "<other>")
    return found


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = S.load_manifest()

    def test_core_accepts_the_manifest_at_source_and_activation(self) -> None:
        for manifest in (
            PluginManifest.from_source_mapping(self.manifest),
            PluginManifest.from_mapping(self.manifest),
        ):
            self.assertEqual(manifest.id, S.PLUGIN_ID)
            self.assertEqual([skill.name for skill in manifest.skills], [S.SKILL_NAME])

    def test_identity_and_skill_only_shape(self) -> None:
        identity = {key: self.manifest[key] for key in ("id", "name", "version", "type")}
        self.assertEqual(
            identity,
            {"id": S.PLUGIN_ID, "name": S.DISPLAY_NAME, "version": "0.2.0", "type": "skill"},
        )
        self.assertTrue(is_skill_only_manifest(self.manifest))
        self.assertEqual((self.manifest["entrypoints"], self.manifest["settings_schema"]), ({}, {}))
        self.assertEqual(self.manifest["capabilities"], {"provides": [], "requires": []})
        for field in ("brane_types", "relation_types", "event_types", "projections", "streams"):
            self.assertEqual(self.manifest[field], [], field)
        self.assertEqual(self.manifest["migrations"], [])
        self.assertIn('version = "0.2.0"', (ROOT / "pyproject.toml").read_text(encoding="ascii"))

    def test_skill_declaration_and_runtime_artifacts(self) -> None:
        artifacts = self.manifest["runtime_artifacts"]
        declarations = parse_skill_declarations(
            self.manifest["skills"], runtime_artifacts=tuple(artifacts)
        )
        self.assertEqual(
            [(d.name, d.path) for d in declarations], [(S.SKILL_NAME, "skills/mailopoly/SKILL.md")]
        )
        self.assertEqual(artifacts, S.skill_files())
        self.assertEqual(artifacts, sorted("skills/mailopoly/" + name for name in S.SKILL_FILES))
        self.assertEqual(len(artifacts), 13)
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_is_the_designed_text(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertEqual(description, DESCRIPTION)

    def test_manifest_and_catalog_are_json_without_duplicate_keys(self) -> None:
        def reject_duplicates(pairs):
            keys = [key for key, _ in pairs]
            self.assertEqual(len(keys), len(set(keys)))
            return dict(pairs)

        for path in (S.PLUGIN_JSON, S.CATALOG_JSON):
            json.loads(read_text(path), object_pairs_hook=reject_duplicates)


class CatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = json.loads(read_text(S.CATALOG_JSON))
        self.description = self.raw["description"]

    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        metadata = read_plugin_catalog_metadata(S.PLUGIN_JSON, S.PLUGIN_ID)
        self.assertEqual(
            metadata, {"summary": self.raw["summary"], "description": self.description}
        )
        self.assertEqual(
            sorted(self.raw), ["description", "plugin_id", "schema_version", "summary"]
        )
        self.assertEqual((self.raw["schema_version"], self.raw["plugin_id"]), (1, S.PLUGIN_ID))
        self.assertLessEqual(len(S.CATALOG_JSON.read_bytes()), 8192)
        self.assertLessEqual(len(self.raw["summary"].encode()), 512)
        self.assertLessEqual(len(self.description.encode()), 4096)
        self.assertEqual(self.raw["summary"], SUMMARY)

    def test_the_sidecar_states_scope_custody_egress_terms_and_platform_in_order(self) -> None:
        places = []
        for phrase in CATALOG_ORDER:
            self.assertEqual(self.description.count(phrase), 1, phrase)
            places.append(self.description.index(phrase))
        self.assertEqual(places, sorted(places), "the statements keep the order of design 15.2")
        for statement in S.D3_STATEMENTS:
            self.assertIn(statement, self.description)
        for phrase in S.PLATFORM_PHRASES:
            self.assertIn(phrase.replace("`", ""), self.description)
        self.assertTrue(self.description.endswith(S.D3_STATEMENTS[-1]))
        self.assertNotIn("keyring", self.description)

    def test_release_status_is_one_sentence_in_one_place(self) -> None:
        # Since the owner's catalog rewrite of 2026-11-30 the README's install sentence is the
        # one place that names the Registry; the catalog names it nowhere.
        readme = normalized(read_text(S.README_MD))
        self.assertEqual(readme.count(S.RELEASE_STATUS), 1)
        self.assertEqual(readme.count("Registry"), S.RELEASE_STATUS.count("Registry"))
        for text in (self.description, readme):
            self.assertNotIn("Release status", text)
        self.assertNotIn("Registry", self.description)
        self.assertNotIn("Registry", self.raw["summary"], "the summary names no Registry")
        for path in (S.SKILL_MD, S.COMMANDS_MD, S.SAFETY_MD, S.SETUP_MD, S.AGENTS_MD):
            self.assertNotIn(S.RELEASE_STATUS, normalized(read_text(path)), path.name)
        for path in (S.SKILL_MD, S.COMMANDS_MD, S.SAFETY_MD, S.SETUP_MD):
            self.assertNotIn("Registry", read_text(path), path.name)
        for statement in S.D3_STATEMENTS:
            self.assertIn(statement, readme)


class SkillPackageTests(unittest.TestCase):
    def test_frontmatter_matches_the_manifest_byte_for_byte(self) -> None:
        declaration = S.load_manifest()["skills"][0]
        header = "---\nname: " + json.dumps(declaration["name"]) + "\ndescription: "
        header += json.dumps(declaration["description"]) + "\n---\n\n# "
        self.assertTrue(S.SKILL_MD.read_bytes().startswith(header.encode("ascii")))
        lines = read_text(S.SKILL_MD).split("\n")
        self.assertEqual(lines.index("---", 1), 3)
        values = {}
        for line in lines[1:3]:
            key, separator, value = line.partition(": ")
            self.assertEqual(separator, ": ", line)
            values[key] = json.loads(value)
        self.assertEqual(
            values, {"name": declaration["name"], "description": declaration["description"]}
        )

    @NEEDS_YAML
    def test_core_frontmatter_parser_reads_name_and_description(self) -> None:
        declaration = S.load_manifest()["skills"][0]
        self.assertEqual(
            skill_metadata(S.SKILL_MD.read_bytes()),
            (declaration["name"], declaration["description"]),
        )

    @NEEDS_YAML
    def test_core_validates_the_packaged_skill(self) -> None:
        validate_skill_artifacts(PluginManifest.from_mapping(S.load_manifest()), _contents())

    @NEEDS_YAML
    def test_web_shell_import_folder_wraps_the_same_skill_and_scripts(self) -> None:
        files = {
            f"{S.SKILL_NAME}/{path.name}": path.read_bytes()
            for path in sorted(SKILL_DIR.iterdir())
            if path.name not in S.IGNORED_NAMES
        }
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.mtest")
        ours = S.load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())

    def test_every_resource_fits_the_read_budget(self) -> None:
        contents = _contents()
        for path, data in contents.items():
            self.assertLess(len(data), 64 * 1024, path)
        documents = sum(len(data) for path, data in contents.items() if path.endswith(".md"))
        self.assertLessEqual(documents, 128 * 1024)
        self.assertEqual(sum(path.endswith(".md") for path in contents), 4)

    def test_relative_links_resolve_to_declared_files(self) -> None:
        declared = set(S.load_manifest()["runtime_artifacts"])
        for path in declared:
            if path.endswith(".md"):
                for target in _LINK.findall(read_text(ROOT / path)):
                    if "://" not in target and not target.startswith("#"):
                        resolved = (PurePosixPath(path).parent / target).as_posix()
                        self.assertIn(resolved, declared, f"{path} links to {target}")
        for document in (S.README_MD, S.AGENTS_MD):
            for target in _LINK.findall(read_text(document)):
                if "://" not in target and not target.startswith("#"):
                    self.assertTrue((ROOT / target).is_file(), f"{document.name} links to {target}")
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", read_text(S.SKILL_MD))


class ScriptPinTests(unittest.TestCase):
    def test_readme_pins_every_shipped_script(self) -> None:
        lines = read_text(S.README_MD).splitlines()
        self.assertEqual(sorted(S.DIGEST_LABELS.values()), sorted(SCRIPT_FILES))
        self.assertEqual(len(S.DIGEST_LABELS), 9)
        for label, name in S.DIGEST_LABELS.items():
            (line,) = [line for line in lines if line.startswith(label + " SHA-256: ")]
            digest = hashlib.sha256((SKILL_DIR / name).read_bytes()).hexdigest()
            self.assertEqual(line, label + " SHA-256: " + digest, name)
        self.assertEqual(sum(" SHA-256: " in line for line in lines), 9)

    def test_every_script_carries_the_plugin_version(self) -> None:
        version = S.load_manifest()["version"]
        for name in SCRIPT_FILES:
            found = []
            for node in _tree(name).body:
                if isinstance(node, ast.Assign):
                    targets = node.targets[0]
                    names = [
                        t.id for t in getattr(targets, "elts", [targets]) if isinstance(t, ast.Name)
                    ]
                    values = getattr(node.value, "elts", [node.value])
                    pairs = zip(names, values, strict=True) if len(names) == len(values) else ()
                    found += [ast.literal_eval(v) for n, v in pairs if n == "VERSION"]
            self.assertEqual(found, [version], name)
        wire = load("read").WIRE
        self.assertEqual(wire.USER_AGENT, "branespace-skill-mailopoly/" + version)
        self.assertEqual(
            wire.CLIENT_INFO, {"name": "branespace-skill-mailopoly", "version": version}
        )


class HygieneTests(unittest.TestCase):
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
        self.assertRegex('{"refresh_' + 'token":"0123456789abcdefXYZ"}', _SECRET_SHAPES)
        for text in ('"client_secret":"%s"', '"refresh_token": "fake-refresh-1"'):
            self.assertNotRegex(text, _SECRET_SHAPES)

    def test_directory_width_shape_and_file_length(self) -> None:
        for directory, entries in _walk(ROOT):
            name = directory.relative_to(ROOT).as_posix()
            self.assertLessEqual(len(entries), 15, name)
            self.assertFalse(any(entry.is_symlink() for entry in entries), name)
            if directory != ROOT:
                kinds = {entry.is_dir() for entry in entries}
                self.assertLessEqual(len(kinds), 1, f"{name} mixes files and folders")
        for path in _files():
            self.assertLessEqual(
                read_text(path).count("\n"), 1000, path.relative_to(ROOT).as_posix()
            )
        for path, budget in DOCUMENT_BUDGETS.items():
            self.assertLessEqual(read_text(path).count("\n"), budget, path.name)

    def test_only_the_expected_files_exist_and_none_is_executable(self) -> None:
        self.assertEqual({entry.name for entry in ROOT.iterdir()} - S.IGNORED_NAMES, _TOP)
        self.assertEqual({entry.name for entry in (ROOT / "skills").iterdir()}, {"mailopoly"})
        self.assertEqual({entry.name for entry in SKILL_DIR.iterdir()}, set(S.SKILL_FILES))
        self.assertEqual(len(S.SKILL_FILES), 13)
        tests = ROOT / "tests"
        self.assertEqual(
            {entry.name for entry in tests.iterdir()} - S.IGNORED_NAMES, set(TEST_FOLDERS)
        )
        for folder, planned in TEST_FOLDERS.items():
            found = {entry.name for entry in (tests / folder).iterdir()} - S.IGNORED_NAMES
            self.assertIn("__init__.py", found, folder)
            if folder in EXACT_FOLDERS:
                self.assertEqual(found, planned, folder)
            else:
                self.assertLessEqual(found, planned, folder)
        for path in _files():
            mode = path.stat().st_mode
            self.assertFalse(mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH), path.name)

    def test_the_script_tests_and_the_harness_are_python_3_9(self) -> None:
        paths = sorted((ROOT / "tests" / "mailopoly_harness").glob("*.py"))
        scripts = sorted((ROOT / "tests").glob("*/test_script_*.py"))
        for path in paths + scripts:
            ast.parse(path.read_text(encoding="ascii"), str(path), feature_version=(3, 9))
        for path in scripts:
            text = path.read_text(encoding="ascii")
            self.assertNotRegex(text, r"(?m)^\s*with \($", path.name)
            self.assertNotIn("from branespace", text, path.name)
            self.assertNotIn("import branespace", text, path.name)

    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            name = path.relative_to(ROOT).as_posix()
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, name)
            self.assertNotRegex(normalized(read_text(path)), _SINGLE_PLATFORM, name)
        for text in ("on this M" + "ac", "in Terminal on your M" + "ac.", "M" + "ac users"):
            self.assertRegex(text, _DEVICE_WORDING)
        for text in ("on macOS", "this computer", "Core's computer resource runs on macOS"):
            self.assertNotRegex(text, _DEVICE_WORDING)
        self.assertRegex("Core's computer resource is " + _OS + "-only today.", _SINGLE_PLATFORM)
        self.assertNotRegex("the default shell on " + _OS + ", or bash", _SINGLE_PLATFORM)

    def test_platform_status_is_stated_plainly(self) -> None:
        for path in (S.README_MD, S.SKILL_MD, S.SAFETY_MD, S.SETUP_MD, S.CATALOG_JSON, S.AGENTS_MD):
            text = normalized(read_text(path)).replace("`", "")
            for phrase in S.PLATFORM_PHRASES:
                self.assertIn(phrase.replace("`", ""), text, path.name)
            for phrase in S.STALE_PLATFORM_PHRASES:
                self.assertNotIn(phrase, text, path.name)


class ScriptSyntaxTests(unittest.TestCase):
    def test_every_script_parses_as_python_3_9_and_keeps_its_budget(self) -> None:
        self.assertEqual(sorted(p.name for p in SKILL_DIR.glob("*.py")), sorted(SCRIPT_FILES))
        self.assertEqual(sorted(BUDGETS), sorted(SCRIPT_FILES))
        for name in SCRIPT_FILES:
            data = (SKILL_DIR / name).read_bytes()
            source = data.decode("ascii")
            ast.parse(source, filename=name, feature_version=(3, 9))
            compile(source, name, "exec", dont_inherit=True)
            self.assertNotIn("__future__", source)
            self.assertLess(len(data), 64 * 1024, name)
            self.assertLessEqual(data.count(b"\n"), BUDGETS[name], name)
            self.assertFalse(data.startswith(b"#!"), "no shebang: the scripts are never executable")


class ImportTests(unittest.TestCase):
    def test_standard_library_imports_only_at_module_level(self) -> None:
        self.assertEqual(sorted(IMPORTS), sorted(SCRIPT_FILES))
        for name, allowed in IMPORTS.items():
            body = _tree(name)
            allowed = set(allowed.split())
            self.assertEqual(_imported(body.body), allowed, name)
            for module in allowed:
                self.assertIn(module.split(".")[0], sys.stdlib_module_names, module)
            nested = [
                node
                for function in ast.walk(body)
                if isinstance(function, (ast.FunctionDef, ast.ClassDef, ast.Lambda))
                for node in ast.walk(function)
                if isinstance(node, (ast.Import, ast.ImportFrom))
            ]
            self.assertEqual(nested, [], name)

    def test_the_pure_modules_import_no_io_module_and_read_no_clock(self) -> None:
        for name in PURE:
            tree = _tree(name)
            names = {item.split(".")[0] for item in _imported(tree.body)}
            self.assertEqual(names & IO_MODULES, set(), name)
            attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
            self.assertEqual(attributes & {"now", "utcnow", "today", "monotonic", "time"}, set())

    def test_no_import_above_the_self_check_loads_openssl(self) -> None:
        body = _tree("mailopoly_read.py").body
        guards = [
            index
            for index, node in enumerate(body)
            if isinstance(node, ast.If) and "PROGRAM is not None" in ast.unparse(node.test)
        ]
        self.assertEqual(len(guards), 1)
        guard = guards[0]
        self.assertLessEqual(_imported(body[:guard]), NO_OPENSSL)
        self.assertLessEqual({"hashlib", "ssl"}, _imported(body[guard + 1 :]))
        self.assertIn("PROGRAM = globals().get('PROGRAM')", ast.unparse(body[guard - 1]))
        self.assertIn("self_check(", ast.unparse(body[guard]))
        self.assertIn("refuse(", ast.unparse(body[guard]))
        for name in ("mailopoly_review.py", "mailopoly_draft.py"):
            body = _tree(name).body
            (index,) = [i for i, node in enumerate(body) if "READ = _read(" in ast.unparse(node)]
            self.assertLessEqual(_imported(body), NO_OPENSSL, name)
            self.assertEqual(_imported(body[index:]), set(), name)
            self.assertIn("if __name__ == '__main__' else None", ast.unparse(body[index]), name)
            (loader,) = [n for n in body if isinstance(n, ast.FunctionDef) and n.name == "_read"]
            text = ast.unparse(loader)
            self.assertLess(text.index("module.PROGRAM = program"), text.index("exec_module"))

    def test_modules_load_by_explicit_path_never_the_import_path(self) -> None:
        for name in ("mailopoly_read.py", "mailopoly_review.py", "mailopoly_draft.py"):
            self.assertIn("spec_from_file_location", (SKILL_DIR / name).read_text())
        for name in SCRIPT_FILES:
            self.assertNotIn("mailopoly_", " ".join(_imported(_tree(name).body)), name)


class BoundaryTests(unittest.TestCase):
    def test_no_dangerous_calls_names_or_words(self) -> None:
        for name in SCRIPT_FILES:
            tree = _tree(name)
            called = {
                n.func.id
                for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            }
            self.assertEqual(called & FORBIDDEN_CALLS, set(), name)
            used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
            used |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
            self.assertEqual(used & FORBIDDEN_NAMES, set(), name)
            spawned = {a for a in _calls_on(tree, "os") if a.startswith(("exec", "spawn"))}
            self.assertEqual(spawned, set(), name)
            source = (SKILL_DIR / name).read_text()
            for word in FORBIDDEN_WORDS:
                self.assertNotRegex(
                    source, rf"(?<![A-Za-z_]){re.escape(word)}(?![A-Za-z_])", (name, word)
                )

    def test_only_the_store_touches_files_and_locks(self) -> None:
        for name in SCRIPT_FILES:
            tree = _tree(name)
            calls = _calls_on(tree, "os") & FILE_CALLS
            if name == "mailopoly_store.py":
                self.assertLessEqual({"open", "write", "replace", "unlink", "mkdir"}, calls)
                self.assertIn("fcntl", _imported(tree.body))
                self.assertLessEqual({"flock", "fcntl"}, _calls_on(tree, "fcntl"))
                continue
            self.assertEqual(calls, set(), name)
            self.assertNotIn("fcntl", {item.split(".")[0] for item in _imported(tree.body)}, name)
            self.assertNotIn("fcntl", (SKILL_DIR / name).read_text(), name)

    def test_only_wire_resolves_or_connects_and_only_signin_binds(self) -> None:
        for name in SCRIPT_FILES:
            source = (SKILL_DIR / name).read_text()
            for word in ("getaddrinfo", "create_connection"):
                self.assertEqual(word in source, name == "mailopoly_wire.py", (name, word))
            self.assertEqual(".bind(" in source, name == "mailopoly_signin.py", name)
            self.assertEqual("socket.socket(" in source, name == "mailopoly_signin.py", name)
            self.assertEqual(".listen(" in source, name == "mailopoly_signin.py", name)

    def test_only_the_draft_script_passes_the_draft_category(self) -> None:
        expected_tables = {"mailopoly_read.py": [("read",)], "mailopoly_draft.py": [("draft",)]}
        expected_tables.update({"mailopoly_review.py": [None], "mailopoly_signin.py": [None]})
        expected_calls = {"mailopoly_read.py": ["read"], "mailopoly_draft.py": ["draft"]}
        for name in SCRIPT_FILES:
            tables, calls = [], []
            for node in ast.walk(_tree(name)):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                if node.func.attr == "table":
                    given = [k.value for k in node.keywords if k.arg == "calls"]
                    tables.append(ast.literal_eval(given[0]) if given else None)
                elif node.func.attr == "call":
                    calls.append(ast.literal_eval(node.args[0]))
            self.assertEqual(tables, expected_tables.get(name, []), name)
            self.assertEqual(calls, expected_calls.get(name, []), name)
        names = frozenset(("M1", "M2", "T1"))
        self.assertEqual(load("read").READ_ROUTES, {"names": names, "calls": ("read",)})
        self.assertEqual(load("review").ROUTES, {"names": names, "calls": ()})
        self.assertEqual(load("draft").ROUTES, {"names": names, "calls": ("draft",)})

    def test_url_host_path_and_address_literals_are_the_fixed_ones(self) -> None:
        for name in SCRIPT_FILES:
            values = _strings(_tree(name))
            urls = {url for value in values for url in _URL.findall(value)}
            self.assertEqual(urls, URLS.get(name, set()), name)
            paths = {value for value in values if value.startswith("/") and len(value) > 1}
            self.assertEqual(paths, PATHS.get(name, set()), name)
            hosts = {value for value in values if _HOST.fullmatch(value)}
            self.assertEqual(hosts, HOSTS.get(name, set()), name)
            networks = set()
            for value in values:
                if "/" in value and any(c.isdigit() for c in value):
                    try:
                        ipaddress.ip_network(value)
                    except ValueError:
                        continue
                    networks.add(value)
            self.assertEqual(networks, NETWORKS if name == "mailopoly_wire.py" else set(), name)
            self.assertEqual(
                "branespace-mailopoly" in values, name == "mailopoly_store.py", (name, "config")
            )
            self.assertEqual("Application Support" in values, name == "mailopoly_store.py", name)
        store = load("read").STORE
        self.assertEqual(store.CONFIG, (".config", "branespace-mailopoly"))
        state = ("Library", "Application Support", "Branespace", "Mailopoly")
        self.assertEqual(store.STATE_FOLDERS, {"darwin": state})
        self.assertEqual(store.OTHER_STATE_FOLDER, (".local", "share", "branespace", "mailopoly"))

    def test_the_environment_is_read_only_for_home_pwd_and_variable_names(self) -> None:
        home, named = "os.environ.get('HOME')", "os.environ.get('PWD')"
        expected = {"mailopoly_read.py": sorted([home] * 2 + [named] * 2 + ["os.environ.keys()"])}
        expected.update(dict.fromkeys(("mailopoly_review.py", "mailopoly_draft.py"), [home]))
        for name in SCRIPT_FILES:
            tree = _tree(name)
            uses = [
                n
                for n in ast.walk(tree)
                if isinstance(n, ast.Attribute) and n.attr in ("environ", "environb")
            ]
            calls = sorted(
                ast.unparse(node)
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and any(node.func.value is use for use in uses)
            )
            self.assertEqual(calls, expected.get(name, []), name)
            self.assertEqual(len(uses), len(calls), name)
        read = load("read")
        refused = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
        refused += ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR")
        self.assertEqual((read.REFUSED_NAMES, read.REFUSED_PREFIXES), (refused, ("LD_", "DYLD_")))


class PatternTests(unittest.TestCase):
    """No pattern is compiled from Mailopoly's data; each fixed pattern has its one use (9.5)."""

    def test_every_pattern_is_a_fixed_one_with_its_allowed_use(self) -> None:
        for name in SCRIPT_FILES:
            tree = _tree(name)
            compiled = _compiled(tree)
            uses = _uses(tree, compiled)
            found = {key: (*compiled[key], uses[key]) for key in compiled}
            self.assertEqual(found, PATTERNS.get(name, {}), name)
            compiles = [node for node in ast.walk(tree) if _is_re(node, "compile")]
            self.assertEqual(len(compiles), len(compiled), name)
            calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
            direct = [n for n in calls if _on(n.func, "re") not in (None, "compile")]
            direct = [(node.func.attr, node.args[0].value) for node in direct]
            self.assertEqual(direct, DIRECT_RE.get(name, []), name)
            attributes = {_on(node, "re") for node in ast.walk(tree)} - {None}
            default = {"compile"} if "re" in _imported(tree.body) else set()
            self.assertEqual(attributes, RE_ATTRIBUTES.get(name, default), name)
        shapes = {"tool": "[A-Za-z0-9_.-]{1,128}", "category": "read|draft"}
        shapes.update({"receipt": "[0-9a-f]{16}", "repeat-of": "[0-9a-f]{16}"})
        shapes.update({"expect": "d-[0-9a-f]{32}", "confirm": "[A-Z2-7]{10}"})
        self.assertEqual(load("read").MODEL.SHAPES, shapes)

    def test_the_scrub_calls_no_pattern_function_but_its_one_run_split(self) -> None:
        tree = _tree("mailopoly_model.py")
        patterns = set(_compiled(tree)) | {"re"}
        functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertLessEqual(set(SCRUB), set(functions))
        found = []
        for function in SCRUB:
            for node in ast.walk(functions[function]):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    owner = node.func.value
                    owner = owner.value if isinstance(owner, ast.Subscript) else owner
                    if isinstance(owner, ast.Name) and owner.id in patterns:
                        found.append((function, owner.id, node.func.attr))
        self.assertEqual(found, [("scrub", "_RUN", "split")])
        model = load("read").MODEL
        self.assertEqual((model.MAX_RUN, model.PEM_LIMIT, model.CHECK_RUNS), (2048, 16384, 4096))


if __name__ == "__main__":
    unittest.main()
