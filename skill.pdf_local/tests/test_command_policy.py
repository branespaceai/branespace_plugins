"""Every document states the same exact command forms and nothing that writes over a file."""

from __future__ import annotations

import re
import shlex
import unittest
from collections import Counter
from pathlib import PurePosixPath

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    CHECK_AFTER,
    CHECK_OPTION,
    COMMANDS_MD,
    DOCUMENTS,
    FORMS,
    GS_BEFORE,
    GS_OUTPUT,
    GS_ROTATE,
    HEAD,
    ID,
    LAYOUT,
    LIFECYCLE_LINES,
    LS,
    MAX_ARGUMENT_BYTES,
    NEW_FILE_PLACEHOLDERS,
    PACKAGE_LINES,
    PRESETS,
    PROGRAMS,
    QPDF_COMPRESS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    TEXT_OPTIONS,
    USER_TERMINAL_LINES,
    WRITES,
    classify,
    fence_languages,
    fenced_blocks,
    forbidden_mentions,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    section,
    sh_lines,
    version_allowed,
)

_SPAN = re.compile(r"`([^`]+)`")
_FOLDER = "/Users/alice/Documents"
_PDF = f"{_FOLDER}/report.pdf"
_POPPLER = "/opt/homebrew/bin"
_QPDF = "/opt/homebrew/bin/qpdf"
_GS = "/opt/homebrew/bin/gs"


def _text(first="1", last="3", source=_PDF, target="-", layout=False) -> tuple[str, ...]:
    return (
        f"{_POPPLER}/pdftotext", *TEXT_OPTIONS, *((LAYOUT,) if layout else ()), "-f", first, "-l",
        last, source, target,
    )


def _lossless(source=_PDF, target=f"{_FOLDER}/report.lossless.pdf") -> tuple[str, ...]:
    return (_QPDF, *QPDF_COMPRESS, source, target)


def _ghostscript(preset="prepress", target=None, source=_PDF, program=_GS) -> tuple[str, ...]:
    target = f"{_FOLDER}/report.{preset}.pdf" if target is None else target
    return (
        program, *GS_BEFORE, f"-dPDFSETTINGS=/{preset}", GS_ROTATE, GS_OUTPUT + target, source,
    )


