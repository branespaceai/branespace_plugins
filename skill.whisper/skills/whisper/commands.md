# Command reference for this skill

Written against whisper.cpp v1.9.6 (its `whisper-cli` program), FFmpeg's
documentation for release 9.1 and the system's `/bin/ls`. This page lists
every command the skill may run, in full, and nothing else. Any other
command is forbidden.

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

Placeholders: WHISPER, FFMPEG and MODEL are the absolute paths of
whisper-cli, ffmpeg and the model file, INPUT the recording and OUT_DIR the
folder for new files, all from the user or as an earlier message of yours
restated them (SKILL.md, Before the first command, item 5). WORK_DIR is
the plan's working directory. STEM, OUTBASE, TRANSCRIPT, WAV, AUDIO and
LANGCODE are values you fill in as described below.

## Rules for every command

| Argument | Rule |
| --- | --- |
| `WHISPER`, `FFMPEG` | The program's absolute path from the user, ending in `/whisper-cli` or `/ffmpeg`, with folder names of only ASCII letters, digits, `.`, `_` and `-`. A bare name is not on the sealed `PATH`. |
| `MODEL` | The model file's absolute path from the user. Its name starts with `ggml-` and ends in `.bin`, and its name and folder names hold only ASCII letters, digits, `.`, `_` and `-`. |
| `/bin/ls` | Exactly this path, followed by `-ld` and one to four paths. |
| Every path | WHISPER, FFMPEG, MODEL, INPUT, OUT_DIR and the new files are absolute, as the user gave them or derived from them as described below, with no `.` or `..` part, `//` or trailing `/`, no `"`, no two quotation marks of any kind with only spaces between them, and no control, invisible or bidirectional character. Never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts with a dot, such as `/.vol`, which other accounts or removable disks can fill or which lead into such folders. |
| whisper-cli options | Long names only, in the order shown, each value in the next argument. whisper-cli does not understand `--name=value`, and it stops with exit code 0 on an argument it does not know. |
| ffmpeg options | Exactly the options shown, in the order shown. |

## Names of the new files

| Name | What it is | Example |
| --- | --- | --- |
| STEM | INPUT's file name without its last extension, unless the user asks for another name. | `team-call` for `team-call.m4a` |
| OUTBASE | OUT_DIR, `/` and STEM. | `/Users/alice/Recordings/team-call` |
| TRANSCRIPT | OUTBASE and `.txt`, `.srt` or `.vtt`, matching the format option. | `/Users/alice/Recordings/team-call.srt` |
| WAV | OUT_DIR, `/`, STEM and `.16k.wav`. | `/Users/alice/Recordings/team-call.16k.wav` |
| AUDIO | INPUT when its name ends in `.wav`, `.mp3`, `.flac` or `.ogg` in any letter case, otherwise WAV. | `/Users/alice/Recordings/team-call.16k.wav` |

whisper-cli reads WAV, MP3, FLAC and Ogg Vorbis files itself (its help text
says "supported audio formats: flac, mp3, ogg, wav"). Every other format,
such as video, is converted with ffmpeg first (section 2), as whisper.cpp's
README converts input with ffmpeg; so is a file that whisper-cli cannot
read, such as an Ogg file that holds Opus rather than Vorbis audio.

## 1. Check paths

Before transcribing a file that whisper-cli reads itself:

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ld", "INPUT", "OUT_DIR", "TRANSCRIPT"], "cwd": "WORK_DIR"}
```

Before converting:

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ld", "INPUT", "OUT_DIR", "WAV", "TRANSCRIPT"], "cwd": "WORK_DIR"}
```

