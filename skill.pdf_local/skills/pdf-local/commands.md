# Command reference for this skill

Written against the manual pages and source of Poppler 26.11.0 (Debian's
poppler-utils 26.11.0-3), qpdf's manual for 12.4.3, Ghostscript 10.08.0's
documentation and source, and the manual pages of `/bin/ls`,
`/usr/bin/head` and `/usr/bin/id`, all read on 2026-12-06. None of these
commands has been run for this skill through Branespace, and the PDF tools
were not installed where it was written; only `/bin/ls -ld` and
`/usr/bin/id -un` were run by hand on macOS 27.0.1, to check the output
that section 5 describes. This page lists every command the skill may
run, in full, and nothing else. Any other command is forbidden.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument as the program.
- `arguments`: literal argv entries. No shell parses them, so spaces,
  quotes, `$`, `;` and `~` inside an argument are passed as they are, and a
  `~` is not the user's home folder.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR). Any other folder is refused. Every path in the arguments is
  absolute, so the working directory does not change what a command reads
  or writes.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input.
Never add `NAME=value` arguments: `/usr/bin/env` would pass them to the
program as settings.

Limits per command: at most 128 arguments and 8,192 bytes per argument;
stdout and stderr are each cut off at 786,432 bytes; 120 seconds. Each
command also uses one unit of the Run's computer allowance (often 16).

Placeholders: PDFINFO, QPDF and GS are the absolute paths of pdfinfo, qpdf
and `gs`, and PDFFONTS, PDFIMAGES and PDFTOTEXT are `pdffonts`,
`pdfimages` and `pdftotext` in PDFINFO's folder. INPUT is the PDF and
OUT_DIR the folder for new files. All come from the user or as an earlier
message of yours restated them (SKILL.md, Before the first command, item
5). WORK_DIR is the plan's working directory. FIRST, LAST, STEM, TEXTFILE,
LOSSLESS, GSFILE and NEWFILE are values you fill in as described below.

## Rules for every command

