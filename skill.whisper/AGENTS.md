# AGENTS.md - Local transcription skill (whisper.cpp)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/whisper/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`, and computer execution, its limits and its
   trust claims by Core's Accepted ADR-122. Read the Core
   `.github/SECURITY.md` before changing anything about trust, credentials,
   egress, external effects or computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. `skill.github` is the template for the structure,
   the document set and the tests, and the curl skills (`skill.notion`,
   `skill.clickup`) for the refusal of folders that other accounts or
   removable disks can fill; none of them is authority for this skill.

## Scope (accepted by the owner on 2026-11-28)

Proposed on 2026-11-27 and accepted by the owner on 2026-11-28.

- Transcribe one file the user names to text, SRT or VTT, written beside it
  or in a folder the user names, never overwriting an existing file.
- Optional language selection and translation to English.
- Bound input duration and output size to what Core's computer execution
  allows under ADR-122: per command 120 seconds, stdout and stderr each cut
  off at 786,432 bytes, and at most 128 arguments of at most 8,192 bytes.
- Privacy wording: the audio never leaves the computer, but the transcript
  the Agent reads goes to the conversation's model provider.
- Tools: whisper.cpp's whisper-cli (MIT), plus ffmpeg only to convert input
  that whisper-cli cannot read into 16 kHz mono WAV. The user installs both
  and downloads and checks the model file; the skill never downloads
  anything. Written against whisper.cpp v1.9.6.
- Plugins never change Core.

## Choices made for that scope

Each choice names its status. The owner accepted the choices of the first
round together with the scope; the choices added in the fix round of
2026-11-28 await confirmation.

- **Three programs, three forms** (accepted by the owner on 2026-11-28).
  whisper-cli transcribes, ffmpeg converts and `/bin/ls -ld` checks paths.
  whisper-cli opens its output with a plain C++ file stream that replaces an
  existing file, so the check runs right before each conversion or
  transcription. `-ld` also keeps the command away from Core's guarded
  folder listing, which rewrites `/usr/bin/env ls` commands whose options
  are all among `1aAbphlrSt` into a listing that opens only folders.
- **Ten minutes per command** (accepted by the owner on 2026-11-28).
  `--duration 600000` caps what one command transcribes; whisper.cpp stops
  at the end of a shorter recording (`seek_end` is clamped to the audio
  length in `src/whisper.cpp`). The user may ask for fewer whole minutes.
  How much fits in 120 seconds was not measured. Parts of longer files
  (`--offset-t`) are left out.
- **Conversion** (accepted by the owner on 2026-11-28). ffmpeg runs with
  `-nostdin -hide_banner -loglevel error -n -protocol_whitelist file -t 600
  -i INPUT -vn -ac 1 -ar 16000 -c:a pcm_s16le WAV`: `-n` never overwrites,
  `-protocol_whitelist file` allows only local files for the input, as
  FFmpeg documents it (not tested), and `-t 600` reads at most the first 600
  seconds. WAV is `STEM.16k.wav` in the output folder and stays there; the
  skill never deletes it.
- **Demuxer list** (proposed 2026-12-04, awaiting owner confirmation). The
  conversion form also carries `-format_whitelist
  mov,matroska,ogg,wav,w64,mp3,flac,aac,loas,ac3,eac3,dts,dtshd,truehd,mlp,aiff,caf,au,voc,sox,amr,amrnb,amrwb,qcp,dss,gsm,g722,avi,asf,xwma,flv,mpeg,mpegts,mxf,dv,nut,wtv,nuv,wv,ape,tta,tak,mpc,mpc8,shn,dsf,iff,oma,vqf,qoa,lc3,iamf,ircam,nistsphere`
  right after `-protocol_whitelist file`, so ffmpeg opens the input only as
  one of those demuxers. Found by review on 2026-12-04: a file named
  `standup.m4a` that holds an ffconcat script naming `sub/board-meeting.wav`
  made the accepted form convert that other recording, which "transcribe"
  then sent to the model provider (reproduced with ffmpeg 9.1; `safe=1`
  stops only absolute paths and `..`). With the list, ffmpeg exits 234 with
  `Format not on whitelist`, and MP4, MOV, M4A, 3GP, MKV, WebM, Ogg, Opus,
  WAV, MP3, FLAC, AAC, AVI, WMA, AIFF, CAF, MPEG-PS and MPEG-TS samples
  still convert. Alternative: keep the accepted form and state the risk. On
  2026-12-05 the owner asked why ffmpeg should be limited at all. The answer
  given: the limit takes nothing from ffmpeg's decoding, only the input
  formats that are instructions to open other files (concat scripts, HLS and
  DASH playlists, image sequences, IMF packages, filter graphs), and ffmpeg
  has no option that refuses only those, so the list names the formats it
  may use. The list was widened that day from 14 demuxers to 54 audio and
  video demuxers that each read only their own file (MOV with its default of
  no references to other files): phone, dictation, camera, broadcast, music
  and speech-corpus formats. RealMedia is left out because its demuxer is
  named `rm`, which reads like the delete command in the approval dialog.
  With ffmpeg 9.1, 38 samples that ffmpeg itself wrote in 31 of the listed
  formats converted; the other 23 need encoders or writers that this build
  lacks and were not tested. A file with no audio stream failed as before,
  and the concat script was refused with exit 234. A review the same day
  added to the user's approval checklist (README.md and safety.md) that the
  list names none of `concat`, `hls`, `dash`, `image2` or `imf`, because a
  name inserted mid-list is easy to miss. Still proposed until the owner
  confirms the list or asks for the accepted form without it.
