"""Manual check of every command form on a throwaway folder. The test suite never runs it.

Run it by hand from the plugin folder, on macOS and on Linux:

    python -B -m tests.form_check

It builds a small synthetic vault in a new temporary folder, runs the forms of FORMS there
through /usr/bin/env with an environment like Branespace's sealed one and empty input, compares
each output with what the documents promise, removes the folder and exits 1 if any check failed.
It changes nothing outside that folder. HOME, USER and LOGNAME get neutral values, which none of
the four tools reads.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from tests.support import FORMS, READ_BYTES

# Branespace allows 120 seconds. A form that waits this long, as grep on macOS does on a named
# pipe without --devices=skip, has already failed.
TIMEOUT_SECONDS = 10
PLAN = (
    "# Plan\n"
    "The budget is in [[Weekly review]].\n"
    "See ![[image.png]] and [text](Weekly%20review.md).\n"
)
OUTSIDE_TEXT = "budget outside the vault\n"


@dataclass(frozen=True)
class Check:
    label: str
    promise: str
    values: dict[str, str]
    code: int
    lines: frozenset[str] | None = None  # stdout lines in any order; empty means no output
    stdout: str | None = None  # stdout exactly
    words: tuple[str, ...] | None = None  # stdout split on white space
    size: int | None = None  # stdout length in bytes


def build(root: Path) -> None:
    """Create the vault, a folder beside it that no form may reach, and a link to the vault."""
    vault, outside = root / "Vault", root / "Outside"
    for folder in (outside, vault / ".obsidian", vault / "Notes" / ".trash", vault / "dir\x01"):
        folder.mkdir(parents=True)
    texts = {
        outside / "secret.md": OUTSIDE_TEXT,
        vault / ".obsidian" / "app.md": "budget in the settings folder\n",
        vault / ".hidden.md": "budget in a hidden note\n",
        vault / "lower.md": "A budget note.\n",
        vault / "Upper.MD": "budget\n",
        vault / "Mixed.Md": "budget\n",
        vault / "bad\nname.md": "budget\n",
        vault / "dir\x01" / "inside.md": "budget\n",
        vault / "long.md": "x" * (READ_BYTES + 100),
        vault / "Notes" / ".trash" / "old.md": "budget\n",
        vault / "Notes" / "image.png": "budget\n",
        vault / "Notes" / "Weekly review.md": "Review.\n",
        vault / "Notes" / "plan.md": PLAN,
    }
    for path, text in texts.items():
        path.write_text(text, encoding="ascii")
    (vault / "link.md").symlink_to(outside / "secret.md")
    (vault / "Linked").symlink_to(outside, target_is_directory=True)
    os.mkfifo(vault / "pipe.md")
    (root / "VaultLink").symlink_to(vault, target_is_directory=True)


def checks(root: Path, *, gnu_grep: bool) -> list[Check]:
    """Every form at least once, with the output the documents promise."""
    vault = str(root / "Vault")
    plan, lower, link = vault + "/Notes/plan.md", vault + "/lower.md", vault + "/link.md"
    long, review, linked = vault + "/long.md", vault + "/Notes/Weekly review.md", vault + "/Linked"
    if gnu_grep:
        followed = ("grep on Linux follows a folder that is a link", 0, {linked + "/secret.md"})
    else:
        followed = ("grep on macOS does not follow a folder that is a link", 1, set())
    return [
        Check("check vault", "the vault's top folder prints its .obsidian",
              {"VAULT": vault}, 0, stdout=vault + "/.obsidian\n"),
        Check("check vault", "a vault given as a link prints nothing",
              {"VAULT": str(root / "VaultLink")}, 0, lines=frozenset()),
        Check("list folders", "dot, control-character and linked folders are skipped",
              {"FOLDER": vault}, 0, lines=frozenset({vault, vault + "/Notes"})),
        Check("list notes", "only regular .md files, no .MD, links, pipes or skipped names",
              {"FOLDER": vault}, 0, lines=frozenset({lower, long})),
        Check("list notes", "find does not follow a folder that is a link",
              {"FOLDER": linked}, 0, lines=frozenset()),
        Check("list all notes", "notes in subfolders too, nothing from skipped folders",
              {"FOLDER": vault}, 0, lines=frozenset({lower, long, plan, review})),
        Check("find notes by name", "NAME ignores case, the .md extension does not",
              {"FOLDER": vault, "NAME": "E"}, 0, lines=frozenset({lower, review})),
        Check("find notes by text", "skips hidden, control-character, .MD, linked names, pipes",
              {"FOLDER": vault, "TEXT": "BUDGET"}, 0, lines=frozenset({lower, plan})),
        Check("find notes by text", "a backlink search finds the linking note",
              {"FOLDER": vault, "TEXT": "[[Weekly review"}, 0, lines=frozenset({plan})),
        Check("find notes by text", "text that starts with - stays text",
              {"FOLDER": vault, "TEXT": "-x"}, 1, lines=frozenset()),
        Check("find lines in a note", "LINE:text, ignoring case",
              {"NOTE": plan, "TEXT": "budget"}, 0,
              stdout="2:The budget is in [[Weekly review]].\n"),
        Check("list links", "wikilinks and embeds without the !, and Markdown targets",
              {"NOTE": plan}, 0,
              stdout="2:[[Weekly review]]\n3:[[image.png]]\n3:](Weekly%20review.md)\n"),
        Check("note size", "the size in bytes, then the note",
              {"NOTE": lower}, 0, words=("15", lower)),
        Check("read note", "the note's raw text",
              {"NOTE": lower}, 0, stdout="A budget note.\n"),
        Check("read note", f"at most {READ_BYTES} bytes",
              {"NOTE": long}, 0, size=READ_BYTES),
        # What the same-Run rule guards against: a listed note or folder that became a link.
        Check("read note", "head follows a note that is a link",
              {"NOTE": link}, 0, stdout=OUTSIDE_TEXT),
        Check("note size", "wc follows a note that is a link",
              {"NOTE": link}, 0, words=(str(len(OUTSIDE_TEXT)), link)),
        Check("find lines in a note", "grep follows a note that is a link",
              {"NOTE": link, "TEXT": "budget"}, 0, stdout="1:" + OUTSIDE_TEXT),
        Check("find notes by text", followed[0],
              {"FOLDER": linked, "TEXT": "budget"}, followed[1], lines=frozenset(followed[2])),
    ]


def arguments(check: Check) -> list[str]:
    """The form of the check with its placeholders replaced."""
    result = []
    for argument in FORMS[check.label]:
        if argument in ("VAULT", "FOLDER", "NOTE"):
            result.append(check.values[argument])
        elif argument == "--regexp=TEXT":
            result.append("--regexp=" + check.values["TEXT"])
        elif argument == "*NAME*.md":
            result.append(f"*{check.values['NAME']}*.md")
        else:
            result.append(argument)
    return result


def run(argv: list[str], cwd: Path) -> subprocess.CompletedProcess[bytes]:
    environment = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(cwd),
        "USER": "user",
        "LOGNAME": "user",
        "LANG": "C",
        "LC_ALL": "C",
        "PWD": str(cwd),
        "TMPDIR": "/tmp",
    }
    return subprocess.run(
        ["/usr/bin/env", *argv],
        cwd=cwd,
        env=environment,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


def problem(check: Check, result: subprocess.CompletedProcess[bytes]) -> str | None:
    out = result.stdout.decode("utf-8", "surrogateescape")
    if result.returncode != check.code:
        return f"exit {result.returncode}, expected {check.code}; stderr {result.stderr!r}"
    if result.stderr:
        return f"stderr {result.stderr!r}"
    if check.stdout is not None and out != check.stdout:
        return f"stdout {out!r}"
    if check.words is not None and tuple(out.split()) != check.words:
        return f"stdout {out!r}"
    if check.size is not None and len(result.stdout) != check.size:
        return f"{len(result.stdout)} bytes"
    if check.lines is not None:
        found = out.split("\n")
        if found.pop() != "" or len(found) != len(set(found)) or set(found) != check.lines:
            return f"lines {out!r}"
    return None


def main() -> int:
    version = run(["/usr/bin/grep", "--version"], Path("/")).stdout.decode().splitlines()[0]
    system = os.uname()
    print(f"{system.sysname} {system.release}; {version}")
    failed = 0
    with tempfile.TemporaryDirectory(prefix="form-check-") as name:
        root = Path(name)
        build(root)
        planned = checks(root, gnu_grep=version.startswith("grep (GNU grep)"))
        for check in planned:
            try:
                issue = problem(check, run(arguments(check), root))
            except subprocess.TimeoutExpired:
                issue = f"no result within {TIMEOUT_SECONDS} seconds"
            if issue is not None:
                failed += 1
                issue = issue.replace(str(root), "ROOT")
            print(f"{'ok  ' if issue is None else 'FAIL'} {check.label}: {check.promise}"
                  + ("" if issue is None else f" -- {issue}"))
    print(f"{len(planned)} checks, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
