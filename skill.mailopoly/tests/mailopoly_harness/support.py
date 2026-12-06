"""Shared facts, script loaders, document parsers and the test runner of the mailopoly skill.

The runner runs one command in-process with injected hooks and checks the output contract on
every run: empty stderr, two lines (three for a draft's claim), printable ASCII under 64 KiB, no
fragment of any fake secret, the script line's digests, one fixed message per error and only its
documented extras; and the disk-state check: only the documented paths under the temporary home
may change, and nothing in a turn's work or outputs folder. This module imports nothing from
Branespace Core, so the script tests also run under the system Python 3.9.
"""

from __future__ import annotations

import contextlib
import fnmatch
import functools
import hashlib
import io
import json
import os
import re
import shutil
import socket
import stat
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

# The documents' pinned facts live in fakes_data.py; they are re-exported here.
from mailopoly_harness.fakes_data import (
    D3_STATEMENTS as D3_STATEMENTS,
    DIGEST_LABELS as DIGEST_LABELS,
    ENDPOINTS,
    ERROR_EXTRAS,
    ERROR_KEYS,
    EXECUTABLE as EXECUTABLE,
    FAKE_KEY,
    OK_KEYS,
    PLATFORM_PHRASES as PLATFORM_PHRASES,
    PREFIX as PREFIX,
    RELEASE_STATUS as RELEASE_STATUS,
    RESIDUAL_RISK as RESIDUAL_RISK,
    SAMPLES,
    SCRIPT_OF as SCRIPT_OF,
    SKILL_FOLDER,
    STALE_PLATFORM_PHRASES as STALE_PLATFORM_PHRASES,
    TAILS,
    TAILS_ALLOWED as TAILS_ALLOWED,
    TURNS,
    USER_WORDS as USER_WORDS,
    WALL,
    WORK_DIR as WORK_DIR,
    client_record,
    token_record,
)
from mailopoly_harness.fakes_net import FakeClock, FakeNetwork, FakeResolver

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "mailopoly"
SKILL_MD, COMMANDS_MD = SKILL_DIR / "SKILL.md", SKILL_DIR / "commands.md"
SAFETY_MD, SETUP_MD = SKILL_DIR / "safety.md", SKILL_DIR / "setup.md"
README_MD, AGENTS_MD = ROOT / "README.md", ROOT / "AGENTS.md"
CATALOG_JSON, PLUGIN_JSON = ROOT / "catalog.json", ROOT / "plugin.json"
SCRIPTS = {name: SKILL_DIR / ("mailopoly_" + name + ".py") for name in ("read", "review", "draft")}
SCRIPT_FILES = tuple(
    "mailopoly_" + n + ".py" for n in ("admit", "draft", "model", "read", "review")
)
SCRIPT_FILES += tuple("mailopoly_" + n + ".py" for n in ("schema", "signin", "store", "wire"))
SKILL_FILES = ("SKILL.md", "commands.md", "safety.md", "setup.md") + SCRIPT_FILES
ENTRY_FILES = ("mailopoly_read.py", "mailopoly_review.py", "mailopoly_draft.py")
PLUGIN_ID, SKILL_NAME, DISPLAY_NAME = (
    "ai.branespace.skill.mailopoly",
    "mailopoly",
    "Inbox reads and drafts for Mailopoly",
)
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})
CONFIG = ".config/branespace-mailopoly"
_PLAIN = re.compile(r"[ -~]{1,64}")
_SPAN = re.compile(r"`([^`\n]+)`")


def _exec(path, name):
    """Run one script's source as a module named name, without writing any bytecode."""
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(path.read_text(encoding="ascii"), str(path), "exec"), module.__dict__)
    return module


@functools.cache
def load(name):
    """mailopoly_read, mailopoly_review or mailopoly_draft; each loads its modules by path."""
    return _exec(SCRIPTS[name], "mailopoly_" + name)


def fresh(name):
    """A new, uncached instance of one entry script, for tests that patch module state."""
    return _exec(SCRIPTS[name], "mailopoly_" + name)


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def load_manifest():
    return json.loads(read_text(PLUGIN_JSON))


def fences(text):
    """[(info string, body)] of every fenced block, matched by fence length; a fence that is
    not closed raises ValueError."""
    blocks, opening, body = [], None, []
    for line in text.split("\n"):
        stripped = line.lstrip()
        ticks = len(stripped) - len(stripped.lstrip("`"))
        if opening is None and ticks >= 3:
            opening, body = (ticks, stripped[ticks:]), []
        elif opening is not None and ticks >= opening[0] and not stripped[ticks:].strip():
            blocks.append((opening[1], "\n".join(body) + "\n"))
            opening = None
        elif opening is not None:
            body.append(line)
    if opening is not None:
        raise ValueError("a fence is never closed")
    return blocks