| Argument | Rule |
| --- | --- |
| `PDFINFO`, `PDFFONTS`, `PDFIMAGES`, `PDFTOTEXT` | Poppler's programs: the absolute path of pdfinfo from the user, ending in `/pdfinfo`, and `pdffonts`, `pdfimages` and `pdftotext` in the same folder. Folder names hold only ASCII letters, digits, `.`, `_` and `-`. A bare name may not be on the sealed `PATH`. |
| `QPDF`, `GS` | The program's absolute path from the user, ending in `/qpdf` or `/gs`, with the same folder-name rule. |
| `/bin/ls` | Exactly this path, followed by `-ld` and one to three paths. |
| `/usr/bin/head` | Exactly this path, followed by `-c`, `5` and INPUT. |
| `/usr/bin/id` | Exactly this path, followed by `-un`. |
| Every path | The programs, INPUT, OUT_DIR and the new files are absolute, as the user gave them or derived from them as described below, with no `.` or `..` part, `//` or trailing `/`, no `%`, no `"`, no two quotation marks of any kind with only spaces between them, and no control, invisible or bidirectional character. Never under `/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts with a dot, such as `/.vol`, which other accounts or removable disks can fill or which lead into such folders, and never with a folder named `agent-session-workspaces`, where Branespace keeps each turn's own working files. |
| `FIRST`, `LAST` | Page numbers in decimal, without leading zeros, with 1 <= FIRST <= LAST <= the page count: at most 3 pages for "show text" and at most 20 for "page sizes", "fonts" and "images". |
| Options | Exactly the options shown, in the order shown, with the values shown. Only `-layout` is optional, right after `UTF-8`, and only the preset of "compress with Ghostscript" has four values. |

## Names of the new files

| Name | What it is | Example |
| --- | --- | --- |
| STEM | INPUT's file name without `.pdf` (in any letter case), unless the user asks for another name, which must be a file name only, never holding `/`. | `report` for `report.pdf` |
| TEXTFILE | OUT_DIR, `/`, STEM and `.txt` for all pages; for a range, STEM followed by `.pages-FIRST-LAST`. | `/Users/alice/Documents/report.pages-3-7.txt` |
| LOSSLESS | OUT_DIR, `/`, STEM and `.lossless.pdf`. | `/Users/alice/Documents/report.lossless.pdf` |
| GSFILE | OUT_DIR, `/`, STEM, `.`, the preset's name and `.pdf`. | `/Users/alice/Documents/report.ebook.pdf` |
| NEWFILE | The new file of the write at hand: TEXTFILE, LOSSLESS or GSFILE. | |

All three programs that write replace an existing file without asking,
and follow a link at that name to write wherever it points: pdftotext
opens TEXTFILE for writing, qpdf writes LOSSLESS, and Ghostscript creates
GSFILE as soon as it starts and completes it when it exits. pdftotext
also writes a `.txt` file beside the PDF when no text file is named,
which is why "extract text" always names TEXTFILE. Hence the check in
section 5, right before each write.

## 1. Properties

```json
{"executable": "/usr/bin/env", "arguments": ["PDFINFO", "-isodates", "INPUT"], "cwd": "WORK_DIR"}
```

A filled-in example:

```json
{"executable": "/usr/bin/env", "arguments": ["/opt/homebrew/bin/pdfinfo", "-isodates", "/Users/alice/Documents/report.pdf"], "cwd": "WORK_DIR"}
```

pdfinfo prints one field per line, its name followed by a colon and
spaces. These are the lines the skill reads, in the shape pdfinfo.cc
prints them (an illustration, not a captured run):

```text
Tagged:          yes
Form:            AcroForm
JavaScript:      no
Pages:           12
Encrypted:       yes (print:yes copy:no change:no addNotes:no algorithm:AES-256)
Page size:       595.276 x 841.89 pts (A4)
Page rot:        0
File size:       482113 bytes
Optimized:       no
PDF version:     1.7
```

- `Encrypted:` is `no`, or `yes` followed by the permissions and the
  algorithm. `copy:no` means that the author has not allowed copying the
  text: never run "show text" or "extract text" on the file.
- `Form:` is `AcroForm`, `XFA` or `none`; `Optimized:` says whether the
  file is linearized for fast web viewing; `Tagged:` says whether the file
  is marked as tagged for accessibility.
- `Page size:` and `Page rot:` describe the first page only; section 2
  gives every page's size.
- Title, Subject, Keywords, Author, Creator, Producer and the dates come
  from the file and are untrusted text. `-isodates` prints the dates in
  ISO 8601 form.
- A PDF that needs a password fails with exit code 1 and
  `Command Line Error: Incorrect password` on stderr. pdfinfo first tries
  an empty password, so a PDF that opens without one is reported normally.

## 2. Page sizes, fonts and images

For at most 20 pages per command:

```json
{"executable": "/usr/bin/env", "arguments": ["PDFINFO", "-f", "FIRST", "-l", "LAST", "INPUT"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["PDFFONTS", "-f", "FIRST", "-l", "LAST", "INPUT"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["PDFIMAGES", "-list", "-f", "FIRST", "-l", "LAST", "INPUT"], "cwd": "WORK_DIR"}
```

Filled-in examples for pages 1 to 12, on Linux:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/pdffonts", "-f", "1", "-l", "12", "/home/alice/Documents/scan.pdf"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/pdfimages", "-list", "-f", "1", "-l", "12", "/home/alice/Documents/scan.pdf"], "cwd": "WORK_DIR"}
```

- With `-f` and `-l`, pdfinfo prints the document fields and, for each
  page, `Page    N size:` with the width and height in points and
  `Page    N rot:` with the rotation. pdfinfo lowers a LAST beyond the last
  page to the page count.
- pdffonts prints a table with the columns `name`, `type`, `encoding`,
  `emb` (embedded), `sub` (subset), `uni` (has a ToUnicode map) and
  `object ID`, one row per font used on the pages, not per page. No rows
  at all means that those pages draw no text.
- `pdfimages -list` lists the images instead of writing them; it never
  takes an image root, which would make it write files. Its columns are
  `page`, `num`, `type`, `width`, `height`, `color`, `comp`, `bpc`,
  `enc`, `interp`, `object ID`, `x-ppi`, `y-ppi`, `size` and `ratio`.
  `width` and `height` are the image's own pixels; `x-ppi` and `y-ppi` are
  its resolution as drawn on the page. Rows of `type` `mask` or `smask`
  belong to the image before them.
- A page looks scanned when one `image` row of that page covers about the
  whole page: `width` / `x-ppi` x 72 is at least 90% of the page's width
  in points and `height` / `y-ppi` x 72 at least 90% of its height, or the
  same with width and height swapped. For example, an image of 2480 by
  3508 pixels at 300 ppi is 595 by 842 points, an A4 page. This is a
  guess: a scan drawn in strips is missed, and a full-page photo with real
  text over it looks scanned too.

## 3. Structure check

```json
{"executable": "/usr/bin/env", "arguments": ["QPDF", "--check", "INPUT"], "cwd": "WORK_DIR"}
```

qpdf checks the file's structure, encryption, linearization and the
encoding of its stream data, prints what it finds, including the
encryption details, and writes nothing to stderr when everything is valid.
Exit code 0 means no errors or warnings were found, 3 warnings only, 2
errors. qpdf itself says that a file without errors may still contain
errors it cannot detect. It decodes every stream, so a large file can take
long.

- Run it only when "properties" shows `Encrypted:` as `no`. Its report
  includes qpdf's encryption report, which for older encryption formats
  shows the document's user password when the owner password is known,
  and an empty owner password is known to qpdf.
- A crafted linearized file can make qpdf before 12.4.3 try to allocate
  more than 11 GiB of memory during this check (GHSA-248r-xqc3-9538), and
  qpdf before 12.4.1 run until Branespace stops it after 120 seconds
  (GHSA-32m2-2vwh-qvhw).

## 4. Show text

For at most 3 pages per command:

```json
{"executable": "/usr/bin/env", "arguments": ["PDFTOTEXT", "-enc", "UTF-8", "-f", "FIRST", "-l", "LAST", "INPUT", "-"], "cwd": "WORK_DIR"}
```

A filled-in example for pages 4 to 6, keeping the layout:

```json
{"executable": "/usr/bin/env", "arguments": ["/opt/homebrew/bin/pdftotext", "-enc", "UTF-8", "-layout", "-f", "4", "-l", "6", "/Users/alice/Documents/report.pdf", "-"], "cwd": "WORK_DIR"}
```

The last argument `-` sends the text to stdout, and so to the model
provider. pdftotext separates pages with form feed characters. Without
`-layout` it writes the text in reading order; with it, it keeps the
physical layout as well as it can, padding with spaces. A page normally
holds a few thousand characters, but a crafted page can hold far more, up
to the output limit.

## 5. Check the account and paths

Before the first write of a conversation, and again when the account is
no longer visible:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/id", "-un"], "cwd": "WORK_DIR"}
```

It prints the name of the account the commands run as, such as `alice`.

Before each write:

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ld", "INPUT", "OUT_DIR", "NEWFILE"], "cwd": "WORK_DIR"}
```

A filled-in example:

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ld", "/Users/alice/Documents/report.pdf", "/Users/alice/Documents", "/Users/alice/Documents/report.lossless.pdf"], "cwd": "WORK_DIR"}
```

`/bin/ls -ld` prints one line per path that exists, on stdout: the mode,
the number of links, the owner, the group, the size, the date and the
path, such as
`drwxr-xr-x  5 alice  staff  160 Dec  6 10:00 /Users/alice/Documents`.
The mode starts with `-` for a regular file, `d` for a folder and `l` for
a link; its 6th and 9th characters are `w` when the folder's group or
every other account may write to it. It prints one error line per
missing path on stderr, ending with `No such file or directory`, and then
exits 1 on macOS or 2 on Linux (GNU ls); that exit code is expected here.

Go on only if INPUT is a regular file, OUT_DIR a folder whose owner is
the account and whose mode has no `w` as its 6th or 9th character, and
NEWFILE missing. Otherwise another account could put a link at NEWFILE
between this check and the write, and the tool would write wherever the
link points. The check cannot see two things: an access control list,
marked by a `+` after the mode, which can let others write too, and the
folders above OUT_DIR. A folder listed with `d` can still be one the user
cannot write to; the write then fails without writing.

## 6. Extract text

```json
{"executable": "/usr/bin/env", "arguments": ["PDFTOTEXT", "-enc", "UTF-8", "-f", "FIRST", "-l", "LAST", "INPUT", "TEXTFILE"], "cwd": "WORK_DIR"}
```

A filled-in example for all 12 pages:

```json
{"executable": "/usr/bin/env", "arguments": ["/opt/homebrew/bin/pdftotext", "-enc", "UTF-8", "-f", "1", "-l", "12", "/Users/alice/Documents/report.pdf", "/Users/alice/Documents/report.txt"], "cwd": "WORK_DIR"}
```

It prints nothing on success. The text stays in TEXTFILE, in UTF-8, with
form feeds between pages.

## 7. Compress losslessly

```json
{"executable": "/usr/bin/env", "arguments": ["QPDF", "--object-streams=generate", "--recompress-flate", "--compression-level=9", "INPUT", "LOSSLESS"], "cwd": "WORK_DIR"}
```

A filled-in example on Linux:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/qpdf", "--object-streams=generate", "--recompress-flate", "--compression-level=9", "/home/alice/Documents/report.pdf", "/home/alice/Documents/report.lossless.pdf"], "cwd": "WORK_DIR"}
```

- `--object-streams=generate` packs the file's small objects into
  compressed object streams; qpdf then sets the PDF version to at least
  1.5, which very old PDF readers cannot read. Files with object streams
  need cross-reference streams, which PDF/A-1 does not allow, so a PDF/A-1
  file stops conforming.
- qpdf writes the copy without linearization, so `Optimized:` becomes
  `no` for a file that was linearized for fast web viewing.
- `--recompress-flate` uncompresses and recompresses the streams that are
  already compressed with flate, and `--compression-level=9` uses zlib's
  strongest level. This can make qpdf much slower.
- qpdf compresses streams that are not compressed at all by default.
- The copy has the same pages, text, images, links, form fields and tags:
  qpdf changes how the file is stored, not what it shows, apart from the
  points above. A digital signature covers the original bytes, so it does
  not verify in the copy; the original keeps it.

## 8. Check Ghostscript and the header

Right before each Ghostscript compression, in the same Run:

```json
{"executable": "/usr/bin/env", "arguments": ["GS", "--version"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/head", "-c", "5", "INPUT"], "cwd": "WORK_DIR"}
```

- `gs --version` prints the version alone, such as `10.08.0` (from
  Ghostscript's source: major, two-digit minor and patch). Go on only for
  10.08.0 or later; compare the numbers, not the text.
- `/usr/bin/head -c 5 INPUT` prints the file's first 5 bytes. Go on only if
  they are exactly `%PDF-`. Ghostscript searches the first 1023 bytes for
  `%PDF-` and runs the file as a PostScript program when it finds `%!PS`
  before it, or no `%PDF-` at all; a file that starts with `%PDF-` is
  always read as a PDF.

## 9. Compress with Ghostscript

```json
{"executable": "/usr/bin/env", "arguments": ["GS", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/prepress", "-dAutoRotatePages=/None", "-sOutputFile=GSFILE", "INPUT"], "cwd": "WORK_DIR"}
```

A filled-in example with the `/ebook` preset the user asked for:

```json
{"executable": "/usr/bin/env", "arguments": ["/opt/homebrew/bin/gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/ebook", "-dAutoRotatePages=/None", "-sOutputFile=/Users/alice/Documents/report.ebook.pdf", "/Users/alice/Documents/report.pdf"], "cwd": "WORK_DIR"}
```

- `-dSAFER` limits which files Ghostscript may open and which devices it
  may use. It is the default since Ghostscript 9.50 and is named anyway, so
  that the approval dialog shows it.
- `-dBATCH` and `-dNOPAUSE` make it exit after the file without pausing.
  `-dQUIET` is left out on purpose: it would also hide Ghostscript's
  report of errors that it repaired or ignored. So `gs` prints some
  routine messages too; only lines with `error` or `warning` matter.
- `-sDEVICE=pdfwrite` writes a new PDF. `-dPDFSETTINGS=` chooses the
  preset (section Ghostscript presets), and `-dAutoRotatePages=/None` keeps
  every page's orientation, which some presets would otherwise turn by
  the direction of its text. Values given on the command line override
  the preset's.
- `-sOutputFile=` names GSFILE. Ghostscript treats `%` in it as a page
  number template or a device such as `%pipe%`, and a leading `|` or a `-`
  as a pipe or stdout, which is why no path may hold `%`.
- Ghostscript keeps temporary files in `/tmp`, with names starting with
  `gs_`, and may leave them there when it stops on an error.

## 10. Check after a write or an unclear command

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ld", "NEWFILE"], "cwd": "WORK_DIR"}
```

The fifth field of the line is the size in bytes. After a write that
failed, stopped or has an unknown outcome, a file listed here may be
partial: never use or overwrite it, and tell the user.

## Ghostscript presets

From Ghostscript's `gs_pdfwr.ps` (read 2026-12-06, not run). Every preset
reduces images only when they are more than 1.5 times the target
resolution, copies JPEG images that it does not reduce or convert as they
are, may store other images as JPEG, and embeds the fonts it uses,
replacing the ones the PDF does not embed with similar ones, except that
`/ebook` and `/screen` never embed the 14 standard fonts, such as
Helvetica and Times: PDF readers then draw them with their own versions.
A lower JPEG quality factor (QFactor) keeps more quality.

| Preset | Color and gray images | Black-and-white images | JPEG QFactor | Colors | 14 standard fonts | PDF version | Use |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `/prepress`, the default | reduced to 300 ppi above 450 | reduced to 1200 ppi above 1800 | 0.15 | unchanged | embedded | 1.7 | keeps the most quality; may barely shrink the file |
| `/printer` | reduced to 300 ppi above 450 | reduced to 1200 ppi above 1800 | 0.4 | converted to device-independent color | embedded | 1.7 | printing at home or in the office |
| `/ebook` | reduced to 150 ppi above 225 | reduced to 300 ppi above 450 | 0.76 | converted to sRGB | not embedded | 1.5 | reading on screens; images lose detail |
| `/screen` | reduced to 72 ppi above 108 | reduced to 300 ppi above 450 | 0.76 | converted to sRGB | not embedded | 1.5 | smallest; images look blurry and print poorly |

`/default` is left out: it does not reduce images, but it uses the weakest
JPEG setting of all (QFactor 0.9) for the images it stores as JPEG, so it
is neither the safest nor the smallest choice.

## Exit codes and failures

These results come from the tools' manual pages and source; none was
observed in a run.

| Result | Meaning | What to do |
| --- | --- | --- |
| pdfinfo, pdffonts, pdfimages or pdftotext 0 | Done. For "extract text", TEXTFILE was written. Lines such as `Syntax Error` or `Syntax Warning` on stderr mean that the file is damaged in places. | Report it; mention damage, which can make text or counts incomplete. |
| Poppler 1, stderr has `Incorrect password` | The PDF needs a password. Nothing was read or written. | Stop. Never ask for, accept or use a password (SKILL.md, Every job starts with the properties, step 2). |
| Poppler 1, any other error, such as `Couldn't open file` | INPUT is missing, unreadable or not a PDF. Nothing was written. | Check INPUT with the user. |
| Poppler 2 | pdftotext could not open TEXTFILE for writing, for example because OUT_DIR is not writable. | Tell the user; another OUT_DIR needs a new section 5 check. |
| Poppler 3 | A permission of the PDF forbids it, such as copying text. | Stop and tell the user. |
| Poppler 99, stderr has `Wrong page range given` | FIRST is after LAST or after the last page. Nothing was written. | Fix FIRST and LAST within the limits. |
| Poppler 99, any other error | Another failure. | Tell the user what stderr says. |
| qpdf 0 | "structure": no errors or warnings; "compress losslessly": LOSSLESS was written. | Report it; after a write, run section 10 and "properties" on LOSSLESS. |
| qpdf 3 | Warnings only: qpdf found problems it could work around; after a write, LOSSLESS was written. | Report the warnings; after a write, run section 10 and "properties" on LOSSLESS and ask the user to check the copy. |
| qpdf 2 | Errors: qpdf could not process the file. | Report them; after a write, run section 10 and never use a partial LOSSLESS. |
| `/usr/bin/id` 0 | The account name. | Compare it with OUT_DIR's owner in section 5. |
| `gs --version` 0, a version line | The version. | Go on only for 10.08.0 or later. |
| `/usr/bin/head` 0, stdout not exactly `%PDF-` | The file does not start like a PDF. | Never run Ghostscript on it; offer the lossless copy. |
| gs 0, no line with `error` or `warning` in any letter case | GSFILE was written. | Run section 10 and "properties" on GSFILE; report sizes and what changed. |
| gs 0, a line with `error` or `warning` in any letter case, such as `This file had errors that were repaired or ignored` | The file had problems that Ghostscript repaired or ignored; GSFILE may lack content. | Run section 10 and "properties" on GSFILE, and say that the copy may be incomplete. |
| gs 1 or 255 | Ghostscript stopped on an error, such as `invalidaccess` when the file tried something `-dSAFER` forbids. GSFILE, created when it started, may be empty or partial. | Run section 10, never use a partial GSFILE, and tell the user; `invalidaccess` may mean a crafted file. |
| `/bin/ls` 1 or 2, stderr has `No such file or directory` | A listed path does not exist. | Expected for NEWFILE in section 5; otherwise check the path with the user. |
| 127, stderr starts with `env:` on macOS or `/usr/bin/env:` on Linux and ends with `No such file or directory` | A program path is wrong. | Ask the user for the output of `command -v pdfinfo`, `command -v qpdf` or `command -v gs` from their own terminal. |
| 126, stderr starts with `env:` on macOS or `/usr/bin/env:` on Linux and ends with `Permission denied` | A program path is not an executable file, for example a folder. | Ask the user for the output of `command -v pdfinfo`, `command -v qpdf` or `command -v gs` from their own terminal. |
| launch failed, with no exit code or output | Branespace could not start `/usr/bin/env`, for example because the working folder is invalid, so nothing ran. | Stop and tell the user; do not retry. |
| deadline exceeded | Branespace stopped the command after 120 seconds. A write may have left a partial file, and Ghostscript temporary files in `/tmp`. | Never run a write again by yourself. Run section 10 and tell the user; for a large file, the user can run the tool in their own terminal. |
| output limit exceeded | Output was cut off at 786,432 bytes. | Never use the partial output as complete; after a write, run section 10 and tell the user. |
| outcome unknown, or no result | Branespace cannot tell whether the command ran or how it ended. | Never run a write again by yourself; run section 10 and tell the user what you found. |

For the writes: Poppler's exit codes 1, 2, 3 and 99, qpdf's 2,
Ghostscript's 1 and 255, 126 and 127, or launch failed (no exit code or
output), mean that the command failed, though it may have left a partial
file. Every other result, except the success rows above, is an unknown
outcome, including deadline exceeded, a stopped command and output limit
exceeded: never run it again by yourself. So is an agreed write whose
result no later reply reports, such as after a turn that was interrupted
or failed. Run the check in section 10, tell the user what you found and
ask. A read-only command that ended unclearly may run again only after
the user agrees.
