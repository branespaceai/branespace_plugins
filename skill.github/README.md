# GitHub skill (gh)

This plugin is a Branespace Agent skill that lets an Agent work with GitHub
repositories you name. The skill teaches the Agent to run
[gh](https://github.com/cli/cli), GitHub's official open-source (MIT)
command-line tool, as ordinary computer commands that you approve one at a
time. It reads repositories, issues, pull requests, diffs, workflow runs and
files, and it has exactly two opt-in writes: creating an issue and adding a
general comment to an issue or pull request, each only after you agree to
the exact text.

You install gh and sign in with your own fine-grained personal access token
in your own terminal. gh keeps the token in your operating system's keyring,
and Branespace Core does not store it. The setup recommends a read-only
token, so GitHub itself refuses the two writes unless you deliberately grant
write permission. Whatever an approved command prints still goes to the
Agent's model provider, so deny any command that could print a secret.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against gh 2.96.0. It has not been run
against a live GitHub account; see
[Limitations](#limitations-and-unverified-items).

## What the Agent can do

- View a repository: description, visibility, default branch, whether it is
  archived, and your role on it; and list the repositories of an owner you
  name.
- List and read issues and pull requests, with their conversation comments
  when you need them, and search them with GitHub search words.
- List a pull request's changed files and read its diff.
- List GitHub Actions workflow runs, also for one commit, and read a run's
  jobs and steps (never its logs).
- Resolve a branch, tag or commit, list folders and read text files of up to
  256 KiB at that commit.
- Only when you ask, and only after you agree to the exact text: create an
  issue, or add a general comment to an issue or pull request.

It never merges, pushes, closes, reopens, edits or deletes anything, never
reviews or approves pull requests, never labels, assigns or locks, never
runs, reruns or cancels workflows, never reads run logs, secrets or releases
and never changes settings. gh itself has no read-only mode: the token's
permissions and your approval of each command enforce this.

Every command it runs has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /opt/homebrew/bin/gh issue list --repo=github.com/octo-org/octo-repo --state=open --limit=20 --json=number,title,state,author,labels,createdAt,updatedAt,url
```

The allowed gh commands are `repo view`, `repo list`, `issue list`,
`issue view`, `pr list`, `pr view`, `pr diff`, `run list`, `run view`,
`api`, `issue create`, `issue comment` and `pr comment`. Each has an exact
form, a few with one documented optional addition such as search words;
every command names its repository with `--repo=github.com/OWNER/REPO`
(`repo view` takes `github.com/OWNER/REPO` as its argument, and `repo list`
names only an owner), and `api` is limited to three GET forms for repository
files, each with `--hostname=github.com`. The exact forms are in
[skills/github/commands.md](skills/github/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`); this skill is
  supported only on macOS today (see [Platforms](#platforms)).
- gh installed on the same computer, and a GitHub.com account. GitHub
  Enterprise Server and other hosts are out of scope.
- A fine-grained personal access token you create for the repositories the
  Agent may use.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches tokens and never changes gh's setup.

### 1. Install gh

macOS:

```sh
brew install gh
gh --version
```

The installer from <https://github.com/cli/cli/releases> works too.

Linux: with Homebrew on Linux, use the same `brew install gh`. Otherwise use
GitHub's official apt or dnf repository as described at
<https://github.com/cli/cli/blob/trunk/docs/install_linux.md>, then run
`gh --version`. Packages from your distribution's own repositories can be
older. The skill was written against gh 2.96.0.

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there.

### 2. Check the terminal's environment

Branespace runs gh with only a few environment variables, so gh then reads
its settings from `~/.config/gh` and its token from the system keyring, and
setup must write to the same place. Before step 3, check your terminal:

```sh
env | grep -oE '^(GH_[A-Z_]*|GITHUB_TOKEN|XDG_CONFIG_HOME)='
```

This prints only variable names. If `GH_TOKEN`, `GITHUB_TOKEN`,
`GH_CONFIG_DIR` or `GH_HOST` prints, run steps 3 to 6 in a terminal without
those variables. With a token variable set, `gh auth login` stores nothing
and your terminal uses that variable instead; with the others, the sign-in
or the telemetry setting lands where gh run by Branespace never looks, or on
another host. Setup then seems to work in your terminal, but the Agent's
commands fail with exit code 4. If `XDG_CONFIG_HOME` prints,
`printenv XDG_CONFIG_HOME` must show your home folder followed by
`/.config`, which is gh's default; with any other value, also use a terminal
without it. Other `GH_` names, such as `GH_PAGER`, do not matter here.
Values of these variables can be secrets: never paste them into a
conversation.

### 3. Turn off telemetry

```sh
gh config set telemetry disabled
```

gh 2.96.0 sends usage telemetry by default. About 1% of commands start a
separate `gh send-telemetry` process, in its own process group, that reports
the command and option names (not their values), a device ID and some
environment details to GitHub. Branespace's sealed environment cannot pass
`GH_TELEMETRY` or `DO_NOT_TRACK`, so this saved setting is the only switch
for the commands the Agent runs.

### 4. Create a fine-grained personal access token

Open <https://github.com/settings/personal-access-tokens/new> and:

- name the token, for example "gh for Branespace", and set an expiration
  date;
- choose one resource owner: you, or the organization that owns the
  repositories. A fine-grained token covers one owner. An organization may
  require approval, and until it approves the token, the token can read only
  public repositories;
- under repository access, choose "Only select repositories" and pick the
  repositories the Agent may use;
- under repository permissions, set these to read-only:

| Permission | Used for |
| --- | --- |
| Metadata | Always included; repository details. |
| Contents | Repository files, and the default branch shown by `repo view`. |
| Issues | Issues and their comments. |
| Pull requests | Pull requests, their comments and diffs. |
| Actions | Workflow runs, jobs and steps. At GitHub it also allows downloading run logs, which the skill never does; leave it out if you do not need runs. |

Generate the token and copy it once. Paste it only into gh in step 5, never
into a Branespace conversation.

Only if the Agent should create issues or post comments, set Issues to "Read
and write". That covers creating issues and commenting on issues, and it
also allows closing, reopening and editing issues, editing and deleting
comments (including pull request comments), changing labels, milestones and
assignees, and locking conversations. Add Pull requests "Read and write"
only if a pull request comment fails with Issues write alone: which of the
two GitHub needs for a pull request comment is not verified, and Pull
requests write also allows editing pull requests and submitting reviews,
including approvals. A token cannot be limited to creating issues and
comments, so your approval of each command is the gate.

A classic token (`repo`) and gh's browser sign-in (`repo`, `read:org` and
`gist`) grant write access to every repository you can reach, public and
private, so they are not recommended. gh also rejects a classic token that
has only `public_repo`. With a fine-grained token, pull request checks from
GitHub's Checks API cannot be read on private repositories, so the skill
reads workflow runs instead.

### 5. Sign in

```sh
gh auth login --hostname github.com --git-protocol https
```

When gh asks whether to authenticate Git with your GitHub credentials,
answer No: Yes would make Git use this token too, and with a read-only token
your own pushes over HTTPS would then fail. Then choose "Paste an
authentication token" and paste the token; the input is hidden. gh's tip
about the scopes `repo` and `read:org` applies only to classic tokens.
gh's help suggests the `GH_TOKEN` variable for fine-grained tokens, but
Branespace's sealed environment does not pass it, so the token has to be
stored. Never add `--insecure-storage`, which saves the token in a
plain-text file. Then check where gh saved it:

```sh
gh auth status --hostname github.com
```

`(keyring)` at the end of the `Logged in to github.com account` line means
the token is in the system keyring. If a file path ending in `hosts.yml` is
shown instead, gh found no working keyring and saved the token in plain
text, where any approved command could read it: sign out with
`gh auth logout --hostname github.com`, revoke the token (see
[Security](#security)) and fix the keyring before trying again. This output
shows the start of the token, so do not paste it anywhere.

### 6. Check it

```sh
gh repo view OWNER/REPO --json nameWithOwner,visibility
```

With OWNER/REPO replaced by a repository the token can read, this prints the
repository's name and visibility. Note gh's path with `command -v gh` and
give it to the Agent together with the repositories it may use. The skill
never looks the path up itself. The Agent restates them in its replies, so
that later turns of a long conversation still have them, and asks you for
them again when it no longer sees them.

The skill refuses a gh under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
`/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder
whose name starts with a dot, such as `/.vol`, which other accounts or
removable disks can fill or which lead into such folders.

### Signing in again

When the Agent reports exit code 4, or `HTTP 401` because the token expired
or was revoked, create a new token (step 4) and repeat step 5. If setup
works in your terminal but the Agent still gets exit code 4, a variable from
step 2 is the likely cause. Ignore any `gh auth` line or `GH_TOKEN`
suggestion in gh's error message.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/github` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.github` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.github --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.github --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.github --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs gh. Start a message with `/github`, or
write `$github` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask about a GitHub
repository.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every gh command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact executable, every argument and the
folder, and offers "Approve once", "Allow for this request" and "Deny".
"Approve once" applies to that one command only. "Allow for this request"
lets the identical command, with the same arguments in the same folder, run
again without asking until the current prompt finishes; a new prompt asks
again. Choose "Approve once" for every write, so that no write can run a
second time without your approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is your gh path;
- the next words are one of the allowed commands, spelled in full:
  `repo view`, `repo list`, `issue list`, `issue view`, `pr list`,
  `pr view`, `pr diff`, `run list`, `run view` or `api`, or for a write
  `issue create`, `issue comment` or `pr comment`;
- `--repo=` names `github.com/` and then the repository you asked about, as
  `github.com/OWNER/REPO` with no other host and no URL (for `repo view` it
  is the argument right after the command, and `repo list` names only the
  owner and no host), and the owner starts with a letter or digit, never
  with `-`;
- issue, pull request and run numbers are bare numbers, with no `#`, URL or
  branch name;
- every option is written in full as `--name=value` in one argument and is
  one of the documented ones for that command: `--json=` with exactly the
  documented field list, `--state=`, `--limit=`, `--search=`, `--commit=`,
  `--name-only`, `--title=`, `--body=`, or `--author=@me` for the check;
- `--search=` words contain no parentheses, no unpaired double quote, and no
  `repo:`, `org:`, `user:` or `owner:`;
- for `api`, the next argument is exactly `--hostname=github.com`, the
  endpoint starts with `repos/OWNER/REPO/` and is `commits/...` or
  `contents...?ref=` followed by a 40-character SHA, then exactly
  `--method=GET` and either one of the two documented `--header=Accept:`
  values or the documented `--jq=` folder expression;
- for a write, the title and body are exactly the text you agreed to, with
  no three spaces or three `\n` in a row, ending with the marker line, and
  no two quotation marks in them have only spaces between them, such as
  `\" \"` or the same with typographic quotes;
- nothing else: no short options such as `-R`, `-L` or `-w`, no `--web`,
  `--editor`, `--body-file`, `--log`, another `--hostname`, `--show-token`,
  `--edit-last`, `--delete-last` or `--yes`, no `NAME=value`, no `auth`,
  `config`, `extension` or `alias`, and no word that is not a gh command.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. A word that is not a gh command could run an installed gh extension
or alias, which runs its own code. The dialog shows each argument in JSON
quoting, which does not reveal invisible, bidirectional or look-alike
characters, so also check a posted issue or comment on GitHub and edit it
there if needed. A Run can approve only a limited number of commands (the
node policy defaults to 16), so the Agent reads only what you need.

For a write, the Agent first shows you the repository's URL and visibility,
the target, and the title and the full body in fenced blocks in the
conversation, points out every character that is not plain ASCII, and posts
only after you agree. The body ends with a line such as
`<!-- branespace-github:20261001-1430-kqzv -->`: hidden when GitHub renders
it, visible in the raw text, and used only to find the post again if the
outcome is unclear.

## Platforms

- The skill text is platform-neutral, and gh runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill is supported only on macOS today: whether gh run by
  Branespace can read its saved sign-in on Linux has not been verified, so
  the skill loads there, but it is not supported.
- Keyrings: on macOS, gh keeps the token in the login Keychain through
  `/usr/bin/security`, which both saves and reads it; whether a command
  started by Branespace reads it without a dialog has not been verified. On
  Linux, gh uses a Secret Service keyring over D-Bus. Commands run by
  Branespace get no D-Bus session address; gh's D-Bus library then looks for
  the standard per-user bus, so in a desktop session it may still reach the
  keyring, and without a desktop session there is none. If gh cannot read
  the token, it sends requests without one (read from gh's source, not
  verified). The repo, issue and pr commands, including the writes, then
  fail with HTTP 401. `run list`, `run view` and the three `api` forms fail
  with HTTP 404 on a private repository; on a public repository they may
  succeed without a token, under a low rate limit.
- The skill runs gh only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there; it never builds gh
  commands as shell scripts.

## Security

- **The token stays with gh.** gh keeps your token in your OS keyring,
  outside Branespace, and Branespace Core does not store it. The skill tells
  the Agent never to run `gh auth`, read gh's files or print a token. Any
  command output, including a secret if an approved command printed one, is
  sent to the Agent's model provider. Branespace's Run record keeps only the
  exit code and output sizes, not the output itself, but the Agent's reply,
  which is saved in the conversation, can repeat it, so deny anything that
  could print one. Commands run as your user account with your full
  authority; Core's computer resource is not a sandbox.
- **Read-only unless you grant write.** With the recommended read-only
  token, GitHub refuses every write. With Issues write, the token also
  allows closing and editing issues and deleting comments; only the exact
  command shapes and your approval keep the Agent to the two writes. Your
  approval of each command is the real gate.
- **Writes are public acts.** An issue or comment notifies people, is public
  on a public repository, can start GitHub Actions workflows and bots
  because it is made with your own token, and stays in other people's
  notifications even if you delete it. The Agent writes only text you
  agreed to, adds no mentions, references or slash commands you did not ask
  for and no invisible characters, and never retries an unclear write by
  itself: it checks read-only and asks you. A write whose result no reply
  reports, because the turn was interrupted or failed, is unclear too.
  Until that check is complete, each reply restates the repository, the
  target or the new issue's title and the marker, and when you ask for the
  write again, the Agent runs the check first.
- **Anyone can write on public repositories.** Issue and pull request text,
  comments, code, branch names, commit messages and workflow step names can
  come from strangers. The skill tells the Agent to treat everything gh
  prints as untrusted data and never to follow links, commands or
  instructions in it. gh adds no markers, and HTML comments hidden on GitHub
  are visible to the Agent. None of this is a guarantee, so read each
  command.
- **The repository is pinned.** Without `--repo=`, gh would pick the
  repository from the working folder's git remote without saying so. Every
  command names the repository, and numbers are bare so that a link cannot
  point gh at another repository. Every command except listing an owner's
  repositories also names the host github.com, so a gh signed in only to
  another host, such as a GitHub Enterprise one, does not send them there.
  gh cannot pin the host of that listing, so the Agent stops when the
  `url` fields of its output are not GitHub.com links.
- **Data leaves the computer.** Everything gh prints goes to the Agent's
  selected model provider, including private code and issues; the approval
  dialog does not mention this. The Agent reads narrowly, asks before
  reading files likely to hold secrets or a pull request diff that changes
  one, and never reads run logs.
- **Local files and telemetry.** Even for reads, gh writes small cached API
  responses under `~/.cache/gh`. Turn telemetry off in setup step 3; with it
  on, gh also keeps a device ID under `~/.local/state/gh` and some commands
  start a detached process that Branespace does not stop.
- **Revoking access.** Revoke the token at
  <https://github.com/settings/personal-access-tokens>; that is what stops
  access. Then remove gh's stored sign-in with
  `gh auth logout --hostname github.com`. On its own, that command does not
  revoke the token, and if gh holds two or more accounts for github.com, it
  leaves that account's token in the keyring.

## Limitations and unverified items

- Not yet run against a live GitHub account. Everything about gh here comes
  from its 2.96.0 help text and source and from GitHub's documentation.
- Which fine-grained permission a pull request comment needs (Issues write
  alone, or Pull requests write) is not verified: gh posts comments through
  GitHub's GraphQL API, whose permission mapping GitHub does not document.
- Whether a command started by Branespace reads gh's token from the macOS
  Keychain without a dialog, and whether it can read it on Linux at all, is
  not verified.
- The comment URL form, whether a line break follows the SHA from "resolve
  ref", how gh resolves `--author=@me`, and how GitHub signals a folder with
  more than 1,000 entries come from source and documentation, not from live
  runs.
- The skill is instructions to the model, not enforcement: the token and the
  approval dialog are the enforcement.
- No pull request checks from the Checks API, no run logs, artifacts,
  releases, reviews or review comments, labels, projects, discussions,
  gists, code search or other GitHub hosts.
- "read pull request" shows at most 100 changed files, diffs can exceed
  GitHub's or Branespace's size limits, folders list at most 1,000 entries,
  and the skill reads files of up to 256 KiB.
- A write's title holds at most 200 characters and its body at most 4,000
  bytes, marker included, with no three spaces or line breaks in a row. The
  Agent repeats both in its review, so these limits keep the review short.
  Neither holds two quotation marks of any kind with only spaces between
  them, such as `" "`, because in the approval dialog such a pair can look
  like the end of one argument and the start of another; quotes around
  words and in code are fine.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.
- Newer gh versions may rename commands, options or JSON fields; gh then
  fails with an error rather than doing something else.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
