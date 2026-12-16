"""The user's terminal lines, the token files, Ortie's configuration and the setup steps.

The token lines run here with a stand-in for Ortie and fake tokens in a temporary home, in bash
and zsh, in the C locale and a UTF-8 one; test_paste.py pastes the read block on a pseudo-terminal
into an interactive bash and zsh. curl runs only against a test server on the loopback address.
Nothing contacts Dropbox, runs the real Ortie or uses a real token.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import tomllib
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from tests.policy import classify
from tests.support import (
    AGENTS_MD,
    AUTHORIZE,
    CHECK_LINE,
    CHMOD_FAILED,
    CONFIG_HOME,
    CURL_CHECK_LINE,
    ENV_LINE,
    FOLDER_CHECK_LINE,
    HEADER_FORMAT,
    INSTALL_LINES,
    PREFIX,
    READ_ACCOUNT,
    READ_FILE_NAME,
    READ_LINES,
    READ_SCOPES,
    README_MD,
    REDIRECT,
    REMOVE_LINES,
    REMOVE_UPLOAD_LINE,
    SETUP_MD,
    SIGN_IN_LINES,
    TOKEN,
    TOKEN_CHARACTERS,
    UPLOAD_ACCOUNT,
    UPLOAD_FILE_NAME,
    UPLOAD_LINES,
    UPLOAD_SCOPES,
    USER_TERMINAL_LINES,
    fenced_blocks,
    normalized,
    prose,
    read_text,
    request,
    section,
    sh_lines,
)

# A fake token that holds every kind of character a bearer token may hold, and no run of
# letters and digits that looks like a real one, and an older fake token for a file already there.
FAKE = "fake.Token-0123_abc~def+ghi/jkl=mno"
OLD = "old.fake.Token-0000_zzz"
E_ACUTE = chr(0xE9)
SAVED = {FAKE: FAKE, FAKE + "\n\n": FAKE, "f" * 20: "f" * 20}
# Values that would break the file's quoted line, that are too short, or that are not a bare token.
REFUSED = (
    "", "f" * 19, FAKE + " ", " " + FAKE, FAKE[:10] + " " + FAKE[10:], FAKE + '"', FAKE + "\\",
    FAKE + "'", FAKE + "$(id)", "`id`" + FAKE, FAKE + ",", FAKE + ";", FAKE + "*", FAKE + "?",
    FAKE + "[", FAKE + "]", FAKE + "!", FAKE + "%s", FAKE + "\t", FAKE[:10] + "\n" + FAKE[10:],
    "\n" + FAKE, FAKE + "\r", "Bearer " + FAKE, '{"accessToken": "' + FAKE + '"}',
    # Letters outside A to Z, which a range such as A-Z matches in macOS's bash 3.2 under a UTF-8
    # locale: accented letters, a sharp s, full-width letters and a no-break space.
    FAKE + E_ACUTE, chr(0xC9) + FAKE, FAKE[:8] + chr(0xDF) + FAKE[8:], FAKE + chr(0xFF41),
    FAKE[:8] + chr(0xFF21) + FAKE[8:], FAKE + chr(0xA0),
)
# The read block, written out literally: a change to the lines in support.py has to change this
# list too, and the setup pages must match support.py.
LITERAL_READ_LINES = (
    "(",
    "set +e +x +a",
    "unset DROPBOX_TOKEN DROPBOX_FILE",
    "mkdir -p -m 700 ~/.config/brane-dropbox",
    "chmod 700 ~/.config/brane-dropbox",
    "umask 077",
    "rm -f ~/.config/brane-dropbox/read.curl",
    "ortie -a dropbox-read token refresh",
    "DROPBOX_TOKEN=$(ortie -a dropbox-read token show) && DROPBOX_FILE=read.curl || DROPBOX_FILE=",
    'case "$DROPBOX_TOKEN" in '
    "*[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-]*) DROPBOX_FILE= ;; "
    "esac",
    "[ ${#DROPBOX_TOKEN} -ge 20 ] || DROPBOX_FILE=",
    '[ -n "$DROPBOX_FILE" ] && rm -f ~/.config/brane-dropbox/"$DROPBOX_FILE" && '
    "printf 'header = \"Authorization: Bearer %s\"\\n' \"$DROPBOX_TOKEN\" >| "
    '~/.config/brane-dropbox/"$DROPBOX_FILE" || DROPBOX_FILE=',
    '[ -z "$DROPBOX_FILE" ] || chmod 600 ~/.config/brane-dropbox/"$DROPBOX_FILE" || '
    'DROPBOX_FILE="$DROPBOX_FILE was written, but chmod 600 failed; remove it with: rm -f '
    '~/.config/brane-dropbox/$DROPBOX_FILE"',
    "printf 'Dropbox read token file: %s\\n' \"${DROPBOX_FILE:-none; nothing was saved}\"",
    ")",
)
RECEIPT = "fake receipt: refreshed, expires in 14400 seconds"
# A stand-in for Ortie: `token refresh` prints a receipt and `token show` the file `token` in the
# home folder, unless a file there makes it fail. Every call is logged.
FAKE_ORTIE = f"""#!/bin/sh
printf '%s\\n' "$*" >> "$HOME/calls"
case "$1 $3 $4" in
"-a token refresh")
  [ -e "$HOME/refresh-fails" ] && {{ echo "fake: refresh failed" >&2; exit 1; }}
  echo "{RECEIPT}" ;;