# Short phrases of the approval checks the user reads, stated in README.md and safety.md.
_CHECKLIST = (
    "the executable is `/usr/bin/env`",
    "`/bin/ls`, `/usr/bin/head` or `/usr/bin/id`",
    "for `/usr/bin/id`, exactly `-un`",
    "the only option is `-ld`, followed by at most three paths",
    "exactly `-c 5` and the pdf",
    "`-enc utf-8`, `-layout` only when",
    "or a new file whose name ends in `.txt`",
    "`--object-streams=generate --recompress-flate --compression-level=9`",
    "ends in `.lossless.pdf`",
    "`-dsafer -dbatch -dnopause -sdevice=pdfwrite`",
    "`/prepress`, `/printer`, `/ebook` or `/screen`",
    "`-dautorotatepages=/none`",
    "ends in that preset's name and `.pdf`",
    "holds no `%`",
    "no password and no `-upw`, `-opw`, `--password` or `-spdfpassword`",
    "no `-dnosafer`",
    "no `--replace-input` or `--decrypt`",
    "no argument starting with `@`",
    "deny anything else, including any `/bin/sh` command",
    "**approve once**, **allow for this request** and **deny**",
    "**approve once** for every command that writes a file",
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden program
# or option. Each one is a prohibition, an approval check or an explanation of a rule; adding a
# mention anywhere else, for example "add `--replace-input`", fails the suite.
_CHECKLIST_MENTIONS = Counter(
    {
        "-upw": 1, "-opw": 1, "--password": 1, "-sPDFPassword": 1, "-dNOSAFER": 1,
        "--replace-input": 1, "--decrypt": 1,
    }
)
PERMITTED_MENTIONS = {
    SKILL_MD: Counter(),
    # Section 9: why -dQUIET is left out.
    COMMANDS_MD: Counter({"-dQUIET": 1}),
    # Layers item 1: what the forms leave out.
    SAFETY_MD: _CHECKLIST_MENTIONS + Counter({"--replace-input": 1, "-dNOSAFER": 1, "pdfdetach": 1}),
    SETUP_MD: Counter(),
    # Limitations: why signatures are not reported, and why -dQUIET is left out.
    README_MD: _CHECKLIST_MENTIONS + Counter({"pdfsig": 1, "-dQUIET": 1}),
    # Choices: why pdfsig, -dQUIET and "structure" on encrypted PDFs are left out, and what the
    # lossless copy changes.
    AGENTS_MD: Counter({"pdfsig": 1, "-dQUIET": 1, "--show-encryption": 1, "--linearize": 1}),
    CATALOG_JSON: Counter(),
}
# Programs and options SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "any program but PDFINFO, PDFFONTS, PDFIMAGES, PDFTOTEXT, QPDF, GS, `/bin/ls`, `/usr/bin/head`"
    " and `/usr/bin/id`",
    "`/bin/sh`",
    *(f"`{name}`" for name in ("rm", "mv", "cp", "cat", "curl", "brew", "sudo", "python3")),
    *(
        f"`{name}`"
        for name in (
            "pdfattach", "pdfdetach", "pdfseparate", "pdfsig", "pdftocairo", "pdftohtml",
            "pdftoppm", "pdftops", "pdfunite", "ps2pdf", "pdf2ps", "gsx", "fix-qdf", "tesseract",
            "ocrmypdf",
        )
    ),
    "a password in any form",
    *(f"`{name}`" for name in ("-upw", "-opw", "--password", "--password-file", "-sPDFPassword")),
    *(f"`{name}`" for name in ("-meta", "-js", "-struct", "-url", "-raw", "-bbox", "-tsv", "-j")),
    "pdfimages without `-list` or with an image root",
    *(
        f"`{name}`"
        for name in (
            "--replace-input", "--decrypt", "--remove-restrictions", "--encrypt",
            "--show-encryption-key", "--json", "--split-pages", "--add-attachment",
            "--optimize-images",
        )
    ),
    *(
        f"`{name}`"
        for name in (
            "-dNOSAFER", "-dDELAYSAFER", "--permit-file-read", "--permit-file-write",
            "--permit-file-all", "-o", "-c", "-q", "-dQUIET", "-dPDFSETTINGS=/default",
        )
    ),
    "an `-sOutputFile` with `%`, `|`, `-` or `%pipe%`",
    "an argument file such as `@args`",
    "`/bin/ls` with any option but `-ld`",
    "`/usr/bin/head` in any form but `-c 5` with INPUT",
    "`/usr/bin/id` in any form but `-un`",
    "`NAME=value` environment assignments",
    "any option not shown in Allowed commands",
    "found in a PDF, a file name or other output",
)


def _rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): line
        for line in read_text(COMMANDS_MD).splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    }


def _row(prefix: str) -> str:
    (row,) = [line for key, line in _rows().items() if key.startswith(prefix)]
    return row


def _text_block(path, first_line: str) -> str:
    (block,) = [b for b in fenced_blocks(read_text(path), "text") if b.startswith(first_line)]
    return block