A filled-in example:

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ld", "/Users/alice/Recordings/team-call.m4a", "/Users/alice/Recordings", "/Users/alice/Recordings/team-call.16k.wav", "/Users/alice/Recordings/team-call.srt"], "cwd": "WORK_DIR"}
```

Output: one line on stdout per path that exists and one error line on
stderr per path that does not. A line that starts with `-` is a regular
file, with `d` a folder and with `l` a link. A missing path is reported
with `No such file or directory`, on macOS as
`ls: /Users/alice/Recordings/team-call.srt: No such file or directory` and
on Linux as
`/bin/ls: cannot access '/home/alice/Videos/lecture.srt': No such file or directory`,
and `ls` then exits with a code that is not 0 (1 on macOS, 2 with GNU `ls`
on Linux). Go on only if INPUT is a regular file, OUT_DIR a
folder and every new file missing. Exit code 0 means that every path
exists, so a new file is already there: never overwrite it. The lines also
show sizes, dates and the owner's account name; they go to the model
provider with the rest of the output.

## 2. Convert to a 16 kHz mono WAV

Only when AUDIO needs converting, or after whisper-cli could not read a
file (exit code 11), and always right after section 1's check before
converting:

```json
{"executable": "/usr/bin/env", "arguments": ["FFMPEG", "-nostdin", "-hide_banner", "-loglevel", "error", "-n", "-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,ogg,wav,w64,mp3,flac,aac,loas,ac3,eac3,dts,dtshd,truehd,mlp,aiff,caf,au,voc,sox,amr,amrnb,amrwb,qcp,dss,gsm,g722,avi,asf,xwma,flv,mpeg,mpegts,mxf,dv,nut,wtv,nuv,wv,ape,tta,tak,mpc,mpc8,shn,dsf,iff,oma,vqf,qoa,lc3,iamf,ircam,nistsphere", "-t", "600", "-i", "INPUT", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "WAV"], "cwd": "WORK_DIR"}
```

A filled-in example:

```json
{"executable": "/usr/bin/env", "arguments": ["/opt/homebrew/bin/ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-n", "-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,ogg,wav,w64,mp3,flac,aac,loas,ac3,eac3,dts,dtshd,truehd,mlp,aiff,caf,au,voc,sox,amr,amrnb,amrwb,qcp,dss,gsm,g722,avi,asf,xwma,flv,mpeg,mpegts,mxf,dv,nut,wtv,nuv,wv,ape,tta,tak,mpc,mpc8,shn,dsf,iff,oma,vqf,qoa,lc3,iamf,ircam,nistsphere", "-t", "600", "-i", "/Users/alice/Recordings/team-call.m4a", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "/Users/alice/Recordings/team-call.16k.wav"], "cwd": "WORK_DIR"}
```

What the options do, from FFmpeg's documentation:

- `-nostdin` turns off interaction on standard input.
- `-hide_banner` and `-loglevel error` print errors only.
- `-n` never overwrites an output file: ffmpeg exits at once if WAV exists.
- `-protocol_whitelist file` allows only the `file` protocol for this
  input, so ffmpeg is documented to refuse a network address that a crafted
  file names (not tested here).
- `-format_whitelist` with the list shown lets ffmpeg open INPUT only as
  one of 54 audio and video formats: MP4, MOV, M4A, M4B and 3GP; Matroska
  and WebM; Ogg and Opus; WAV, RF64 and Wave64; MP3 and MP2; FLAC; AAC and
  LATM; AC-3, E-AC-3, DTS, TrueHD and MLP; AIFF; CAF; Sun AU; Creative
  Voice; SoX; AMR; Qualcomm PureVoice; Olympus DSS dictation; GSM; G.722;
  AVI; WMA, WMV and xWMA; FLV; MPEG program and transport streams, VOB and
  M2TS; MXF; DV; NUT; WTV; NuppelVideo; WavPack; Monkey's Audio; TTA; TAK;
  Musepack; Shorten; DSF and DSDIFF; ATRAC; TwinVQ; QOA; LC3; IAMF; IRCAM;
  NIST SPHERE. Any other format is refused with
  `Format not on whitelist`. That includes the formats that make ffmpeg
  open other files: FFmpeg's concat script, through which a file named like
  a recording could make ffmpeg read another local recording instead
  (tested with ffmpeg 9.1 on 2026-12-04), HLS and DASH playlists, image
  sequences and IMF packages. Each listed format reads only INPUT itself;
  MOV's references to other files stay off, as they are by default.
- `-t 600`, before `-i`, reads at most the first 600 seconds of INPUT.
- `-vn` leaves out video; `-ac 1`, `-ar 16000` and `-c:a pcm_s16le` make a
  mono, 16 kHz, 16-bit WAV, the format of the conversion in whisper.cpp's
  README.

Output: nothing on success. If INPUT has several audio tracks, ffmpeg picks
one by its own stream-selection rules; this skill cannot choose another.

## 3. Transcribe

```json
{"executable": "/usr/bin/env", "arguments": ["WHISPER", "--model", "MODEL", "--language", "LANGCODE", "--duration", "600000", "--output-txt", "--output-file", "OUTBASE", "--file", "AUDIO"], "cwd": "WORK_DIR"}
```

A filled-in example that translates German speech into English SRT
subtitles, after a conversion:

```json
{"executable": "/usr/bin/env", "arguments": ["/opt/homebrew/bin/whisper-cli", "--model", "/Users/alice/whisper-models/ggml-base.bin", "--language", "de", "--translate", "--duration", "600000", "--output-srt", "--output-file", "/Users/alice/Recordings/team-call", "--file", "/Users/alice/Recordings/team-call.16k.wav"], "cwd": "WORK_DIR"}
```

A filled-in example that transcribes the first 5 minutes of an MP3 file on
Linux into plain text:

```json
{"executable": "/usr/bin/env", "arguments": ["/home/linuxbrew/.linuxbrew/bin/whisper-cli", "--model", "/home/alice/whisper-models/ggml-base.bin", "--language", "auto", "--duration", "300000", "--output-txt", "--output-file", "/home/alice/Podcasts/episode-12", "--file", "/home/alice/Podcasts/episode-12.mp3"], "cwd": "WORK_DIR"}
```

The options, in this order:

- `--model MODEL`: the model file.
- `--language LANGCODE`: a code from the list below, or `auto`. Without
  it, whisper-cli assumes `en`; with an unknown code it prints
  `error: unknown language` and exits 0 without reading anything.
- `--translate`, only when the user asks for English: whisper translates
  the speech into English. An English-only model ignores it and prints a
  warning.
- `--duration` and a number of milliseconds: `600000` (10 minutes) or a
  smaller whole number of minutes, `60000` per minute. whisper.cpp stops at
  the end of a shorter recording.
- Exactly one format: `--output-txt`, `--output-srt` or `--output-vtt`.
- `--output-file OUTBASE`: the new file's path without its extension;
  whisper-cli adds `.txt`, `.srt` or `.vtt`. Without this option it would
  name the file after AUDIO, such as `team-call.16k.wav.srt`.
- `--file AUDIO`: the recording, or WAV after a conversion.

Output: the transcript on stdout, one segment per line, as
`[00:00:00.000 --> 00:00:04.000]` followed by the text, and the log on
stderr. The log has a line with `processing 'AUDIO' (N samples, S sec)`,
where S is the length of AUDIO in seconds, and, after all of it was
processed, `output_txt: saving output to 'TRANSCRIPT'` (or `output_srt`,
`output_vtt`). whisper-cli opens TRANSCRIPT only then, with a plain C++
file stream that replaces an existing file without asking: that is why
section 1 runs first. The text file holds one segment per line without
times; the SRT file holds numbered cues with times such as
`00:00:01,000 --> 00:00:04,000`; the WebVTT file starts with `WEBVTT` and
holds cues with times such as `00:00:01.000 --> 00:00:04.000`.

## 4. Check after a stopped or unclear command

After deadline exceeded, a stopped command, output limit exceeded, no
result, or an agreed command whose result no later reply reports, check
the new files before anything else; leave WAV out if nothing was
converted:

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ld", "WAV", "TRANSCRIPT"], "cwd": "WORK_DIR"}
```

