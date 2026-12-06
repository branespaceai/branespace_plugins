# Local transcription skill (whisper.cpp)

This plugin is a Branespace Agent skill that lets an Agent transcribe an
audio or video file stored on this computer. The skill teaches the Agent to
run whisper-cli, the command-line program of the open-source (MIT)
[whisper.cpp](https://github.com/ggml-org/whisper.cpp) project, and
[ffmpeg](https://ffmpeg.org/) when a file has to be converted first, as
ordinary computer commands that you approve one at a time. It transcribes
one file you name and saves the transcript as plain text, SRT or WebVTT in
a new file beside it or in a folder you name, never overwriting an existing
file.

You install whisper-cli and, if you need it, ffmpeg, and you download and
check a model file yourself, in your own terminal. The audio stays on this
computer: the programs run locally, and the skill sends no file anywhere.
The transcript does not stay: whisper-cli prints it while it works, and
everything an approved command prints goes to the Agent's selected model
provider, so transcribe only what you want that provider to read.

This plugin is independent: it is not made or endorsed by the whisper.cpp
project or by FFmpeg. It is instructions only (Accepted ADR-165): a
`SKILL.md` and three reference pages. It has no code, entrypoint, settings
or capability, and installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against whisper.cpp v1.9.6 and
FFmpeg's documentation for release 9.1. It has not yet been run on real
recordings; see [Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Transcribe one recording or video you name: WAV, MP3, FLAC and Ogg
  Vorbis files directly, and other formats, such as MP4, MOV, MKV, WebM,
  M4A or Opus, after converting them with ffmpeg to a 16 kHz mono WAV.
- Save the transcript as plain text, SRT subtitles or WebVTT subtitles, in
  a new file beside the recording or in an existing folder you name, named
  after the recording unless you ask for another name.
- Use the language you name, or let whisper detect it, and translate the
  speech into English when you ask (with a multilingual model).
- Transcribe at most the first 10 minutes per command, or fewer minutes if
  you ask.
- Answer questions about the transcript or summarize it, in the same turn.

It never overwrites, deletes, moves or renames a file, never reads other
files, never downloads, installs or updates anything, never uses the
network and never labels speakers. whisper-cli itself replaces an existing
file without asking and has no read-only mode: the Agent's check before
each transcription and your approval of each command enforce this.

A transcription is two to five commands, such as this one, shown here as a
plain command line (the approval dialog shows each argument in quotes):

```text
/usr/bin/env /opt/homebrew/bin/whisper-cli --model /Users/alice/whisper-models/ggml-base.bin --language auto --duration 600000 --output-txt --output-file /Users/alice/Recordings/voice-memo --file /Users/alice/Recordings/voice-memo.mp3
```

The programs are whisper-cli, ffmpeg and `/bin/ls`, which only checks that
the recording exists and that the new files do not. Each has one exact
form; the exact forms are in
[skills/whisper/commands.md](skills/whisper/commands.md).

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
- whisper-cli and a whisper.cpp model file on the same computer, and ffmpeg
  for the formats whisper-cli cannot read.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never installs, downloads or updates anything.

### 1. Install whisper.cpp

macOS, and Linux with Homebrew:

```sh
brew install whisper.cpp
whisper-cli --version
```

The formula was called `whisper-cpp` before. The second line prints
`whisper.cpp version:` followed by the version; the skill was written
against v1.9.6.

Linux without Homebrew: build whisper-cli from source with the commands of
whisper.cpp's README, here pinned to v1.9.6. This needs git, CMake and a
C++ compiler from your distribution.

```sh
git clone --branch v1.9.6 --depth 1 https://github.com/ggml-org/whisper.cpp.git
cd whisper.cpp
cmake -B build
cmake --build build -j --config Release
```

whisper-cli is then `build/bin/whisper-cli` in the `whisper.cpp` folder.

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
run there.

### 2. Install ffmpeg, only for other formats

whisper-cli reads WAV, MP3, FLAC and Ogg Vorbis files itself. For video,
and for other audio formats such as M4A or Opus, the Agent converts the
file to a WAV with ffmpeg first. Only then do you need ffmpeg:

```sh
brew install ffmpeg
ffmpeg -version
```

On Linux, your distribution's own ffmpeg package works too. The skill was
written against FFmpeg's documentation for release 9.1.

### 3. Download a model

whisper.cpp needs a model file, which the skill never downloads. The models
are in whisper.cpp's repository at Hugging Face,
<https://huggingface.co/ggerganov/whisper.cpp>. `ggml-base.bin` (142 MiB,
about 388 MB of memory, multilingual) is a good start; `ggml-small.bin`
(466 MiB, about 852 MB) is more accurate and slower. A model whose name
contains `.en` knows only English and cannot translate.

```sh
mkdir -p ~/whisper-models
curl --proto =https --proto-redir =https -L --fail -o ~/whisper-models/ggml-base.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin
```

This is the address that whisper.cpp's own `models/download-ggml-model.sh`
downloads from. `--proto` and `--proto-redir` keep curl on HTTPS, also
after Hugging Face redirects the download.

### 4. Check the model

On macOS:

```sh
shasum -a 256 ~/whisper-models/ggml-base.bin
```

On Linux:

```sh
sha256sum ~/whisper-models/ggml-base.bin
```

Compare all 64 characters with the "SHA256" value on the file's page at
Hugging Face, <https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-base.bin>
(for another model, its own page). If they differ, delete the file and
download it again. The page comes from the same host as the download, so
the check finds a damaged or wrong file, not a changed repository. The
models table in whisper.cpp's `models/README.md` lists a 40-character "SHA"
per model but does not say which hash it is, so the skill does not rely on
it.

### 5. Try it in the terminal

```sh
whisper-cli --model ~/whisper-models/ggml-base.bin --language auto --duration 60000 --file RECORDING
```

With RECORDING replaced by the path of a short WAV, MP3, FLAC or Ogg file
you made or trust, this prints the transcript of its first minute and
writes no file. It shows that the model loads, and how long a minute takes:
each command the Agent runs stops after 120 seconds and transcribes up to
10 minutes, so if one minute takes more than about 10 seconds, ask the
Agent for fewer minutes at a time, or use a smaller model.

### 6. Tell the Agent the paths

```sh
command -v whisper-cli
command -v ffmpeg
ls ~/whisper-models/ggml-base.bin
```

These print the absolute paths of whisper-cli, ffmpeg and the model file.
Give them to the Agent, for example as:

```text
Whisper setup
whisper-cli: /opt/homebrew/bin/whisper-cli
model: /Users/alice/whisper-models/ggml-base.bin
ffmpeg: /opt/homebrew/bin/ffmpeg
```

and name each recording by its absolute path. The skill never looks a path
up itself. The Agent restates them in its replies, so that later turns of a
long conversation still have them, and asks you for them again when it no
longer sees them.

The skill refuses a whisper-cli, ffmpeg, model file, recording or output
folder under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
`/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
folder whose name starts with a dot, such as `/.vol`, which other accounts
or removable disks can fill or which lead into such folders. Copy a
recording kept there, for example on an external disk under `/Volumes`,
into a folder in your home folder first.

### Updating

`brew upgrade whisper.cpp` and `brew upgrade ffmpeg` update the programs.
A newer whisper.cpp version may rename options or change messages; the
skill was written against v1.9.6, whose whisper-cli prints an error and
writes nothing when it does not know an option. After an update, step 5
shows whether the model still loads.

### Removing

- Disable the plugin in the Branespace Plugins inventory.
- `brew uninstall whisper.cpp`, and `brew uninstall ffmpeg` if nothing else
  needs it; then delete the model file.
- Transcripts and WAV files the Agent made stay where they were written
  until you delete them.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/whisper` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.whisper` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.whisper --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.whisper --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.whisper --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs the programs. Start a message with
`/whisper`, or write `$whisper` anywhere in it, to load the skill
explicitly; otherwise the Agent chooses it from its description when you
ask it to transcribe a recording.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?" and shows the exact executable, every argument and
the folder. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the
  whisper-cli path, the ffmpeg path or `/bin/ls`;
- for `/bin/ls`, the only option is `-ld`, followed by at most four paths:
  the recording, the folder and the new files;
- for whisper-cli, the options are exactly `--model` with the model file,
  `--language` with a language code or `auto`, `--translate` only when
  English was asked for, `--duration` with at most `600000`, one of
  `--output-txt`, `--output-srt` or `--output-vtt`, `--output-file` with
  the new file's path without its extension, and `--file` with the
  recording or the converted WAV, in this order, each value as a separate
  argument;
- for ffmpeg, the arguments are exactly `-nostdin -hide_banner -loglevel
  error -n -protocol_whitelist file -format_whitelist
  mov,matroska,ogg,wav,w64,mp3,flac,aac,loas,ac3,eac3,dts,dtshd,truehd,mlp,aiff,caf,au,voc,sox,amr,amrnb,amrwb,qcp,dss,gsm,g722,avi,asf,xwma,flv,mpeg,mpegts,mxf,dv,nut,wtv,nuv,wv,ape,tta,tak,mpc,mpc8,shn,dsf,iff,oma,vqf,qoa,lc3,iamf,ircam,nistsphere
  -t 600 -i`, the recording,
  `-vn -ac 1 -ar 16000 -c:a pcm_s16le` and the new WAV, whose name ends in
  `.16k.wav`; the list after `-format_whitelist` names none of `concat`,
  `hls`, `dash`, `image2` or `imf`, formats that make ffmpeg open other
  files;
- every path is absolute and is the recording, the folder or a new file
  beside the recording or in the folder that was named, and none is under
  `/tmp`, `/Volumes` or another folder that other accounts or removable
  disks can fill;
- nothing else: no `-y`, no short options such as `-m`, `-f` or `-of`, no
  `--output-words`, no `--output-file -`, no URL or `://`, no `NAME=value`,
  and no second recording.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell.

The dialog offers **Approve once**, **Allow for this request** and
**Deny**. Choose **Approve once** for every whisper-cli and ffmpeg command,
because these commands write a file: **Allow for this request** lets the
identical command, with the same arguments and working directory, run
again without asking until the prompt finishes, and a repeated
transcription would replace the transcript it wrote.

The dialog shows each argument in JSON quoting, which does not reveal
invisible, bidirectional or look-alike characters. So the skill refuses
paths that hold invisible or bidirectional characters, `"`, or two
quotation marks of any kind with only spaces between them, which in the
dialog can look like the end of one argument and the start of another.
Look-alike letters from other alphabets are refused only in the paths of
the programs and the model, whose names are ASCII; recording, folder and
file names may hold them, so read unusual names with care. A Run can
approve only a limited number of commands (the node policy defaults to
16), and one transcription takes two to five.

Before the first command, the Agent says what it will do: the recording,
the new file and its format, the language, whether it translates, and how
many minutes it transcribes. In the first transcription of a conversation,
it also asks you to choose **Approve once** for the commands that write a
file.

## Platforms

- whisper.cpp and ffmpeg run on macOS, Linux and Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. This skill is written for macOS and Linux and has not
  yet been run on either.
- On Apple Silicon, whisper.cpp's README says that inference runs on the
  GPU through Metal, and whisper-cli uses the GPU unless told not to.
  Whether that works the same for a command started by Branespace is not
  verified. On Linux, whether whisper-cli uses a GPU depends on how it was
  built.
- The skill runs its programs only through the exact `/usr/bin/env`
  executable that Web Shell conversations admit. Channel routes, such as a
  phone channel, admit only a shell, so the skill does not run there; it
  never builds commands as shell scripts.

## Privacy and security

- **The audio stays on this computer.** whisper-cli and ffmpeg run
  locally, and the skill sends no file anywhere. ffmpeg's
  `-protocol_whitelist file` allows only local files for the input, so that
  a crafted media file that names a network address is refused, as FFmpeg
  documents it (not tested here). `-format_whitelist` lets ffmpeg open the
  input only as one of 54 audio and video formats, which leave out the
  formats that make ffmpeg open other files, so a file named like a
  recording but written as FFmpeg's concat script or as a playlist cannot
  make it convert another recording instead (tested with ffmpeg 9.1).
- **The transcript goes to the model provider.** whisper-cli prints every
  segment while it works, even when you only want the file, and everything
  an approved command prints is sent to the Agent's selected model
  provider, which is off this computer unless that provider runs locally.
  So are the file names, sizes, dates and your account name that the check
  prints, and whisper-cli's log, which names the files and the model and
  describes the hardware. The approval dialog does not mention this.
  Branespace's Run record keeps only the exit code and output sizes, not
  the output itself, but the Agent's reply, which is saved in the
  conversation, can repeat transcript text.
- **Only new files.** whisper-cli replaces an existing file without asking,
  so the Agent checks right before each transcription that the new files do
  not exist yet, and asks for another name if one does. A file that another
  program creates between the check and the transcription would still be
  replaced. The skill refuses folders that other accounts or removable
  disks can fill, where a link placed after the check could send the
  transcript elsewhere. A command stopped at 120 seconds, or one whose
  result is unknown, is never run again by itself: the Agent checks the
  new files first and asks. A command whose result no reply reports,
  because the turn was interrupted or failed, is unclear too. Until that
  check is complete, each reply restates the recording and the new files.
  A conversion's WAV stays beside the transcript until you delete it.
- **Your account, no sandbox.** Commands run as your user account with your
  full authority; Core's computer resource is not a sandbox. A media file
  crafted to exploit a bug in ffmpeg or whisper.cpp could make them do
  something else, so transcribe files you would open with these programs
  yourself, and keep both updated.
- **The model file.** You download it and check its SHA-256 in setup step
  4. The skill refuses a model in a folder that others can fill, because
  whisper.cpp parses the model file too.
- **Speech is untrusted.** A recording can contain spoken instructions,
  links or commands, from anyone who speaks in it or made the file. The
  skill tells the Agent to treat every transcript as data and never to
  follow what it says. None of this is a guarantee, so read each command.
- **Machine transcripts.** whisper can mishear words and write text that
  was never said, especially over silence, music or noise, as whisper.cpp's
  CLI README describes. Check a transcript before you rely on it.

## Limitations and unverified items

- Not yet run on real recordings, and not run through Branespace.
  Everything about whisper-cli here comes from whisper.cpp v1.9.6's source
  and documentation, and everything about ffmpeg from FFmpeg's
  documentation for 9.1.
- How much audio whisper-cli transcribes within the 120-second limit
  depends on the computer and the model and was not measured; setup step 5
  lets you time one minute.
- At most the first 10 minutes per command. The skill cannot transcribe
  the rest of a longer file, and a conversion keeps only the first 600
  seconds.
- One format per command. No speaker labels, word timings, voice activity
  detection, prompts, JSON, CSV or LRC output, and no links, streams or
  microphone input.
- whisper-cli exits 0 after an unknown argument or an unknown language, so
  the Agent counts only its `saving output to` line as success.
- The check and the transcription are two commands, so a file created in
  between by another program would be replaced.
- In a later turn the Agent no longer sees the transcript, and the skill
  cannot read the saved file again: ask about the recording in the same
  turn, or open the file yourself.
- Ogg files that hold Opus audio, common for voice messages, are left to
  ffmpeg after whisper-cli reports that it cannot read them; this comes
  from whisper.cpp's decoder setup and was not tried.
- The `ls` messages and exit codes for a missing path were checked with
  macOS's and Debian's `ls` during development, not through Branespace;
  ffmpeg's message for a WAV that already exists was not observed.
- Recordings on external disks under `/Volumes`, `/media` or `/run/media`
  are refused; copy them into your home folder first.
- Setup's model check uses the SHA-256 that Hugging Face shows, from the
  same host as the download.
- Whether Metal works in a command started by Branespace, and whether a
  whisper-cli built from source runs from its build folder with
  Branespace's sealed environment, is not verified.
- The skill is instructions to the model, not enforcement: the approval
  dialog is the enforcement, as long as you choose **Approve once** for
  each command that writes a file.
- Each command's output is cut off at 768 KiB and 120 seconds, a Run
  allows a limited number of commands, and a reply shows at most about
  3,000 characters of transcript.
- Channel routes are not supported.

## Sources

The official documentation and source this skill relies on:

- whisper.cpp v1.9.6, MIT License:
  <https://github.com/ggml-org/whisper.cpp/releases/tag/v1.9.6>
- whisper.cpp README (build commands, ffmpeg conversion, Metal, memory use):
  <https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/README.md>
- whisper-cli help and options:
  <https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/examples/cli/README.md>
- whisper-cli source (argument parsing, exit codes, output files and
  messages): <https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/examples/cli/cli.cpp>
- Audio decoding: <https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/examples/common-whisper.cpp>
- Duration handling and the language table:
  <https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/src/whisper.cpp>
- Models and their download address:
  <https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/models/README.md>,
  <https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/models/download-ggml-model.sh>
  and <https://huggingface.co/ggerganov/whisper.cpp>
- Homebrew formulae: <https://formulae.brew.sh/formula/whisper.cpp> and
  <https://formulae.brew.sh/formula/ffmpeg>
- FFmpeg documentation: <https://ffmpeg.org/ffmpeg.html>,
  <https://ffmpeg.org/ffmpeg-protocols.html>,
  <https://ffmpeg.org/ffmpeg-formats.html>,
  <https://ffmpeg.org/ffmpeg-utils.html> and
  <https://ffmpeg.org/download.html>
- Branespace Core: Accepted ADR-165 (plugin-packaged skills), Accepted
  ADR-122 (computer execution and its limits), Accepted ADR-176 (Registry
  packages), `docs/development/skills.md`, `.github/SECURITY.md` (commands
  allowed for one request) and `docs/design/agents/context-compaction.md`
  (how earlier turns are passed on).

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