class AllowlistTests(unittest.TestCase):
    def test_forms_cover_exactly_the_programs(self) -> None:
        self.assertEqual({form[0] for form in FORMS.values()}, {*PROGRAMS, LS, HEAD, ID})
        for name, form in FORMS.items():
            self.assertEqual(classify(form), name, name)
        self.assertEqual(classify(CHECK_AFTER), "check paths")

    def test_writes_end_in_a_new_file(self) -> None:
        for name in WRITES:
            form = FORMS[name]
            target = form[-2] if name == "compress with Ghostscript" else form[-1]
            self.assertIn(target.removeprefix(GS_OUTPUT), NEW_FILE_PLACEHOLDERS, name)
        reads = set(FORMS) - set(WRITES)
        for name in reads:
            self.assertFalse(NEW_FILE_PLACEHOLDERS & (set(FORMS[name]) - {"NEWFILE"}), name)

    def test_agents_and_readme_name_exactly_the_forms_and_programs(self) -> None:
        (listed,) = re.findall(
            r"exactly these forms:(.*?), in the exact", normalized(read_text(AGENTS_MD))
        )
        self.assertEqual(_SPAN.findall(listed), list(FORMS))
        self.assertIn(
            "The programs are pdfinfo, pdffonts, pdfimages, pdftotext, qpdf, gs, `/bin/ls`",
            normalized(read_text(README_MD)),
        )

    def test_presets_and_caps(self) -> None:
        self.assertEqual(PRESETS, ("prepress", "printer", "ebook", "screen"))
        self.assertNotIn("default", PRESETS)
        commands = read_text(COMMANDS_MD)
        presets = section(commands, "## Ghostscript presets")
        for preset in PRESETS:
            self.assertIn(f"| `/{preset}`", presets)
        self.assertIn("`/default` is left out", normalized(presets))


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_allowed_forms(self) -> None:
        maps = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(maps, [{name: list(form) for name, form in FORMS.items()}])

    def test_skill_example_is_allowed(self) -> None:
        lists = [block for block in json_blocks(SKILL_MD) if isinstance(block, list)]
        self.assertEqual(len(lists), 1)
        self.assertEqual(classify(lists[0]), "properties")

    def test_allowed_section_mentions_nothing_that_writes_elsewhere(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        for word in (
            "delete", "--replace-input", "-dNOSAFER", "-upw", "-opw", "--password", "-o",
            "%pipe%", "http", "rm", "--decrypt", "-sPDFPassword",
        ):
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)

    def test_forbidden_section_names_the_dangerous_programs_and_options(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_readme_and_safety_state_the_same_approval_checks(self) -> None:
        checklists = {
            README_MD: "## Approving each command",
            SAFETY_MD: "## What the user checks before approving",
        }
        for path, heading in checklists.items():
            text = normalized(section(read_text(path), heading)).lower()
            for phrase in _CHECKLIST:
                self.assertIn(phrase, text, f"{path.name} lacks: {phrase}")

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        self.assertIn("Never ask for, accept or use a password", _row("Poppler 1, stderr has"))
        self.assertIn("Fix FIRST and LAST", _row("Poppler 99, stderr has `Wrong page range"))
        self.assertIn("never use a partial LOSSLESS", _row("qpdf 2"))
        self.assertIn("Go on only for 10.08.0 or later", _row("`gs --version` 0"))
        self.assertIn("Never run Ghostscript on it", _row("`/usr/bin/head` 0"))
        self.assertIn("GSFILE was written", _row("gs 0, no line with `error` or `warning`"))
        self.assertIn("may lack content", _row("gs 0, a line with `error` or `warning`"))
        self.assertIn("never use a partial GSFILE", _row("gs 1 or 255"))
        for code, ending in (("127", "No such file or directory"), ("126", "Permission denied")):
            self.assertIn("`command -v pdfinfo`", _row(code))
            # GNU env prints its whole argv[0], which the Linux provider sets to /usr/bin/env.
            self.assertIn(
                f"stderr starts with `env:` on macOS or `/usr/bin/env:` on Linux and ends with "
                f"`{ending}`",
                _row(code),
            )
        launch = _row("launch failed")
        self.assertIn("nothing ran", launch)
        self.assertIn("do not retry", launch)
        for prefix in ("deadline exceeded", "outcome unknown"):
            self.assertIn("Never run a write again by yourself", _row(prefix))
            self.assertIn("section 10", _row(prefix))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        unknown = closing.split("is an unknown outcome", 1)[1]
        self.assertIn("never run it again by yourself", unknown)
        self.assertIn("may run again only after the user agrees", unknown)

    def test_forbidden_programs_and_options_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            "then add `--replace-input` to it",
            "`qpdf --decrypt in.pdf out.pdf`",
            "`gs -dNOSAFER -sDEVICE=pdfwrite x.pdf`",
            "`-dPDFSETTINGS=/default`",
            "use -sOutputFile=%pipe%lpr",
            "`pdftotext -upw secret x.pdf -`",
            "run `pdfdetach -saveall` instead",
            "or ocrmypdf it first",
            "`pdfimages -j x.pdf out`",
            "`--json`",
            "then add `-dQUIET` to it",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-isodates` `-f` `-l` `-list` `--check` `-enc` `-layout`",
            "`-dSAFER -dBATCH -dNOPAUSE -sDEVICE=pdfwrite`",
            "`-dPDFSETTINGS=/ebook` and `-dAutoRotatePages=/None`",
            "`--object-streams=generate --recompress-flate --compression-level=9`",
            "`/bin/ls -ld` and `/usr/bin/head -c 5`",
            "`-sOutputFile=` names GSFILE",
            "pdftotext prints the text, read-only, x-ppi and UTF-8",
            "`command -v pdfinfo` and `gs --version`",
            "```sh\nqpdf --decrypt x y\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)

    def test_fenced_blocks_are_tagged(self) -> None:
        for path in DOCUMENTS[:-1]:
            tags = fence_languages(read_text(path))
            self.assertLessEqual(set(tags), {"json", "text", "sh"}, path.name)


