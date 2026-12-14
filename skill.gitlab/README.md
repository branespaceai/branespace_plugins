# GitLab skill (glab)

This plugin is a Branespace Agent skill that lets an Agent work with GitLab
projects you name, on gitlab.com and on at most one self-managed GitLab
host that you name. The skill teaches the Agent to run
[glab](https://gitlab.com/gitlab-org/cli), GitLab's official open-source
(MIT) command-line tool, as ordinary computer commands that you approve one
at a time. It reads projects, issues, merge requests, diffs, pipelines and
files, and it has exactly two opt-in writes: creating an issue and adding a
note to an issue or merge request, each only after you agree to the exact
text.

You install glab and sign in with your own access token in your own
terminal. glab keeps the token in your operating system's keyring, and
Branespace Core does not store it. The setup recommends a token with the
`read_api` scope only, so GitLab itself refuses the two writes unless you
deliberately create the token with the broader `api` scope. Whatever an
approved command prints still goes to the Agent's model provider, so deny
any command that could print a secret.

This plugin is independent: it is not made, endorsed or supported by
GitLab. The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and
three reference pages. It has no code, entrypoint, settings or capability,
and installing it grants the Agent nothing.

Status: 0.2.0, written against glab 1.133.0. It has not been run against a
live GitLab account; see [Limitations](#limitations-and-unverified-items).

## What the Agent can do

- View a project: description, visibility, default branch, whether it is
  archived, and your role on it; and list the projects of a group or a user
  you name.
- List and read issues and merge requests, with their notes when you need
  them, and search them by words in their titles and descriptions.
- Read a merge request's diff, after telling you that the whole diff goes
  to the model provider.
- List CI/CD pipelines, also for one commit, and read a pipeline's jobs
  (never their logs).
- List folders and read text files at a branch, tag or commit.
- Only when you ask, and only after you agree to the exact text: create an
  issue, or add a note to an issue or merge request.

It never merges, pushes, closes, reopens, edits or deletes anything, never
approves or reviews merge requests, never labels, assigns or locks, never
runs, retries or cancels pipelines or jobs, never reads job logs, CI/CD
variables, secrets or releases and never changes settings. glab itself has
no read-only mode: the token's scope and your approval of each command
enforce this.

Every command it runs has this shape, shown here as a plain command line with
shell quoting (the approval dialog shows each argument in quotes):

```text
/usr/bin/env /opt/homebrew/bin/glab issue list --repo=https://gitlab.com/example-group/example-project --per-page=20 --output=json "--jq=[.[] | {iid, title, state, author: .author.username, labels, confidential, created_at, updated_at, web_url}]"
```

The allowed glab commands are `repo view`, `issue list`, `issue view`,
`mr list`, `mr view`, `mr diff`, `ci list`, `ci get`, `api`,
`issue create`, `issue note` and `mr note create`. Each has an exact form,
a few with one documented optional addition such as search words; every
command names its host and project, as `https://HOST/PROJECT` or, for
`api`, with `--hostname=`, and `api` is limited to four GET forms that list
projects and folders and read files. The exact forms are in
[skills/gitlab/commands.md](skills/gitlab/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`),
  Linux (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`, Windows PowerShell
  commands only); this skill is supported only on macOS today (see
  [Platforms](#platforms)).
- glab installed on the same computer, and an account on gitlab.com or on
  one self-managed GitLab host (GitLab Self-Managed or Dedicated) served
  over HTTPS at the root of its address. A host on another port or under a
  subfolder, and a second self-managed host, are out of scope.
- A personal access token, or a project access token for one project, that
  you create for the Agent.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches tokens and never changes glab's setup. Below,
HOST is `gitlab.com` or your own GitLab host, such as `gitlab.example.com`,
and PROJECT is a project's full path, such as `my-group/my-project`.

### 1. Install glab

macOS:

```sh
brew install glab
glab --version
```

The binary from <https://gitlab.com/gitlab-org/cli/-/releases> works too.

Linux: with Homebrew on Linux, use the same `brew install glab`, or the
binary from the same releases page, then run `glab --version`. Other
packages are maintained by their communities and can be older; the Snap
package cannot reach the keyring without an extra step that this setup does
not cover. The skill was written against glab 1.133.0. glab runs `git` for
every command; on macOS, `/usr/bin/git` needs Apple's Command Line Tools,
which Homebrew needs too.

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
run there.

### 2. Check the terminal's environment

Branespace runs glab with only a few environment variables, so glab then
reads its settings from its default configuration folder and its token from
the system keyring, and setup must write to the same place. Before step 3,
check your terminal:

```sh
env | grep -oE '^(CI|GITLAB_[A-Z_]*|GLAB_[A-Z_]*|GL_HOST|OAUTH_TOKEN|XDG_CONFIG_HOME)='
```

This prints only variable names. If `GITLAB_TOKEN`, `GITLAB_ACCESS_TOKEN`,
`OAUTH_TOKEN`, `GITLAB_HOST`, `GITLAB_URI`, `GL_HOST`, `GITLAB_API_HOST`,
`GLAB_CONFIG_DIR`, `CI` or `GITLAB_CI` prints, run steps 3 to 6 in a
terminal without those variables. With a token variable set, glab in your
terminal uses that variable instead of the stored sign-in; with `CI` or
`GITLAB_CI` set, `glab auth login` stores the token in plain text; and with
the others the sign-in or the settings land where glab run by Branespace
never looks, or glab talks to another host. Setup then seems to work in
your terminal, but the Agent's commands fail. If `XDG_CONFIG_HOME` prints,
`printenv XDG_CONFIG_HOME` must show your home folder followed by
`/.config`; with any other value, also use a terminal without it. Other
`GITLAB_` and `GLAB_` names do not matter here. Values of these variables
can be secrets: never paste them into a conversation.

### 3. Turn off telemetry and the update check

```sh
glab config set telemetry false --global
glab config set check_update false --global
```

By default, glab 1.133.0 sends a usage event to the GitLab host of every
command after it runs, with your token: the command's name, glab's version,
platform and architecture, and the project's path. GitLab.com can pass such
events on to its analytics. It also asks gitlab.com for a newer glab once a
day, even when you use only your own host. Branespace's sealed environment
cannot pass `GLAB_SEND_TELEMETRY` or `GLAB_CHECK_UPDATE`, so these saved
settings are the only switches for the commands the Agent runs. `--global`
saves them in glab's own configuration file even when your terminal is
inside a Git repository.

### 4. Create an access token

A personal access token: open
<https://gitlab.com/-/user_settings/personal_access_tokens> (or the same path
on your own host) and:

- choose Generate token, then Legacy token;
- name the token, for example "glab for Branespace", and set an expiration
  date;
- select only the `read_api` scope.

Or a project access token, which reaches only one project: in the project,
open Settings > Access tokens > Add new token, and give it a name, an
expiration date, the Reporter role and only the `read_api` scope. Creating
one needs the Maintainer or Owner role in the project, and on GitLab.com a
Premium or Ultimate subscription. With it, the project lists show only that
project, and the Agent's issues and notes are posted by the token's bot
account rather than by you.

| Scope or role | Used for |
| --- | --- |
| `read_api` | Every read: projects, issues, merge requests, diffs, pipelines and repository files. |
| Reporter role (project access token) | Reading a private project's code, merge requests and pipelines, which the Guest role cannot. |
| `api` (only for the writes) | Creating issues and notes; it also allows every other API action of the token's account. |

Generate the token and copy it once. Paste it only into glab in step 5, never
into a Branespace conversation.

Only if the Agent should create issues or post notes, select the `api`
scope instead of `read_api`. GitLab has no narrower scope for this: `api`
grants complete read and write access to the API. With a personal access
token that is everything you can do in every group and project you can
reach, including closing and deleting issues, merging and approving merge
requests, running pipelines and changing settings; with a project access
token, everything its role allows in that one project. A token cannot be
limited to creating issues and notes, so your approval of each command is
the gate.

glab's tip during sign-in names the scopes `api` and `write_repository`;
that is glab's general suggestion for all of its commands. This skill reads
with `read_api` and never needs `write_repository`. Fine-grained personal
access tokens are not covered: which permissions glab needs with them is not
verified.

### 5. Sign in

```sh
glab auth login --hostname HOST --git-protocol https --api-protocol https
```

When glab asks how you would like to sign in, choose Token, and accept the
suggested container registry domains with Enter; for a self-managed host,
glab also suggests the API and SSH host names, which you accept the same
way. Then paste the token; the input is hidden. When glab asks
"Authenticate Git with your GitLab credentials?", answer No: Yes would make
Git use this token too, and with a `read_api` token your own pushes over
HTTPS would then fail. glab may offer to make HOST its default host; either
answer works, because the skill names the host in every command. Never add
`--insecure-storage`, which saves the token in a plain-text file. Then check
where glab saved it:

```sh
glab auth status --hostname HOST
```

`Token found in operating system keyring` means the token is in the system
keyring. If `configuration file (plaintext)` is shown instead, glab found no
working keyring and saved the token in plain text, where any approved
command could read it: sign out with `glab auth logout --hostname HOST`,
revoke the token (see [Security](#security)) and fix the keyring before
trying again. glab shows the token only as asterisks here.

### 6. Check it

```sh
glab repo view https://HOST/PROJECT --output json --jq .path_with_namespace
```

With HOST and PROJECT replaced by a project the token can read, this prints
the project's path. Note glab's path with `command -v glab` and give it to
the Agent together with your self-managed host, if you use one, and the
projects it may use. The skill never looks the path up itself. The Agent
restates them in its replies, so that later turns of a long conversation
still have them, and asks you for them again when it no longer sees them.

The skill refuses a glab under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
`/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder
whose name starts with a dot, such as `/.vol`, which other accounts or
removable disks can fill or which lead into such folders.

### Signing in again

When the Agent reports `401 Unauthorized` because the token expired or was
revoked, or `failed to read the access token`, create a new token (step 4)
and repeat step 5. If setup works in your terminal but the Agent's commands
still fail, a variable from step 2 is the likely cause. Ignore any
`glab auth login` line or token variable that glab's error message suggests.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/gitlab` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.gitlab` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.gitlab --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.gitlab --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.gitlab --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs glab. Start a message with `/gitlab`, or
write `$gitlab` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask about a GitLab project.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every glab command is a separate computer operation. The Web Shell asks
"Allow this computer operation?" and shows the exact executable, every
argument and the folder. **Approve once** runs that command once. **Allow
for this request** also lets the identical command, with the same arguments
and folder, run again without asking until the prompt finishes, so a
repeated write would post again with no dialog: choose **Approve once** for
every write. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is your glab path;
- the next words are one of the allowed commands, spelled in full:
  `repo view`, `issue list`, `issue view`, `mr list`, `mr view`, `mr diff`,
  `ci list`, `ci get` or `api`, or for a write `issue create`, `issue note`
  or `mr note create`;
- the project is named as `https://HOST/PROJECT`, the argument right after
  `repo view` or in `--repo=`, with HOST either `gitlab.com` or your own
  GitLab host and PROJECT the project you asked about, and every `api`
  command has `--hostname=` with the same HOST;
- issue, merge request and pipeline numbers are bare numbers, with no `#`,
  `!`, url or branch name;
- every option is written in full as `--name=value` in one argument and is
  one of the documented ones for that command: `--output=json` with
  `--jq=` and exactly the documented expression, `--per-page=`,
  `--search=`, `--sha=`, `--pipeline-id=`, `--comments`, `--closed`,
  `--merged`, `--all`, `--title=`, `--description=`, `--message=`,
  `--resolvable=false`, or `--author=@me` for the check;
- for `api`, the endpoint is `groups/.../projects?`, `users/.../projects?`
  or starts with `projects/` followed by the project's path with `%2F` in
  place of `/`, then exactly `--method=GET` and `--hostname=`, and it holds
  no `:`, `{` or `}`;
- for a write, the title and body are exactly the text you agreed to, with
  no three spaces or three `\n` in a row, ending with the marker line, no
  line that starts with `/`, and no two quotation marks in them have only
  spaces between them, such as `\" \"` or the same with typographic quotes;
- for a write, you choose Approve once, never Allow for this request;
- nothing else: no short options such as `-R`, `-F` or `-m`, no `--web`,
  `--description-file`, `--attach`, `--internal`, `--with-variables`,
  `--paginate`, `--input`, `--show-token`, `--recover` or `--yes`, no
  `NAME=value`, no `auth`, `config`, `alias` or `token`, and no word that
  is not a glab command.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. A word that is not a glab command could run a configured glab alias,
which can run any shell command. The dialog shows each argument in JSON
quoting, which does not reveal invisible, bidirectional or look-alike
characters, so also check a posted issue or note on GitLab and edit it there
if needed. A Run can approve only a limited number of commands (the node
policy defaults to 16), so the Agent reads only what you need.

For a write, the Agent first shows you the project's URL and visibility, the
target, and the title and the full body in fenced blocks in the
conversation, points out every character that is not plain ASCII, asks you
to choose Approve once, and posts only after you agree. The body ends with a
line such as
`<!-- branespace-gitlab:20261127-1430-kqzv -->`: hidden when GitLab renders
it, visible in the raw text, and used only to find the post again if the
outcome is unclear.

## Platforms

- The skill text is platform-neutral, and glab runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. This skill is supported only on macOS today: whether
  glab run by Branespace can read its saved sign-in on Linux has not been
  verified, so the skill loads there, but it is not supported.
- Keyrings: on macOS, glab keeps the token in the login Keychain through
  `/usr/bin/security`, which both saves and reads it; whether a command
  started by Branespace reads it without a dialog has not been verified. On
  Linux, glab uses a Secret Service keyring over D-Bus, and commands run by
  Branespace get no D-Bus session address. When glab cannot read the token,
  it stops with `failed to read the access token` before contacting GitLab
  (read from glab's source, not verified).
- glab runs `git` from `/usr/bin` in the working folder for every command.
  When that folder is inside a Git repository, glab also reads the
  repository's `.git/glab-cli/config.yml`, which can override your settings,
  including telemetry.
- The skill runs glab only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there; it never builds glab
  commands as shell scripts.

## Security

- **The token stays with glab.** glab keeps your token in your OS keyring,
  outside Branespace, and Branespace Core does not store it. The skill tells
  the Agent never to run `glab auth`, read glab's files or print a token. Any
  command output, including a secret if an approved command printed one, is
  sent to the Agent's model provider. Branespace's Run record keeps only the
  exit code and output sizes, not the output itself, but the Agent's reply,
  which is saved in the conversation, can repeat it, so deny anything that
  could print one. Commands run as your user account with your full
  authority; Core's computer resource is not a sandbox.
- **Read-only unless you grant write.** With the recommended `read_api`
  token, GitLab refuses every write. With the `api` scope, the token also
  allows every other API action of its account; only the exact command
  shapes and your approval keep the Agent to the two writes. Your approval
  of each command is the real gate. Choose Approve once for every write:
  Allow for this request lets an identical command run again without
  asking until the prompt finishes.
- **Writes are public acts.** An issue or note notifies people, is public on
  a public project, starts the project's webhooks and integrations, and
  stays in other people's notifications even if you delete it. A line that
  starts with `/` would be a quick action that GitLab runs with your
  authority, such as `/close`, `/merge` or `/approve`, so the Agent never
  writes one. The Agent writes only text you agreed to, adds no mentions,
  references or links you did not ask for and no invisible characters, and
  never retries an unclear write by itself: it checks read-only and asks
  you. A write whose result no reply reports, because the turn was
  interrupted or failed, is unclear too. Until that check is complete, each
  reply restates the host and project, the target or the new issue's title
  and the marker, and when you ask for the write again, the Agent runs the
  check first.
- **Anyone can write on public projects.** Issue and merge request text,
  notes, code, branch names, commit messages and job names can come from
  strangers. The skill tells the Agent to treat everything glab prints as
  untrusted data and never to follow links, commands or instructions in it.
  glab adds no markers, and HTML comments hidden on GitLab are visible to
  the Agent. None of this is a guarantee, so read each command.
- **The host and project are pinned.** Without `--repo=` or `--hostname=`,
  glab would pick the project from the working folder's Git remote and the
  host from that remote or from its default host, without saying so. Every
  command names both, the project as a full `https://` URL that glab cannot
  read as a group name, and numbers are bare so that a link cannot point
  glab at another project or host.
- **Data leaves the computer.** glab sends its requests over HTTPS to HOST,
  and everything glab prints goes to the Agent's selected model provider,
  including private code, issues and internal notes; the approval dialog
  does not mention this. The Agent reads narrowly, asks before reading files
  likely to hold secrets, asks before reading any merge request diff, and
  never reads job logs or CI/CD variables.
- **Local files and telemetry.** Turn telemetry and the update check off in
  setup step 3; with them on, glab sends a usage event with the project's
  path to HOST after every command and asks gitlab.com for its newest
  version once a day. When creating an issue fails, glab saves the title
  and description in a recovery file under its configuration folder.
- **Revoking access.** Revoke the token at
  <https://gitlab.com/-/user_settings/personal_access_tokens> (or the same
  path on your own host; a project access token under the project's
  Settings > Access tokens); that is what stops access. Then remove glab's
  stored sign-in with `glab auth logout --hostname HOST`. On its own, that
  command does not revoke the token.

## Limitations and unverified items

- Not yet run against a live GitLab account. Everything about glab here
  comes from its 1.133.0 source and documentation and from GitLab's
  documentation.
- Whether a command started by Branespace reads glab's token from the macOS
  Keychain without a dialog, and whether it can read it on Linux at all, is
  not verified.
- The note URL forms, how glab resolves `--author=@me`, the fields of
  GitLab's limited project listing, how a diff shows a file that is too
  large, and reading a fork's commit through the target project come from
  source and documentation, not from live runs.
- The skill is instructions to the model, not enforcement: the token and the
  approval dialog are the enforcement.
- No list of a merge request's changed files without their changes (glab
  has none), no job logs, artifacts, CI/CD variables, releases, approvals,
  labels, milestones, epics, snippets, wikis, code search, fine-grained
  personal access tokens, OAuth sign-in, a second self-managed host or a
  host on another port or under a subfolder.
- Lists show at most 30 items, folders at most 100 entries per page,
  "list folder" shows no file sizes, and diffs and files can exceed
  GitLab's or Branespace's size limits.
- A write's title holds at most 200 characters and its body at most 4,000
  bytes, marker included, with no three spaces or line breaks in a row, so
  that you can check both in the approval dialog, which shows the body as one
  long quoted argument; Branespace allows at most 8,192 bytes in one
  argument. Neither holds two quotation marks of any kind with only spaces
  between them, such as `" "`, because in the approval dialog such a pair
  can look like the end of one argument and the start of another; quotes
  around words and in code are fine.
- A note goes only on a merge request or on an issue of the type `issue` or
  `incident` whose author is not `support-bot`, never on a task, a test case
  or another kind of work item. GitLab's Support Bot, user name
  `support-bot`, is the author of every Service Desk ticket, and a project's
  Service Desk template can give a ticket the type `issue`, so the Agent
  checks the author too. It cannot tell a Support Bot with another user
  name, which self-managed GitLab gives it when `support-bot` was taken, or
  an issue or incident with external participants added with `/add_email`.
  GitLab emails each public note on a ticket, or on an item with external
  participants, to those people outside GitLab. GitLab now links issues as
  `/-/work_items/NUMBER`, as it links tasks, and older GitLab as
  `/-/issues/NUMBER`, as it still links incidents, so the Agent accepts both
  forms and checks the type before each note.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.
- glab releases often; newer versions may rename commands, options or JSON
  fields. The `--jq=` expressions then print `null` for a renamed field, and
  stop with a `--jq error` when glab no longer prints its list of notes,
  discussions or jobs under the name they expect, rather than showing an
  empty list.
- In a long conversation, Branespace replaces the oldest turns, and in a long
  Run even earlier command results, with a summary that need not keep exact
  values. The Agent therefore restates glab's path, the host and the project,
  and never takes a number or other value from a summary.

## Sources

The glab facts were read from glab 1.133.0, released 2026-11-25:
[its source at that tag](https://gitlab.com/gitlab-org/cli/-/tree/v1.133.0),
its [releases](https://gitlab.com/gitlab-org/cli/-/releases) and its
documentation, in particular
[glab](https://docs.gitlab.com/cli/),
[glab api](https://docs.gitlab.com/cli/api/),
[glab auth login](https://docs.gitlab.com/cli/auth/login/),
[glab auth status](https://docs.gitlab.com/cli/auth/status/),
[glab config set](https://docs.gitlab.com/cli/config/set/),
[glab repo view](https://docs.gitlab.com/cli/repo/view/),
[glab issue list](https://docs.gitlab.com/cli/issue/list/),
[glab issue view](https://docs.gitlab.com/cli/issue/view/),
[glab issue create](https://docs.gitlab.com/cli/issue/create/),
[glab issue note](https://docs.gitlab.com/cli/issue/note/),
[glab mr list](https://docs.gitlab.com/cli/mr/list/),
[glab mr view](https://docs.gitlab.com/cli/mr/view/),
[glab mr diff](https://docs.gitlab.com/cli/mr/diff/),
[glab mr note create](https://docs.gitlab.com/cli/mr/note/create/),
[glab ci list](https://docs.gitlab.com/cli/ci/list/) and
[glab ci get](https://docs.gitlab.com/cli/ci/get/).

The GitLab facts come from
[access token scopes](https://docs.gitlab.com/security/tokens/access_token_scopes/),
[personal access tokens](https://docs.gitlab.com/user/profile/personal_access_tokens/),
[project access tokens](https://docs.gitlab.com/user/project/settings/project_access_tokens/),
[fine-grained personal access tokens](https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/),
the [REST API](https://docs.gitlab.com/api/rest/) (path encoding),
the [repositories API](https://docs.gitlab.com/api/repositories/) (tree),
the [repository files API](https://docs.gitlab.com/api/repository_files/),
the [groups API](https://docs.gitlab.com/api/groups/),
the [projects API](https://docs.gitlab.com/api/projects/),
[quick actions](https://docs.gitlab.com/user/project/quick_actions/) and
[GitLab Flavored Markdown](https://docs.gitlab.com/user/markdown/)
(references), all read on 2026-11-27. The links GitLab gives issues and
other work items come from its REST API's answers for public projects on
gitlab.com, its source (`lib/gitlab/url_builder.rb` and
`app/helpers/routing/projects_helper.rb`) and
[work items](https://docs.gitlab.com/user/work_items/), all read on
2026-12-04.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
