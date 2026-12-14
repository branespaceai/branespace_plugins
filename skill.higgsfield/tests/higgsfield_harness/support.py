"""Shared facts, script loaders, document parsers and the test case of the higgsfield skill.

ScriptTestCase runs one command in-process with injected hooks and checks the output contract
on every run: empty stderr, two lines (three with a claimed line), printable ASCII under 64
KiB, no fragment of a fake secret, the script line's digests, one fixed message per error and
only its documented extras; and the disk-state check: only the documented paths under the
temporary folder may change. Real sockets, processes and native libraries are blocked in setUp,
and the credential store is a FakeVault. This module imports nothing from Branespace Core, so
the script tests also run under the system Python 3.9.
"""

import contextlib
import ctypes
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
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from higgsfield_harness import fakes_net as net, fakes_store as stores

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "higgsfield"
SKILL_MD, COMMANDS_MD = SKILL_DIR / "SKILL.md", SKILL_DIR / "commands.md"
SAFETY_MD, SETUP_MD = SKILL_DIR / "safety.md", SKILL_DIR / "setup.md"
README_MD, AGENTS_MD = ROOT / "README.md", ROOT / "AGENTS.md"
CATALOG_JSON, PLUGIN_JSON = ROOT / "catalog.json", ROOT / "plugin.json"
SCRIPT_FILES = ("hf_model.py", "hf_profiles.py", "hf_rest.py", "hf_results.py", "hf_review.py")
SCRIPT_FILES += ("hf_store.py", "hf_terminal.py", "hf_wire.py", "hf_write.py", "os_vault.py")
DOC_FILES = ("SKILL.md", "commands.md", "safety.md", "setup.md")
SKILL_FILES = DOC_FILES + SCRIPT_FILES
ENTRY = {"rest": "hf_rest.py", "review": "hf_review.py", "write": "hf_write.py"}
ENTRY["terminal"] = "hf_terminal.py"
PLUGIN_ID, SKILL_NAME = "ai.branespace.skill.higgsfield", "higgsfield"
DISPLAY_NAME = "Images and videos for Higgsfield"
PREFIX, EXECUTABLE, WORK_DIR = ("/usr/bin/python3", "-I", "-S", "-B"), "/usr/bin/env", "WORK_DIR"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})
# Distinctive tails, so that even a few leaked characters of a secret are detectable.
TAILS = ("QzXvKpWmRjNy", "HbTsLqWcVnMd", "PkGzRfXyJuWe", "ZrBnQmTkVyXc")
FAKE_KEY_ID = "fake-key-id-for-tests-" + TAILS[0]
FAKE_SECRET = "fake-key-secret-for-tests-only-" + TAILS[1]
OTHER_KEY_ID = "fake-other-key-id-for-tests-" + TAILS[2]
OTHER_SECRET = "fake-other-secret-for-tests-" + TAILS[3]
WALL = 1792065600  # 2026-10-15T12:00:00Z
TODAY = "2026-10-15"
TURNS = ("11111111-2222-4333-8444-555555555555", "66666666-7777-4888-8999-aaaaaaaaaaaa")
TURNS += ("bbbbbbbb-cccc-4ddd-8eee-ffffffffffff",)
SKILL_FOLDER = "skill-" + "0123456789abcdef" * 2
REQUEST_ID = "0f6b2a8e-3c4d-4e5f-9a1b-2c3d4e5f6a7b"
OTHER_REQUEST = "1a2b3c4d-5e6f-4a1b-8c2d-3e4f5a6b7c8d"
IDEMPOTENCY = "9d2c7f0e-1b3a-4c5d-8e6f-7a8b9c0d1e2f"
PROMPT = "A red fox in the snow at dawn"
PLACEHOLDER = "A plain white ceramic cup on a wooden table in soft daylight."
OPTIONS = {"recraft": ("--aspect=1:1", "--format=jpg"), "ideogram": ("--aspect=1:1",)}
OPTIONS.update(grok=("--aspect=1:1",), kling=("--aspect=16:9", "--duration=5", "--resolution=720p"))
OPTIONS["seedance"] = ("--aspect=16:9", "--duration=5", "--resolution=720p", "--audio=off")
OPTIONS["minimax"] = ("--aspect=16:9", "--duration=5", "--watermark=off")
PARTIES = {"recraft": "Higgsfield and Recraft", "ideogram": "Higgsfield and Ideogram"}
PARTIES.update(grok="Higgsfield and xAI", seedance="Higgsfield and ByteDance")
PARTIES.update(kling="Higgsfield and Kling", minimax="Higgsfield and MiniMax")
ENDPOINTS = ("GET /requests/{id}/status", "POST /requests/{id}/cancel", "GET download")
OK_KEYS = ["calls", "command", "data", "exit", "schema", "status", "truncated", "untrusted"]
ERROR_KEYS = ["calls", "command", "error", "exit", "schema", "status", "truncated", "untrusted"]
_HTTP = {"http_status", "correlation_id"}
_FAILED_CHECK = {"receipt"}
# The only extras each code may add to code and message (design 4.6).
ERROR_EXTRAS = {"bad_arguments": {"option", "rule"}, "key_format": {"rule"}}
ERROR_EXTRAS.update(unexpected_environment={"variable"}, acknowledgement_mismatch={"option"})
ERROR_EXTRAS.update(max_below_estimate={"max_usd", "usd"}, replay_price_changed={"max_usd", "usd"})
ERROR_EXTRAS.update(max_above_ceiling={"max_usd", "ceiling"}, max_not_agreed={"max_usd"})
ERROR_EXTRAS.update(estimate_above_ceiling={"usd", "ceiling"}, not_queued={"status"})
ERROR_EXTRAS.update(not_completed={"status"}, daily_cap_reached={"kind", "used", "cap", "frees_at"})
ERROR_EXTRAS.update(duplicate={"receipts"}, generation_blocked={"receipts"})
for _code in ("estimate_refused", "request_not_found", "submit_refused", "cancel_too_late"):
    ERROR_EXTRAS[_code] = set(_HTTP)
