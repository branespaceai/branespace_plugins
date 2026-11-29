# Command reference for this skill

Written against the tools that macOS 27.0.1 ships (find, grep
2.6.0-FreeBSD, wc and head) and those of Debian 12 (GNU findutils 4.9.0,
GNU grep 3.8 and GNU coreutils 9.1). This page lists every command the skill
may run, in full, and nothing else. Any other command is forbidden.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument as the program.
- `arguments`: literal argv entries. No shell parses them, so spaces,
  quotes, `*`, `$`, `;` and line breaks inside an argument are passed as
  they are. find and grep, not a shell, read `*.md` and `.*` as name
  patterns.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR). Any other folder is refused.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input. With
`LC_ALL=C`, find and grep compare bytes, and ignoring case works only for
the ASCII letters A to Z. Never add `NAME=value` arguments to change that
environment.

Limits per command: at most 128 arguments and 8,192 bytes per argument;
stdout and stderr are each cut off at 786,432 bytes; 120 seconds. Each
command also uses one unit of the Run's computer allowance (often 16).

Placeholders: VAULT is the vault folder from the user, or as an earlier
message of yours restated it (SKILL.md, Before the first command, item 4);
FOLDER is VAULT or a folder that "list folders" printed in this Run; NOTE
is a note that a listing or a search printed in this Run; NAME and TEXT are
the user's words; WORK_DIR is the plan's working directory. A folder or
note from an earlier turn is only a hint until a listing in this Run
prints it again (SKILL.md, Allowed commands).

## Rules for every command

| Argument | Rule |
| --- | --- |
| Program | Exactly `/usr/bin/find`, `/usr/bin/grep`, `/usr/bin/wc` or `/usr/bin/head`, the system's own tools, as the first argument after `/usr/bin/env`. Never another program, a bare name or a copy in another folder. |
| VAULT | `/Users/ACCOUNT` on macOS or `/home/ACCOUNT` on Linux, where ACCOUNT is the name of the user's home folder, followed by one or more folders inside it, such as `/Users/alice/Notes`. Never the home folder itself, never `/Users/Shared`, no part that is empty, `.` or `..` or starts with a dot, and no `/` at the end. So it is never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts with a dot, such as `/.vol`, which other accounts or removable disks can fill or which lead into such folders. |
| FOLDER | VAULT, or a whole line that "list folders" printed in this Run. |
| NOTE | A whole line that "list notes", "list all notes", "find notes by name" or "find notes by text" printed in this Run: VAULT, `/`, then a path that ends in `.md`. Never built from the user's words or from note content, and never taken from an earlier turn without listing it again. |
| NAME | Part of a note's name without `.md`: 1 to 100 characters, with no `*`, `?`, `[`, `]`, `\` or `/`. |
| TEXT | One line of 1 to 200 characters, not only spaces, with no control, invisible or bidirectional characters, searched as plain text. |
| Options | Exactly as shown, each option and its value in one argument. |

## 1. Check the vault

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/find", "VAULT", "-maxdepth", "1", "-name", ".obsidian", "-print"], "cwd": "WORK_DIR"}
```

Output: exactly one line, VAULT followed by `/.obsidian`, when VAULT is the
top folder of an Obsidian vault, because Obsidian creates its configuration
folder there. Nothing when VAULT has no `.obsidian`, and nothing when VAULT
is a symbolic link, because find does not follow links. The check only
matches that name in VAULT's own listing; it never reads `.obsidian`.

## 2. List folders

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/find", "FOLDER", "-name", ".*", "-prune", "-o", "-name", "*[[:cntrl:]]*", "-prune", "-o", "-type", "d", "-print"], "cwd": "WORK_DIR"}
```