"-a token show")
  [ -e "$HOME/show-fails" ] && {{ echo "fake: no token" >&2; exit 1; }}
  cat "$HOME/token"
  [ -e "$HOME/show-exits-1" ] && exit 1 ;;
*) exit 2 ;;
esac
exit 0
"""


def _report(label: str, written: str | None) -> str:
    return f"Dropbox {label} token file: {written or 'none; nothing was saved'}\n"


def _header(token: str) -> str:
    return HEADER_FORMAT % token + "\n"


def _shells() -> dict[str, list[str]]:
    """macOS's bash 3.2 and zsh, and any other bash or zsh on PATH, without startup files. zsh
    also runs with extendedglob, which some users set and which changes what `~` and `^` mean."""
    found: dict[str, list[str]] = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        for program in (f"/bin/{name}", shutil.which(name)):
            if program and os.path.exists(program):
                found.setdefault(os.path.realpath(program), [program, *options])
    shells = {path: command for path, command in found.items()}
    for path, command in list(found.items()):
        if path.endswith("zsh"):
            shells[path + " extendedglob"] = [*command[:-1], "-o", "extendedglob", "-c"]
    return shells


def _locales() -> list[str]:
    """The C locale, and a UTF-8 locale where one is installed."""
    try:
        listed = subprocess.run(
            ["locale", "-a"], capture_output=True, text=True, timeout=30, check=False
        ).stdout.split()
    except OSError:
        listed = []
    utf8 = [name for name in ("en_US.UTF-8", "en_US.utf8", "C.UTF-8", "C.utf8") if name in listed]
    return ["C", *utf8[:1]]


def _home(root: str, token: str = FAKE, *flags: str) -> Path:
    home = Path(root)
    bin_folder = home / "bin"
    bin_folder.mkdir()
    ortie = bin_folder / "ortie"
    ortie.write_text(FAKE_ORTIE, encoding="utf-8")
    ortie.chmod(0o755)
    (home / "token").write_bytes(token.encode("utf-8"))
    for flag in flags:
        (home / flag).write_text("", encoding="utf-8")
    return home


def _run(command: list[str], script: str, home: Path, locale: str = "C"):
    return subprocess.run(
        [*command, script], capture_output=True, text=True, encoding="utf-8",
        errors="replace", stdin=subprocess.DEVNULL,
        env={"HOME": str(home), "PATH": f"{home}/bin:/usr/bin:/bin", "LANG": locale,
             "LC_ALL": locale},
        cwd=home, timeout=60, check=False,
    )


def _curl() -> tuple[str, tuple[int, ...]]:
    curl = shutil.which("curl", path="/usr/bin:/bin")
    if curl is None:
        raise unittest.SkipTest("curl is not installed here")
    words = subprocess.run([curl, "--version"], capture_output=True, text=True, timeout=30,
                           check=False).stdout.split()
    version = tuple(int(part) for part in re.findall(r"[0-9]+", words[1])[:3])
    if version < (7, 83, 0):
        raise unittest.SkipTest(f"curl {words[1]} is older than the forms need")
    return curl, version


class _Recorder(BaseHTTPRequestHandler):
    seen: list[dict] = []

    def _record(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        type(self).seen.append({
            "method": self.command,
            "path": self.path,
            "headers": {name.lower(): self.headers.get_all(name)
                        for name in set(self.headers.keys())},
            "body": self.rfile.read(length) if length else b"",
        })
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    do_GET = do_POST = _record  # noqa: N815

    def log_message(self, *args: object) -> None:
        pass


class _Server:
    def __enter__(self) -> _Server:
        _Recorder.seen = []
        self.server = HTTPServer(("127.0.0.1", 0), _Recorder)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self

    def url(self, url: str) -> str:
        """The test server in place of Dropbox's host."""
        return f"http://127.0.0.1:{self.server.server_address[1]}/" + url.split("/", 3)[3]

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()


