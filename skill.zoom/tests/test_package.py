"""The manifest, catalog and skill package pass Core's real validators; repository hygiene."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import re
import stat
import unittest
from pathlib import Path, PurePosixPath

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    D4_STATEMENTS,
    DIGEST_LABELS,
    DISPLAY_NAME,
    IGNORED_NAMES,
    PLATFORM_PHRASES,
    PLUGIN_ID,
    PLUGIN_JSON,
    README_MD,
    RELEASE_STATUS,
    ROOT,
    SAFETY_MD,
    SCRIPT_FILES,
    SETUP_MD,
    SKILL_DIR,
    SKILL_FILES,
    SKILL_MD,
    SKILL_NAME,
    STALE_PLATFORM_PHRASES,
    load_manifest,
    normalized,
    read_text,
    skill_files,
)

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
NEEDS_YAML = unittest.skipUnless(
    HAVE_YAML, "Core parses skill frontmatter with PyYAML, not installed"
)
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
_TESTS = {
    "__init__.py",
    "fakes.py",
    "support.py",
    "test_command_policy.py",
    "test_document_facts.py",
}
_TESTS |= {"test_package.py", "test_script_args.py", "test_script_auth.py", "test_script_reads.py"}
_TESTS |= {"test_script_review.py", "test_script_signin.py", "test_script_source.py"}
_TESTS |= {"test_script_transcript.py", "test_script_transport.py", "test_script_writes.py"}
_PY39 = ("fakes.py", "support.py", "__init__.py")


def _contents() -> dict[str, bytes]:
    return {path: (ROOT / path).read_bytes() for path in load_manifest()["runtime_artifacts"]}


def _walk(directory: Path):
    entries = sorted(entry for entry in directory.iterdir() if entry.name not in IGNORED_NAMES)
    yield directory, entries
    for entry in entries:
        if entry.is_dir() and not entry.is_symlink():
            yield from _walk(entry)


def _files() -> list[Path]:
    return [entry for _, entries in _walk(ROOT) for entry in entries if entry.is_file()]


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()

    def test_core_accepts_the_manifest_at_source_and_activation(self) -> None:
        for manifest in (
            PluginManifest.from_source_mapping(self.manifest),
            PluginManifest.from_mapping(self.manifest),
        ):
            self.assertEqual(manifest.id, PLUGIN_ID)
            self.assertEqual([skill.name for skill in manifest.skills], [SKILL_NAME])

    def test_identity_and_skill_only_shape(self) -> None:
        identity = {key: self.manifest[key] for key in ("id", "name", "version", "type")}
        self.assertEqual(
            identity, {"id": PLUGIN_ID, "name": DISPLAY_NAME, "version": "0.2.0", "type": "skill"}
        )
        self.assertTrue(is_skill_only_manifest(self.manifest))
        self.assertEqual((self.manifest["entrypoints"], self.manifest["settings_schema"]), ({}, {}))
        self.assertEqual(self.manifest["capabilities"], {"provides": [], "requires": []})
        for field in (
            "brane_types",
            "relation_types",
            "event_types",
            "projections",
            "streams",
            "migrations",
        ):
            self.assertEqual(self.manifest[field], [], field)

    def test_skill_declaration_and_runtime_artifacts(self) -> None:
        artifacts = self.manifest["runtime_artifacts"]
        declarations = parse_skill_declarations(
            self.manifest["skills"], runtime_artifacts=tuple(artifacts)
        )
        self.assertEqual(
            [(d.name, d.path) for d in declarations], [(SKILL_NAME, "skills/zoom/SKILL.md")]
        )
        self.assertEqual(artifacts, skill_files())
        self.assertEqual(artifacts, sorted("skills/zoom/" + name for name in SKILL_FILES))
        self.assertEqual(len(artifacts), 11)
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_supports_automatic_selection(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        for phrase in (
            "Read the user's own Zoom meetings and cloud recordings",
            "create or change one scheduled meeting after an agreed review",
            "bundled Python scripts, run as approved computer commands",
            "Use when",
            "a window of up to 30 days",
            "Never deletes, ends or cancels meetings, never invites anyone, never controls recordings and"
            " never downloads video or audio.",
            "in their own terminal",
            "/usr/bin/python3 3.9 or later",
        ):
            self.assertIn(phrase, description)

    def test_manifest_and_catalog_are_json_without_duplicate_keys(self) -> None:
        def reject_duplicates(pairs):
            keys = [key for key, _ in pairs]
            self.assertEqual(len(keys), len(set(keys)))
            return dict(pairs)

        for path in (PLUGIN_JSON, CATALOG_JSON):
            json.loads(read_text(path), object_pairs_hook=reject_duplicates)


class CatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = json.loads(read_text(CATALOG_JSON))
        self.description = self.raw["description"]

    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        metadata = read_plugin_catalog_metadata(PLUGIN_JSON, PLUGIN_ID)
        self.assertEqual(
            metadata, {"summary": self.raw["summary"], "description": self.description}
        )
        self.assertEqual(
            sorted(self.raw), ["description", "plugin_id", "schema_version", "summary"]
        )
        self.assertEqual((self.raw["schema_version"], self.raw["plugin_id"]), (1, PLUGIN_ID))
        self.assertLessEqual(len(CATALOG_JSON.read_bytes()), 8192)
        self.assertLessEqual(len(self.raw["summary"].encode()), 512)
        self.assertLessEqual(len(self.description.encode()), 4096)

    def test_the_sidecar_states_scope_custody_egress_terms_and_platform(self) -> None:
        for phrase in (
            "It never deletes, ends or cancels meetings, never invites anyone, never controls recordings"
            " and never downloads video or audio.",
            "untested for private apps",
            "whose read scopes reach the whole account",
            "Writes need a second app of yours, signed in separately; Server-to-Server is never used for"
            " writes.",
            "The credential files are plain text in ~/.config/branespace-zoom. Branespace Core does not"
            " store them; any program running as you, and your backups, can read them",
            "a signed-in file is rewritten whenever Zoom returns a new refresh token",
            "six for reading and four for writing; the scripts refuse a broader token",
            "and never retry",
            "including other participants' words in transcripts, goes to the Agent's selected model"
            " provider",
            "so a separate Zoom Profile without them is recommended",
            "Zoom's API terms bind you as the developer of your own app, and a legal reading of how they"
            " apply to this skill is still pending.",
        ):
            self.assertIn(phrase, self.description)
        for statement in D4_STATEMENTS:
            self.assertIn(statement, self.description)
        for phrase in PLATFORM_PHRASES:
            self.assertIn(phrase.replace("`", ""), self.description)
        self.assertTrue(self.description.endswith(D4_STATEMENTS[-1]))
        self.assertNotIn("keyring", self.description)

    def test_release_status_is_one_sentence_in_one_place(self) -> None:
        # Since the owner's catalog rewrite of 2026-11-30 the README's install sentence is the
        # one place that names the Registry; the catalog names it nowhere.
        readme = normalized(read_text(README_MD))
        self.assertEqual(readme.count(RELEASE_STATUS), 1)
        self.assertEqual(readme.count("Registry"), RELEASE_STATUS.count("Registry"))
        for text in (self.description, readme):
            self.assertNotIn("Release status", text)
        self.assertNotIn("Registry", self.description)
        self.assertNotIn("Registry", self.raw["summary"], "the summary names no Registry")
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, AGENTS_MD):
            self.assertNotIn(RELEASE_STATUS, normalized(read_text(path)), path.name)

    def test_the_readme_carries_every_owner_statement(self) -> None:
        text = normalized(read_text(README_MD))
        for statement in D4_STATEMENTS:
            self.assertIn(statement, text)


class SkillPackageTests(unittest.TestCase):
    def test_frontmatter_matches_the_manifest_byte_for_byte(self) -> None:
        declaration = load_manifest()["skills"][0]
        lines = read_text(SKILL_MD).split("\n")
        self.assertEqual(lines[0], "---")
        end = lines.index("---", 1)
        header = {}
        for line in lines[1:end]:
            key, separator, value = line.partition(": ")
            self.assertEqual(separator, ": ", line)
            self.assertNotIn(key, header)
            header[key] = json.loads(value)
        self.assertEqual(
            header, {"name": declaration["name"], "description": declaration["description"]}
        )
        self.assertTrue(lines[end + 1] == "" and lines[end + 2].startswith("# "))

    @NEEDS_YAML
    def test_core_frontmatter_parser_reads_name_and_description(self) -> None:
        declaration = load_manifest()["skills"][0]
        self.assertEqual(
            skill_metadata(SKILL_MD.read_bytes()), (declaration["name"], declaration["description"])
        )

    @NEEDS_YAML
    def test_core_validates_the_packaged_skill(self) -> None:
        validate_skill_artifacts(PluginManifest.from_mapping(load_manifest()), _contents())

    @NEEDS_YAML
    def test_web_shell_import_folder_wraps_the_same_skill_and_scripts(self) -> None:
        files = {
            f"{SKILL_NAME}/{path.name}": path.read_bytes()
            for path in sorted(SKILL_DIR.iterdir())
            if path.name not in IGNORED_NAMES
        }
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.ztest")
        ours = load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())

    def test_every_resource_fits_the_read_budget(self) -> None:
        contents = _contents()
        for path, data in contents.items():
            self.assertLess(len(data), 64 * 1024, path)
        documents = sum(len(data) for path, data in contents.items() if path.endswith(".md"))
        self.assertLessEqual(documents, 128 * 1024)

    def test_relative_links_resolve_to_declared_files(self) -> None:
        declared = set(load_manifest()["runtime_artifacts"])
        for path in declared:
            if path.endswith(".md"):
                for target in _LINK.findall(read_text(ROOT / path)):
                    if "://" not in target and not target.startswith("#"):
                        resolved = (PurePosixPath(path).parent / target).as_posix()
                        self.assertIn(resolved, declared, f"{path} links to {target}")
        for document in (README_MD, AGENTS_MD):
            for target in _LINK.findall(read_text(document)):
                if "://" not in target and not target.startswith("#"):
                    self.assertTrue((ROOT / target).is_file(), f"{document.name} links to {target}")
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", read_text(SKILL_MD))


class ScriptPinTests(unittest.TestCase):
    def test_readme_pins_every_shipped_script(self) -> None:
        lines = read_text(README_MD).splitlines()
        self.assertEqual(sorted(DIGEST_LABELS.values()), sorted(SCRIPT_FILES))
        for label, name in DIGEST_LABELS.items():
            (line,) = [line for line in lines if line.startswith(label + " SHA-256: ")]
            digest = hashlib.sha256((SKILL_DIR / name).read_bytes()).hexdigest()
            self.assertEqual(line, label + " SHA-256: " + digest, name)

    def test_every_script_carries_the_plugin_version(self) -> None:
        version = load_manifest()["version"]
        for name in SCRIPT_FILES:
            found = []
            for node in ast.parse((SKILL_DIR / name).read_text(encoding="ascii")).body:
                if isinstance(node, ast.Assign):
                    targets = node.targets[0]
                    names = [
                        t.id for t in getattr(targets, "elts", [targets]) if isinstance(t, ast.Name)
                    ]
                    values = getattr(node.value, "elts", [node.value])
                    pairs = zip(names, values, strict=True) if len(names) == len(values) else ()
                    found += [ast.literal_eval(v) for n, v in pairs if n == "VERSION"]
            self.assertEqual(found, [version], name)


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
        for text in (
            "ey" + "J0eXAiOiJKV1QiLCJhbGciOi.eyJ1c2VyX2lkIjoiYWJj",
            '"client_' + 'secret": "a1b2c3d4e5f6a7b8c9"',
            '{"refresh_' + 'token":"0123456789abcdefXYZ"}',
        ):
            self.assertRegex(text, _SECRET_SHAPES)
        for text in (
            '"client_secret":"%s"',
            '"refresh_token": "fake-refresh-1"',
            '"client_id": "CLIENT_ID"',
        ):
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

    def test_only_the_expected_files_exist_and_none_is_executable(self) -> None:
        self.assertEqual({entry.name for entry in ROOT.iterdir()} - IGNORED_NAMES, _TOP)
        self.assertEqual({entry.name for entry in (ROOT / "skills").iterdir()}, {"zoom"})
        self.assertEqual({entry.name for entry in SKILL_DIR.iterdir()}, set(SKILL_FILES))
        self.assertEqual(
            {entry.name for entry in (ROOT / "tests").iterdir()} - IGNORED_NAMES, _TESTS
        )
        for path in _files():
            mode = path.stat().st_mode
            self.assertFalse(mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH), path.name)

    def test_the_script_tests_and_their_helpers_are_python_3_9(self) -> None:
        for path in sorted((ROOT / "tests").glob("*.py")):
            if path.name in _PY39 or path.name.startswith("test_script_"):
                ast.parse(path.read_text(encoding="ascii"), str(path), feature_version=(3, 9))
                self.assertNotRegex(path.read_text(), r"(?m)^\s*with \($", path.name)

    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            name = path.relative_to(ROOT).as_posix()
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, name)
            self.assertNotRegex(normalized(read_text(path)), _SINGLE_PLATFORM, name)
        for text in ("on this M" + "ac", "in Terminal on your M" + "ac.", "M" + "ac users"):
            self.assertRegex(text, _DEVICE_WORDING)
        for text in (
            "on macOS",
            "this computer",
            "Core's computer resource runs on macOS, Linux and Windows",
        ):
            self.assertNotRegex(text, _DEVICE_WORDING)
        self.assertRegex("Core's computer resource is " + _OS + "-only today.", _SINGLE_PLATFORM)
        self.assertNotRegex("the default shell on " + _OS + ", or bash", _SINGLE_PLATFORM)

    def test_platform_status_is_stated_plainly(self) -> None:
        for path in (README_MD, SKILL_MD, SAFETY_MD, SETUP_MD, CATALOG_JSON, AGENTS_MD):
            text = normalized(read_text(path)).replace("`", "")
            for phrase in PLATFORM_PHRASES:
                self.assertIn(phrase.replace("`", ""), text, path.name)
            for phrase in STALE_PLATFORM_PHRASES:
                self.assertNotIn(phrase, text, path.name)


if __name__ == "__main__":
    unittest.main()
