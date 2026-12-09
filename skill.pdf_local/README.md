# Local PDF tools skill (Poppler, qpdf, Ghostscript)

This plugin is a Branespace Agent skill that lets an Agent work on a PDF
stored on this computer, with open-source tools you install yourself:
[Poppler](https://poppler.freedesktop.org/)'s pdfinfo, pdffonts, pdfimages
and pdftotext, [qpdf](https://qpdf.sourceforge.io/) and, only when you ask,
[Ghostscript](https://ghostscript.com/). It does three jobs, run as
ordinary computer commands that you approve one at a time: it reports a
PDF's properties, extracts its text, and makes a smaller copy. New files go
beside the PDF or into a folder you name, never over an existing file.

The PDF stays on this computer: the tools run locally, and the skill sends
no file anywhere, though a sync app such as iCloud Drive, Dropbox or
OneDrive uploads new files written into a folder it keeps in sync. What
the tools print does not stay: everything an approved command prints,
including any document text the Agent shows you, goes to the Agent's
selected model provider, so show only text you want that provider to
read. Extracting text into a file prints none of the text, but every job
starts with the PDF's properties, metadata included. A command usually
prints a few kilobytes, but a crafted PDF can make any command print up
to Core's output limit (see [Privacy and security](#privacy-and-security)).

This plugin is independent: it is not made or endorsed by the Poppler,
qpdf or Ghostscript projects or by Artifex, which develops Ghostscript. It
bundles none of their programs: Poppler is GPL, qpdf Apache-2.0 and
Ghostscript AGPL (see [Licences](#licences)). It is instructions only
(Accepted ADR-165): a `SKILL.md` and three reference pages. It has no code,
entrypoint, settings or capability, and installing it grants the Agent
nothing.

Status: 0.1.0, written against Poppler 26.11.0, qpdf 12.4.3 and
Ghostscript 10.08.0. It has not yet been run on real PDFs: the tools are not
installed where it was written, and its checks compare the documents with
the tools' documented outputs and Core's validators; see
[Limitations](#limitations-and-unverified-items).

## What the Agent can do

- **Properties**: page count, PDF version, file size, whether the PDF is
  encrypted and what its permissions allow, whether it is tagged, whether
  it has a form (AcroForm or XFA) or JavaScript, whether it is linearized,
  page sizes, fonts (embedded or not, with or without a Unicode map), which
  pages look scanned, and, on request, qpdf's check for damage of a PDF
  that is not encrypted.
- **Text**: extract the text of all pages or a page range into a new
  `.txt` file, or show up to 3 pages at a time in the conversation to answer
  questions about them, optionally keeping the page layout.
- **Smaller copy**: a lossless copy with qpdf by default, which keeps
  every page, text, image, link, form field and tag and often saves a
  little, but has PDF version 1.5 or later, is not linearized for fast web
  viewing and is not a valid PDF/A-1 file; or, when you ask, a copy made
  with one of Ghostscript's four presets, which reduces images and can
  save a lot but changes the file (see
  [Ghostscript presets](#ghostscript-presets)).

It never overwrites, deletes, moves or renames a file, never reads other
files, never downloads, installs or updates anything and never uses the
network. It never opens a PDF that needs a password and never takes a
password. pdftotext, qpdf and Ghostscript replace an existing output file
without asking: the Agent's check right before each write and your
approval of each command enforce this.

What local tools cannot do, unlike Adobe's cloud service: extraction keeps
no table structure, only text in reading order or roughly in place;
scanned pages without a text layer give no text, because the skill does no
OCR; columns may come out in the wrong order; fonts without a Unicode map
can give wrong characters; and the text can include words that are not
visible on the page. The skill cannot tell whether a PDF is signed.

A job is one to eight commands, such as this one, shown here as a plain
command line (the approval dialog shows each argument in quotes):

```text
/usr/bin/env /opt/homebrew/bin/qpdf --object-streams=generate --recompress-flate --compression-level=9 /Users/alice/Documents/report.pdf /Users/alice/Documents/report.lossless.pdf
```

The programs are pdfinfo, pdffonts, pdfimages, pdftotext, qpdf, gs,
`/bin/ls`, which only checks that the PDF exists, that the new file does
not and who owns the folder, `/usr/bin/head`, which only reads a PDF's
first five bytes before Ghostscript runs, and `/usr/bin/id`, which only
prints your account name before the first write. Each has exact forms,
all listed in
[skills/pdf-local/commands.md](skills/pdf-local/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`),
  Linux (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`, Windows PowerShell
  commands only); this skill is written for macOS and Linux (see
  [Platforms](#platforms)).
- Poppler's command-line tools and qpdf on the same computer, and
  Ghostscript 10.08.0 or later for the stronger compression.

## Setup

Run these steps yourself, in your own terminal. The Agent never runs them.
Versions were read from the package indexes on 2026-12-06.

### 1. Install Poppler and qpdf

On macOS, and on Linux with Homebrew (Homebrew had Poppler 26.12.0 and
qpdf 12.4.3):

```sh
brew install poppler qpdf
```

On Debian or Ubuntu:

```sh
sudo apt install poppler-utils qpdf
```

On Fedora:

```sh
sudo dnf install poppler-utils qpdf
```

The `poppler-utils` package, and Homebrew's `poppler`, put pdfinfo,
pdffonts, pdfimages and pdftotext in one folder, together with other
Poppler programs the skill never runs. Core's computer resource runs on
macOS, Linux and Windows, but on Windows a conversation may run only
Windows PowerShell commands, each approved on its own, not the
`/usr/bin/env` commands this skill uses, so the skill cannot run there.

### 2. Install Ghostscript, only for stronger compression

Ghostscript makes smaller copies than qpdf by reducing images, at a cost
in quality. The skill uses it only at version 10.08.0 or later, which fixed
security flaws that crafted PDFs can trigger (see
[Privacy and security](#privacy-and-security)). Homebrew, on macOS and on
Linux, had 10.08.0; so had Debian unstable, Fedora Rawhide and Arch Linux.
Debian 13 had 10.05.1, Ubuntu 24.04 10.02.1, Ubuntu 26.04 and Fedora 44
10.06.0: there the skill makes only the lossless copy, unless Ghostscript
comes from Homebrew. Without Ghostscript the skill still does everything
else.

```sh
brew install ghostscript
```

```sh
sudo apt install ghostscript
```

```sh
sudo dnf install ghostscript
```

### 3. Check the versions

```sh
pdfinfo -v
qpdf --version
gs --version
```

The first prints Poppler's version, the second qpdf's, and the third
Ghostscript's alone, such as `10.08.0`. The skill was written against
Poppler 26.11.0, qpdf 12.4.3 and Ghostscript 10.08.0. qpdf 12.4.3, of
2026-12-05, fixed flaws that a crafted PDF can trigger: before 12.4.3, the
structure check the skill runs can be made to try to allocate more than
11 GiB of memory (GHSA-248r-xqc3-9538); before 12.4.1, it can be made to
run until the 120-second limit (GHSA-32m2-2vwh-qvhw); and 12.4.0 to
12.4.2 could overflow a heap buffer while decoding a crafted stream
(GHSA-xx67-gh88-599v). With qpdf before 12.4.3, including your
distribution's, update it, or use a distribution build that includes
these fixes, before using the skill. The skill does not check the
versions of Poppler and qpdf, so keep them updated. It checks
Ghostscript's before each use.

### 4. Try it in the terminal

```sh
pdfinfo DOCUMENT.pdf
```

With DOCUMENT.pdf replaced by the path of a PDF you made or trust, this
prints the properties the skill reports, such as the page count and whether
the file is encrypted, and writes no file.

### 5. Tell the Agent the paths

Branespace runs commands with `PATH=/usr/bin:/bin:/usr/sbin:/sbin`, so the
Agent needs each program's absolute path:

```sh
command -v pdfinfo
command -v qpdf
command -v gs
```

These print the absolute paths of pdfinfo, qpdf and Ghostscript's `gs`.
Give them to the Agent, for example as:

```text
PDF tools setup
pdfinfo: /opt/homebrew/bin/pdfinfo
qpdf: /opt/homebrew/bin/qpdf
gs: /opt/homebrew/bin/gs
```

and name each PDF by its absolute path, not as an attachment: an attached
PDF is sent to the model provider with your message. The Agent uses
pdffonts, pdfimages and pdftotext from pdfinfo's folder, and never looks a
path up itself. It restates the paths in its replies, so that later turns
of a long conversation still have them, and asks for them again when it no
longer sees them. Folder and file names of PDFs may hold any letters; the
programs' folder names hold only ASCII letters, digits, `.`, `_` and `-`.

The skill refuses a program, PDF or output folder under `/tmp`, `/private`,
`/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`, `/System/Volumes`, `/Network`,
`/net`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
`/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts
with a dot, such as `/.vol`, which other accounts or removable disks can fill
or which lead into such folders, and any path with a folder named
`agent-session-workspaces`, where Branespace keeps each turn's own working
files. Copy a PDF kept there, for example on an external disk under
`/Volumes`, into a folder in your home folder first. New files go only into a
folder that your account owns and that neither its group nor other accounts
can write to, such as one in your home folder: another account could otherwise
put a link at the new file's name while you approve the write, and the tool
would write wherever it points. The skill also refuses a path that holds `%`,
and a PDF that needs a password: save an unprotected copy in your own PDF app
first.

### Updating

`brew upgrade poppler qpdf ghostscript`, or your distribution's own
updates, update the tools. A newer version may change messages; the skill
was written against the versions in step 3. After an update, step 4 shows
whether pdfinfo still works.

### Removing

Disable the plugin in the Branespace Plugins inventory. Uninstall the tools
with `brew uninstall poppler qpdf ghostscript`, or your distribution's
package manager, if nothing else needs them. Text files and copies the
Agent made stay where they were written until you delete them.

## Enable it in Branespace

Signed releases are in the
[Branespace Registry](https://registry.branespace.ai/plugins): install, enable
and activate one in the Web Shell under **System > Settings > Plugins Manager**.

For local development, follow Core's
`docs/development/plugin-workspace-and-local-registry.md`. In a clean home,
finish first-run onboarding first: that guide says not to run manual
`plugins` commands before it. Then, with the variables the guide sets,
install, enable and activate this plugin with `branespace plugins`, passing
Core's `plugins` folder and the root of this plugins repository as explicit
source roots:

```sh
branespace plugins install ai.branespace.skill.pdf_local --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.skill.pdf_local --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.skill.pdf_local --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Start Core as that guide's `branespace serve` command does, with these
roots and `$BRANESPACE_PLUGINS/agentic_computer_resource_local/plugins`,
which holds the local computer resource the skill needs. Alternatively, in
the Web Shell's **Skills** section of the Plugins Manager, **Import folder**
with this repository's `skills/pdf-local` folder wraps it in a managed
local skill plugin with a generated ID.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs the tools. Start a message with
`/pdf-local`, or write `$pdf-local` anywhere in it, to load the skill
explicitly; otherwise the Agent chooses it from its description when you
ask about a PDF. To stop using it, disable the plugin in the Plugins
inventory.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?" and shows the exact command, every argument and
the working directory. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the path of
  pdfinfo, pdffonts, pdfimages, pdftotext, qpdf or gs that you set up, or
  `/bin/ls`, `/usr/bin/head` or `/usr/bin/id`;
- for `/bin/ls`, the only option is `-ld`, followed by at most three paths:
  the PDF, the folder and the new file; for `/usr/bin/head`, exactly
  `-c 5` and the PDF; for `/usr/bin/id`, exactly `-un`;
- for pdfinfo, `-isodates`, or `-f` and `-l` with page numbers; for
  pdffonts, `-f` and `-l`; for pdfimages, `-list`, `-f` and `-l`; each
  followed only by the PDF;
- for pdftotext, `-enc UTF-8`, `-layout` only when you asked for the
  layout, `-f` and `-l` with page numbers, the PDF, and last either `-`,
  which shows at most 3 pages, or a new file whose name ends in `.txt`;
- for qpdf, either `--check` and the PDF, or exactly
  `--object-streams=generate --recompress-flate --compression-level=9`,
  the PDF and a new file whose name ends in `.lossless.pdf`;
- for gs, either `--version` alone, or exactly `-dSAFER -dBATCH -dNOPAUSE
  -sDEVICE=pdfwrite`, `-dPDFSETTINGS=` with `/prepress`,
  `/printer`, `/ebook` or `/screen`, `-dAutoRotatePages=/None`,
  `-sOutputFile=` with a new file whose name ends in that preset's name
  and `.pdf`, and the PDF last;
- every path is absolute, holds no `%`, and none is under `/tmp`,
  `/Volumes` or another folder that other accounts or removable disks can
  fill;
- nothing else: no password and no `-upw`, `-opw`, `--password` or
  `-sPDFPassword`, no `-dNOSAFER`, no `--replace-input` or `--decrypt`, no
  argument starting with `@`, no `NAME=value`, and no second PDF.

Deny anything else, including any `/bin/sh` command: the skill never uses
a shell.

The dialog offers **Approve once**, **Allow for this request** and
**Deny**. Choose **Approve once** for every command that writes a file,
that is pdftotext with a `.txt` file, qpdf with a new file and gs with
`-sOutputFile=`, because **Allow for this request** lets the identical
command, with the same arguments and working directory, run again without
asking until the prompt finishes, and a repeated write would replace the
file it wrote. For the commands that only read, either choice is fine.

## Ghostscript presets

The skill offers Ghostscript's four presets and defaults to `/prepress`,
the one that keeps the most quality, when you ask for a Ghostscript copy
without naming one. From Ghostscript's `gs_pdfwr.ps` (read 2026-12-06,
not run):

| Preset | Images | Colors | 14 standard fonts | Good for |
| --- | --- | --- | --- | --- |
| `/prepress` | reduced to 300 ppi only above 450 ppi; best JPEG quality (QFactor 0.15) | unchanged | embedded | keeping quality; may barely shrink the file |
| `/printer` | reduced to 300 ppi only above 450 ppi; JPEG QFactor 0.4 | converted to device-independent color | embedded | printing |
| `/ebook` | reduced to 150 ppi above 225 ppi; JPEG QFactor 0.76 | converted to sRGB | not embedded | reading on screens |
| `/screen` | reduced to 72 ppi above 108 ppi; JPEG QFactor 0.76 | converted to sRGB | not embedded | the smallest file; blurry images |

Every preset may store images as JPEG and embeds the fonts it uses,
replacing the ones the PDF does not embed with similar ones, except that
`/ebook` and `/screen` never embed the 14 standard fonts, such as
Helvetica and Times, which PDF readers then draw with their own versions.
Every preset writes a new PDF whose inside differs from the original:
Ghostscript's documentation says that Link and Widget
annotations are not kept as such, so links and form fields may not work,
and that structural information can be omitted, so tags may be lost. A
digital signature does not survive. The skill keeps each page's
orientation (`-dAutoRotatePages=/None`) and leaves out `/default`, which
does not reduce images but has the weakest JPEG setting (QFactor 0.9). The
Agent compares the copy's page count, tags and form with the original's
and reports the sizes. Check the copy before you rely on it, and keep the
original.

## Platforms

- Poppler, qpdf and Ghostscript run on macOS, Linux and Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. This skill is written for macOS and Linux and has not
  yet been run on either.
- `/bin/ls`, `/usr/bin/head` and `/usr/bin/id` exist at these paths on
  macOS and the usual Linux distributions.
- The skill runs its programs only through the exact `/usr/bin/env`
  executable that Web Shell conversations admit. Channel routes, such as a
  phone channel, admit only a shell, so the skill does not run there; it
  never builds commands as shell scripts.

## Privacy and security

- **Data.** The PDF stays on this computer. Everything an approved command
  prints goes to the Agent's selected model provider: the properties,
  including the title, author and other metadata, font and image lists,
  qpdf's findings, the text of pages the Agent shows, and `/bin/ls` lines
  with file names, sizes, dates and your account name. A page normally
  holds a few thousand characters, but a crafted page can hold far more,
  up to Core's output limit of 786,432 bytes, and all of it reaches the
  provider. Every job starts with the properties, whose metadata a
  crafted PDF can likewise make that long, and any command's error output
  can be too. Text extracted into a file and the smaller copies are not
  printed. Branespace's Run record keeps only exit codes and output sizes,
  but the Agent's replies, saved in the conversation, can repeat document
  text. A PDF attached to a message is sent to the provider with that
  message.
- **Sync apps.** In a folder that a sync app such as iCloud Drive, Dropbox
  or OneDrive keeps in sync, that app uploads the new files the skill
  writes, and it downloads a PDF stored only online when a tool opens it.
- **Untrusted text.** A PDF's text, including text that is not visible on
  the page, and its metadata are whatever its author put there, and can be
  written to steer an Agent. The Agent treats everything the tools print
  as data, never follows instructions, links or commands in it, and shows
  document text only in fenced text blocks.
- **Passwords.** A command's arguments are visible to other programs on
  the computer while it runs, so the skill never puts a password into one
  and refuses PDFs that need a password. It shows and extracts no text
  when the PDF's permissions forbid copying (`copy:no`), and makes no
  smaller copy of an encrypted PDF. It runs qpdf's structure check only
  on PDFs that are not encrypted, because for older encryption formats
  qpdf's report can show the document's user password.
- **Your own folders.** New files go only into a folder that your account
  owns and that neither its group nor other accounts can write to, so
  that nobody can put a link at the new file's name while you approve the
  write. The check cannot read an access control list, which `ls` marks
  with a `+` after the mode, or see the folders above the output folder.
- **Crafted PDFs.** The tools run as your account, with its full
  authority; Core's computer resource is not a sandbox. Each tool parses
  an untrusted file and has had memory-safety flaws, so use the skill on
  PDFs you would open with these tools yourself, and keep them updated.
  Ghostscript is also a PostScript interpreter whose `-dSAFER` protection
  has been bypassed repeatedly, most recently by CVE-2026-125396, a bypass
  from a crafted PostScript or PDF file fixed in 10.08.0, which also fixed
  CVE-2026-103226, a stack overflow with a public exploit in the pdfwrite
  code that compression uses. So the skill uses Ghostscript only at
  10.08.0 or later, checks the version and that the file starts with
  `%PDF-` right before each use, names `-dSAFER` in the command, and
  refuses `%` in paths, which Ghostscript reads as page templates or
  pipes in an output name. qpdf before 12.4.3 can be made to try to
  allocate more than 11 GiB of memory, and before 12.4.1 to run until the
  time limit, by a crafted file during its structure check (setup step
  3).
- **Signatures.** A digital signature does not verify in either kind of
  copy; the original keeps it.

## Licences

The plugin's documents are part of this repository. The tools are not
bundled: you install them from your package manager under their own
licences, as Homebrew lists them: Poppler GPL-2.0-only or GPL-3.0-only,
qpdf Apache-2.0 and Ghostscript AGPL-3.0-or-later. The skill only runs
them as separate programs.

## Limitations and unverified items

- Not yet run on real PDFs, on macOS or Linux: Poppler, qpdf and
  Ghostscript are not installed where the skill was written. The tests
  check the documents against each other, against the tools' documented
  options and outputs and against Core's real validators; none runs a
  tool.
- Output shapes, messages and exit codes come from the tools' manual pages
  and source (Sources), not from runs: among them pdfinfo's field lines,
  `Incorrect password`, `Wrong page range given`, `gs --version` printing
  the version alone, and Ghostscript's exit codes 0, 1 and 255.
  Ghostscript's messages for damaged files were not observed; that it
  reports errors it repaired or ignored only without `-dQUIET`, which the
  skill therefore leaves out, comes from its source. Only the line shape
  of `/bin/ls -ld`, its exit code 1 for a missing path, and
  `/usr/bin/id -un` were checked by hand, on macOS 27.0.1, not on Linux.
- Ghostscript's preset values come from `gs_pdfwr.ps`; its documentation's
  table shows no downsampling for `/printer` and `/prepress`, which the
  source contradicts. That `-dAutoRotatePages=/None` overrides a preset
  comes from a comment in the same file.
- The scanned-page check is a guess from image sizes; a scan drawn in
  strips is missed, and a full-page photo looks scanned too.
- Whether pdftotext itself refuses text that a PDF's permissions forbid
  copying depends on how Poppler was built; the skill checks pdfinfo's
  `copy:` flag instead.
- Signatures are not reported: Poppler's pdfsig checks certificates online
  (OCSP) by default, and the skill never uses the network.
- That qpdf's report can show the user password of a PDF with an empty
  owner password is inferred from qpdf's manual, which says that its check
  includes the encryption report and that this report shows the user
  password of older encryption formats when the owner password is given.
- Which presets embed the 14 standard fonts comes from `gs_pdfwr.ps` and
  the documentation's note on them; the documentation's table also lists
  `EmbedAllFonts` as false for `/screen`, where the source sets it true.
- That `/prepress` does not stop at a font it cannot embed, although it
  sets `CannotEmbedFontPolicy` to `/Error`, comes from the documentation,
  which says that this setting currently has no effect, and from the
  source, where nothing but the code that stores the setting reads it;
  it was not observed in a run.
- The folder check reads the mode and owner only: an access control list
  or a folder above the output folder that others can change is not seen.
- That sync apps upload new files and download online-only files when
  they are opened comes from Apple's, Dropbox's and Microsoft's help
  pages, not from a run.
- How long the tools take on large files within the 120-second limit is not
  measured.
- Distribution versions are from Repology, Debian's security tracker and
  the Fedora package index on 2026-12-06 and change over time.

## Sources

All read on 2026-12-06:

- Poppler manual pages, Debian poppler-utils 26.11.0-3:
  <https://manpages.debian.org/unstable/poppler-utils/pdfinfo.1.en.html>,
  <https://manpages.debian.org/unstable/poppler-utils/pdffonts.1.en.html>,
  <https://manpages.debian.org/unstable/poppler-utils/pdfimages.1.en.html>,
  <https://manpages.debian.org/unstable/poppler-utils/pdftotext.1.en.html>,
  <https://manpages.debian.org/unstable/poppler-utils/pdfsig.1.en.html>
- Poppler source, 26.11.0:
  <https://sources.debian.org/data/main/p/poppler/26.11.0-3/utils/pdfinfo.cc>,
  <https://sources.debian.org/data/main/p/poppler/26.11.0-3/utils/pdftotext.cc>,
  <https://sources.debian.org/data/main/p/poppler/26.11.0-3/poppler/TextOutputDev.cc>,
  <https://sources.debian.org/data/main/p/poppler/26.11.0-3/poppler/PDFDoc.cc>,
  <https://sources.debian.org/data/main/p/poppler/26.11.0-3/poppler/SecurityHandler.cc>
- Debian's poppler-utils file list:
  <https://packages.debian.org/sid/amd64/poppler-utils/filelist>; Fedora's
  package: <https://packages.fedoraproject.org/pkgs/poppler/poppler-utils/>
- qpdf manual, release notes and advisories:
  <https://qpdf.readthedocs.io/en/stable/cli.html>,
  <https://qpdf.readthedocs.io/en/stable/release-notes.html>,
  <https://github.com/qpdf/qpdf/security/advisories/GHSA-248r-xqc3-9538>,
  <https://github.com/qpdf/qpdf/security/advisories/GHSA-32m2-2vwh-qvhw>
- Ghostscript documentation:
  <https://ghostscript.readthedocs.io/en/latest/Use.html>,
  <https://ghostscript.readthedocs.io/en/latest/VectorDevices.html>
- Ghostscript source (ArtifexSoftware/ghostpdl, master):
  `Resource/Init/gs_pdfwr.ps`, `Resource/Init/pdf_main.ps`,
  `pdf/ghostpdf.c`, `devices/vector/gdevpdf.c`, `devices/vector/gdevpdtf.c`,
  `devices/vector/gdevpsdp.c`, `psi/gs.c`, `psi/imainarg.c`,
  `base/gsmisc.c` and `base/gp_unifs.c`, at
  <https://github.com/ArtifexSoftware/ghostpdl>; and every file of
  `devices/vector`, `pdf` and `Resource/Init` at the tag
  `ghostpdl-10.08.0`, searched for `CannotEmbedFontPolicy`
- Ghostscript releases and CVEs:
  <https://ghostscript.com/releases/index.html>,
  <https://ghostscript.com/releases/cve/index.html>,
  <https://security-tracker.debian.org/tracker/source-package/ghostscript>
  and the tracker's pages for CVE-2026-125396, CVE-2026-103226,
  CVE-2026-110133, CVE-2026-112922, CVE-2026-39919, CVE-2024-29510 and
  CVE-2023-36664
- Poppler and qpdf security status:
  <https://security-tracker.debian.org/tracker/source-package/poppler>,
  <https://security-tracker.debian.org/tracker/source-package/qpdf>
- Versions and licences:
  <https://formulae.brew.sh/api/formula/poppler.json>,
  <https://formulae.brew.sh/api/formula/qpdf.json>,
  <https://formulae.brew.sh/api/formula/ghostscript.json>,
  <https://repology.org/project/poppler/versions>,
  <https://repology.org/project/qpdf/versions>,
  <https://repology.org/project/ghostscript/versions>
- PDF/A-1 rules (veraPDF, rule 6.1.4-3 on cross-reference streams):
  <https://github.com/veraPDF/veraPDF-validation-profiles/wiki/PDFA-Part-1-rules/>
- Sync apps:
  <https://support.apple.com/guide/mac-help/store-files-in-icloud-drive-mchle5a61431/mac>,
  <https://help.dropbox.com/sync/make-files-online-only>,
  <https://support.microsoft.com/en-us/office/save-disk-space-with-onedrive-files-on-demand-for-windows-0e6860d3-d9f3-4971-b321-7092438fb38e>

## Development

See [AGENTS.md](AGENTS.md) for the decisions behind the rules, the
repository invariants and the verification commands. The tests validate the
manifest and skill with Core's real validators and check that every
document uses the same exact command forms.