for _code in ("key_rejected", "insufficient_credits", "model_unavailable"):
    ERROR_EXTRAS[_code] = _HTTP | _FAILED_CHECK
ERROR_EXTRAS["higgsfield_unavailable"] = _HTTP | _FAILED_CHECK
ERROR_EXTRAS["outcome_unknown"] = _HTTP | {"receipt"}
for _code in ("accepted_unverified", "receipt_not_finalized"):
    ERROR_EXTRAS[_code] = {"receipt"}
ERROR_EXTRAS["not_sent"] = {"reason", "receipt", "usd", "max_usd"} | _HTTP
for _code in ("bad_response", "network_error", "deadline_exceeded"):
    ERROR_EXTRAS[_code] = set(_FAILED_CHECK)
ERROR_EXTRAS["tls_failed"] = {"receipt", "host"}
for _code in ("store_unavailable", "store_locked", "store_failed", "outputs_unavailable"):
    ERROR_EXTRAS[_code] = {"reason"}
ERROR_EXTRAS["not_attachable"] = {"reason"}
ERROR_EXTRAS.update(download_refused={"host"}, unexpected_content={"host"})
ERROR_EXTRAS.update(download_failed={"host", "http_status"}, signin_unverified={"http_status"})
ERROR_EXTRAS["credential_reflected"] = {"credential", "receipt", "receipt_state"}
ERROR_EXTRAS["output_too_large"] = {"receipt", "receipt_state"}
ERROR_EXTRAS["internal_error"] = {"type"}

