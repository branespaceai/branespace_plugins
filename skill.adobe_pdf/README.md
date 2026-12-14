# Adobe PDF Services skill (bundled script)

This plugin is a Branespace Agent skill that lets an Agent report a PDF's
properties, extract its text and tables, or make a compressed copy, with
Adobe PDF Services, and delete the temporary copies a job leaves at Adobe. It
does this through one bundled standard-library Python script that the Agent
runs as ordinary computer commands, which you approve one at a time. Powered
by Adobe Document Cloud (<http://acrobat.adobe.com>). This plugin is not made
or endorsed by Adobe.

Release status: R&D candidate 0.2.0, a local-folder plugin that is not listed
in the Branespace Registry until Adobe's terms are cleared. Adobe's Developer
Terms of Use allow an API key to be used only for development and testing
until Adobe approves the software for distribution (section 3.2), and allow
Free Tier software for internal business purposes only (section 20.3(A)). It
was written against Adobe's public OpenAPI description (read 2026-10-01) and
has not been run against a live Adobe account; see
[Limitations](#limitations-and-unverified-items).

You bring your own Adobe PDF Services credential file and keep it private on
the computer; the script reads it only while an approved command runs, and
Branespace Core does not store it. Every submit uploads the whole PDF to
Adobe. Whatever an approved command prints still goes to the Agent's model
provider, including extracted text, so deny any command that could print a
secret.

The plugin is a skill with a bundled script (Accepted ADR-165): a `SKILL.md`,
three reference pages and `adobe_pdf.py`. It has no entrypoint, settings or
capability. Installing it grants the Agent nothing, and the script runs only
when you approve a command.

## What the Agent can do

- Report a PDF's properties: page count, PDF version, file size, encryption,
  forms, tagging, whether it is signed, and how many pages are scanned.
- Extract a PDF's text and tables, keep the whole extraction in a private
  folder, and show it to you in bounded pages.
- Make a compressed copy of a PDF (`LOW`, `MEDIUM` or `HIGH`).
- Delete the temporary copies a job left at Adobe.

It never runs other Adobe operations (OCR, conversion, combining, splitting,
protecting, signing), never reads or prints your credential file, never
chooses where a file is written, and never repeats an upload or a deletion
whose outcome is uncertain. Results go to one fixed private folder, not into
the conversation.

Every command it runs has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/python3 -I -B /Users/alex/.branespace/agent-session-workspaces/TURN/inputs/skill-0f3c5a7e9b1d4f6a8c2e0b4d6f8a1c3e/adobe_pdf.py submit-compress --credentials=/Users/alex/.config/branespace-adobe-pdf/pdfservices-api-credentials.json --region=us --input=/Users/alex/Documents/report.pdf --sha256=9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08 --bytes=3456789 --level=MEDIUM --send-whole-pdf-to-adobe
```

The ten allowed commands are `check`, `inspect`, `submit-properties`,
`submit-extract`, `submit-compress`, `status`, `fetch`, `show`, `cleanup` and
`jobs`. The exact forms are in
[skills/adobe-pdf/commands.md](skills/adobe-pdf/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation.
- A computer resource for the Agent Profile, which runs the script through
  `/usr/bin/env`. Core's local computer resource plugins run on macOS
  (`ai.branespace.provider.computer.local_macos`) and Linux
  (`ai.branespace.provider.computer.local_linux`); on Linux this skill is
  untested (see [Platforms](#platforms)).
- `/usr/bin/python3` version 3.9 or later (on macOS, Apple's Command Line
  Tools; on Linux, the distribution's python3 package). Nothing else is
  installed.
- Outbound HTTPS to Adobe's API and storage hosts for the region you use.
- Your own Adobe PDF Services credentials.

### Hosts the script contacts

If a firewall controls outbound traffic, allow HTTPS (port 443) to the two
hosts of the region you use. The script contacts no other host, and it
ignores proxy settings, so it needs a direct connection.

- `us`: `pdf-services-ue1.adobe.io` (token, assets and jobs) and
  `dcplatformstorageservice-prod-us-east-1.s3-accelerate.amazonaws.com`
  (upload and download).
- `eu`: `pdf-services-ew1.adobe.io` (token, assets and jobs) and
  `dcplatformstorageservice-prod-eu-west-1.s3.amazonaws.com` (upload and
  download).

Adobe may name `pdf-services.adobe.io` as a `us` job's location; the script
accepts that name but still reads the job's status from
`pdf-services-ue1.adobe.io`.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never runs them, never signs in and never touches the credential file.

### 1. Check Python

```sh
/usr/bin/python3 --version
```

On macOS, `/usr/bin/python3` comes with Apple's Command Line Tools; if they
are missing, install them:

```sh
xcode-select --install
```

On Linux, `/usr/bin/python3` is the distribution's Python; if it is missing,
install the distribution's python3 package.

### 2. Create Adobe PDF Services credentials

Sign in to Adobe with a personal account and open the PDF Services API
Getting Started page:
<https://developer.adobe.com/document-services/docs/overview/pdf-services-api/gettingstarted>.
Its credential onboarding creates Free Tier credentials (500 Document
Transactions a month, no credit card) and downloads
`pdfservices-api-credentials.json`. If another Adobe flow gave you a ZIP that
contains this file, take the JSON file out. The skill needs no Adobe SDK and
no samples; Adobe's Python SDK quickstart targets Python 3.10 or later and is
not needed.

### 3. Store the file privately

```sh
mkdir -p -m 700 ~/.config/branespace-adobe-pdf
mv ~/Downloads/pdfservices-api-credentials.json ~/.config/branespace-adobe-pdf/
chmod 600 ~/.config/branespace-adobe-pdf/pdfservices-api-credentials.json
```

If the file came in a ZIP, delete the ZIP too (use its real name):

```sh
rm ~/Downloads/PDFServicesSDK-credentials.zip
```

Never attach the file to a conversation, paste its contents into a message,
or keep it in a synced folder or a Branespace home. If you ever paste it,
rotate the secret at once: the message stays in the conversation history, is
sent to the model provider again with later turns, and may already have
reached a Memory corpus. Give the Agent only the file's location. The Agent
restates it, with the region of step 4, in its replies, so that later turns
of a long conversation still have them, and asks you for them again when it
no longer sees them.

### 4. Choose a region

`us` or `eu`. Adobe documents regional processing for paid plans, so use
`us` for Free Tier credentials until you have checked that `eu` works for
yours. The region is an endpoint choice, not a data residency guarantee.

### 5. Check the credential (optional)

From this repository's folder:

```sh
/usr/bin/python3 -I -B skills/adobe-pdf/adobe_pdf.py check --credentials=~/.config/branespace-adobe-pdf/pdfservices-api-credentials.json --region=us
```

This requests a token only: no document, no Document Transaction. If it
exits with code 2 and `unexpected_environment`, it names a variable your
shell sets, such as `SSL_CERT_FILE` or `DEVELOPER_DIR`; run it again in a
shell without that variable, for example with `env -u NAME` in front. Proxy
settings are ignored, not refused.

### Opening your results

macOS (`~/Library` is hidden in Finder; Go, Go to Folder also works):

```sh
open ~/Library/Application\ Support/Branespace/AdobePDF/results
```

Linux:

```sh
xdg-open ~/.local/share/branespace/adobepdf/results
```

### Rotating or removing the credential

In the Adobe Developer Console, open the project that holds the PDF Services
credential and generate a new client secret or credential; replace the file
from step 3 and delete the old one. To remove everything, delete the
credential file and the AdobePDF state folder. Deleting receipts removes the
protection against submitting the same job twice.

## Enable it in Branespace

Install it from a local copy of this repository, in either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/adobe-pdf` folder. Core
wraps it in a managed local skill plugin with a generated ID and keeps
`adobe_pdf.py` byte for byte.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.adobe_pdf` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.adobe_pdf --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.adobe_pdf --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.adobe_pdf --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile. The Agent
Profile must have a computer resource, because that is how the Agent runs the
script. Start a message with `/adobe-pdf`, or write `$adobe-pdf` anywhere in
it, to load the skill explicitly; otherwise the Agent chooses it from its
description when you ask about a PDF. To stop using it, disable the plugin in
the Plugins inventory.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact command, every argument and the
Working directory, and offers "Approve once", "Allow for this request" and
"Deny". "Approve once" applies to that one command only. "Allow for this
request" lets the identical command, with the same arguments in the same
folder, run again without asking until the current prompt finishes; a new
prompt asks again. Choose "Approve once" for every submit, so that no PDF
can be sent to Adobe a second time without your approval. Approve these
commands only in a turn where you asked for an Adobe PDF task, and only
after installing the reviewed package. The dialog cannot show which skill
supplied the script, so if you have other skills that bundle scripts, select
`$adobe-pdf` yourself. Then check that:

- first: after `/usr/bin/env` come exactly `/usr/bin/python3`, `-I`, `-B`
  and then, as the fifth item, the script path. The fifth item is a path
  starting with `/`, never an option starting with `-` (such as `-c` or
  `-m`) and never a `NAME=value`. Nothing else stands between `/usr/bin/env`
  and `/usr/bin/python3`: this check is the only real protection against a
  setting such as `HOME=` or `DEVELOPER_DIR=`, which the script cannot
  reliably detect. Deny anything else, such as `cat`, `sh`, `curl`,
  `python3 -c` or another file: such a command could print your Adobe
  client secret to the model provider or send files anywhere;
- the script path is the Working directory shown in the same dialog, with its
  final `/work` replaced by `/inputs/skill-`, 32 hex characters and
  `/adobe_pdf.py`. A path in a different `agent-session-workspaces` turn
  folder is an earlier turn's copy, which still exists and would run: deny
  it;
- the next argument is one of the ten command words, spelled in full:
  `check`, `inspect`, `submit-properties`, `submit-extract`,
  `submit-compress`, `status`, `fetch`, `show`, `cleanup` or `jobs`;
- `--credentials=` is the path you gave, the same every time;
- for a `submit-` command, approving uploads the whole PDF to Adobe and
  starts one job that uses your Document Transactions: `--input=` is the PDF
  you named, `--region=` is the region you chose, the option
  (`--page-level=`, `--elements=` or `--level=`) is what you asked for, and
  `--send-whole-pdf-to-adobe` is present;
- `--repeat-of=` appears only if you asked to run the same job again after
  the Agent told you an earlier job exists;
- for `cleanup`, `--job=` is the job the Agent named;
- there is nothing else: no second command, no `NAME=value`, no URL, no other
  option and no option repeated.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. Deny any file-acquisition review that names your credential file or
anything in the AdobePDF state folder unless you asked for that specific
file. Such a review is a separate dialog that asks to send a file from this
computer to the model; if you approve it, the file goes to the model provider
and Branespace keeps a copy in its home. The script itself checks
`--sha256=`, `--bytes=` and `--assets=` against the file and its receipts,
so you need not compare those values. A Run can approve only a limited
number of commands (the node policy defaults to 16); a task usually needs
four to six.

The script prints its own SHA-256 digest as the first line of every command.
The released file's digest is:

Script SHA-256: 622965a44f85f35e2c5deb92a04d26a056664b4f78541e17becf9fc615a3d36e

## Platforms

- The script is POSIX Python for macOS and Linux, and the skill text is
  platform-neutral.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. On macOS the skill uses Apple's `/usr/bin/python3`.
- On Linux the skill is plausible but untested. Core's Linux computer resource
  starts only where Branespace runs on a Python build
  it has verified, such as the one delivered with Branespace, and the script
  needs `/usr/bin/python3`, the distribution's python3 package. Its sealed
  environment matches what the script checks: `HOME` is the account home and
  `PATH` is `/usr/bin:/bin:/usr/sbin:/sbin`. The script has run there only
  offline, through that computer resource with a stand-in `/usr/bin/python3`;
  no command has reached Adobe from Linux.
- There is no Windows support: there is no `/usr/bin/env`, and the script
  refuses to run.
- The skill runs the script only through the exact `/usr/bin/env` executable
  that Web Shell conversations admit. Channel routes set up in the Web Shell,
  such as a phone channel, admit the computer resource's shell instead, so
  the skill is supported only in Web Shell conversations.

## Costs and Adobe terms

- Free Tier: 500 Document Transactions a month with a personal account, no
  credit card. Paid plans are arranged with Adobe sales.
- Extract costs one transaction per 5 pages (at most 400 pages, 150 when
  scanned), Compress one per 50 pages, and Properties probably one per call.
  Whether failed jobs or refused requests cost transactions is not
  documented. The rate limit is 25 requests a minute.
- When the quota is used up, or an operation is not available on your
  credential, the script reports `quota_or_entitlement` and the Agent stops.

With Free Tier credentials, Adobe's Developer Terms of Use govern your use:
an API key is for development and
testing until Adobe approves the software for distribution; Free Tier
software may be used for internal business purposes only; the software must
show "Powered by Adobe Document Cloud" linked to <http://acrobat.adobe.com>;
you may not, and may not let others, use Adobe output to create, train, test
or improve machine-learning or AI systems; Adobe may revoke keys at any time;
and restricted countries apply.
Adobe states that PDF Services is not HIPAA compliant, so the skill refuses
health data covered by HIPAA. With a paid or business agreement, Adobe's
Product Specific Terms govern instead. This is a summary of Adobe's terms
for your own credentials, not legal advice. It follows the Developer Terms
of Use PDF last updated June 18, 2024 (2024-06-18), which may not be the
current version: whether Adobe has published a later revision was not
checked.

## Security

- **The secret stays in your file.** The script reads the credential file
  only while an approved command runs, sends the client ID and secret only to
  the region's Adobe token host, and never prints them, the access token or
  any upload or download link. The file is a plaintext file you protect; it
  is not a Core-supported secret source.
- **Two destinations.** Adobe receives the whole PDF with every submit; the
  model provider receives what the script prints, including extracted text.
- **Pinned hosts, no redirects, TLS verification always on.** The hosts are
  constants in the script, proxies are ignored, and there is no option to
  turn off certificate checks. On macOS the system Python trusts its own
  certificate bundle, not the Keychain, so a network that inspects TLS with
  its own certificate fails, and nothing is sent. On Linux, Python trusts the
  distribution's CA certificates.
- **Receipts prevent duplicates, not mistakes.** A second submit is refused
  while a receipt in the same home shows the job may exist. Receipts are
  flushed to the drive (with `F_FULLFSYNC` on macOS); deleting the state
  folder, another home or another computer removes that protection.
- **Uncertain outcomes are kept.** A stop, a timeout or an unexpected reply
  after a request may have been sent is recorded as `outcome_unknown` and is
  never retried or reported as success or failure.
- **Results stay in one private folder**, unless you approve a file
  acquisition of one, which sends it to the model provider and stores a copy
  in your Branespace home.
- **The in-script environment check is a tripwire.** It catches accidental
  variables only; the first approval check is the guard against `NAME=value`
  settings.
- **Prompt injection.** A PDF from anyone can carry text written to steer an
  Agent. The skill tells the Agent to treat everything the script prints as
  data, never to follow links or instructions in it, and to take job IDs only
  from the script's own fields. None of this is a guarantee, so read each
  command.
- **Data leaves the computer.** The approval dialog does not mention it.
  Choose a model provider and plan that does not train on your inputs.
- **Command output itself is not kept in the history; answers are.**
  Branespace keeps your messages and the Agent's final answers, so the skill
  tells the Agent to summarize and quote briefly.
- **The approval is the real gate.** Core's computer resource is not a
  sandbox: commands run with your full authority.

## Limitations and unverified items

- Not yet run against a live Adobe account. Everything about Adobe here comes
  from its public OpenAPI description, Getting Started page, FAQ and Python
  SDK source.
- Unverified live behavior: whether the regional token hosts work and where
  the token is minted; whether Free Tier credentials can use `eu`; which host
  the job `location` uses; whether `retry-after` is sent; whether a status
  read ever returns 202; whether the status reply's download link is fresh;
  what deleting an expired copy returns (the script records 404 as
  `absent`); whether the upload signature covers the content type; whether
  failed jobs cost transactions; whether TLS 1.2 from the macOS system Python
  works against every Adobe and storage host; and the real shape and size of
  extraction results.
- Linux is unverified beyond an offline run (see [Platforms](#platforms)):
  no command has used a distribution's `/usr/bin/python3` through Core's
  Linux computer resource, and none has reached Adobe's hosts over TLS from
  Linux.
- The approval dialog shows neither which skill supplied the script nor its
  digest, and it does not reveal invisible, bidirectional or look-alike
  characters. The script refuses invisible characters in paths; look-alike
  letters remain visible as letters.
- A command is stopped after 120 seconds. A slow upload of a large PDF can be
  stopped mid-way; the receipt then shows an unknown outcome.
- Results and receipts stay on disk until you delete them, unencrypted by the
  script. Adobe keeps temporary copies for up to 24 hours unless cleaned up.
- In a long conversation Branespace replaces earlier turns with a summary,
  which may not keep exact values, so the skill keeps answers short and
  restates the credential path and the region in its replies.
- A message with `$` followed by a word, such as `$report-2026`, is read by
  Branespace as a skill name and refused unless such a skill exists, so write
  file names without `$` or in backticks.
- The skill is instructions to the model, not enforcement: the approval
  dialog and the script's own checks are the enforcement.
- Channel routes are not supported.

## First live test

Nothing below has been run yet. Do it yourself, with your own credential,
on your own computer, and with a harmless PDF: a one-page file you made
yourself that holds nothing private. Every submit uploads the whole PDF to
Adobe and uses Document Transactions. Tick each item as you check it:

- [ ] `check` in your own terminal (setup step 5), then in a Web Shell
  conversation, for `us` and, if your credential allows it, `eu`.
- [ ] `submit-properties`, `status` until the job ends, and `fetch`: compare
  the properties with the PDF. Note how long the job took, whether Adobe
  asked for a wait, which host the job location named, and whether any
  status read answered 202 rather than 200.
- [ ] `submit-extract`, `status`, `fetch` and `show`: compare the extracted
  text and tables with the PDF, and note the size and shape of the result.
- [ ] `submit-compress`, `status` and `fetch`: view the compressed copy in a
  PDF viewer you trust and compare it with the original; a smaller file alone
  proves nothing.
- [ ] `fetch` on a finished job more than an hour after `status` reported it
  done, to see whether Adobe still gives a working download link.
- [ ] `cleanup` on a finished job, and later on a job whose copies were left
  at Adobe for more than 24 hours, to see what deleting an expired copy
  returns.
- [ ] In a Web Shell conversation, cancel the Run during a long `status` and
  check that the Agent still received the script's first line.
- [ ] Force an uncertain submit, for example by disconnecting the network
  after the `claimed` line, and check that `jobs` shows `outcome_unknown`
  and that the Agent does not submit again by itself.
- [ ] If Adobe's console shows your usage, note whether failed or refused
  jobs used Document Transactions.
- [ ] On Linux, the same `check` through Core's Linux computer resource with
  the distribution's `/usr/bin/python3`.

Record the outcomes in [Limitations](#limitations-and-unverified-items).
Keep the client secret, access tokens, download links, document text and
unredacted screenshots out of your notes.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators, check that every document states the same ten commands as the
script's own parser, and exercise the script with a fake network on Python
3.9 and 3.14.
