# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails because a program or the model file is
missing or unusable, walk them through the relevant steps and let them run
the commands themselves. The plugin's README has the same steps in more
detail.

## 1. Install whisper.cpp

- macOS, and Linux with Homebrew: `brew install whisper.cpp` (the formula
  was called `whisper-cpp` before).
- Linux without Homebrew: build whisper-cli from whisper.cpp's source, as
  its README describes; the plugin's README has the commands, with the
  version pinned. whisper-cli is then `build/bin/whisper-cli` in the
  `whisper.cpp` folder.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there.

```sh
brew install whisper.cpp
whisper-cli --version
```

The second line prints `whisper.cpp version:` followed by the version. The
skill was written against whisper.cpp v1.9.6.

## 2. Install ffmpeg, only for other formats

whisper-cli reads WAV, MP3, FLAC and Ogg Vorbis files itself. For video,
and for other audio formats such as M4A or Opus, the Agent converts the
file to a WAV with ffmpeg first. Only then is ffmpeg needed:

```sh
brew install ffmpeg
ffmpeg -version
```

On Linux, the distribution's own ffmpeg package works too. The skill was
written against FFmpeg's documentation for release 9.1.

## 3. Download a model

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

## 4. Check the model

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
(for another model, its own page). If they differ, the user deletes the
file and downloads it again. The page comes from the same host as the
download, so the check finds a damaged or wrong file, not a changed
repository. The models table in whisper.cpp's `models/README.md` lists a
40-character "SHA" per model but does not say which hash it is, so the
skill does not rely on it.

## 5. Try it in the terminal

```sh
whisper-cli --model ~/whisper-models/ggml-base.bin --language auto --duration 60000 --file RECORDING
```

With RECORDING replaced by the path of a short WAV, MP3, FLAC or Ogg file
the user made or trusts, this prints the transcript of its first minute and
writes no file. It shows that the model loads, and how long a minute takes:
each command the Agent runs stops after 120 seconds and transcribes up to
10 minutes, so if one minute takes more than about 10 seconds, the user
asks the Agent for fewer minutes at a time or uses a smaller model.

## 6. Tell the Agent the paths

```sh
command -v whisper-cli
command -v ffmpeg
ls ~/whisper-models/ggml-base.bin
```

These print the absolute paths of whisper-cli, ffmpeg and the model file.
The user gives them to the Agent, for example as:

```text
Whisper setup
whisper-cli: /opt/homebrew/bin/whisper-cli
model: /Users/alice/whisper-models/ggml-base.bin
ffmpeg: /opt/homebrew/bin/ffmpeg
```

and names each recording by its absolute path. The skill never looks a
path up itself. The Agent restates them in its replies, so that later turns
of a long conversation still have them, and asks for them again when it no
longer sees them.

The skill refuses a whisper-cli, ffmpeg, model file, recording or output
folder under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
`/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
folder whose name starts with a dot, such as `/.vol`, which other accounts
or removable disks can fill or which lead into such folders. A recording
kept there, for example on an external disk under `/Volumes`, is copied
into a folder in the home folder first.

## Updating

`brew upgrade whisper.cpp` and `brew upgrade ffmpeg` update the programs.
A newer whisper.cpp version may rename options or change messages; the
skill was written against v1.9.6, whose whisper-cli prints an error and
writes nothing when it does not know an option. After an update, step 5
shows whether the model still loads.

## Removing

- Disable the plugin in the Branespace Plugins inventory.
- `brew uninstall whisper.cpp`, and `brew uninstall ffmpeg` if nothing
  else needs it; then delete the model file.
- Transcripts and WAV files the Agent made stay where they were written
  until the user deletes them.