# The sentences the documents carry verbatim (design 3.3, 3.4, 7.10, 10.4).
SKILL_DESCRIPTION = (
    "Generate images and short videos through Higgsfield AI's developer API with the user's own "
    "API key, using the skill's bundled Python scripts run as approved computer commands. Use "
    "when the user asks to create an image or a video with Higgsfield or with one of its six "
    "fixed models (Recraft V4.1, Ideogram 4.0, Grok Imagine 2.0, Seedance 2.0, Kling 3.0 Turbo or "
    "MiniMax H3), to check, cancel or save such a generation, or to attach a saved image to the "
    "conversation. Every generation is priced in US dollars for its exact settings with a "
    "placeholder prompt, agreed in an earlier turn, priced again with the real prompt, sent once "
    "by the Agent with a stored idempotency key, never retried and capped per 24 hours; an "
    "unclear outcome blocks all generations until the user resolves it. Never uploads files, "
    "never uses webhooks and never attaches videos. Requires the user's own Higgsfield API key, "
    "saved by the user in the operating system's credential store from their own terminal, and "
    "/usr/bin/python3 3.9 or later."
)
CATALOG_HEAD = (
    "A skill that teaches a Branespace Agent to generate one image or one short video at a time "
    "through Higgsfield AI's developer API, with small Python scripts bundled in the skill, run "
    "as computer commands you approve one at a time. It offers six fixed models with reviewed "
    "settings: Recraft V4.1, Ideogram 4.0 and Grok Imagine 2.0 for images, and Seedance 2.0, "
    "Kling 3.0 Turbo and MiniMax H3 for videos. Every generation is first priced by Higgsfield in "
    "US dollars for its exact settings, with a fixed placeholder in place of your prompt, and you "
    "agree to that price and to the most you accept to pay by replying with its confirmation "
    "code; only then is your prompt sent to Higgsfield: the command carries the agreed amount, "
    "prices the exact request again and runs only if that price is within it, and is sent once, "
    "never retried, with a stored idempotency key, so that a request whose reply was lost can be "
    "repeated from your own terminal, which Higgsfield documents as returning the original "
    "request without a second charge while it still remembers the key (for how long is not "
    "published). Each generation counts toward caps of 10 images and 2 videos in any 24 hours "
    "that only you can change, in your own terminal. A generation whose outcome is unclear stops "
    "all further generations until you resolve it in your own terminal. Outputs are saved to a "
    "private results folder on the computer running Branespace; an image is attached to the "
    "conversation only when you ask and it fits the conversation's limits, and videos never are."
)
P1 = "This skill works with Higgsfield. It is not made or endorsed by Higgsfield."
P2 = (
    "Each user brings their own Higgsfield account and API key; Branespace ships no key, "
    "account or balance and never shares, pools or proxies a key. The key is kept in your "
    "operating system's own credential store: the login Keychain on macOS, the Secret "
    "Service on Linux and Credential Manager on Windows, never in a file this skill writes. "
    "On Linux the Secret Service encrypts it on disk only when its collection has a "
    "password; GNOME Keyring keeps a collection with a blank password unencrypted. A "
    "command that needs the key refuses when no store is reachable."
)
P3 = (
    "Prompts and settings go to Higgsfield and may also reach the model's own provider, "
    "such as ByteDance, Kling, MiniMax, Recraft, Ideogram or xAI, and Higgsfield's other AI "
    "model and compute providers."
)
P4 = (
    "Higgsfield may use prompts and outputs to train its models unless you have an "
    "Enterprise agreement with Higgsfield."
)
P5 = (
    "Higgsfield's terms forbid using its outputs to train, fine-tune or distill any AI "
    "model, or to otherwise transfer knowledge to one; an image you attach goes to your "
    "Agent's model provider, so choose one whose terms and settings exclude training on "
    "your inputs, or do not attach it."
)
P6 = (
    "Outputs stay on Higgsfield for at least seven days. Keep auto top-up off in the "
    "Higgsfield console: your prepaid balance is the only hard spending ceiling."
)
P7 = (
    "Core's local computer resource runs on macOS. Its Linux and Windows computer resources "
    "start only on their supported environments: the Linux one, which has "
    "not yet run this skill's Agent commands, where Branespace runs on a Python build it has "
    "verified, and the Windows one on Windows 10 or later or Windows Server 2016 or later, on "
    "x86-64 or ARM64 and not on a domain controller, tested only on Windows Server 2025. There "
    "a conversation may run only Windows PowerShell commands, each approved on its own, not "
    "the /usr/bin/env commands this skill uses. So "
    "this skill's Agent commands are supported only on macOS today; on Linux and Windows "
    "only its terminal steps are. Its tests pass on macOS and Linux, and it has not yet run "
    "on a real Windows computer."
)
# Since the owner's catalog rewrite of 2026-11-30 the catalog carries no release status;
# the README's install sentence is the one place that names the Registry.
P8 = (
    "Install a signed release through the [Branespace Registry]"
    "(https://registry.branespace.ai/plugins), or use a local source folder for development."
)
P9 = "Not yet run against a live Higgsfield account."
MONEY = (
    "Write money amounts as a number followed by USD, such as 0.50 USD. Branespace reads a "
    "dollar sign followed by letters, or by digits joined to letters or a dash, such as $5k "
    "or $10-20, as the name of a skill and refuses the whole message."
)
BALANCE = (
    "Keep auto top-up off in the Higgsfield API console. Your prepaid balance is then the "
    "hard ceiling on what any generation can cost. A dedicated Higgsfield organization with "
    "a small balance is the practical budget for this skill."
)
SUMMARY = "Generate images and short videos with Higgsfield after reviewing the estimated cost."
SENTENCES = tuple(globals()["P" + str(number)] for number in range(1, 10) if number != 8)
CATALOG_DESCRIPTION = CATALOG_HEAD + "".join(" " + sentence for sentence in SENTENCES)


