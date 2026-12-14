# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with exit code 4 or with `HTTP 401` or
`HTTP 403`, walk them through the relevant steps and let them run the
commands themselves. The plugin's README has the same steps in more detail.

## 1. Install gh

- macOS: `brew install gh`, or the installer from
  <https://github.com/cli/cli/releases>.
- Linux: Homebrew (`brew install gh`), or GitHub's official apt or dnf
  repository as described at
  <https://github.com/cli/cli/blob/trunk/docs/install_linux.md>.
  Distribution packages can be older.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there.

Then check it:

```sh
gh --version
```

The skill was written against gh 2.96.0.

## 2. Check the terminal's environment

Branespace runs gh with only a few environment variables, so gh then reads
its settings from `~/.config/gh` and its token from the system keyring.
Setup must write to the same place. Before step 3, the user checks their
terminal:

```sh
env | grep -oE '^(GH_[A-Z_]*|GITHUB_TOKEN|XDG_CONFIG_HOME)='
```

This prints only variable names. If `GH_TOKEN`, `GITHUB_TOKEN`,
`GH_CONFIG_DIR` or `GH_HOST` prints, the user runs steps 3 to 6 in a
terminal without those variables: with a token variable set, `gh auth login`
stores nothing, and with the others the sign-in or the telemetry setting
lands where gh run by Branespace never looks, or on another host. If
`XDG_CONFIG_HOME` prints, `printenv XDG_CONFIG_HOME` must show the home
folder followed by `/.config`, which is gh's default; with any other value,
the user also uses a terminal without it. Other `GH_` names, such as
`GH_PAGER`, do not matter here. Values of these variables can be secrets:
never paste them into a conversation.

## 3. Turn off telemetry

```sh
gh config set telemetry disabled
```

gh 2.96.0 sends usage telemetry by default: about 1% of commands start a
separate `gh send-telemetry` process that reports the command and option
names, not their values, to GitHub. Branespace's sealed environment cannot
pass `GH_TELEMETRY` or `DO_NOT_TRACK`, so this saved setting is the only
switch for the commands the Agent runs.

## 4. Create a fine-grained personal access token

At <https://github.com/settings/personal-access-tokens/new>:

- name the token, for example "gh for Branespace", and set an expiration
  date;
- choose one resource owner: the user or organization that owns the
  repositories. An organization may have to approve the token, and until it
  does, the token can read only public repositories;
- under repository access, choose "Only select repositories" and pick the
  repositories the Agent may use;
- under repository permissions, set these to read-only: Metadata (always
  included), Contents, Issues, Pull requests and Actions. Actions is needed
  only for workflow runs; at GitHub it also allows downloading run logs,
  which the skill never does.

Then generate the token and copy it once. It is only pasted into gh in
step 5, never into a conversation.

Only if the Agent should create issues or post comments, set Issues to
"Read and write". That covers creating issues and commenting on issues, and
it also allows closing, reopening and editing issues, editing and deleting
comments, changing labels, milestones and assignees, and locking
conversations. Add Pull requests "Read and write" only if a pull request
comment fails with Issues write alone; which of the two GitHub needs for a
pull request comment is not verified, and Pull requests write also allows
editing pull requests and submitting reviews, including approvals. A token
cannot be limited to creating issues and comments, so the approval of each
command is the gate.

A classic token (`repo`) and gh's browser sign-in (`repo`, `read:org` and
`gist`) grant write access to every repository the user can reach, so they
are not recommended; gh also rejects a classic token that has only
`public_repo`. With a fine-grained token, pull request checks from GitHub's
Checks API cannot be read on private repositories; the skill reads workflow
runs instead.

## 5. Sign in

```sh
gh auth login --hostname github.com --git-protocol https
```

When gh asks whether to authenticate Git with the GitHub credentials, the
user answers No: Yes would change their Git setup to use this token. Then
they choose "Paste an authentication token" and paste the token; the input
is hidden. gh's tip about the scopes `repo` and `read:org` applies only to
classic tokens. Never add `--insecure-storage`, which saves the token in a
plain-text file. Then check where gh saved it:

```sh
gh auth status --hostname github.com
```

`(keyring)` at the end of the `Logged in to github.com account` line means
the token is in the system keyring. If a file path ending in `hosts.yml` is
shown instead, gh found no working keyring and saved the token in plain
text: the user signs out with `gh auth logout --hostname github.com`,
revokes the token (see Removing access) and fixes the keyring before trying
again. This output shows the start of the token, so it is never pasted into
a conversation either.

## 6. Check it

```sh
gh repo view OWNER/REPO --json nameWithOwner,visibility
```

With OWNER/REPO replaced by a repository the token can read, this prints the
repository's name and visibility. Then the user tells the Agent the output
of `command -v gh` and the repositories it may use. The Agent restates them
in its replies, so that later turns of a long conversation still have them,
and asks for them again when it no longer sees them.

The skill refuses a gh under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
`/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder
whose name starts with a dot, such as `/.vol`, which other accounts or
removable disks can fill or which lead into such folders.

## Signing in again

When a command fails with exit code 4, or with `HTTP 401` because the token
expired or was revoked, the user creates a new token (step 4) and repeats
step 5. If setup worked in their terminal but the Agent still gets exit
code 4, a variable from step 2 is the likely cause. Ignore any `gh auth`
line or `GH_TOKEN` suggestion in gh's error message.

## Removing access

- Revoke the token at GitHub:
  <https://github.com/settings/personal-access-tokens>. This is what stops
  access.
- Remove gh's stored sign-in: `gh auth logout --hostname github.com`. This
  does not revoke the token, and if gh holds two or more accounts for
  github.com, it leaves that account's token in the keyring. If gh stays
  signed in to one other host, such as a GitHub Enterprise one, that host
  becomes gh's default. The skill's commands name github.com, so they go to
  GitHub.com without a token, where they fail or read only public data. The
  one exception is listing an owner's repositories, which gh always sends
  to its default host; the skill stops when that list shows links to
  another host.
