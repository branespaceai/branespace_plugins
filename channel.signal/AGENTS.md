# AGENTS.md — Signal channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its current clarifications.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The original demo is historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin or a Core-private module from runtime code.
- Registration and import are inert: no signal-cli, key reads, network or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history and
  delivery records. The plugin owns only the Signal transport and fixed native setup.
- One live signal-cli session per linked device, opened only by an active Core
  receive context and holding the device lock. Sends use that exact route's live
  session; without one, send dispatches nothing. Never add a restart, catch-up,
  queue or retry. Drop every notification that cannot be this account's own Note
  to Self on the plugin's thread that reads signal-cli's output
  (`may_be_note_to_self`), before `RpcClient`'s own bounded notification queue
  (128 by default), so a burst of other traffic cannot fill it.
- Uncertain sends and links stay `outcome_unknown`. Never retry them
  automatically, and never report acceptance as delivery.
- Keys stay in the private per-user state folder: 0700 on macOS and Linux. On
  Windows the folder relies on the per-user profile ACL it inherits from
  `%LOCALAPPDATA%`, which the plugin neither sets nor checks. Never put keys,
  link URIs, message text or phone numbers into settings, logs, errors or
  fixtures. Settings hold only non-secret identity pins. A device folder is never
  a symlink or Windows junction; removal deletes a link itself, never its target.
- signal-cli runs with a closed environment (off macOS an absolute `JAVA_HOME`
  passes through), `--trust-new-identities on-first-use` and downloads off.
  Never pass `always`, never unregister or delete an account, and do not
  describe any of this as sandboxing.
- The plugin supports macOS, Linux and Windows. Windows is implemented but
  untested on real Windows; say so wherever it matters. Keep every platform
  branch behind a `_system()` seam (`native_process`, `local_state`,
  `native_open` and `signal_cli`), so each branch stays testable on any OS.
- No shell and no `shell=True`; start only absolute executables, with bounded
  deadlines and output, and kill the whole process tree on timeout (Windows uses
  `taskkill /T`, which cannot reach descendants already orphaned). Never run a
  `.bat` or `.cmd` file: on Windows, `java.exe` runs signal-cli's main class
  directly, with the options its start script sets.
- Open pages only through `native_open`, never the stdlib `webbrowser` module,
  and offer Link Signal only when `native_open.opener_available()` is true.
  The QR code is drawn in pure Python; the link URI goes back to signal-cli only
  over stdin and never into a command line.
- Setup actions are a closed, fixed list with no arguments. Installs never
  upgrade silently.
- This release pairs only the account's own Note to Self. Supporting another
  account needs a reviewed pairing ceremony and Core support first.
- `native_process.py`, `native_open.py`, `local_state.py` and `stdio_transport.py`
  are shared portable primitives. `native_process.py` and `native_open.py` are
  byte-identical in all six channel plugins (Signal, Teams, Telegram, WhatsApp,
  Slack and Google Chat); `local_state.py` and `stdio_transport.py` are
  byte-identical in Signal and WhatsApp, the plugins that carry them. Change
  every copy together and compare their SHA-256 hashes; never let one diverge.
- Any changed manifest or runtime-artifact byte requires a new plugin version.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
python3.14 -B -m unittest discover -s tests -t .
ruff check signal_channel tests
```

Tests use a signal-cli double and temporary folders; none may run the real
signal-cli, contact Signal or read real keys. Run the suite on macOS and on real
Linux. Windows branches are covered only by injected doubles (the `_system()`
seams); say so when reporting. Add a focused test for every new platform branch.
Live linking and phone round trips are manual checks on the user's own account.
Report exactly what was and was not run.