def _exec(path, name):
    """Run one script's source as a module named name, without writing any bytecode."""
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(path.read_text(encoding="ascii"), str(path), "exec"), module.__dict__)
    return module


@functools.cache
def load(name):
    """hf_rest, hf_review, hf_write or hf_terminal; each loads its modules by explicit path."""
    return _exec(SKILL_DIR / ENTRY[name], ENTRY[name][:-3])


def fresh(name):
    """A new, uncached instance of one entry script, for tests that patch module state."""
    return _exec(SKILL_DIR / ENTRY[name], ENTRY[name][:-3])


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def load_manifest():
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text):
    return " ".join(text.split())


def fences(text):
    """[(info string, body)] of every fenced block, matched by fence length."""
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


def json_lines(path):
    """Every JSON value in the json blocks of a document: whole blocks, or one per line."""
    found = []
    for block in fenced_blocks(read_text(path), "json"):
        try:
            found.append(json.loads(block))
        except ValueError:
            found += [json.loads(line) for line in block.splitlines() if line.strip()]
    return found


def requests_in(path):
    """The documented computer requests: objects with executable, arguments and cwd."""
    return [item for item in json_lines(path) if isinstance(item, dict) and "executable" in item]


def tails_in(path):
    """The documented argument tails: lists, and the lists inside objects of json blocks."""
    found = []
    for item in json_lines(path):
        values = item.values() if isinstance(item, dict) and "executable" not in item else [item]
        found += [value for value in values if isinstance(value, list)]
    return found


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