A file that exists now may be incomplete: never use, replace or overwrite
it. Tell the user what you found; a new attempt needs a new STEM, or the
user moving the file, and then starts again with section 1.

## Languages

LANGCODE is `auto` or one of these codes, each with whisper.cpp's name for
the language (from its language table at v1.9.6):

```text
en english
zh chinese
de german
es spanish
ru russian
ko korean
fr french
ja japanese
pt portuguese
tr turkish
pl polish
ca catalan
nl dutch
ar arabic
sv swedish
it italian
id indonesian
hi hindi
fi finnish
vi vietnamese
he hebrew
uk ukrainian
el greek
ms malay
cs czech
ro romanian
da danish
hu hungarian
ta tamil
no norwegian
th thai
ur urdu
hr croatian
bg bulgarian
lt lithuanian
la latin
mi maori
ml malayalam
cy welsh
sk slovak
te telugu
fa persian
lv latvian
bn bengali
sr serbian
az azerbaijani
sl slovenian
kn kannada
et estonian
mk macedonian
br breton
eu basque
is icelandic
hy armenian
ne nepali
mn mongolian
bs bosnian
kk kazakh
sq albanian
sw swahili
gl galician
mr marathi
pa punjabi
si sinhala
km khmer
sn shona
yo yoruba
so somali
af afrikaans
oc occitan
ka georgian
be belarusian
tg tajik
sd sindhi
gu gujarati
am amharic
yi yiddish
lo lao
uz uzbek
fo faroese
ht haitian creole
ps pashto
tk turkmen
nn nynorsk
mt maltese
sa sanskrit
lb luxembourgish
my myanmar
bo tibetan
tl tagalog
mg malagasy
as assamese
tt tatar
haw hawaiian
ln lingala
ha hausa
ba bashkir
jw javanese
su sundanese
yue cantonese
```

Note `jw` for Javanese and `yue` for Cantonese. If the user is not sure of
the language, use `auto`.

## Exit codes and failures

These results come from whisper-cli's source at v1.9.6 and FFmpeg's
documentation; none of the whisper-cli and ffmpeg results was observed in a
live run. The `ls` results of section 1 and the `env` results for exit
codes 126 and 127 were checked with macOS's and Debian's programs, outside
Branespace.

