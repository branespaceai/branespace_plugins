# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails because a program is missing, too old or
unusable, walk them through the relevant steps and let them run the
commands themselves. The plugin's README has the same steps in more detail.
Versions below were read from the package indexes on 2026-12-06.

## 1. Install Poppler and qpdf

- macOS, and Linux with Homebrew: `brew install poppler qpdf` (Homebrew
  had Poppler 26.12.0 and qpdf 12.4.3).
- Debian and Ubuntu: `sudo apt install poppler-utils qpdf`.
- Fedora: `sudo dnf install poppler-utils qpdf`.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there.

```sh
brew install poppler qpdf
```

```sh
sudo apt install poppler-utils qpdf
```

```sh
sudo dnf install poppler-utils qpdf
```

The `poppler-utils` package, and Homebrew's `poppler`, put pdfinfo,
pdffonts, pdfimages and pdftotext in one folder, together with other
Poppler programs the skill never runs.

## 2. Install Ghostscript, only for stronger compression

Ghostscript makes smaller copies than qpdf by reducing images, at a cost
in quality. The skill uses it only at version 10.08.0 or later, which fixed
security flaws that crafted PDFs can trigger. Homebrew, on macOS and on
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

## 3. Check the versions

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
(GHSA-xx67-gh88-599v). With qpdf before 12.4.3, including a
distribution's, the user updates it, or uses a distribution build that
includes these fixes, before using the skill. The skill does not check
the versions of Poppler and qpdf; the user keeps them updated. It checks
Ghostscript's before each use.

## 4. Try it in the terminal

```sh
pdfinfo DOCUMENT.pdf
```

With DOCUMENT.pdf replaced by the path of a PDF the user made or trusts,
this prints the properties the skill reports, such as the page count and
whether the file is encrypted, and writes no file.

## 5. Tell the Agent the paths

```sh
command -v pdfinfo
command -v qpdf
command -v gs
```

These print the absolute paths of pdfinfo, qpdf and Ghostscript's `gs`.
The user gives them to the Agent, for example as:

```text
PDF tools setup
pdfinfo: /opt/homebrew/bin/pdfinfo
qpdf: /opt/homebrew/bin/qpdf
gs: /opt/homebrew/bin/gs
```

and names each PDF by its absolute path. The Agent uses pdffonts,
pdfimages and pdftotext from pdfinfo's folder, and never looks a path up
itself. It restates the paths in its replies, so that later turns of a
long conversation still have them, and asks for them again when it no
longer sees them.

The skill refuses a program, PDF or output folder under `/tmp`, `/private`,
`/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`, `/System/Volumes`, `/Network`,
`/net`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
`/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts
with a dot, such as `/.vol`, which other accounts or removable disks can fill
or which lead into such folders, and any path with a folder named
`agent-session-workspaces`, where Branespace keeps each turn's own working
files. A PDF kept there, for example on an external disk under `/Volumes`, is
copied into a folder in the home folder first. New files go only into a folder
that the user's account owns and that neither its group nor other accounts can
write to, such as one in the home folder. The skill also refuses a path that
holds `%`, and a PDF that needs a password: the user saves an unprotected copy
in their own PDF app first.

## Updating

`brew upgrade poppler qpdf ghostscript`, or the distribution's own
updates, update the tools. A newer version may change messages; the skill
was written against the versions in step 3. After an update, step 4 shows
whether pdfinfo still works.

## Removing

- Disable the plugin in the Branespace Plugins inventory.
- `brew uninstall poppler qpdf ghostscript`, or the distribution's package
  manager, if nothing else needs them.
- Text files and copies the Agent made stay where they were written until
  the user deletes them.