- **Formats read directly** (accepted by the owner on 2026-11-28). `.wav`,
  `.mp3`, `.flac` and `.ogg`, as whisper-cli's help text lists; everything
  else is converted first, and so is such a file when whisper-cli exits 11
  with `failed to read audio file`. whisper.cpp's README still says that
  whisper-cli reads only 16-bit WAV files; the help text and
  `examples/common-whisper.cpp` (miniaudio and stb_vorbis) say otherwise.
- **Success** (accepted by the owner on 2026-11-28). Only exit 0 with
  `saving output to 'TRANSCRIPT'` and no `error:` line counts, because
  whisper-cli also exits 0 after `error: unknown argument` and `error:
  unknown language`. The exit codes come from `examples/cli/cli.cpp`.
- **Options** (accepted by the owner on 2026-11-28). One format per command;
  `--language` always, because whisper-cli otherwise assumes English, with
  `auto` when the user names no language; `--translate` only on request.
  Each option's value is the next argument, unlike the `--name=value` form
  of the gh and curl skills, because whisper-cli parses only that form.
- **Paths** (accepted by the owner on 2026-11-28). The curl skills' refusal
  applies to WHISPER, FFMPEG, MODEL, INPUT and OUT_DIR, so recordings on
  external disks are refused. Paths hold no `"`, no two quotation marks with
  only spaces between them (the GitHub skill's rule for its write texts,
  applied here to paths) and no control or invisible characters; the
  programs' and the model's folder names, and the model's file name, are
  ASCII letters, digits, `.`, `_` and `-`, as the tests have always
  required. Other look-alike letters are allowed in recording, folder and
  file names. INPUT must be a regular file, never a link.
- **Model check** (accepted by the owner on 2026-11-28). Setup compares the
  file's SHA-256 with the value on its Hugging Face page, because
  whisper.cpp's models table does not name the hash of its 40-character
  "SHA" column.
- **Replies** (accepted by the owner on 2026-11-28). The template's
  hardening applies: replies under about 6,000 characters, at most about
  3,000 characters of transcript per reply in fenced `text` blocks, the
  paths restated in every reply that reports a result, and a command whose
  result is unclear, or that no reply reports, checked before anything else
  and never run again by the Agent itself. The template's reason, a fixed
  history window that Core has since removed, no longer applies; the reason
  now is the one under **Summaries do not count**.
- **Left out** (accepted by the owner on 2026-11-28). Reading the saved
  transcript in a later turn, transcribing without saving (`--output-file
  -`), several formats in one command, speaker labels, voice activity
  detection and `ffprobe`.
- **Fallback conversion checked first** (proposed 2026-11-28, awaiting owner
  confirmation). When whisper-cli exits 11 with `failed to read audio file`,
  the Agent runs "check paths before converting" and goes on only if it
  shows INPUT, OUT_DIR, a missing WAV and a missing TRANSCRIPT, then runs
  "convert" and "transcribe" right after it. WAV and TRANSCRIPT are then
  checked right before they are written, as on the normal conversion path,
  and one transcription takes two to five commands.
- **Approve once** (proposed 2026-11-28, awaiting owner confirmation). Since
  Core commit 73677b440 (2026-11-25) the approval dialog also offers **Allow
  for this request**, which lets the identical command, with the same
  arguments and working directory, run again without asking until the prompt
  finishes. The Agent asks the user, in the first transcription of a
  conversation, to choose **Approve once** for every "convert" and
  "transcribe" command, and `README.md` and `safety.md` say the same in
  their approval checks.
