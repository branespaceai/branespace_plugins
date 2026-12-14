# AGENTS.md - Local PDF tools skill (Poppler, qpdf, Ghostscript)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/pdf-local/` and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`; computer commands by ADR-122. Read the
   Core `.github/SECURITY.md` before changing anything about trust,
   egress, external effects or computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. `skill.whisper` (a local program), `skill.github`
   (document set and tests) and the held `skill.adobe_pdf` (the three
   jobs) are the patterns this one follows; none of them is authority.

## Scope (from the owner's brief of 2026-12-06)

The held `skill.adobe_pdf` uploads every PDF to Adobe. This skill does the
same three jobs on the user's own computer with open-source tools the user
installs: properties, text, and a smaller copy. It never overwrites, moves
or deletes a file, never uses the network and never downloads or installs
anything. Version 0.1.0; not yet run on real PDFs, because Poppler, qpdf
and Ghostscript are not installed where it was written.

## Choices made for that scope

Each choice names its evidence; sources are listed in README.md, all read
on 2026-12-06. Core references are to the snapshot of Core main 531414658.

- **Exactly these forms.** The skill runs exactly these forms:
  `properties`, `page sizes`, `fonts`, `images`, `structure`,
  `show text`, `check account`, `check paths`, `extract text`,
  `compress losslessly`,
  `check Ghostscript`, `check header`, `compress with Ghostscript`, in the
  exact argument order SKILL.md shows, through `/usr/bin/env`, the only
  executable the Web Shell computer plan admits (ADR-122; Core's
  `computer_executions/approvals/shell_selection.py`). Options come from
  the Debian manual pages of poppler-utils 26.11.0-3, qpdf's manual and
  Ghostscript's `Use.html` and `VectorDevices.html`.
- **Programs.** The user gives the paths of pdfinfo, qpdf and `gs`; the
  other three Poppler programs come from pdfinfo's folder, where Debian's
  `poppler-utils` file list and Homebrew's single `bin` folder put them.
  Program folder names are ASCII only, so that a look-alike letter cannot
  hide a different program in the approval dialog.
- **No new file over an old one.** pdftotext, qpdf and Ghostscript
  overwrite their output (Poppler's `TextOutputDev.cc` opens the text file
  with `wb`; neither qpdf's nor Ghostscript's documentation offers a
  refusal), so each write follows a `/bin/ls -ld` check in the same Run,
  as in `skill.whisper`. `-ld` is not rewritten into Core's guarded folder
  listing, which accepts only options from `1aAbphlrSt`
  (`approval/folder_listing.py`). pdftotext writes `file.txt` beside the
  PDF when no output is named (its manual page), so "extract text" always
  names TEXTFILE. New names carry what made them: `.txt`, `.lossless.pdf`,
  `.prepress.pdf` and the other presets; a STEM the user chooses holds no
  `/`, so that NEWFILE lies directly in the folder the check lists (review
  of 2026-12-06).
- **Only the account's own folders** (review of 2026-12-06). All three
  writers follow a link at the output name, and Ghostscript creates its
  output as soon as it starts (`pdf_open` in `devices/vector/gdevpdf.c`).
  Another account that can write to OUT_DIR could put a link at NEWFILE
  while the user approves the write. So `check account`
  (`/usr/bin/id -un`) runs before the first write, and the `/bin/ls -ld`
  line of OUT_DIR must show that account as owner and no `w` as the
  mode's 6th or 9th character. An access control list (`+`) and the
  folders above OUT_DIR stay unchecked; the documents say so. `/proc`
  joined the refused folders, because `/proc/self/root` and
  `/proc/self/cwd` lead into any folder, including `/tmp` and Core's
  per-turn folder.
- **Output caps.** The Agentic Engine passes a command's whole output to
  the model (`settled_context.py`), and Core cuts each stream at 786,432
  bytes (ADR-122). So "show text" covers at most 3 pages, the page-range
  listings at most 20 pages, a reply quotes at most about 3,000 characters
  of document text, and "extract text" prints nothing. These caps count
  pages, not bytes: a crafted page can hold far more text, and pdfinfo
  prints metadata strings whole (`printInfoString` in `pdfinfo.cc`), so a
  crafted PDF can make any command, "properties" included, fill the output
  limit. No allowed form can cut another program's output short, so the
  description, the catalog, SKILL.md's Properties section, safety.md and
  README.md state that limit (review of 2026-12-06).