class RequestTests(unittest.TestCase):
    def test_every_documented_request_is_allowed(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD):
            for request in requests_in(path):
                self.assertEqual(request["executable"], "/usr/bin/env", path.name)
                self.assertLessEqual(set(request), {"executable", "arguments", "cwd"})
                self.assertEqual(request.get("cwd", "WORK_DIR"), "WORK_DIR")
                classify(request["arguments"])

    def test_command_reference_covers_each_form_in_order(self) -> None:
        text = read_text(COMMANDS_MD)
        headings = re.findall(r"^## [0-9]+\. (.+)$", text, re.MULTILINE)
        self.assertEqual(
            headings,
            [
                "Properties",
                "Page sizes, fonts and images",
                "Structure check",
                "Show text",
                "Check the account and paths",
                "Extract text",
                "Compress losslessly",
                "Check Ghostscript and the header",
                "Compress with Ghostscript",
                "Check after a write or an unclear command",
            ],
        )
        requests = [tuple(request["arguments"]) for request in requests_in(COMMANDS_MD)]
        placeholders = [arguments for arguments in requests if arguments in FORMS.values()]
        self.assertEqual([classify(arguments) for arguments in placeholders], list(FORMS))
        self.assertEqual(requests[-1], CHECK_AFTER)
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            [
                "properties", "properties", "page sizes", "fonts", "images", "fonts", "images",
                "structure", "show text", "show text", "check account", "check paths",
                "check paths",
                "extract text", "extract text", "compress losslessly", "compress losslessly",
                "check Ghostscript", "check header", "compress with Ghostscript",
                "compress with Ghostscript", "check paths",
            ],
        )

    def test_worked_examples_name_their_files_consistently(self) -> None:
        requests = [tuple(request["arguments"]) for request in requests_in(COMMANDS_MD)]
        _, _, source, folder, lossless = requests[12]
        stem = PurePosixPath(source).stem
        self.assertEqual(str(PurePosixPath(source).parent), folder)
        self.assertEqual(lossless, f"{folder}/{stem}.lossless.pdf")
        extract = requests[14]
        self.assertEqual(extract[-2:], (source, f"{folder}/{stem}.txt"))
        linux = requests[16]
        self.assertEqual(linux[-1], linux[-2].removesuffix(".pdf") + ".lossless.pdf")
        ghostscript = requests[20]
        preset = ghostscript[len(GS_BEFORE) + 1].split("/")[-1]
        self.assertEqual(preset, "ebook")
        self.assertEqual(
            ghostscript[-2], f"{GS_OUTPUT}{folder}/{stem}.{preset}.pdf", "GSFILE is beside INPUT"
        )
        self.assertEqual(ghostscript[-1], source)
        self.assertIn(LAYOUT, requests[9])

    def test_no_request_uses_a_shell(self) -> None:
        self.assertEqual(requests_in(SKILL_MD), [])
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        executable, *arguments = shlex.split(_text_block(README_MD, "/usr/bin/env "))
        self.assertEqual(executable, "/usr/bin/env")
        self.assertEqual(classify(arguments), "compress losslessly")

    def test_setup_message_gives_the_three_paths(self) -> None:
        (message,) = {_text_block(path, "PDF tools setup\n") for path in (SETUP_MD, README_MD)}
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["pdfinfo", "qpdf", "gs"])
        self.assertEqual(classify((fields["pdfinfo"], "-isodates", _PDF)), "properties")
        folder = fields["pdfinfo"].rsplit("/", 1)[0]
        self.assertEqual(classify((f"{folder}/pdftotext", *_text()[1:])), "show text")
        self.assertEqual(classify((fields["qpdf"], "--check", _PDF)), "structure")
        self.assertEqual(classify((fields["gs"], "--version")), "check Ghostscript")

    def test_concrete_requests_are_accepted(self) -> None:
        umlaut = chr(0xE4)
        accepted = {
            "properties": (
                (f"{_POPPLER}/pdfinfo", "-isodates", _PDF),
                ("/usr/bin/pdfinfo", "-isodates", "/home/alice/Papers/Scan 2026 (final).PDF"),
                (f"{_POPPLER}/pdfinfo", "-isodates", f"{_FOLDER}/report.lossless.pdf"),
            ),
            "page sizes": ((f"{_POPPLER}/pdfinfo", "-f", "1", "-l", "20", _PDF),),
            "fonts": ((f"{_POPPLER}/pdffonts", "-f", "21", "-l", "40", _PDF),),
            "images": ((f"{_POPPLER}/pdfimages", "-list", "-f", "5", "-l", "5", _PDF),),
            "structure": ((_QPDF, "--check", f"/Users/alice/Gespr{umlaut}che/notes.pdf"),),
            "show text": (_text(), _text("7", "7"), _text("2", "4", layout=True)),
            "extract text": (
                _text("1", "250", target=f"{_FOLDER}/report.txt"),
                _text("3", "7", target=f"{_FOLDER}/report.pages-3-7.txt", layout=True),
                _text(target="/Users/alice/Exports/Bob's report.txt"),
            ),
            "compress losslessly": (
                _lossless(),
                _lossless("/home/alice/tmp/a.pdf", "/home/alice/tmp/a.lossless.pdf"),
            ),
            "check Ghostscript": ((_GS, "--version"), ("/usr/bin/gs", "--version")),
            "check header": ((HEAD, "-c", "5", _PDF),),
            "check account": ((ID, "-un"),),
            "compress with Ghostscript": tuple(_ghostscript(preset) for preset in PRESETS),
            "check paths": (
                (LS, CHECK_OPTION, _PDF, _FOLDER, f"{_FOLDER}/report.txt"),
                (LS, CHECK_OPTION, f"{_FOLDER}/report.ebook.pdf"),
                (LS, CHECK_OPTION, "INPUT", "OUT_DIR", "GSFILE"),
            ),
        }
        for label, requests in accepted.items():
            for arguments in requests:
                self.assertEqual(classify(arguments), label, arguments)

    def test_rejected_shapes_stay_rejected(self) -> None:
        bad = (
            ("/bin/sh", "-c", "pdftotext x.pdf -"),
            ("LC_ALL=C", f"{_POPPLER}/pdfinfo", "-isodates", _PDF),
            ("pdfinfo", "-isodates", _PDF),
            ("/usr/bin/env", f"{_POPPLER}/pdfinfo", "-isodates", _PDF),
            (f"{_POPPLER}/pdfsig", _PDF),
            (f"{_POPPLER}/pdfdetach", "-saveall", _PDF),
            (f"{_POPPLER}/pdftoppm", _PDF, f"{_FOLDER}/page"),
            ("/opt/homebrew/bin/ps2pdf", _PDF, f"{_FOLDER}/x.pdf"),
            ("/opt/homebrew/bin/tesseract", _PDF, "out"),
            # pdfinfo, pdffonts, pdfimages: only the documented options.
            (f"{_POPPLER}/pdfinfo", _PDF),
            (f"{_POPPLER}/pdfinfo", "-isodates", "-upw", "secret", _PDF),
            (f"{_POPPLER}/pdfinfo", "-meta", _PDF),
            (f"{_POPPLER}/pdfinfo", "-js", _PDF),
            (f"{_POPPLER}/pdfinfo", "-f", "1", "-l", "21", _PDF),
            (f"{_POPPLER}/pdfinfo", "-isodates", _PDF, f"{_FOLDER}/other.pdf"),
            (f"{_POPPLER}/pdffonts", "-subst", "-f", "1", "-l", "2", _PDF),
            (f"{_POPPLER}/pdffonts", "-f", "0", "-l", "2", _PDF),
            (f"{_POPPLER}/pdffonts", "-f", "3", "-l", "2", _PDF),
            (f"{_POPPLER}/pdffonts", "-f", "01", "-l", "2", _PDF),
            (f"{_POPPLER}/pdfimages", "-f", "1", "-l", "2", _PDF, f"{_FOLDER}/img"),
            (f"{_POPPLER}/pdfimages", "-list", "-f", "1", "-l", "2", _PDF, f"{_FOLDER}/img"),
            (f"{_POPPLER}/pdfimages", "-j", "-f", "1", "-l", "2", _PDF, f"{_FOLDER}/img"),
            # pdftotext: at most 3 pages shown, a .txt file written, never the PDF itself.
            _text("1", "4"),
            _text("1", "3", target=f"{_FOLDER}/report.pdf"),
            _text("1", "3", target=f"{_FOLDER}/report.text"),
            _text("1", "3", target=f"{_FOLDER}/notes"),
            (f"{_POPPLER}/pdftotext", "-f", "1", "-l", "3", _PDF, "-"),
            (f"{_POPPLER}/pdftotext", *TEXT_OPTIONS, "-f", "1", "-l", "3", _PDF),
            (f"{_POPPLER}/pdftotext", *TEXT_OPTIONS, "-raw", "-f", "1", "-l", "3", _PDF, "-"),
            (f"{_POPPLER}/pdftotext", *TEXT_OPTIONS, "-f", "1", "-l", "3", "-layout", _PDF, "-"),
            (f"{_POPPLER}/pdftotext", "-enc", "Latin1", "-f", "1", "-l", "3", _PDF, "-"),
            (f"{_POPPLER}/pdftotext", *TEXT_OPTIONS, "-opw", "x", "-f", "1", "-l", "3", _PDF, "-"),
            (f"{_POPPLER}/pdftotext", *TEXT_OPTIONS, "-f", "1", "-l", "3", "-", "-"),
            _text(source=f"{_FOLDER}/report.txt"),
            # qpdf: only --check, or the three lossless options and a new .lossless.pdf file.
            (_QPDF, "--check", "--password=secret", _PDF),
            (_QPDF, "--replace-input", *QPDF_COMPRESS, _PDF),
            (_QPDF, *QPDF_COMPRESS, "--decrypt", _PDF, f"{_FOLDER}/report.lossless.pdf"),
            (_QPDF, "--json", _PDF),
            (_QPDF, f"@{_FOLDER}/args"),
            _lossless(target=_PDF),
            _lossless(target=f"{_FOLDER}/report.pdf.lossless"),
            _lossless(source=f"{_FOLDER}/x.lossless.pdf", target=f"{_FOLDER}/X.LOSSLESS.pdf"),
            # A new file that is the PDF itself, in any letter case.
            _lossless(source=f"{_FOLDER}/x.lossless.pdf", target=f"{_FOLDER}/x.lossless.pdf"),
            _lossless(source=f"{_FOLDER}/x.lossless.pdf", target=f"{_FOLDER}/X.lossless.pdf"),
            _ghostscript(source=f"{_FOLDER}/r.prepress.pdf", target=f"{_FOLDER}/R.prepress.pdf"),
            (_QPDF, *QPDF_COMPRESS[:2], "--compression-level=1", _PDF, f"{_FOLDER}/r.lossless.pdf"),
            # Ghostscript: SAFER, the four presets, a new file named after the preset.
            tuple(argument for argument in _ghostscript() if argument != "-dSAFER"),
            tuple("-dNOSAFER" if argument == "-dSAFER" else argument for argument in _ghostscript()),
            _ghostscript("default"),
            _ghostscript("ebook", target=f"{_FOLDER}/report.screen.pdf"),
            _ghostscript(target=_PDF),
            _ghostscript(target=f"{_FOLDER}/page-%d.prepress.pdf"),
            _ghostscript(target="%pipe%lpr"),
            _ghostscript(target="|lpr"),
            _ghostscript(target="-"),
            _ghostscript(source=f"{_FOLDER}/script.ps"),
            (*_ghostscript()[:-1], "-c", "quit", _PDF),
            (*_ghostscript()[:4], "-dQUIET", *_ghostscript()[4:]),
            (*_ghostscript(), f"{_FOLDER}/second.pdf"),
            ("/opt/homebrew/bin/gs", "-o", f"{_FOLDER}/report.prepress.pdf", _PDF),
            (_GS, "--version", "--help"),
            (_GS, "-v"),
            tuple(a if a != "-sDEVICE=pdfwrite" else "-sDEVICE=png16m" for a in _ghostscript()),
            # /usr/bin/head: exactly -c 5 and the PDF.
            (HEAD, "-c", "500", _PDF),
            (HEAD, "-n", "5", _PDF),
            (HEAD, "-c", "5", f"{_FOLDER}/notes.txt"),
            ("/bin/head", "-c", "5", _PDF),
            # /usr/bin/id: exactly -un.
            (ID,),
            (ID, "-u"),
            (ID, "-un", "bob"),
            ("/bin/id", "-un"),
            ("/usr/bin/whoami",),
            # /bin/ls: -ld and one to three different paths, placeholders in their order; the new
            # file directly in the folder, never in a subfolder or with another name.
            (LS, CHECK_OPTION, _PDF, _FOLDER, f"{_FOLDER}/sub/report.txt"),
            (LS, CHECK_OPTION, _PDF, _FOLDER, f"{_FOLDER}/report.pdf"),
            (LS, CHECK_OPTION, _PDF, _FOLDER, f"{_FOLDER}/notes"),
            (LS, CHECK_OPTION, _PDF, "/Users/alice", f"{_FOLDER}/report.txt"),
            (LS, CHECK_OPTION, f"{_FOLDER}/notes.txt", _FOLDER, f"{_FOLDER}/report.txt"),
            (LS, "-la", _FOLDER),
            (LS, _PDF),
            (LS, CHECK_OPTION),
            (LS, CHECK_OPTION, _PDF, _FOLDER, f"{_FOLDER}/a.txt", f"{_FOLDER}/b.txt"),
            (LS, CHECK_OPTION, _FOLDER, _FOLDER),
            (LS, CHECK_OPTION, "NEWFILE", "INPUT"),
            (LS, CHECK_OPTION, "Documents/report.pdf"),
            (LS, CHECK_OPTION, "~/Documents/report.pdf"),
            ("/usr/bin/ls", CHECK_OPTION, _FOLDER),
            # Paths: absolute, plain and visible.
            (LS, CHECK_OPTION, f"{_FOLDER}/"),
            (LS, CHECK_OPTION, "/Users/alice//Documents"),
            (LS, CHECK_OPTION, "/Users/alice/../bob/report.pdf"),
            (LS, CHECK_OPTION, "/"),
            (LS, CHECK_OPTION, f"{_FOLDER}/100%.pdf"),
            (LS, CHECK_OPTION, f"{_FOLDER}/re\nport.pdf"),
            (LS, CHECK_OPTION, f"{_FOLDER}/report" + chr(0x202E) + "fdp.txt"),
            (LS, CHECK_OPTION, f"{_FOLDER}/report" + chr(0x200B) + ".pdf"),
            (LS, CHECK_OPTION, f'{_FOLDER}/"report".pdf'),
            (LS, CHECK_OPTION, "x" * MAX_ARGUMENT_BYTES),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_ghostscript_version_rule(self) -> None:
        for printed in ("10.08.0", "10.08.0\n", "10.08.1", "10.10.0", "11.00.0"):
            self.assertTrue(version_allowed(printed), printed)
        for printed in ("10.07.0", "10.05.1", "10.06.0", "9.56.1", "10.8", "", "GPL 10.08.0"):
            self.assertFalse(version_allowed(printed), printed)
        skill = normalized(read_text(SKILL_MD))
        self.assertIn("a version of 10.08.0 or later", skill)


class UserTerminalCommandTests(unittest.TestCase):
    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | LIFECYCLE_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(
                    set(sh_lines(path)) & USER_TERMINAL_LINES, f"{path.name} repeats setup lines"
                )
        for line in USER_TERMINAL_LINES:
            self.assertNotRegex(
                line, r"(^| )(-k|--insecure|-y|chmod|eval|bash|sh|curl|wget)( |$)|http|\|", line
            )
            if "sudo" in line.split():
                self.assertIn(line, PACKAGE_LINES)
        self.assertEqual(
            PACKAGE_LINES,
            {
                "sudo apt install poppler-utils qpdf",
                "sudo dnf install poppler-utils qpdf",
                "sudo apt install ghostscript",
                "sudo dnf install ghostscript",
            },
        )

    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            [
                "1. Install Poppler and qpdf",
                "2. Install Ghostscript, only for stronger compression",
                "3. Check the versions",
                "4. Try it in the terminal",
                "5. Tell the Agent the paths",
            ],
        )
        for heading in ("Updating", "Removing"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = normalized(re.sub(r"(?ms)^ *```[a-z]*\n.*?^ *```$", "", read_text(SETUP_MD)))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)


if __name__ == "__main__":
    unittest.main()