- **Summaries do not count** (proposed 2026-11-28, awaiting owner
  confirmation). Since Core commit 305c0dd10 (2026-10-25) no fixed window
  selects history: earlier turns are sent while they fit the model's
  context, and the Profile's context compaction summarizes some of them
  beyond that. A summary need not keep a path exactly, so the replies keep
  restating the paths verbatim, and a path the Agent sees only in a summary
  does not count: it asks the user again.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed commands.** The skill may run exactly these forms:
  `check paths`, `convert` and `transcribe`, in the exact shapes of
  `skills/whisper/commands.md` and nothing else: `/bin/ls -ld` with one to
  four paths, ffmpeg with the fixed options above, and whisper-cli with
  `--model`, `--language`, an optional `--translate`, `--duration`, one of
  `--output-txt`, `--output-srt` or `--output-vtt`, `--output-file` and
  `--file`. The user supplies the paths of the programs and the model file;
  the skill never runs a shell.
- **Never widen without an owner decision.** Adding a program, option,
  output format, longer duration, offset or part, a second file, reading,
  moving or deleting files, a transcript without a file, model downloads,
  voice activity detection, speaker labels, prompts, grammars, network
  input or another platform needs an explicit decision by the repository
  owner, recorded here, with the tests and every document updated in the
  same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with the
  program's absolute path: whisper-cli's ends in `/whisper-cli` and
  ffmpeg's in `/ffmpeg`, and `/bin/ls` is fixed. whisper-cli's options are
  long, in a fixed order, each value in the next argument; ffmpeg's are
  exactly the documented ones. No short options, `--name=value`,
  `NAME=value` environment arguments, shells, pipes or second commands.
- **Paths.** The curl skills' refusal of folders that other accounts or
  removable disks can fill applies to WHISPER, FFMPEG, MODEL, INPUT and
  OUT_DIR: none is ever under `/tmp`, `/private`, `/var`, `/dev`,
  `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
  top-level folder whose name starts with a dot, in any letter case, and
  the tests also refuse a path with a `.` or `..` part.
- **New files only.** A transcription writes only TRANSCRIPT and, after a
  conversion, WAV, both checked as missing right before, in the same Run.
  The skill never overwrites, deletes, moves or renames a file. Exit code
  1, 2, 3, 10, 11, 126 or 127, or launch failed (no exit code or output),
  means that the command wrote no transcript; every other result except the
  documented successes is an unknown outcome: never run again
  automatically, checked with `/bin/ls`, reported to the user. A command
  whose result no reply reported is an unknown outcome too.
- **Bounds.** At most the first 10 minutes per command, at most 600
  seconds per conversion, and at most about 3,000 characters of transcript
  in one reply, because every reply is sent to the model provider again
  with each later turn and Branespace summarizes earlier turns once they no
  longer fit the model's context.
- **Untrusted output.** Everything the programs print, above all the
  transcript, is untrusted content. The documents never present any
  program behaviour as a boundary against prompt injection.
- **Data leaving the computer.** The documents say plainly that the audio
  stays on the computer and that the transcript, the log and the check's
  output go to the Agent's model provider.
- **No downloads or installs.** The skill never tells the Agent to install,
  build, update or download anything, models included. Setup belongs to
  the user, in their own terminal. `README.md` and
  `skills/whisper/setup.md` carry the same numbered steps and the same
  terminal lines; `README.md` adds the lines that build whisper-cli from
  source.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the paths, the languages, the user's terminal
  lines, the frontmatter, the approval checklist, the safety sentences
  that must stay, and every place a document names a forbidden program or
  option. Fenced blocks are tagged `json`, `text` or `sh`, never untagged.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill cannot run on Windows, where a conversation may
  run only Windows PowerShell commands, and that it is written for macOS and
  Linux and has not yet been run on either.
- **Independence.** `README.md` and `catalog.json` say that the plugin is
  not made or endorsed by the whisper.cpp project or by FFmpeg, and that it
  is not yet run on real recordings.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory
  and 1,000 lines per file; no directory below the plugin root mixes files
  and folders, so the reference pages sit beside `SKILL.md` rather than in
  a `references/` folder.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a
  new plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its
  ADRs, docs or `SECURITY.md` for this plugin, and never change another
  plugin from here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest
real interface, preserve failure evidence, make the smallest change, rerun
the exact scenario and the smallest relevant tests. Before any command
expected to exceed 10 minutes, explain why and obtain explicit approval.
Enter release qualification only with the user's explicit approval of its
scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout. Core's virtual environment has
no ruff, so use one on `PATH`. Also run the suite on real Linux, for
example in a `python:3.14-slim` container without network and with Core on
`PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Tests read only this repository and Core's validators; none
runs whisper-cli, ffmpeg or `ls`, reads a recording or downloads a model.
Live checks are manual, by the user, with their own installs, model file
and recordings. Report exactly what was and was not run, and on which
systems.