def _local(arguments: tuple[str, ...], curl: str, server: _Server) -> list[str]:
    """A whole form aimed at the test server: the two options that allow only https are dropped,
    and the URL names the loopback address."""
    head = list(arguments[: len(PREFIX)])
    head[0] = curl
    for option in ("--proto", "--proto-redir"):
        index = head.index(option)
        del head[index : index + 2]
    return [*head, *arguments[len(PREFIX) : -1], server.url(arguments[-1])]


# A stand-in for `chmod` that fails on the token file's `chmod 600`.
_FAILING_CHMOD = """#!/bin/sh
[ "$1" = 600 ] && {{ echo "fake: chmod failed" >&2; exit 1; }}
exec {program} "$@"
"""


def _stand_in(home: Path, name: str, script: str) -> None:
    program = shutil.which(name, path="/usr/bin:/bin")
    assert program is not None, name
    path = home / "bin" / name
    path.write_text(script.format(program=program), encoding="utf-8")
    path.chmod(0o755)


class TokenLineTests(unittest.TestCase):
    def test_lines_save_only_well_formed_tokens_in_bash_and_zsh(self) -> None:
        shells = _shells()
        self.assertTrue(any("bash" in name for name in shells), shells)
        locales = _locales()
        if sys.platform == "darwin":
            self.assertEqual(len(locales), 2, locales)
            self.assertTrue(any("zsh" in name for name in shells), shells)
        cases = [*SAVED.items(), *((token, None) for token in REFUSED)]
        for shell, command in shells.items():
            for locale in locales:
                # The upload block differs only in its account, file and label.
                for lines, account, name, label, tried in (
                    (READ_LINES, READ_ACCOUNT, READ_FILE_NAME, "read", cases),
                    (UPLOAD_LINES, UPLOAD_ACCOUNT, UPLOAD_FILE_NAME, "upload", cases[:6]),
                ):
                    for token, saved in tried:
                        with tempfile.TemporaryDirectory() as root:
                            home = _home(root, token)
                            result = _run(command, "\n".join(lines), home, locale)
                            case = (shell, locale, label, token)
                            self.assertEqual(result.returncode, 0, (case, result.stderr))
                            self.assertEqual(result.stderr, "", case)
                            calls = (home / "calls").read_text(encoding="utf-8").splitlines()
                            self.assertEqual(calls, [f"-a {account} token refresh",
                                                     f"-a {account} token show"], case)
                            folder = home / ".config" / "brane-dropbox"
                            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, case)
                            written = sorted(entry.name for entry in folder.iterdir())
                            if token.strip():
                                self.assertNotIn(token.strip(), result.stdout, case)
                            self.assertEqual(result.stdout,
                                             RECEIPT + "\n" + _report(label, saved and name),
                                             case)
                            if saved is None:
                                self.assertEqual(written, [], case)
                                continue
                            self.assertEqual(written, [name], case)
                            path = folder / name
                            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600, case)
                            self.assertEqual(path.read_text(encoding="utf-8"), _header(saved),
                                             case)

    def test_lines_trust_only_the_exit_status_of_token_show(self) -> None:
        # Ortie's `token show` refreshes an expired token itself, with auto-refresh on, and fails
        # when it cannot (src/token/show.rs), so a failed `token refresh` alone does not stop the
        # write; a failed `token show` does, even when it printed something, and so does a token
        # that the block refuses. Each run starts with an old token file in place: a run that
        # saves nothing removes it, so that the last line's "none" is true and no still-valid
        # upload token is left behind.
        cases = ((FAKE, ("refresh-fails",), True), (FAKE, ("show-fails",), False),
                 (FAKE, ("show-exits-1",), False), (FAKE, ("refresh-fails", "show-fails"), False),
                 (FAKE + '"', (), False), ("f" * 19, (), False))
        for shell, command in _shells().items():
            for lines, name, label in ((READ_LINES, READ_FILE_NAME, "read"),
                                       (UPLOAD_LINES, UPLOAD_FILE_NAME, "upload")):
                for token, flags, saved in cases:
                    with tempfile.TemporaryDirectory() as root:
                        home = _home(root, token, *flags)
                        path = home / ".config" / "brane-dropbox" / name
                        path.parent.mkdir(parents=True, mode=0o700)
                        path.write_text(_header(OLD), encoding="utf-8")
                        result = _run(command, "\n".join(lines), home)
                        case = (shell, label, token, flags)
                        self.assertEqual(result.returncode, 0, case)
                        self.assertTrue(result.stdout.endswith(
                            _report(label, name if saved else None)), case)
                        self.assertNotIn(FAKE, result.stdout + result.stderr, case)
                        self.assertEqual(path.exists(), saved, case)
                        if saved:
                            self.assertEqual(path.read_text(encoding="utf-8"), _header(FAKE),
                                             case)
                        if flags and "show-exits-1" not in flags:
                            self.assertNotEqual(result.stderr, "", case)

    def test_lines_replace_a_file_under_noclobber_and_report_a_failed_write(self) -> None:
        # Some users set noclobber, an old token file may be read-only or a link to a file
        # elsewhere, the folder may be read-only, and a write can fail. None of them may leave an
        # old token in place, write through a link, or end in a report of a file not written.
        script = "set -o noclobber\n" + "\n".join(READ_LINES)
        for shell, command in _shells().items():
            for existing in ("file", "read-only file", "link", "folder", "read-only folder",
                             "folder is a file"):
                with tempfile.TemporaryDirectory() as root:
                    home = _home(root)
                    folder = home / ".config" / "brane-dropbox"
                    elsewhere = home / "elsewhere.curl"
                    target = folder / READ_FILE_NAME
                    if existing == "folder is a file":
                        folder.parent.mkdir()
                        folder.write_text("old\n", encoding="utf-8")
                    else:
                        folder.mkdir(parents=True, mode=0o700)
                    if existing == "folder":
                        target.mkdir()
                    elif existing == "link":
                        elsewhere.write_text("old\n", encoding="utf-8")
                        elsewhere.chmod(0o644)
                        target.symlink_to(elsewhere)
                    elif existing in ("file", "read-only file", "read-only folder"):
                        target.write_text("old\n", encoding="utf-8")
                        target.chmod(0o400 if existing == "read-only file" else 0o644)
                    if existing == "read-only folder":
                        folder.chmod(0o500)
                    result = _run(command, script, home)
                    case = (shell, existing)
                    self.assertEqual(result.returncode, 0, (case, result.stderr))
                    self.assertNotIn(FAKE, result.stdout + result.stderr, case)
                    if existing in ("folder", "folder is a file"):
                        self.assertNotEqual(result.stderr, "", case)
                        self.assertTrue(result.stdout.endswith(_report("read", None)), case)
                        self.assertFalse(target.is_file(), case)
                        continue
                    self.assertEqual(result.stderr, "", case)
                    self.assertTrue(result.stdout.endswith(_report("read", READ_FILE_NAME)), case)
                    self.assertFalse(target.is_symlink(), case)
                    self.assertEqual(target.read_text(encoding="utf-8"), _header(FAKE), case)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, case)
                    self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, case)
                    if existing == "link":
                        self.assertEqual(elsewhere.read_text(encoding="utf-8"), "old\n", case)

    def test_lines_report_a_file_written_when_chmod_fails(self) -> None:
        # If `chmod 600` fails after the write, the file exists: the last line says so and gives
        # the line that removes it, instead of reporting that nothing was saved. The user's own
        # umask is 022 here, so only the block's `umask 077` keeps the file readable only by them.
        for shell, command in _shells().items():
            for lines, name, label in ((READ_LINES, READ_FILE_NAME, "read"),
                                       (UPLOAD_LINES, UPLOAD_FILE_NAME, "upload")):
                with tempfile.TemporaryDirectory() as root:
                    home = _home(root)
                    _stand_in(home, "chmod", _FAILING_CHMOD)
                    result = _run(command, "umask 022\n" + "\n".join(lines), home)
                    case = (shell, label)
                    remove = f"rm -f {CONFIG_HOME}/{name}"
                    self.assertEqual(result.returncode, 0, (case, result.stderr))
                    self.assertTrue(result.stdout.endswith(
                        f"Dropbox {label} token file: {name} {CHMOD_FAILED}{CONFIG_HOME}/{name}\n"),
                        (case, result.stdout))
                    self.assertTrue(result.stdout.rstrip("\n").endswith(remove), case)
                    self.assertIn("fake: chmod failed", result.stderr, case)
                    self.assertNotIn(FAKE, result.stdout + result.stderr, case)
                    path = home / ".config" / "brane-dropbox" / name
                    self.assertEqual(path.read_text(encoding="utf-8"), _header(FAKE), case)
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600, case)
                    if label == "upload":
                        self.assertEqual(remove, REMOVE_UPLOAD_LINE)

    def test_token_lines_are_pinned_literally(self) -> None:
        self.assertEqual(READ_LINES, LITERAL_READ_LINES)
        upload = tuple(
            line.replace("dropbox-read", "dropbox-upload").replace("read.curl", "upload.curl")
            .replace("Dropbox read token", "Dropbox upload token")
            for line in LITERAL_READ_LINES
        )
        self.assertEqual(UPLOAD_LINES, upload)

    def test_lines_hold_no_history_reference_and_only_ascii(self) -> None:
        for line in (*USER_TERMINAL_LINES, *INSTALL_LINES):
            self.assertNotIn("!", line)
            self.assertTrue(line.isascii(), line)
        self.assertEqual(sorted(TOKEN_CHARACTERS), sorted(set(TOKEN_CHARACTERS)))
        self.assertEqual(len(TOKEN_CHARACTERS), 26 * 2 + 10 + 7)
        self.assertEqual(set(TOKEN_CHARACTERS) - set("0123456789"),
                         {chr(c) for c in range(ord("A"), ord("Z") + 1)}
                         | {chr(c) for c in range(ord("a"), ord("z") + 1)} | set("-._~+/="))