- **Passwords.** A PDF that needs a password makes pdfinfo exit 1 with
  `Incorrect password` (`SecurityHandler.cc`, after trying an empty
  password). The skill stops there and never takes a password, because a
  command's arguments are visible to other processes, the approval dialog
  and the model provider. "structure" runs only when `Encrypted:` is
  `no`: qpdf's manual says that `--check` includes the output of
  `--show-encryption`, which shows the user password of older encryption
  formats when the owner password is given, as an empty one is (review of
  2026-12-06).
- **Ghostscript gates.** Only on request; only at 10.08.0 or later, checked
  with `gs --version`, which prints the version alone (`psi/imainarg.c`,
  `base/gsmisc.c`); only on a file whose first five bytes are `%PDF-`,
  because `pdf_main.ps` runs a file as PostScript when `%!PS` comes before
  `%PDF-` in its first 1023 bytes or `%PDF-` is missing; `-dSAFER` named
  although it is the default since 9.50 (`Use.html`); no `%` in any path,
  because `-sOutputFile` reads `%d` as a page template and `%pipe%` as a
  pipe (`Use.html`); `-dAutoRotatePages=/None`, which overrides the
  preset (`gs_pdfwr.ps`: "Don't override parameters defined on the command
  line"); no `-dQUIET`, because under it the PDF interpreter does not
  report that a file had errors that were repaired or ignored
  (`pdfi_report_errors` in `pdf/ghostpdf.c`). Presets are described from
  `gs_pdfwr.ps`, which contradicts the documentation's table on
  downsampling for `/printer` and `/prepress` and on `EmbedAllFonts` for
  `/screen`. `/ebook` and `/screen` set `NeverEmbed` to the 14 standard
  fonts (source, and the documentation's note 11). `/prepress` sets
  `CannotEmbedFontPolicy` to `/Error` and the others to `/Warning`, but
  the documentation's note 0 says that this parameter "currently has no
  effect", and at the tag `ghostpdl-10.08.0` no file of `devices/vector`,
  `pdf` or `Resource/Init` acts on it: `gdevpsdp.c` only stores and
  reports it, and `gs_pdfwr.ps` passes it on unchanged. So `/prepress`
  stays the default: it keeps the most quality and, unlike `/ebook` and
  `/screen`, also embeds the 14 standard fonts.
  Exit codes 0, 1 and 255 come from `psi/gs.c`; temporary files named
  `gs_` in `TMPDIR` from `base/gp_unifs.c`.
- **Lossless default.** qpdf's `--object-streams=generate`,
  `--recompress-flate` and `--compression-level=9` (manual) rewrite the
  file without changing what it shows; qpdf is "content-preserving", and
  its exit codes 0, 2 and 3 are documented. The copy is not linearized
  unless `--linearize` is given (manual), has PDF version 1.5 or later,
  and stops conforming to PDF/A-1, whose rule 6.1.4-3 forbids the
  cross-reference streams that object streams need (veraPDF); the
  documents say so (review of 2026-12-06).
- **Branespace's per-turn folders.** Core prepares
  `agent-session-workspaces/<turn>/inputs`, `work` and `outputs`
  (`sessions/context/operation_workspace.py`), runs computer commands in
  `work` and checks what `inputs` and `outputs` hold
  (`function_tool_context.py`); the Agentic Engine tells the model about
  them (`model_context.py`). The skill never reads or writes there, and
  asks for the path of a PDF on disk instead of using an attachment, which
  the Engine already sends to the model (`runtime.py`).
- **Folders others can fill.** The curl skills' refusal of folders that
  other accounts or removable disks can fill applies to every program, PDF
  and output folder, in any letter case, together with the refusal of `.`
  and `..` parts, `//`, a trailing `/`, quote pairs and hidden characters.
- **Scanned pages.** A guess from `pdfimages -list`'s `width`, `height`,
  `x-ppi` and `y-ppi` (manual page) against each page's size from
  `pdfinfo -f -l`, and from pdffonts listing no font for the range.
- **Signatures.** Not reported: `pdfsig` checks certificate revocation
  online by default (manual page).
- **Approvals.** The Web Shell offers "Approve once", "Allow for this
  request" and "Deny" (`shell/web/src/modules/agentic/workspace/view.ts`);
  the three writes ask for "Approve once", as in `skill.whisper`.
- **Licences.** Homebrew lists Poppler as GPL-2.0-only or GPL-3.0-only,
  qpdf as Apache-2.0 and Ghostscript as AGPL-3.0-or-later. Nothing is
  bundled.
- **Name.** The brief's display name "Local PDF tools (Poppler, qpdf,
  Ghostscript)" is kept: it names the tools the user must install.

## Owner decisions

These were decided in the build of 2026-12-06 and need the owner's review:

1. Ghostscript only at 10.08.0 or later, refusing distribution builds with
   older version numbers even when they carry backported fixes (Debian 13's
   10.05.1 still has CVE-2026-110133 and CVE-2026-112922 open). On most
   current distributions this leaves only the lossless copy unless
   Ghostscript comes from Homebrew.
2. No version floor for Poppler and qpdf; setup tells users of qpdf
   before 12.4.3 to update, but the skill does not check. Before 12.4.3,
   "structure" (`qpdf --check`) on a crafted 633-byte file can try to
   allocate about 11 to 26 GiB (GHSA-248r-xqc3-9538), and before 12.4.1
   it can loop until the 120-second limit (GHSA-32m2-2vwh-qvhw); most
   distributions ship older qpdf. A `qpdf --version` check before
   "structure" would close this at the cost of one more form.
3. No text from a PDF whose permissions say `copy:no`, although many
   Poppler builds would extract it.
4. No smaller copy of any encrypted PDF, even one that opens without a
   password.
5. No PDF attachments: the user names a file on disk. Writing results into
   Branespace's per-turn `outputs` folder, so that the Web Shell offers
   them as conversation files, is left out.
6. Ghostscript's `/default` preset is left out and `/prepress` is the
   default; the lossless qpdf copy is the overall default.
7. At most 3 pages of text per command and 20 pages per listing.
8. Windows is not supported, because a Windows conversation may run only
   Windows PowerShell commands, each approved on its own.
9. "structure" only for PDFs that are not encrypted, so that qpdf never
   prints a user password; encryption details come from pdfinfo.
10. New files only in a folder that the account owns and that neither its
    group nor other accounts can write, which rules out shared project
    folders even when their members are trusted.

## Repository invariants

- `plugin.json` and the `SKILL.md` frontmatter carry byte-identical `name`
  and `description`; `runtime_artifacts` lists exactly the four files under
  `skills/pdf-local/`.
- The skill is instructions only: no code, entrypoint, settings or
  capability.
- `tests/support.py` is the single test-side statement of the command
  policy; a change to an allowed form changes it, SKILL.md, commands.md,
  safety.md, README.md and this file together.
- Forbidden programs and options are named only where the tests allow it.
- The disclosures and refusal rules stay in the documents that readers
  and the Agent consult, pinned as short phrases, not sentences, by
  `tests/test_disclosures.py` and `tests/test_repository_hygiene.py`: the
  PDF stays on the computer, printed output goes to the model provider,
  document text is untrusted, no file is overwritten, no password is
  taken, the network is never used, Windows is not supported, and nothing
  has yet been run on real PDFs.
- Files are printable ASCII with LF endings, at most 1,000 lines each, at
  most 15 entries per folder; no folder below the root mixes files and
  folders.

## Verification

From this folder, with `BRANESPACE_CORE` naming a Core checkout:

```sh
env PYTHONPATH="$BRANESPACE_CORE:." PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

Then, from the repository root, `python3 .github/check_catalog.py`. Core's
virtual environment may have no ruff; use one on `PATH`. Without PyYAML
the checks that use Core's frontmatter parser skip. The tests read only
this folder and Core's validators; none runs pdfinfo, qpdf, Ghostscript,
`ls`, `head` or `id`, or reads a PDF. Live checks are manual, by the user, with
their own installs and PDFs. Report exactly what was and was not run, and
on which systems.