Output: FOLDER and every folder below it, one per line, in no particular
order. The first `-prune` skips every file and folder whose name starts
with a dot, such as `.obsidian`, `.trash` or `.git`, without looking
inside. The second skips every name that holds a control character, such
as a line break, which could make one name look like two lines and so fake
a path. `-type d` keeps only real folders, so a symbolic link to a folder
is neither listed nor followed.

## 3. List notes

The notes directly in one folder:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/find", "FOLDER", "-maxdepth", "1", "-name", ".*", "-prune", "-o", "-name", "*[[:cntrl:]]*", "-prune", "-o", "-type", "f", "-name", "*.md", "-print"], "cwd": "WORK_DIR"}
```

All the notes in a folder and below it:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/find", "FOLDER", "-name", ".*", "-prune", "-o", "-name", "*[[:cntrl:]]*", "-prune", "-o", "-type", "f", "-name", "*.md", "-print"], "cwd": "WORK_DIR"}
```

Output: one note path per line, in no particular order; nothing when the
folder has no notes. The names are skipped as in section 2. `-type f` keeps
only regular files, so symbolic links, named pipes and other special files
are not listed. Only names that end in `.md`, in lower case, are notes;
images, PDFs, canvases and other attachments are not listed. For a large
vault, list the folders first and then one folder at a time: a listing cut
off by the output limit is not complete.

## 4. Find notes by name

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/find", "FOLDER", "-name", ".*", "-prune", "-o", "-name", "*[[:cntrl:]]*", "-prune", "-o", "-type", "f", "-name", "*.md", "-iname", "*NAME*.md", "-print"], "cwd": "WORK_DIR"}
```

Output: as in section 3, only the notes whose name contains NAME. `-name`
keeps only names that end in `.md` in lower case, as in section 3, and
`-iname` then matches NAME ignoring the case of the ASCII letters A to Z.
The `*` before and after NAME match any characters, which is why NAME
holds no `*`, `?`, `[`, `]` or `\`. With part of a note's name as NAME and
VAULT as FOLDER, this is also how a note from an earlier turn is listed
again before it is used.

## 5. Find notes by text

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/grep", "--recursive", "--files-with-matches", "--ignore-case", "--fixed-strings", "--binary-files=without-match", "--devices=skip", "--include=*.md", "--exclude=.*", "--exclude=*[[:cntrl:]]*", "--exclude-dir=.*", "--exclude-dir=*[[:cntrl:]]*", "--regexp=TEXT", "FOLDER"], "cwd": "WORK_DIR"}
```

Output: the path of each note under FOLDER that contains TEXT, one per line,
in no particular order; nothing, with exit code 1, when no note does.
`--recursive` searches every folder below FOLDER and does not follow the
symbolic links it finds there. grep on Linux does follow FOLDER itself if
FOLDER has become a link since it was listed, and then prints paths that
look as if they were in the vault, which is one reason why FOLDER comes
from a listing in this Run. `--fixed-strings` searches TEXT as plain
text, and `--regexp=` keeps TEXT in one argument, even when it starts with
`-`. `--devices=skip` skips named pipes and devices, on which grep on macOS
otherwise waits until the deadline. `--include=*.md` keeps only notes, and
the `--exclude=` and `--exclude-dir=` values skip the same names as section
2: when several of these match a name, the last one decides.