class CurlTests(unittest.TestCase):
    def test_curl_sends_the_token_and_the_exact_forms(self) -> None:
        # The forms, with the token file that the lines write, aimed at a test server on the
        # loopback address: what curl sends for each, byte for byte.
        curl, _ = _curl()
        text = "@/etc/hosts\nsecond line, caf" + E_ACUTE + "\n\n"
        with tempfile.TemporaryDirectory() as root, _Server() as server:
            home = _home(root)
            for lines in (READ_LINES, UPLOAD_LINES):
                self.assertEqual(_run(["/bin/sh", "-c"], "\n".join(lines), home).returncode, 0)
            folder = home / ".config" / "brane-dropbox"
            values = {"LIST_FOLDER": {"FOLDER": ""}, "LIST_MORE": {"CURSOR": "AAGvR5x-_Lm9"},
                      "SEARCH": {"WORDS": "caf" + E_ACUTE}, "DETAILS": {"ITEM": "/Notes"},
                      "READ_FILE": {"FILE": "/Notes/todo.md"},
                      "CHECK_NAME": {"NEW_FILE": "/Notes/new.txt"},
                      "SAVE_FILE": {"NEW_FILE": "/Notes/new.txt"}}
            for form, value in values.items():
                name = UPLOAD_FILE_NAME if form in ("CHECK_NAME", "SAVE_FILE") else READ_FILE_NAME
                arguments = request(form, curl=curl, config=str(folder / name), text=text,
                                    **value)
                _Recorder.seen = []
                result = subprocess.run(_local(arguments, curl, server), capture_output=True,
                                        env={"HOME": root, "PATH": "/usr/bin:/bin"}, timeout=30,
                                        check=False)
                self.assertEqual(result.returncode, 0, (form, result.stderr))
                (seen,) = _Recorder.seen
                headers = seen["headers"]
                self.assertEqual(seen["method"], "POST", form)
                self.assertEqual(seen["path"], "/" + arguments[-1].split("/", 3)[3], form)
                self.assertEqual(headers["authorization"], [f"Bearer {FAKE}"], form)
                if form == "READ_FILE":
                    # `-X POST` without a body: no body, no Content-Type and no length.
                    self.assertEqual(seen["body"], b"", form)
                    self.assertNotIn("content-type", headers, form)
                    self.assertNotIn("content-length", headers, form)
                    self.assertEqual(headers["dropbox-api-arg"],
                                     ['{"path": "/Notes/todo.md"}'], form)
                elif form == "SAVE_FILE":
                    # `--data-raw` sends TEXT as it is: no file is read for the leading `@`, and
                    # line breaks and non-ASCII characters stay.
                    self.assertEqual(seen["body"], text.encode("utf-8"), form)
                    self.assertEqual(headers["content-type"], ["application/octet-stream"], form)
                    self.assertEqual(headers["dropbox-api-arg"], [
                        '{"path": "/Notes/new.txt", "mode": "add", "autorename": false, '
                        '"strict_conflict": true}'], form)
                else:
                    self.assertEqual(seen["body"], arguments[-2].encode("ascii"), form)
                    self.assertEqual(headers["content-type"], ["application/json"], form)
                    self.assertNotIn("dropbox-api-arg", headers, form)
                self.assertEqual(result.stdout, b"{}", form)

    def test_curl_without_a_usable_token_file(self) -> None:
        # commands.md, exit code 26: curl 7.83.0 or newer stops before it sends anything when the
        # token file is missing or unreadable, but an empty file or a folder in its place does
        # not stop curl 8.7.1, which then sends the request without the token.
        curl, version = _curl()
        commands = normalized(read_text(Path(SETUP_MD).parent / "commands.md"))
        self.assertIn("An empty token file, or a folder in its place, is no such case: curl "
                      "8.7.1 then sends the request without the token", commands)
        with tempfile.TemporaryDirectory() as root, _Server() as server:
            cases = {"missing": Path(root, "missing.curl"), "empty": Path(root, "empty.curl"),
                     "folder": Path(root, "folder.curl")}
            cases["empty"].write_text("", encoding="utf-8")
            cases["folder"].mkdir()
            if os.geteuid() != 0:  # root reads any file
                cases["unreadable"] = Path(root, "unreadable.curl")
                cases["unreadable"].write_text(_header(FAKE), encoding="utf-8")
                cases["unreadable"].chmod(0)
            for case, config in cases.items():
                _Recorder.seen = []
                arguments = request("DETAILS", curl=curl, config=str(config), ITEM="/Notes")
                result = subprocess.run(_local(arguments, curl, server), capture_output=True,
                                        text=True, env={"HOME": root, "PATH": "/usr/bin:/bin"},
                                        timeout=30, check=False)
                if case in ("missing", "unreadable"):
                    self.assertEqual(result.returncode, 26, (case, result.stderr))
                    self.assertEqual(_Recorder.seen, [], case)
                    continue
                self.assertTrue(all("authorization" not in seen["headers"]
                                    for seen in _Recorder.seen), case)
                if version == (8, 7, 1):
                    self.assertEqual((result.returncode, len(_Recorder.seen)), (0, 1),
                                     (case, result.stderr))


    def test_a_repeated_proto_replaces_the_first(self) -> None:
        # The checklists: curl uses the last of a repeated `--proto`, which starts again from
        # curl's default protocols, so a second `--proto -ftp` allows http again.
        curl, version = _curl()
        with _Server() as server:
            url = server.url("https://api.dropboxapi.com/2/files/list_folder")
            runs = {}
            for name, options in (("first only", ["--proto", "=https"]),
                                  ("repeated", ["--proto", "=https", "--proto", "-ftp"])):
                result = subprocess.run([curl, "-q", "-sS", "--max-time", "10", *options, url],
                                        capture_output=True, text=True, timeout=30, check=False)
                runs[name] = result.returncode
        self.assertEqual(runs["first only"], 1)
        if version == (8, 7, 1):
            self.assertEqual(runs["repeated"], 0)
        for path in (README_MD, Path(SETUP_MD).parent / "safety.md"):
            self.assertIn("curl uses the last of a repeated `--proto`, `--proto-redir`, "
                          "`--max-redirs`, `--max-time` or `--max-filesize`",
                          normalized(read_text(path)), path.name)


