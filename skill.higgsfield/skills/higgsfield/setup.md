# Setting up the Higgsfield skill

The user does every step on this page, in their own terminal and in the
Higgsfield API console. The Agent never runs any command on this page,
never asks for a key ID or secret, and never reads, lists or changes the
credential store or the skill's state folder.

Each user brings their own Higgsfield account and API key; Branespace ships
no key, account or balance and never shares, pools or proxies a key.
`/usr/bin/python3 --version` must show Python 3.9 or later. On macOS it runs
the Python of Xcode or the Command Line Tools, which may first offer to
install them; on Linux it is the distribution's python3 package.

## 1. Account and balance

Create a Higgsfield API account at `https://open.higgsfield.ai`; it is
separate from a plan on higgsfield.ai, and you must be 18 or older. Add a
small prepaid balance there.

Keep auto top-up off in the Higgsfield API console. Your prepaid balance is
then the hard ceiling on what any generation can cost. A dedicated
Higgsfield organization with a small balance is the practical budget for
this skill.

Whether an estimate call itself is free is not documented by Higgsfield.
Each generation makes two of them (the first estimate, with a placeholder
prompt, and the final price check), and a replay one more.

## 2. Create an API key

In the console's API keys page, create a key; the secret is shown once.
Never paste it into a conversation. If you did, revoke it at once, create a
new one and save that one.

## 3. Save it

`signin` asks for the key ID and the secret with hidden input, checks the
key with one status read of a request that does not exist (no charge), and
saves it in the operating system's own credential store after you type yes.
Run it from a folder outside any Branespace turn folder.

- macOS (the login Keychain; unlocked while you are logged in at the
  computer's desktop; over SSH the Keychain usually cannot be used):

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.higgsfield/skills/higgsfield/hf_terminal.py signin
```

- Linux (the Secret Service, with an unlocked default collection, on the
  session bus at `/run/user/<your uid>/bus`): the same line, with your
  distribution's `python3` 3.9 or later if `/usr/bin/python3` is missing.
  Use a collection with a non-blank password. GNOME Keyring stores a
  collection whose password is blank unencrypted on disk; in Passwords and
  Keys (Seahorse), set a password for the login keyring first. Only GNOME
  Keyring has been exercised with this skill, in a test container; KDE
  Wallet and KeePassXC with its Secret Service integration on should work
  but have not been tried.
- Windows (Credential Manager), in PowerShell or cmd:

```text
py -3 -I -S -B C:\path\to\skill.higgsfield\skills\higgsfield\hf_terminal.py signin
```

The key is never saved in a file. When no store can be reached, `signin`
and every command that needs the key refuse (`store_unavailable`, with a
`reason`) and nothing falls back to a file. On macOS the Keychain item
trusts `/usr/bin/security`, so any program running as you can read the key
without a prompt; the store protects it at rest and from other users.

## 4. Check it

On macOS and Linux:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.higgsfield/skills/higgsfield/hf_rest.py check
```

It contacts nobody, never loads the key, and should end with exit code 0
and `"store": {"kind": ..., "status": "present", ...}`.

## 5. Caps

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.higgsfield/skills/higgsfield/hf_terminal.py caps
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.higgsfield/skills/higgsfield/hf_terminal.py caps --images=10 --videos=2
```

The first shows the counts of the last 24 hours and the caps; the second
sets them after you type yes (images 0 to 50, videos 0 to 10; 0 turns a kind
off). Every attempt that may have been charged counts for 24 hours from when
it was made, failed, moderated and canceled requests included, whatever the
calendar day.

## 6. An unclear generation

After `outcome_unknown`, `accepted_unverified` or `receipt_not_finalized`,
every generation is blocked until you settle it. First look for a request
made at that time in the Requests list of the Higgsfield API console, then:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.higgsfield/skills/higgsfield/hf_rest.py receipts
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.higgsfield/skills/higgsfield/hf_terminal.py resolve --receipt=RECEIPT
```

`resolve` offers a replay (the same request with the same Idempotency-Key,
priced first and refused above the agreed most), a status check of a
recorded request ID, or your verdict: `created` or `not_created`. A replay
is offered only within 1 hour of the request and only with the key the
request was sent with. If you rotate or replace the key while a generation
is unresolved, replay is no longer offered for it; look in the console and
record created or not_created. While the resolve dialog waits for you, Agent
commands of this skill answer busy; each answer must come within 2 minutes.

## 7. The results folder

`save` keeps every output in a private folder of your own, which you open
yourself:

```sh
open "$HOME/Library/Application Support/Branespace/Higgsfield/results"   # macOS
xdg-open "$HOME/.local/share/branespace/higgsfield/results"              # Linux
```

```text
explorer "%LOCALAPPDATA%\Branespace\Higgsfield\results"
```

(Windows has no saved results, since `save` does not run there.)
Saved files stay until you delete them; Higgsfield keeps outputs for at
least seven days. Backups or sync of your home folder may copy them.

## 8. A Profile for Higgsfield

Create an Agent Profile for `/higgsfield` in the Web Shell with the local
computer resource, no web-search provider, no image-generation provider, no
typed or MCP tools and Memory mode disabled, and leave Debug capture off in
that Profile's Agent debugger (it is off by default). In a tool-capable Run,
web search and image generation need no per-command approval, nor do typed
tools delegated to the Run as read-only, or typed and MCP tools whose consent
you chose to remember, so a prompt or Higgsfield's text could reach them
after one approved command. Nothing enforces this Profile; it is your choice.

## 9. Removing access

Revoke the key in the Higgsfield API console, then:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.higgsfield/skills/higgsfield/hf_terminal.py signout
```

The state folder (`~/Library/Application Support/Branespace/Higgsfield` on
macOS, `~/.local/share/branespace/higgsfield` on Linux) keeps the receipts,
the caps and `state.key`. Delete it whole or not at all, and only when
`receipts` shows nothing unresolved: receipts without their `state.key` stop
every estimate with `state_unsafe`.

## 10. If a key may have leaked

Revoke it in the console, create a new one, and run `signin` with the new
one. After a Higgsfield reply held a key (`credential_reflected`), `signin`
refuses that same key (`key_not_rotated`). Notify Higgsfield within 24 hours
if you think the key was exposed, as its terms ask.

## 11. Money amounts

Write money amounts as a number followed by USD, such as 0.50 USD.
Branespace reads a dollar sign followed by letters, or by digits joined to
letters or a dash, such as $5k or $10-20, as the name of a skill and refuses
the whole message.

## 12. Platforms

Core's local computer resource runs on macOS. Its Linux and Windows computer
resources start only on their supported environments: the Linux one,
which has not yet run this skill's Agent commands, where Branespace
runs on a Python build it has verified, and the Windows one on Windows 10 or
later or Windows Server 2016 or later, on x86-64 or ARM64 and not on a domain
controller, tested only on Windows Server 2025. There a conversation may run
only Windows PowerShell commands, each approved on its own, not the
/usr/bin/env commands this skill uses. So this skill's Agent commands are
supported only on macOS today; on Linux and Windows only its terminal steps
are.

Windows: only `hf_terminal.py` runs, tested only with test doubles. The
terminal steps need a terminal of your own on the computer running
Branespace.