def fenced_blocks(text, language):
    return [body for tag, body in fences(text) if tag == language]


def json_blocks(path):
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path):
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path):
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def prose(text):
    """The text with every fenced block removed."""
    kept, opening = [], None
    for line in text.split("\n"):
        stripped = line.lstrip()
        ticks = len(stripped) - len(stripped.lstrip("`"))
        if opening is None and ticks >= 3:
            opening = ticks
        elif opening is not None and ticks >= opening and not stripped[ticks:].strip():
            opening = None
        elif opening is None:
            kept.append(line)
    return "\n".join(kept)


def spans(text):
    return _SPAN.findall(prose(text))


def section(text, heading):
    start = text.index(heading + "\n")
    level = heading.split(" ", 1)[0]
    end = text.find("\n" + level + " ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def normalized(text):
    return " ".join(text.split())


def bullet_items(text):
    """The top-level "- " items of the first Markdown list, in second person."""
    items = []
    for line in text.splitlines():
        if line.startswith("- "):
            items.append(line[2:])
        elif items and line.startswith("  ") and line.strip():
            items[-1] += " " + line.strip()
        elif items and not line.strip():
            break
    pronouns = {"they": "you", "them": "you", "their": "your"}
    return [
        re.sub(r"\b(they|them|their)\b", lambda m: pronouns[m.group(1)], normalized(item))
        for item in items
    ]


def skill_files():
    found = (ROOT / "skills").rglob("*")
    return sorted(
        p.relative_to(ROOT).as_posix() for p in found if p.is_file() and p.name not in IGNORED_NAMES
    )


def substituted(arguments):
    """Replace documented placeholders with sample values the parsers accept."""
    result = []
    for argument in arguments:
        name, separator, value = argument.partition("=")
        result.append(name + separator + SAMPLES.get(value, value) if separator else argument)
    return result


def digests():
    return {
        name: hashlib.sha256((SKILL_DIR / name).read_bytes()).hexdigest() for name in SCRIPT_FILES
    }


def secret_fragments(text):
    """Every five-character piece of a fake secret's tail that appears in the text."""
    pieces = {tail[start : start + 5] for tail in TAILS for start in range(len(tail) - 4)}
    return sorted(piece for piece in pieces if piece in text)


def write_json(path, value, mode=0o600):
    path = Path(path)
    path.write_bytes(
        value if isinstance(value, bytes) else (json.dumps(value) + "\n").encode("ascii")
    )
    os.chmod(str(path), mode)
    return path


def make_home(root, client=None, token=None, key=FAKE_KEY, folder_mode=0o700):
    """A disposable HOME with the private sign-in folder and obviously fake values."""
    home = Path(root) / "home"
    folder = home / CONFIG
    folder.mkdir(parents=True)
    for name, value in (("client.json", client), ("token.json", token)):
        if value is not False:
            write_json(
                folder / name,
                value
                if value is not None
                else (client_record() if name == "client.json" else token_record()),
            )
    if key is not None:
        write_json(folder / "local.key", (key + "\n").encode("ascii"))
    os.chmod(str(folder), folder_mode)
    return home


class Turn:
    """<root>/base/agent-session-workspaces/<turn>/{inputs/skill-<hex>/scripts, work, outputs}."""

    def __init__(self, root, turn_id=TURNS[0]):
        self.root = Path(root) / "base" / "agent-session-workspaces" / turn_id
        self.skill, self.work, self.id = (
            self.root / "inputs" / SKILL_FOLDER,
            self.root / "work",
            turn_id,
        )
        self.skill.mkdir(parents=True)
        (self.root / "outputs").mkdir()
        self.work.mkdir()
        for name in SCRIPT_FILES:
            shutil.copyfile(str(SKILL_DIR / name), str(self.skill / name))
            os.chmod(str(self.skill / name), 0o600)

    def hooks(self, script):
        return {"cwd": str(self.work), "script": str(self.skill / script)}


def tree_state(root):
    """Every path under root with its type, size, mode and modification time."""
    paths = {}
    for folder, folders, files in os.walk(str(root)):
        for name in folders + files:
            path = os.path.join(folder, name)
            info = os.lstat(path)
            paths[path] = (stat.S_IFMT(info.st_mode), info.st_size, info.st_mode, info.st_mtime_ns)
    return paths


def changed(before, after, root):
    """The relative paths added, removed or modified between two states."""
    keys = set(before) | set(after)
    return sorted(os.path.relpath(k, str(root)) for k in keys if before.get(k) != after.get(k))


def _no_network(*arguments, **keywords):
    raise AssertionError("a test tried to use the network")


def _plain(value):
    if value is None or isinstance(value, (bool, int)):
        return True
    return isinstance(value, str) and _PLAIN.fullmatch(value) is not None


class ScriptTestCase(unittest.TestCase):
    """No sockets, no sleep, a temporary HOME with a fake sign-in, the entry scripts loaded."""

    def setUp(self):
        super().setUp()
        for name in ("socket", "create_connection", "getaddrinfo"):
            patcher = mock.patch.object(socket, name, _no_network)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.read, self.review, self.draft = load("read"), load("review"), load("draft")
        self.temp = Path(tempfile.mkdtemp(prefix="mailopoly-test-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.home = make_home(self.temp)
        self.folder = self.home / CONFIG
        self.state = Path(self.read.STORE.state_path(str(self.home)))
        self.state_rel = os.path.relpath(str(self.state), str(self.home))
        self.clock = FakeClock()

    def allow(self, *kinds):
        """fnmatch patterns, relative to the home, of the paths a command may change."""
        parts, found = self.state_rel.split("/"), []
        for kind in kinds:
            if kind == "token":
                found += [CONFIG, CONFIG + "/token.json", CONFIG + "/token.lock"]
            elif kind == "marker":
                found += [CONFIG, CONFIG + "/token.pending"]
            elif kind == "client":
                found += [CONFIG, CONFIG + "/client.json"]
            elif kind == "key":
                found += [CONFIG, CONFIG + "/local.key"]
            elif kind == "state":
                found += (
                    ["."]
                    + ["/".join(parts[: i + 1]) for i in range(len(parts) - 1)]
                    + [self.state_rel + "*"]
                )
            elif kind == "notes":
                found += [self.state_rel, self.state_rel + "/notes", self.state_rel + "/notes/*"]
            elif kind == "all":
                found += ["*"]
        return tuple(found)

    def script(self, name):
        return {"read": self.read, "review": self.review, "draft": self.draft}[name]

    def run_script(self, name, argv, *steps, allowed=None, network=None, **hooks):
        """Run one command in-process and check the output contract; return (exit code,
        envelope, network, stdout text)."""
        hooks.setdefault("clock", self.clock)
        network = network or FakeNetwork(*steps, clock=hooks["clock"])
        hooks.setdefault("home", str(self.home))
        hooks.setdefault("wall", lambda: WALL)
        hooks.setdefault("resolver", FakeResolver())
        hooks.setdefault("cwd", str(self.temp))
        allowed = self.allow("token") if allowed is None else allowed
        out, err, before = io.StringIO(), io.StringIO(), tree_state(self.temp)
        no_sleep = mock.patch("time.sleep", side_effect=AssertionError("sleep"))
        with contextlib.redirect_stderr(err), no_sleep:
            code = self.script(name).run(list(argv), out=out, connection=network, **hooks)
        moved = changed(before, tree_state(self.temp), self.home)
        stray = [p for p in moved if not any(fnmatch.fnmatch(p, pattern) for pattern in allowed)]
        self.assertEqual(stray, [], "only the documented paths change")
        text = out.getvalue()
        return code, self.check_output(code, text, err.getvalue(), name), network, text

    def run_read(self, argv, *steps, **hooks):
        return self.run_script("read", argv, *steps, **hooks)

    def check_output(self, code, text, err, name="read", event=True):
        """The output contract of every run; return the parsed result envelope."""
        self.assertEqual(err, "", "nothing on stderr")
        self.assertTrue(text.endswith("\n"))
        lines = text[:-1].split("\n")
        claimed = [line for line in lines if '"event":"claimed"' in line]
        self.assertEqual(len(lines), (2 if event else 1) + len(claimed), text)
        self.assertTrue(all(32 <= ord(c) <= 126 for c in "".join(lines)), "printable ASCII")
        self.assertLess(len(text), 65536, "stdout stays under 64 KiB")
        self.assertEqual(secret_fragments(text), [], "no piece of a secret is printed")
        self.assertNotIn(FAKE_KEY, text)
        if event:
            first = {"event": "script", "name": "mailopoly_" + name + ".py", "version": "0.2.0"}
            self.assertEqual(json.loads(lines[0]), dict(first, sha256=digests()))
        envelope = json.loads(lines[-1])
        self.assertEqual(
            (envelope["schema"], envelope["exit"]), ("branespace.skill.mailopoly.result.v1", code)
        )
        if envelope["status"] == "ok":
            self.assertEqual((code, sorted(envelope)), (0, OK_KEYS))
        else:
            self.assertEqual(code, self.read.ERRORS[envelope["error"]["code"]][0])
            self.assertEqual(sorted(set(envelope) - {"data"}), ERROR_KEYS)
            self.assertFalse(envelope["untrusted"])
            self.check_error(envelope["error"], name)
        for call in envelope["calls"]:
            self.assertLessEqual(set(call), {"endpoint", "rpc", "grant", "status"}, call)
            self.assertIn(call["endpoint"], ENDPOINTS)
        return envelope

    def check_error(self, failure, name="read"):
        """One fixed message per code, only the documented extras, no URL, path or server text."""
        code = failure["code"]
        self.assertEqual(failure["message"], self.read.ERRORS[code][1], failure)
        extras = set(failure) - {"code", "message"}
        self.assertLessEqual(
            extras, ERROR_EXTRAS.get(code, set()) | ({"note"} if name == "read" else set()), failure
        )
        for key in extras:
            items = failure[key] if isinstance(failure[key], list) else [failure[key]]
            limit = 200 if key == "at" else 64
            self.assertTrue(
                all(
                    _plain(item) or (isinstance(item, str) and len(item) <= limit) for item in items
                ),
                failure,
            )
        self.assertNotIn("private-mailopoly", json.dumps(failure))

    def assertError(self, result, code, exit_code=None):
        self.assertEqual(result[1]["status"], "error", result[3])
        self.assertEqual(result[1]["error"]["code"], code, result[3])
        if exit_code is not None:
            self.assertEqual(result[0], exit_code)
        if result[1]["command"] != "check":
            self.assertNotIn("data", result[1], "an error keeps no Mailopoly data")

    def token(self, name="token.json"):
        return json.loads((self.folder / name).read_text())

    def write_file(self, name, value, mode=0o600):
        os.chmod(str(self.folder), 0o700)
        return write_json(self.folder / name, value, mode)

    def make_state(self):
        """The state folder with its subfolders, as review or activate would make it."""
        for part in (self.state, self.state / "receipts", self.state / "reviews"):
            part.mkdir(parents=True, exist_ok=True)
            os.chmod(str(part), 0o700)
        return self.state

    def activate(
        self, name, category="read", keys=("query",), basis="hint", digest=None, tools=None
    ):
        """Write one activation entry, as the user's activate would, for a tool of the catalog."""
        from mailopoly_harness.fakes_data import catalog, find

        raw = find(tools or catalog(), name)
        state = self.make_state()
        path = state / "activations.json"
        value = (
            json.loads(path.read_text())
            if path.exists()
            else {"schema": "branespace.skill.mailopoly.activations.v1", "tools": {}}
        )
        entry = {
            "category": category,
            "hash": digest or self.read.ADMIT.tool_hash(raw),
            "keys": sorted(keys),
        }
        entry.update(
            read_only_basis=basis if category == "read" else None,
            activated=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(WALL - 60)),
        )
        value["tools"][name] = entry
        write_json(path, value)
        return entry

    def records(self, folder="receipts"):
        path = self.state / folder
        found = sorted(path.glob("*.json")) if path.is_dir() else []
        return [json.loads(item.read_text()) for item in found]


class DraftTestCase(ScriptTestCase):
    """Two turn folders and save_draft activated as a draft tool."""

    def setUp(self):
        super().setUp()
        self.turns = (Turn(self.temp, TURNS[0]), Turn(self.temp, TURNS[1]))
        self.activate("save_draft", "draft", ("body", "subject", "to", "reply_to_email_id"))

    def run_review(self, argv, *steps, turn=0, wall=WALL, allowed=None, **hooks):
        hooks = dict(self.turns[turn].hooks("mailopoly_review.py"), **hooks)
        allowed = self.allow("token", "key", "state") if allowed is None else allowed
        return self.run_script("review", argv, *steps, allowed=allowed, wall=lambda: wall, **hooks)

    def run_draft(self, argv, *steps, turn=1, wall=WALL + 60, allowed=None, **hooks):
        hooks = dict(self.turns[turn].hooks("mailopoly_draft.py"), **hooks)
        allowed = self.allow("token", "state") if allowed is None else allowed
        return self.run_script("draft", argv, *steps, allowed=allowed, wall=lambda: wall, **hooks)

    def state_key(self):
        return bytes.fromhex((self.state / "state.key").read_text(encoding="ascii")[:64])
