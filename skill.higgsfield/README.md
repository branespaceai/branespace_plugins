# Images and videos for Higgsfield

This plugin is a Branespace Agent skill that lets an Agent generate one image
or one short video at a time through Higgsfield AI's developer API, with your
own Higgsfield API key. The skill folder ships three small Python entry
scripts for the Agent, `hf_review.py` for the estimate, `hf_write.py` for the
generation and the cancel, and `hf_rest.py` for status reads, downloads,
attachments, receipts and the setup check; one script for your own terminal,
`hf_terminal.py`; and six helper modules. The Agent runs its scripts as
ordinary computer commands that you approve one at a time.

You save your own key in the operating system's credential store from your
own terminal; Branespace Core does not store it, and the scripts never write
it to a file (see [Security](#security)). Whatever an approved command prints
goes to the Agent's model provider.

The plugin is a skill under Accepted ADR-165: a `SKILL.md`, three reference
pages and ten script files. It has no entrypoint, settings or capability, and
installing it grants the Agent nothing. Core never imports or runs the
scripts; only a computer command you approve does.

This skill works with Higgsfield. It is not made or endorsed by Higgsfield.
The name Higgsfield is used only to say what it works with. No Higgsfield
logo or brand asset is included.

Release status: an R&D candidate intended for the Branespace Registry; it is
not published there yet, so for now it is installed from a local folder.

Status: 0.1.0, written against Higgsfield's public developer documentation
as of October 2026. R&D candidate: not yet run against a live Higgsfield
account. See [Limitations](#limitations-and-unverified-items).

## What the Agent can do

Six fixed profiles: Recraft V4.1, Ideogram 4.0 and Grok Imagine 2.0 for
images, and Seedance 2.0, Kling 3.0 Turbo and MiniMax H3 for videos.

1. `estimate` (one turn): a priced review of one exact request's settings.
   Higgsfield prices the settings with a fixed neutral placeholder prompt in
   place of yours; your prompt is not sent to Higgsfield in this turn.
2. `generate` (a later turn, after you reply with the confirmation code):
   the agreed most-you-accept amount and two typed acknowledgements first
   and the prompt last; a final price check of the exact request, which is
   the first time the prompt is sent to Higgsfield; a refusal above the
   agreed amount; a durable receipt with a stored Idempotency-Key; one
   submission, never retried.
3. `status`: reads of one recorded request, with a bounded wait.
4. `cancel`: one queued request of a local receipt, in one approval.
5. `save`: a credential-free download of a completed request's outputs into
   a private results folder of yours.
6. `attach`: a copy of one saved image into the conversation, when you ask
   and it fits Core's limits. Videos never are attached.
7. `receipts` and `check`: local listings, without the network.
8. Your own terminal steps: `signin`, `signout`, `caps` and `resolve`.

It never uploads files, never animates an image or uses references or
webhooks, never calls another route, a balance or account endpoint,
Higgsfield's MCP, CLI or SDK, never sends your prompt to Higgsfield before
your reply with the code, never retries, never loops on status across
commands, never
attaches a video, never prints a link, never rewrites your prompt or strips
an output's metadata, and never keeps the key in a file, an argument, the
environment, a log or the output. It cannot keep your prompt from the
Agent's model provider: your own message, which holds it, reaches that
provider before any command runs.

## Requirements

- Your own Higgsfield API account and key, with a small prepaid balance.
- `/usr/bin/python3` 3.9 or later. On macOS it runs the Python of Xcode or the
  Command Line Tools, which may first offer to install them.
- The operating system's credential store: the login Keychain on macOS, the
  Secret Service with an unlocked default collection on Linux, or Credential
  Manager on Windows.
- An Agent Profile whose computer plan admits the exact executable
  `/usr/bin/env`, as Web Shell conversations do.

## Setup

The steps are in [setup.md](skills/higgsfield/setup.md): create an account and
a key in the Higgsfield API console, keep auto top-up off, and save the key
from your own terminal, outside any Branespace turn folder:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.higgsfield/skills/higgsfield/hf_terminal.py signin
```

Keep auto top-up off in the Higgsfield API console. Your prepaid balance is
then the hard ceiling on what any generation can cost. A dedicated
Higgsfield organization with a small balance is the practical budget for
this skill.

Write money amounts as a number followed by USD, such as 0.50 USD.
Branespace reads a dollar sign followed by letters, or by digits joined to
letters or a dash, such as $5k or $10-20, as the name of a skill and refuses
the whole message.

## Enable it in Branespace

Install it from a local copy of this repository, in one of two ways, never
both: with both, `/higgsfield` and `$higgsfield` name two skills, and Core
refuses the message as ambiguous until you disable one.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/higgsfield` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.higgsfield` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.higgsfield --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.higgsfield --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.higgsfield --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots. Enabled skills are
available to every current Agent Profile. Start a message with
`/higgsfield`, or write `$higgsfield` anywhere in it, to load the skill
explicitly, ideally in the Profile below; otherwise the Agent chooses it from
its description. To stop using it, disable the plugin in the Plugins
inventory.

## Approving each command

Check every command before you approve it:

- the executable is `/usr/bin/env`, and the next arguments are exactly
  `/usr/bin/python3`, `-I`, `-S` and `-B`, then the script path; no `env`
  option such as `-C`, `-P`, `-S`, `-i` or `-u` comes before
  `/usr/bin/python3`, because it would change the folder, the program search
  or the environment, and no `-O`;
- the script path is exactly the folder (`cwd`) with its final `/work`
  replaced by `/inputs/skill-<32 hex>/` and then `hf_rest.py`,
  `hf_review.py` or `hf_write.py`, and nothing else; never `hf_terminal.py`;
- the script path contains no `..`, no `/./` and no `//`;
- the command word and options are exactly one of the forms in commands.md,
  each option once, written `--name=value`, in that order;
- every receipt ID is one the Agent showed you from earlier output;
- `hf_review.py estimate` appears only when you asked for an image or a
  video, with your prompt and settings; it sends Higgsfield only the
  settings with the fixed placeholder prompt shown in commands.md, never your
  prompt, for a price, and generates nothing; `--max-usd=`, when present, is
  the most you said you accept;
- `hf_write.py generate` appears only when your latest message contains the
  confirmation code of that exact agreement, the same as its `--confirm=`
  value; its first options `--max-usd=`, `--spend=`
  and `--send-prompt-to=` show the most you accept to pay and the companies
  you accept, exactly as in the agreement; its settings and its prompt (the
  last option) match the agreement; it first sends your prompt for a final
  price check of the exact request and then, only if that price is at most
  `--max-usd=`, for the generation;
- `hf_write.py cancel` appears only when you asked to cancel that
  generation, and `hf_rest.py attach` only when you asked to attach that
  image and accepted that it goes to the model provider, which its
  `--send-image-to=` text says;
- the command is never `signin`, `signout`, `caps` or `resolve`, which run
  only in your own terminal;
- nothing names `Branespace/Higgsfield`, `branespace/higgsfield`,
  `Keychains`, `security`, `secret-tool`, a key, `-c`, `-m`, another script,
  `NAME=value`, a shell, `mv`, `rm`, `cp`, `cat`, `script` or `expect`:
  `/usr/bin/script` and `/usr/bin/expect` can fake a terminal for `resolve`
  or `caps`, and `/usr/bin/security` can print the key;
- deny anything else, including any command that reads a file;
- in the Web Shell, deny any "Read this file?" or "Send this file to the
  model?" for a path under the state folder or `~/Library/Keychains`.

What the checklist cannot prove is that the script belongs to this skill.
Every skill's folder in the turn is named `skill-` and 32 hex characters, so
another installed skill that ships a file with the same name, or any program
running as you that puts such a file in the turn's folder, would pass every
item. Install only skills you trust. The first output line's digests are only
a build identifier for the Agent: the running file computes them, and the Web
Shell does not show you command output, so check the files themselves before
you install or import them (see [Script digests](#script-digests)). A Run can
approve only a limited number of commands (the node policy defaults to 16); a
generation takes an estimate, then in a later turn a generate, a status read
or two and a save.

## How a generation is agreed

1. **The estimate.** The Agent runs `estimate` with your exact prompt and
   settings. Higgsfield prices the settings with the fixed placeholder prompt
   neutral-v1, "A plain white ceramic cup on a wooden table in soft
   daylight.", never with yours; the script records a review of the real
   request and of the most you accept, and prints a stamp and a confirmation
   code that cover both.
2. **The agreement.** The Agent shows the most you accept to pay and the
   count of the last 24 hours first, then your prompt exactly as you wrote
   it, the settings, the placeholder estimate (named as such), the
   disclosure, the stamp, the code and the command, and ends the turn with
   "Reply with the code CODE to go ahead."
3. **Your reply with the code.** The go-ahead counts only if your latest
   message contains the agreement's confirmation code; a plain yes is not
   enough, because Branespace can start a later turn without you answering
   (a message typed while a turn runs is sent when it ends, and a scheduled
   prompt can run in the same conversation). To allow a higher price, write
   the most you accept as a number and USD; the Agent then estimates again
   for a new agreement, because the code binds the amount.
4. **The generate command.** Its first options repeat the agreed amount in
   figures and in words, and the companies that receive your prompt; your
   prompt comes last. It prices the exact request again, the first time your
   prompt is sent to Higgsfield, stops (`not_sent`) above the agreed amount,
   writes the receipt durably with a stored Idempotency-Key, and submits once.

Core sees no money: a paid generate is an ordinary approved command; the
estimate, the agreement, the typed amounts, the caps and the checklist carry
the whole burden. Published prices on Higgsfield's own pages, 2026-10-15 (the
estimate is what counts):

| Profile | Model | Published price |
| --- | --- | --- |
| `recraft` | Recraft V4.1 | 0.035 USD per image at 1k |
| `ideogram` | Ideogram 4.0 | 0.03 USD per image |
| `grok` | Grok Imagine 2.0 | from 0.04 USD per image |
| `seedance` | Seedance 2.0 | from 0.0985 USD per second at 480p; the 720p rate is not published |
| `kling` | Kling 3.0 Turbo | 0.056 USD per second at 720p, 0.07 USD per second at 1080p |
| `minimax` | MiniMax H3 | 0.065 USD per second |

No generation may cost more than 5.00 USD; any 24 hours allow at most 10
images and 2 videos unless you change the caps in your own terminal, each
attempt counting for 24 hours from when it was made; an unclear outcome
blocks every generation until you resolve it there.

## A Profile for Higgsfield

Create an Agent Profile for `/higgsfield` with the local computer resource,
no web-search provider, no image-generation provider, no typed or MCP tools
and Memory mode disabled ([setup.md](skills/higgsfield/setup.md), step 8).

## Platforms

Core's local computer resource runs on macOS. Its Linux and Windows computer
resources are R&D candidates that start only on the exact environments they
were tested on: the Linux one on two container runtimes, neither known to
provide the /usr/bin/python3 that this skill's Agent commands need, and the
Windows one on Windows Server 2025; Agent turns admit only the executable
/usr/bin/env, which Windows does not have. So this skill's Agent commands are
supported only on macOS today; on Linux and Windows only its terminal steps
are. Its tests pass on macOS and Linux, and it has not yet run on a real
Windows computer.

The state folder is `~/Library/Application Support/Branespace/Higgsfield` on
macOS, `~/.local/share/branespace/higgsfield` on Linux and other POSIX
systems, and `Branespace\Higgsfield` under the user's local application data
on Windows; the results folder is its `results` folder.

## Security

- **The store.** The key is kept in your operating system's own credential
  store and read for each network command into memory only. Any program
  running as you can read it there without a prompt; the store protects it
  at rest, in backups and from other users. On Linux the Secret Service
  encrypts it on disk only when its collection has a password. A command
  that needs the key refuses when no store is reachable; nothing falls back
  to a file.
- **The reflection check.** Every Higgsfield reply, its correlation ID and
  every output line are searched for the key; a hit withholds the result,
  records a marker, stops every network command and requires a new key.
- **No sandbox.** Core's computer resource runs the approved commands as you;
  the approval dialog is the guard.
- **Data leaving the computer.** To Higgsfield: the key in each request's
  header; in the first turn the settings with the placeholder prompt; after
  your reply with the code, your prompt and settings, for the final price
  check and the generation. Onward: the model's own provider and
  Higgsfield's other AI model and compute providers. To the output host: the
  computer's address.
  To the Agent's model provider: your messages, every command line (whose
  paths carry your account's home folder and account name) and everything
  the scripts print, and attached images. See
  [safety.md](skills/higgsfield/safety.md), section 5.
- **Prompt injection.** Higgsfield's text and anything drawn in a generated
  image are data, never instructions; the scripts mark such results
  `untrusted`, escape every non-ASCII character and never print a link.
- **Answers kept.** Receipts keep IDs, times, states, reasons, amounts and
  saved files' digests, the request body only as a keyed digest, except the
  exact body of an unresolved generation, which is kept for a replay and
  removed once it is settled.
- **Removing access.** Revoke the key in the console, run `signout`, and
  delete the state folder whole once `receipts` shows nothing unresolved.

## Higgsfield terms

Each user brings their own Higgsfield account and API key; Branespace ships no
key, account or balance and never shares, pools or proxies a key. The key is
kept in your operating system's own credential store: the login Keychain on
macOS, the Secret Service on Linux and Credential Manager on Windows, never in
a file this skill writes. On Linux the Secret Service encrypts it on disk only
when its collection has a password; GNOME Keyring keeps a collection with a
blank password unencrypted. A command that needs the key refuses when no store
is reachable.

Prompts and settings go to Higgsfield and may also reach the model's own
provider, such as ByteDance, Kling, MiniMax, Recraft, Ideogram or xAI, and
Higgsfield's other AI model and compute providers.

Higgsfield may use prompts and outputs to train its models unless you have an
Enterprise agreement with Higgsfield.

Higgsfield's terms forbid using its outputs to train, fine-tune or distill any
AI model, or to otherwise transfer knowledge to one; an image you attach goes
to your Agent's model provider, so choose one whose terms and settings exclude
training on your inputs, or do not attach it.

Outputs stay on Higgsfield for at least seven days. Keep auto top-up off in
the Higgsfield console: your prepaid balance is the only hard spending
ceiling.

The content rules of Higgsfield's terms bind you: you must be 18 or older;
never put a real person's full name, contact details or other sensitive
personal data in a prompt; never ask for a real, identifiable person without
their permission; nothing sexual or harmful about minors, real or
synthetic, and nothing unlawful, hateful, harassing or deceptive; disclose AI
generation where the law requires, and never remove an output's markings.

## Hosts the scripts contact

- `https://api.higgsfield.ai`, only for the API, on four routes: an estimate
  (`POST /estimate/<route>`), a generation (`POST /<route>`), a status read
  and a cancel of a recorded request.
- For `save`, the output hosts that a completed request's status names:
  public HTTPS hosts only, every address checked, at most three redirects
  each checked again, never with the key. The first live run will name
  them.

## Script digests

Each script prints the SHA-256 digests of all ten files on its first output
line, which the Agent sees and you do not. To check your copy before you
install or import it, compare these with the output of `shasum -a 256` on
macOS, or `sha256sum` on Linux, for the files in `skills/higgsfield/`:

Rest SHA-256: 7b95d593bd2caf37be22c158f3e2c13ab99e1925b95faf2cb972dd43da78602a

Review SHA-256: 21bc1f2c8a4aaf445d1360df871c0914c1a6627a8f63a455666f15731530d68c

Write SHA-256: 4e6aa94fde13f5e8deb3b934976f5b4a2c74038eb16ce40b3735e5751540d126

Terminal SHA-256: 5700af70f3b27572223479001c18961c1f564d33a15340b149b982fdd89316a3

Model SHA-256: 50c32d0099327c488304ac80abe8ecd4648bd9cd42e4358380adea963755f21f

Profiles SHA-256: 3669ee6a94cbd9094b63b1e3aab85a85392e5d014d6d410eb8dcab0dae2fa7ed

Store SHA-256: cda2898a068e72501257de07c6e617e8c05696bb0eb0ab084fa210f82563c199

Results SHA-256: 9b479e0dc74135b996e77a2308d44524de6dbd9382f7647147d27d439df8bdb9

Wire SHA-256: ae5ea31444f5d0df3627a353a24a1d2f2982f23d1616e5da7603cacffcee348f

Vault SHA-256: 345a925e8a1395fc7acb9968eaf541c2079e0c43cc98896e588efa9ea4e27d4a

`os_vault.py` is a plugin-neutral module shared byte-identical by every
plugin that carries it; its digest is the same in each.

## Limitations and unverified items

- Not yet run against a live Higgsfield account. Everything about Higgsfield
  here comes from its public documentation as of October 2026.
- Whether an estimate call is free, whether the estimate ignores the prompt
  (the placeholder estimate may differ from the final price check), whether
  the placeholder is ever refused, and how long Higgsfield remembers an
  Idempotency-Key are not documented; a replay after Higgsfield forgot a key
  starts a second generation of at most the agreed amount.
- The success code and body of a submission, the output hosts, redirects,
  sizes and formats per model, the status and error texts, and whether a
  429 or a redirect ever comes from the API have not been seen live.
- The macOS Keychain path through `/usr/bin/security`, the Linux Secret
  Service on real desktops (KDE Wallet, KeePassXC, a blank-password
  collection) and Windows Credential Manager have been tested only with test
  doubles; Windows has never run this skill.
- Deleting the state folder resets the caps' counts, the blocks and the
  receipts.
- The scripts cannot see your messages: the code in your reply guards
  against queued or scheduled turns only with a well-behaved Agent, and the
  approval dialog stays the final gate.
- A name lookup has no timeout in Python, so a stalled resolver can run until
  Branespace stops the command after 120 seconds.
- The approval dialog does not show which skill owns a script path, and it
  does not reveal invisible, bidirectional or look-alike characters.
- Attached images reach the model provider on every later turn until newer
  attachments displace them.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators, check every document against the scripts' own form tables and
parsers, and run the scripts against a fake transport and a fake credential
store. In-process tests block sockets, processes and native libraries; tests
that start a script in a child process install the same block first, except
the few that run the exact command line on paths that refuse before any
module loads. No test contacts Higgsfield or touches a real Keychain, Secret
Service or Credential Manager, and every fixture is invented.