def section(text, heading):
    start = text.index(heading + "\n")
    level = heading.split(" ", 1)[0]
    end = text.find("\n" + level + " ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def bullet_items(text):
    """The top-level "- " items of the first Markdown list in text."""
    items = []
    for line in text.splitlines():
        if line.startswith("- "):
            items.append(line[2:])
        elif items and line.startswith("  ") and line.strip():
            items[-1] += " " + line.strip()
        elif items and not line.strip():
            break
    return [normalized(item) for item in items]


def table_rows(text):
    """The cells of every Markdown table row in text, header and separator rows left out."""
    rows = []
    for line in text.splitlines():
        if line.startswith("|") and not re.fullmatch(r"\|[ |:-]+\|", line):
            rows.append([cell.strip() for cell in line.strip("|").split(" | ")])
    return rows


def skill_files():
    found = (ROOT / "skills").rglob("*")
    names = (p for p in found if p.is_file() and not (IGNORED_NAMES & set(p.parts)))
    return sorted(p.relative_to(ROOT).as_posix() for p in names)


def digests(folder=SKILL_DIR):
    return {
        name: hashlib.sha256((Path(folder) / name).read_bytes()).hexdigest()
        for name in SCRIPT_FILES
    }


def secret_fragments(text):
    """Every five-character piece of a fake secret's tail that appears in the text."""
    pieces = {tail[start : start + 5] for tail in TAILS for start in range(len(tail) - 4)}
    return sorted(piece for piece in pieces if piece in text)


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


def _blocked(*arguments, **keywords):
    raise AssertionError("a test tried to use the network, a process or a native library")


BLOCKED = [(socket, name) for name in ("socket", "create_connection", "getaddrinfo")]
BLOCKED += [(subprocess, "Popen"), (subprocess, "run"), (ctypes, "CDLL")]
BLOCKED += [(ctypes, "WinDLL")] if hasattr(ctypes, "WinDLL") else []


def block_everything(case):
    for owner, name in BLOCKED:
        patcher = mock.patch.object(owner, name, _blocked)
        patcher.start()
        case.addCleanup(patcher.stop)


def _plain(value):
    if value is None or isinstance(value, (bool, int)):
        return True
    return isinstance(value, str) and re.fullmatch(r"[ -~]{0,300}", value) is not None


class ScriptTestCase(unittest.TestCase):
    """No sockets, processes or libraries; a temporary HOME without a login keychain; a
    FakeVault holding the fake key; the four entry scripts loaded."""

    def setUp(self):
        super().setUp()
        block_everything(self)
        self.rest, self.review = load("rest"), load("review")
        self.write, self.terminal = load("write"), load("terminal")
        self.model, self.store, self.profiles = self.rest.MODEL, self.rest.STORE, self.rest.PROFILES
        self.wire, self.vaults, self.results = self.rest.WIRE, self.rest.OS_VAULT, self.rest.RESULTS
        self.temp = Path(tempfile.mkdtemp(prefix="higgsfield-test-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.home = self.temp / "home"
        self.home.mkdir()
        os.chmod(str(self.home), 0o700)
        self.value = self.model.encode(FAKE_KEY_ID, FAKE_SECRET)
        self.vault = stores.FakeVault(self.vaults.Refused, self.value)
        self.clock, self.said, self.answers, self.hidden = net.FakeClock(), [], [], []
        self.root = Path(self.store.root(str(self.home)))
        self.turns = [
            stores.Turn(self.temp, t, SKILL_FOLDER, SKILL_DIR, SCRIPT_FILES) for t in TURNS
        ]
        self.slept, self.uuids = [], [IDEMPOTENCY]

    def script(self, name):
        return {
            "rest": self.rest,
            "review": self.review,
            "write": self.write,
            "terminal": self.terminal,
        }[name]

    def hooks(self, **extra):
        """The default hooks of an in-process run; extra overrides them."""
        hooks = {
            "clock": self.clock,
            "wall": lambda: WALL,
            "home": str(self.home),
            "uid": os.getuid(),
        }
        hooks.update(cwd=str(self.temp), vault=self.vault, user="tester")
        hooks.update(resolver=net.FakeResolver(), jitter=lambda low, high: 0.25)
        hooks.update(say=self.said.append, terminal=lambda: True)
        hooks.update(ask=self._ask, secret=self._secret, uuid=self._uuid, sleep=self._sleep)
        hooks.update(extra)
        return hooks

    def _ask(self, prompt, timeout=None):
        self.said.append(prompt)
        answer = self.answers.pop(0) if self.answers else ""
        if callable(answer):
            return answer()
        return answer

    def _secret(self, prompt):
        self.said.append(prompt)
        answer = self.hidden.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def _uuid(self):
        return self.uuids.pop(0) if self.uuids else self.store.new_uuid()

    def _sleep(self, seconds):
        self.slept.append(seconds)
        self.clock.now += seconds

    def run_script(self, name, argv, *steps, allowed=None, network=None, claimed=None, **hooks):
        """Run one command in-process and check the output contract; return (exit code,
        envelope, network, stdout text)."""
        network = network or net.FakeNetwork(*steps, clock=self.clock)
        hooks = self.hooks(connection=network, **hooks)
        if isinstance(hooks.get("vault"), stores.FakeVault):
            script = self.script(name)
            hooks["vault"].Refused = (script if name == "rest" else script.REST).OS_VAULT.Refused
        out, err, before = io.StringIO(), io.StringIO(), tree_state(self.temp)
        no_sleep = mock.patch("time.sleep", side_effect=AssertionError("time.sleep"))
        with contextlib.redirect_stderr(err), no_sleep:
            code = self.script(name).run(list(argv), out=out, **hooks)
        if allowed is not None:
            moved = changed(before, tree_state(self.temp), self.temp)
            stray = [
                p for p in moved if not any(fnmatch.fnmatch(p, pattern) for pattern in allowed)
            ]
            self.assertEqual(stray, [], "only the documented paths change")
        text = out.getvalue()
        envelope = self.check_output(code, text, err.getvalue(), name, claimed=claimed)
        return code, envelope, network, text

    def check_output(self, code, text, err, name="rest", event=True, claimed=None):
        """The output contract of every run; return the parsed result envelope."""
        self.assertEqual(err, "", "nothing on stderr")
        self.assertTrue(text.endswith("\n"))
        lines = text[:-1].split("\n")
        claims = [line for line in lines if line.startswith('{"event":"claimed"')]
        if claimed is not None:
            self.assertLessEqual(len(claims), 1 if claimed else 0, text)
        self.assertEqual(len(lines), (2 if event else 1) + len(claims), text)
        self.assertTrue(all(32 <= ord(c) <= 126 for c in "".join(lines)), "printable ASCII")
        self.assertLessEqual(len(text), 65536, "stdout stays within 64 KiB")
        self.assertEqual(secret_fragments(text), [], "no piece of a secret is printed")
        if event:
            first = {"event": "script", "name": ENTRY[name], "version": "0.2.0"}
            self.assertEqual(json.loads(lines[0]), dict(first, sha256=digests()))
        envelope = json.loads(lines[-1])
        schema = "branespace.skill.higgsfield.result.v1"
        self.assertEqual((envelope["schema"], envelope["exit"]), (schema, code))
        if envelope["status"] == "ok":
            self.assertEqual((code, sorted(envelope)), (0, OK_KEYS))
        else:
            self.assertEqual(code, self.rest.ERRORS[envelope["error"]["code"]][0])
            self.assertEqual(sorted(set(envelope) - {"data"}), ERROR_KEYS)
            self.check_error(envelope["error"])
        for call in envelope["calls"]:
            self.assertLessEqual(set(call), {"endpoint", "status", "prompt", "host"}, call)
            known = call["endpoint"] in ENDPOINTS or call["endpoint"].startswith("POST /")
            self.assertTrue(known, call)
            self.assertIn(call["prompt"], (None, "placeholder", "exact"))
        return envelope

    def check_error(self, failure):
        """One fixed message per code, only the documented extras, no URL, path or reply text."""
        code = failure["code"]
        self.assertEqual(failure["message"], self.rest.ERRORS[code][1], failure)
        extras = set(failure) - {"code", "message"}
        self.assertLessEqual(extras, ERROR_EXTRAS.get(code, set()), failure)
        for key in extras:
            items = failure[key] if isinstance(failure[key], list) else [failure[key]]
            self.assertTrue(all(_plain(item) for item in items), failure)
        self.assertNotIn("private-higgsfield", json.dumps(failure))
        self.assertNotIn("://", json.dumps(failure))

    def assertError(self, result, code, exit_code=None):
        self.assertEqual(result[1]["status"], "error", result[3])
        self.assertEqual(result[1]["error"]["code"], code, result[3])
        if exit_code is not None:
            self.assertEqual(result[0], exit_code)

    def assertOk(self, result):
        self.assertEqual(result[1]["status"], "ok", result[3])
        return result[1]["data"]

    # State helpers: records written as the scripts would write them.
    def state_key(self):
        return bytes.fromhex((self.root / "state.key").read_text(encoding="ascii")[:64])

    def records(self, folder="receipts"):
        path = self.root / folder
        found = sorted(path.glob("*.json")) if path.is_dir() else []
        return [json.loads(item.read_text()) for item in found]

    def receipt(self, receipt_id=None):
        rows = self.records()
        if receipt_id is None:
            self.assertEqual(len(rows), 1, rows)
            return rows[0]
        return [row for row in rows if row["receipt"] == receipt_id][0]

    def write_record(self, folder, record, field):
        path = self.root / folder
        path.mkdir(parents=True, exist_ok=True)
        os.chmod(str(path), 0o700)
        target = path / (record[field] + ".json")
        target.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="ascii")
        os.chmod(str(target), 0o600)
        return target

    def make_state(self):
        """The state root with state.key, as the first estimate would make it."""
        state = self.store.open_state(str(self.root), True)
        try:
            self.store.lock_state(state, "2026-10-15T11:00:00Z")
            self.store.state_key(state)
        finally:
            state.close()
        return self.state_key()

    # The two-turn flow: an estimate in turn 0, the generate tail in turn 1.
    def estimate_argv(self, profile="recraft", prompt=PROMPT, max_usd=None, repeat=None):
        head = ["estimate"] + (["--max-usd=" + max_usd] if max_usd else [])
        head += ["--repeat-of=" + repeat] if repeat else []
        return head + ["--profile=" + profile] + list(OPTIONS[profile]) + ["--prompt=" + prompt]

    def run_estimate(self, *steps, turn=0, wall=WALL, **keywords):
        argv = keywords.pop("argv", None) or self.estimate_argv(**keywords.pop("shape", {}))
        hooks = dict(self.turns[turn].hooks("hf_review.py"), wall=lambda: wall)
        hooks.update(keywords)
        return self.run_script("review", argv, *steps, **hooks)

    def estimated(self, profile="recraft", prompt=PROMPT, usd="0.035", **shape):
        """A successful estimate: (data, the generate tail with the prompt filled in)."""
        shape = dict(shape, profile=profile, prompt=prompt)
        result = self.run_estimate(net.estimate_reply(usd), shape=shape)
        data = self.assertOk(result)
        tail = [argument for argument in data["generate_tail"]]
        tail[-1] = "--prompt=" + prompt
        return data, tail

    def run_generate(self, tail, *steps, turn=1, wall=WALL + 60, **hooks):
        hooks = dict(self.turns[turn].hooks("hf_write.py"), wall=lambda: wall, **hooks)
        return self.run_script("write", tail, *steps, **hooks)

    def submitted_receipt(self, profile="recraft", request_id=REQUEST_ID, status="queued"):
        """An estimate and a generate that Higgsfield accepted: the receipt."""
        data, tail = self.estimated(profile)
        steps = (net.estimate_reply("0.035"), net.submit_reply(request_id, status))
        result = self.run_generate(tail, *steps)
        self.assertOk(result)
        return self.receipt(result[1]["data"]["receipt"])
