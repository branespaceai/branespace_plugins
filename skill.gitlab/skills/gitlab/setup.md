# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with `401 Unauthorized`, `403 Forbidden` or
`failed to read the access token`, walk them through the relevant steps and
let them run the commands themselves. The plugin's README has the same steps
in more detail.

HOST is `gitlab.com`, or the user's one self-managed GitLab host, such as
`gitlab.example.com`; PROJECT is a project's full path, such as
`my-group/my-project`.

## 1. Install glab

- macOS: `brew install glab`, or the binary from
  <https://gitlab.com/gitlab-org/cli/-/releases>.
- Linux: Homebrew (`brew install glab`), or the binary from the same
  releases page. Other packages are maintained by their communities and can
  be older; the Snap package cannot reach the keyring without an extra step
  that this setup does not cover.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there.

Then check it:

```sh
glab --version
```

The skill was written against glab 1.133.0. glab runs `git` for every
command; on macOS, `/usr/bin/git` needs Apple's Command Line Tools, which
Homebrew needs too.

## 2. Check the terminal's environment

Branespace runs glab with only a few environment variables, so glab then
reads its settings from its default configuration folder and its token from
the system keyring. Setup must write to the same place. Before step 3, the
user checks their terminal:

```sh
env | grep -oE '^(CI|GITLAB_[A-Z_]*|GLAB_[A-Z_]*|GL_HOST|OAUTH_TOKEN|XDG_CONFIG_HOME)='
```

This prints only variable names. If `GITLAB_TOKEN`, `GITLAB_ACCESS_TOKEN`,
`OAUTH_TOKEN`, `GITLAB_HOST`, `GITLAB_URI`, `GL_HOST`, `GITLAB_API_HOST`,
`GLAB_CONFIG_DIR`, `CI` or `GITLAB_CI` prints, the user runs steps 3 to 6 in
a terminal without those variables: with a token variable set, glab in that
terminal uses the variable instead of the stored sign-in; with `CI` or
`GITLAB_CI` set, `glab auth login` stores the token in plain text; and with
the others the sign-in or the settings land where glab run by Branespace
never looks, or glab talks to another host. If `XDG_CONFIG_HOME` prints,
`printenv XDG_CONFIG_HOME` must show the home folder followed by `/.config`;
with any other value, the user also uses a terminal without it. Other
`GITLAB_` and `GLAB_` names do not matter here. Values of these variables
can be secrets: never paste them into a conversation.

## 3. Turn off telemetry and the update check

```sh
glab config set telemetry false --global
glab config set check_update false --global
```

glab 1.133.0 sends a usage event to the GitLab host of every command by
default, with the project's path and the command's name, and once a day asks
gitlab.com for a newer glab. Branespace's sealed environment cannot pass
`GLAB_SEND_TELEMETRY` or `GLAB_CHECK_UPDATE`, so these saved settings are the
only switches for the commands the Agent runs. `--global` saves them in
glab's own configuration file even when the terminal is inside a Git
repository.

## 4. Create an access token

A personal access token, at
<https://gitlab.com/-/user_settings/personal_access_tokens> (or the same
path on the user's own host):

- choose Generate token, then Legacy token;
- name the token, for example "glab for Branespace", and set an expiration
  date;
- select only the `read_api` scope.

Or a project access token, which reaches only one project: in the project,
Settings > Access tokens > Add new token, with a name, an expiration date,
the Reporter role and only the `read_api` scope. It needs the Maintainer or
Owner role in the project, and on GitLab.com a Premium or Ultimate
subscription. With it, the project lists show only that project, and notes
and issues are posted by the token's bot account rather than the user.

Then generate the token and copy it once. It is only pasted into glab in
step 5, never into a conversation.

Only if the Agent should create issues or post notes, select the `api`
scope instead of `read_api`. `api` grants complete read and write access to
the API: with a personal access token, everything the user can do in every
group and project they can reach, including closing and deleting issues,
merging and approving merge requests, running pipelines and changing
settings; with a project access token, everything its role allows in that
one project. A token cannot be limited to creating issues and notes, so the
approval of each command is the gate.

glab's tip during sign-in names the scopes `api` and `write_repository`;
that is glab's general suggestion for all of its commands. This skill reads
with `read_api` and never needs `write_repository`. Fine-grained personal
access tokens are not covered: which permissions glab needs with them is not
verified.

## 5. Sign in

```sh
glab auth login --hostname HOST --git-protocol https --api-protocol https
```

The user chooses Token when glab asks how to sign in and accepts the
suggested container registry domains with Enter; for a self-managed host
glab also suggests the API and SSH host names, which the user accepts the
same way. Then they paste the token; the input is hidden. When glab asks
"Authenticate Git with your GitLab credentials?", the user answers No: Yes
would change their Git setup to use this token. glab may offer to make HOST
its default host; either answer works, because the skill names the host in
every command. Never add `--insecure-storage`, which saves the token in a
plain-text file. Then check where glab saved it:

```sh
glab auth status --hostname HOST
```

`Token found in operating system keyring` means the token is in the system
keyring. If `configuration file (plaintext)` is shown instead, glab found no
working keyring and saved the token in plain text: the user signs out with
`glab auth logout --hostname HOST`, revokes the token (see Removing access)
and fixes the keyring before trying again. glab shows the token only as
asterisks here.

## 6. Check it

```sh
glab repo view https://HOST/PROJECT --output json --jq .path_with_namespace
```

With HOST and PROJECT replaced by a project the token can read, this prints
the project's path. Then the user tells the Agent the output of
`command -v glab`, the self-managed host if they use one, and the projects
it may use. The Agent restates them in its replies, so that later turns of a
long conversation still have them, and asks for them again when it no
longer sees them.

The skill refuses a glab under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
`/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder
whose name starts with a dot, such as `/.vol`, which other accounts or
removable disks can fill or which lead into such folders.

## Signing in again

When a command fails with `401 Unauthorized` because the token expired or was
revoked, or with `failed to read the access token`, the user creates a new
token (step 4) and repeats step 5. If setup worked in their terminal but the
Agent's commands still fail, a variable from step 2 is the likely cause.
Ignore any `glab auth login` line or token variable suggested in glab's error
message.

## Removing access

- Revoke the token at GitLab: a personal access token at
  <https://gitlab.com/-/user_settings/personal_access_tokens> (or the same
  path on the user's own host), a project access token under the project's
  Settings > Access tokens. This is what stops access.
- Remove glab's stored sign-in: `glab auth logout --hostname HOST`. This
  removes the token from glab's configuration and keyring, but it does not
  revoke the token.