Backlinks: with TEXT `[[` followed by a note's name without `.md`, this
lists the notes with a wikilink or an embed that starts with that name. A
filled-in example:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/grep", "--recursive", "--files-with-matches", "--ignore-case", "--fixed-strings", "--binary-files=without-match", "--devices=skip", "--include=*.md", "--exclude=.*", "--exclude=*[[:cntrl:]]*", "--exclude-dir=.*", "--exclude-dir=*[[:cntrl:]]*", "--regexp=[[Weekly review", "/Users/alice/Notes"], "cwd": "WORK_DIR"}
```

It finds `[[Weekly review]]`, `[[Weekly review|text]]`,
`[[Weekly review#Heading]]` and `![[Weekly review]]`, and also links to
notes whose names only start with that name. It misses links written with
a folder, such as `[[Reviews/Weekly review]]`, Markdown links, such as
`[text](Weekly%20review.md)`, and links through an alias.

## 6. Find lines in a note

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/grep", "--line-number", "--ignore-case", "--fixed-strings", "--max-count=20", "--regexp=TEXT", "NOTE"], "cwd": "WORK_DIR"}
```

Output: at most 20 matching lines of NOTE, each as `LINE:text`, where LINE
is the line number; nothing, with exit code 1, when no line matches. A
Markdown paragraph is often one long line.

## 7. List links

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/grep", "--line-number", "--only-matching", "--extended-regexp", "--regexp=\\[\\[[^]]*]]|]\\([^)]*\\)", "NOTE"], "cwd": "WORK_DIR"}
```

Output: each link in NOTE as `LINE:link`, one per line: `[[...]]` for a
wikilink or an embed, without the embed's `!`, including any `|text`,
`#heading` or `#^block` part, and `](...)` with the target of a Markdown
link, which can also be a web address or an image. Nothing, with exit code
1, when the note has no links. Links inside code blocks and comments are
listed too. The pattern is fixed: never change it.

## 8. Read a note

The note's size in bytes:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/wc", "-c", "NOTE"], "cwd": "WORK_DIR"}
```

Output: the size, then NOTE; on macOS with spaces before the number.

The note's text, at most its first 65,536 bytes:

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/head", "--bytes=65536", "NOTE"], "cwd": "WORK_DIR"}
```

Output: the note's raw text, including its front matter (the properties
between the `---` lines at the top), `%%` comments and HTML comments. If
stdout holds exactly 65,536 bytes, the note may be longer: say that only
its beginning was read and that its last character may be cut, and offer
section 6 for a specific part. Read only the notes the user needs, one at a
time.

wc and head, like grep in sections 6 and 7, follow NOTE if it has become a
link since it was listed and then print the linked file, wherever it lies.
That is why NOTE is a line that a listing printed in this Run.

## Exit codes and failures

| Result | Meaning | What to do |
| --- | --- | --- |
| 0 | Success. Empty output from find means that nothing matched. | Read the output. For "check vault", continue only with exactly one line, VAULT followed by `/.obsidian`. |
| 1 from grep, with no output | Nothing matched. | Say so; this is not an error. |
| 1 or 2, stderr has `No such file or directory` | VAULT, the folder or the note does not exist, for example after a rename. | For VAULT, ask the user to check it (setup step 2). Otherwise list again; never guess another path. |
| 1 or 2, stderr has `Permission denied` or `Operation not permitted` | The system refused to open a folder or a note. On macOS, a vault in Documents, Desktop, Downloads or iCloud Drive can need the user's permission for the program that runs Branespace. | Tell the user, with setup step 3. Output printed before the error is partial; say so. |
| 1 from head, stderr mentions a directory | NOTE is a folder, not a note. | List again; never guess. |
| 2 from grep, any other error | grep could not read something. | Tell the user what stderr says; never add, remove or change options. |
| 127, stderr `env: ... No such file or directory` | The program is not at that path on this computer. | Stop and tell the user: the skill needs the system's own find, grep, wc and head in `/usr/bin` (setup step 1). |
| 126, stderr `env: ... Permission denied` | The program path is not an executable file. | Stop and tell the user (setup step 1). |
| launch failed, with no exit code or output | Branespace could not start `/usr/bin/env`, for example because the working folder is invalid. | Stop and tell the user; do not retry. |
| deadline exceeded | Branespace stopped the command after 120 seconds, for example in a very large folder. | Tell the user; do not repeat it at once. Search or list one folder instead. |
| output limit exceeded | Output was cut off. | Never use the partial output as complete. List or search one folder, or use more specific words. |

None of these commands writes to the vault, so a failed or stopped command
wrote nothing there.