class CheckLineTests(unittest.TestCase):
    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:4], ["env", "|", "grep", "-oiE"])
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_is_the_skills_list_of_the_top_folder(self) -> None:
        # zsh reads an unquoted word that starts with `=` as a command lookup.
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], f"{CONFIG_HOME}/{READ_FILE_NAME}")
        config = "/Users/alice" + words[15].removeprefix("~")
        arguments = ("/usr/bin/curl", *words[1:15], config, *words[16:])
        self.assertEqual(classify(arguments), "LIST_FOLDER")
        self.assertEqual(arguments, request("LIST_FOLDER", curl="/usr/bin/curl", config=config,
                                            FOLDER=""))
        self.assertEqual(shlex.split(CURL_CHECK_LINE), ["ls", "-lL", "$(command -v curl)"])
        self.assertEqual(shlex.split(FOLDER_CHECK_LINE),
                         ["ls", "-ld", "~/.config", CONFIG_HOME, f"{CONFIG_HOME}/{READ_FILE_NAME}"])
        self.assertEqual(shlex.split(REMOVE_UPLOAD_LINE),
                         ["rm", "-f", f"{CONFIG_HOME}/{UPLOAD_FILE_NAME}"])
        self.assertEqual(SIGN_IN_LINES, (
            "ortie -a dropbox-read auth get", "ortie -a dropbox-read token inspect",
            "ortie -a dropbox-upload auth get", "ortie -a dropbox-upload token inspect"))
        self.assertEqual(shlex.split(REMOVE_LINES[-1]), [
            "rm", "-f", f"{CONFIG_HOME}/{READ_FILE_NAME}", f"{CONFIG_HOME}/{UPLOAD_FILE_NAME}"])


    def test_step_8_has_the_user_check_for_links_modes_and_owner(self) -> None:
        # `ls -ld` shows a link itself, not where it leads: a line that starts with `l` means that
        # the token file lives somewhere else than its path says.
        for path, heading, owner in ((SETUP_MD, "## 8. Check it", "the user's own name"),
                                     (README_MD, "### 8. Check it", "your own name")):
            text = section(read_text(path), heading)
            self.assertIn(FOLDER_CHECK_LINE, text.splitlines(), path.name)
            check = normalized(prose(text))
            for fact in ("three", "may start with `l`, a symbolic link",
                         "the second must show `drwx------` and the third `-rw-------`",
                         f"all three {owner} as owner"):
                self.assertIn(fact, check, path.name)
            self.assertRegex(check, r"None of the three (`ls -ld` )?lines may start with `l`",
                             path.name)