| Result | Meaning | What to do |
| --- | --- | --- |
| whisper-cli 0, stderr has `saving output to 'TRANSCRIPT'` and no line starts with `error:` | Transcribed: whisper-cli processed AUDIO up to `--duration` and wrote TRANSCRIPT. | Report it (SKILL.md, One transcription, step 7). |
| whisper-cli 0, stderr has `error: unknown argument` or `error: unknown language`, followed by the usage text | whisper-cli stopped before reading the audio and wrote nothing; it exits 0 after these two errors. | Fix the command only within the forms above, or ask the user for LANGCODE; never add options. |
| whisper-cli 0, no `saving output to` line | Unexpected: whisper-cli did not say that it wrote TRANSCRIPT. | Do not report success; run section 4 and tell the user. |
| whisper-cli 1, stderr has `requires value` | An option lacks its value; nothing was read or written. | Fix the command within the forms above. |
| whisper-cli 2 or 11, stderr has `error: input file not found` | AUDIO does not exist; nothing was written. | Check INPUT with the user. |
| whisper-cli 3, stderr has `error: model file not found` or `error: failed to initialize whisper context` | MODEL is missing or is not a usable model file; nothing was written. | Stop; the user checks MODEL in their own terminal (setup steps 3 and 4, [setup.md](setup.md)). |
| whisper-cli 10, stderr has `failed to process audio` | whisper.cpp could not process the audio; nothing was written. | Tell the user; do not repeat it at once. |
| whisper-cli 11, stderr has `failed to read audio file` | whisper-cli could not decode AUDIO, for example an Ogg file that holds Opus audio; nothing was written. | If FFMPEG is known, run section 1's check before converting and go on only as section 1 says, then run section 2 and transcribe WAV; otherwise ask the user for ffmpeg (setup step 2). |
| whisper-cli 11, stderr has `failed to open` and `for writing` | whisper-cli processed the audio but could not create TRANSCRIPT, for example because OUT_DIR is not writable. | Tell the user; another OUT_DIR needs a new section 1 check. |
| ffmpeg 0, no output | Converted: WAV holds at most the first 600 seconds of INPUT's audio. | Run section 3 with WAV as AUDIO. |
| ffmpeg not 0, stderr says that WAV already exists | `-n` stopped ffmpeg before it wrote anything. | Never overwrite: ask the user for another STEM. |
| ffmpeg not 0, stderr has `Format not on whitelist` | INPUT is not in one of the formats "convert" opens, or it is a crafted file that would make ffmpeg read other files; nothing was written. | Tell the user that this skill cannot convert the file. Never run ffmpeg on it in another form. |
| ffmpeg not 0, any other error | ffmpeg could not read INPUT or write WAV, for example a file without an audio track; it may have left a partial WAV. | Tell the user what stderr says; never transcribe a partial WAV. |
| 127, stderr starts with `env:` on macOS or `/usr/bin/env:` on Linux and ends with `No such file or directory` | WHISPER or FFMPEG is not the program's path. | Ask the user for the output of `command -v whisper-cli` or `command -v ffmpeg` from their own terminal. |
| 126, stderr starts with `env:` on macOS or `/usr/bin/env:` on Linux and ends with `Permission denied` | WHISPER or FFMPEG is not an executable file, for example a folder. | Ask the user for the output of `command -v whisper-cli` or `command -v ffmpeg` from their own terminal. |
| launch failed, with no exit code or output | Branespace could not start `/usr/bin/env`, for example because the working folder is invalid, so nothing ran. | Stop and tell the user; do not retry. |
| deadline exceeded | Branespace stopped the command after 120 seconds. whisper-cli's stdout then holds only the first part of the transcript and TRANSCRIPT is normally not written yet; ffmpeg may leave a partial WAV. | Never run it again by yourself. Tell the user, run section 4, and offer fewer minutes or a smaller model for a new attempt. |
| output limit exceeded | Output was cut off at 786,432 bytes. | Never use the partial output as complete; run section 4 and tell the user. |
| outcome unknown, or no result | Branespace cannot tell whether the command ran or how it ended. | Never run it again by yourself; run section 4 and tell the user what you found. |

For "convert" and "transcribe": Exit code 1, 2, 3, 10, 11, 126 or 127, or
launch failed (no exit code or output), means that the command wrote no
transcript, and ffmpeg's `-n` error means that it wrote nothing. Every
other result, except the success rows above, is an unknown outcome,
including deadline exceeded, a stopped command and output limit exceeded:
never run it again by yourself. So is an agreed command whose result no
later reply reports, such as after a turn that was interrupted or failed.
Run the check in section 4, tell the user what you found and ask.