class OrtieConfigurationTests(unittest.TestCase):
    def test_accounts_parse_with_exactly_the_documented_keys(self) -> None:
        blocks = fenced_blocks(read_text(SETUP_MD), "toml")
        self.assertEqual(fenced_blocks(read_text(README_MD), "toml"), blocks)
        self.assertEqual(len(blocks), 2)
        accounts = tomllib.loads(blocks[0])["accounts"]
        self.assertEqual(list(accounts), [READ_ACCOUNT, UPLOAD_ACCOUNT])
        for name, scopes in ((READ_ACCOUNT, READ_SCOPES), (UPLOAD_ACCOUNT, UPLOAD_SCOPES)):
            account = accounts[name]
            self.assertEqual(account, {
                "client-id": "APP-KEY",
                "extras": {"token_access_type": "offline"},
                "endpoints": {"authorization": AUTHORIZE, "token": TOKEN, "redirection": REDIRECT},
                "scopes": scopes,
                "auto-refresh": True,
                "storage": {
                    "read": {"command": ["/usr/bin/security", "find-generic-password", "-s",
                                         "ortie", "-a", name, "-w"]},
                    "write": {"command": "/usr/bin/security add-generic-password -U -s ortie "
                                         f'-a {name} -w "$(cat)"'},
                },
            })
        linux = tomllib.loads(blocks[1])
        self.assertEqual(linux, {"storage": {
            "read": {"command": ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account",
                                 READ_ACCOUNT]},
            "write": {"command": f"/usr/bin/secret-tool store --label ortie/{READ_ACCOUNT} "
                                 f"service ortie account {READ_ACCOUNT}"},
        }})
        # Neither scope set may change, share or reach the account.
        for scope in (*READ_SCOPES, *UPLOAD_SCOPES):
            self.assertRegex(scope, r"^files\.(metadata|content)\.(read|write)$")
        self.assertNotIn("files.content.write", READ_SCOPES)
        self.assertNotIn("files.content.read", UPLOAD_SCOPES)


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps_and_lines(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(steps, [
            "1. Check curl", "2. Install Ortie", "3. Check the environment",
            "4. Create the Dropbox app", "5. Configure Ortie", "6. Sign in with Ortie",
            "7. Write the token files", "8. Check it", "9. Tell the Agent the paths"])
        for heading in ("Renewing the token files", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(set(sh_lines(SETUP_MD)), USER_TERMINAL_LINES)
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in (README_MD, SETUP_MD):
            blocks = fenced_blocks(read_text(path), "sh")
            for lines in (READ_LINES, UPLOAD_LINES, REMOVE_LINES):
                self.assertIn("\n".join(lines) + "\n", blocks, path.name)
            self.assertEqual(sum(block.count("token show") for block in blocks), 2, path.name)
        self.assertEqual(self._message(README_MD), self._message(SETUP_MD))

    @staticmethod
    def _message(path: Path) -> list[str]:
        return [block for block in fenced_blocks(read_text(path), "text")
                if block.startswith("Dropbox setup")]

    def test_setup_message_names_only_the_three_paths(self) -> None:
        (message,) = self._message(SETUP_MD)
        lines = message.splitlines()
        self.assertEqual(lines[0], "Dropbox setup")
        fields = dict(line.split(": ", 1) for line in lines[1:])
        self.assertEqual(list(fields), ["curl", "read token file", "upload token file"])
        for form, config in (("DETAILS", fields["read token file"]),
                             ("CHECK_NAME", fields["upload token file"])):
            arguments = request(form, curl=fields["curl"], config=config,
                                **{"ITEM" if form == "DETAILS" else "NEW_FILE": "/notes.txt"})
            self.assertEqual(classify(arguments), form)
        for word in ("token:", "Bearer", "key", "secret"):
            self.assertNotIn(word, message)

    def test_both_state_the_same_setup_facts(self) -> None:
        # Short facts, not sentences, so that either page's wording can change.
        for path in (README_MD, SETUP_MD):
            text = normalized(prose(read_text(path)))
            for fact in (
                "7.83.0", "7.82.0", "without the token", "8.4.0", "8.7.1", "7.81.0",
                "Windows PowerShell", "`ls -lL`", "`root`", "`-rwxr-xr-x`",
                "Homebrew tap", "pkg.pimalaya.org", "`install.sh`", "not recommended",
                "<https://www.dropbox.com/developers/apps>", "Developer Terms",
                "App folder", "Full Dropbox", "cannot be changed", "`drop`",
                "`http://localhost:8765/` exactly", '"Allow public clients"', "PKCE",
                '"Generate access token"', "`files.metadata.read`", "`files.content.read`",
                "`files.content.write` only if the Agent should save files",
                "`account_info.read`", "development status", "production status",
                "`client-secret`", "process list", "`secret-tool`", "never the token itself",
                "port 8765 is taken", "authorization code", "`noclobber`", "nothing was saved",
                "one by one", "fish", "four hours", "HTTP 401",
                "`drwx------`", "`-rw-------`", "without `~`", "`/Users/Shared`",
                "Connected apps", "does not revoke", "stays valid until it expires",
                "deletes files", "never paste", "into a conversation",
            ):
                self.assertIn(fact, text, (path.name, fact))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        text = prose(read_text(SETUP_MD))
        self.assertNotRegex(re.sub(r"`[^`]*`", "", text), r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", text)
        self.assertIn("The Agent suggests only the lines on this page", normalized(text))
        self.assertRegex(prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_token_block_explanations_match_the_lines(self) -> None:
        setup = normalized(section(read_text(SETUP_MD), "## 7. Write the token files"))
        for phrase in ("`(` and `)` make the shell read every line before it runs any of them",
                       "They also run the lines in a subshell",
                       "the token, its variables and `umask 077` are gone when the block ends, "
                       "even when Control-C stops it",
                       "`set +e +x +a` turns off, inside the block, three shell options",
                       "`set -e`, which would end the block at the first failing command, such "
                       "as a failed `token refresh`, before its last line, and close a shell "
                       "that has it on",
                       "`set -x`, which would print",
                       "`set -a`, which would hand the token to every program the block starts",
                       "`unset` then removes any `DROPBOX_TOKEN` or `DROPBOX_FILE`",
                       "the `rm -f` right after `umask 077` removes the old token file first, so "
                       "a run that fails leaves no token file and the last line's \"none\" is "
                       "true",
                       "into the shell variable `DROPBOX_TOKEN`",
                       "at least 20 characters long",
                       "ASCII letters, digits, `.`, `_`, `~`, `+`, `/`, `=` and `-`",
                       "`printf` is built into the shell",
                       "the second `rm -f` removes the token file, or a symbolic link in its "
                       "place, again right before the write",
                       "`>|` writes it even when", "`DROPBOX_FILE=` clears the name",
                       "if it fails after the write, the last line says that the file was written "
                       "and gives the `rm -f` line that removes it"):
            self.assertIn(phrase, setup)
        self.assertNotIn("until that terminal window is closed", setup)
        readme = normalized(section(read_text(README_MD), "### 7. Write the token files"))
        for phrase in ("The parentheses run the block in a subshell",
                       "even if you press Control-C",
                       "`set +e +x +a` and `unset` keep the token off the screen and out of "
                       "other programs' environments",
                       "with `set -e` a failing command such as a failed `token refresh` neither "
                       "ends the block before its last line nor closes your shell",
                       "The block first removes the old token file, so a run that fails leaves "
                       "no token file and the last line's \"none\" is true",
                       "if `chmod 600` failed after the write, that the file was written and how "
                       "to remove it"):
            self.assertIn(phrase, readme)
        agents = normalized(read_text(AGENTS_MD))
        for phrase in ("that starts with `set +e +x +a` and `unset DROPBOX_TOKEN DROPBOX_FILE`",
                       "a user's `set -e` neither ends the block before its report nor closes the "
                       "shell when `token refresh` fails",
                       "Right after `umask 077` they remove the old token file, so a run that "
                       "fails leaves none"):
            self.assertIn(phrase, agents)
        self.assertEqual(len(TOKEN_CHARACTERS) - 62, len("._~+/=-"))


if __name__ == "__main__":
    unittest.main()
