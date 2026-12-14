# AGENTS.md - WhatsApp channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its current clarifications.
4. Treat `plugin.json`, runtime source, the helper lockfile and executable tests
   as implementation truth. The original demo is historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts. Never import another
  plugin or a Core-private module from runtime code.
- Registration and import are inert: no Node.js, key reads, network or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history and
  delivery records. The plugin owns only WhatsApp transport and fixed native setup.
- One live helper session per linked device, opened only by an active Core
  receive context. Sends use that exact route's live session; without one, send
  dispatches nothing. Never add a reconnect, catch-up, queue or retry.
- Uncertain sends, links and unlinks stay `outcome_unknown`. Never retry them
  automatically, and never report acceptance as delivery.
- Device keys stay in the private state folder: mode 0700 on macOS and Linux;
  on Windows only the per-user profile ACL, which the plugin does not verify.
  Never put keys, message text or native identifiers into settings, logs,
  errors, results or fixtures. Settings hold only non-secret identity pins.
- Setup actions are a closed, fixed list with no arguments. Package installs use
  the committed lockfile with install scripts disabled and never upgrade silently.
- The helper runs with Node's permission model, `--no-addons` and a closed
  environment. Do not describe that as sandboxing.
- This release pairs only the account's own "Message yourself" chat. Supporting
  another account needs a reviewed pairing ceremony and Core support first.
- Any changed manifest or runtime-artifact byte requires a new plugin version.
  A changed helper source also changes the helper digest, so paired routes must
  be paired again; say so in `README.md`.

## Platforms

- macOS, Linux and Windows are supported. Windows is implemented but has not been
  run on a real Windows computer; say so in every report, and never claim a
  Windows check that only ran against doubles.
- OS differences stay behind the `_system()` seams in `native_process.py`,
  `local_state.py`, `native_open.py`, `helper.py` and `native_setup.py`. Every
  branch needs a focused test; Windows branches use injected doubles, and the
  suite must pass on macOS and on real Linux.
- `native_process.py`, `stdio_transport.py`, `local_state.py` and `native_open.py`
  are shared portable primitives. `native_process.py` and `native_open.py` are
  byte-identical in all six channel plugins (Signal, Teams, Telegram, WhatsApp,
  Slack and Google Chat); `local_state.py` and `stdio_transport.py` are
  byte-identical in Signal and WhatsApp, the plugins that carry them. Change
  every copy together and compare their SHA-256 hashes; never let one diverge.
- Children run with absolute executables, never `shell=True`, and with closed
  environments. Windows refuses `.bat` and `.cmd` executables. The tree kill is
  a process-group kill on POSIX and `taskkill /T /F` on Windows, whose small
  orphan gap is documented; Job Objects are out of scope.
- Pages open only through `native_open.open_target`, never the stdlib
  `webbrowser` module. The link page stays a private temporary file; do not add
  a loopback web server. Snap and Flatpak browsers may not open it on Linux.
- User-facing text says "this computer" or "the computer running Branespace",
  never "this Mac". Keep macOS words only where they are macOS-specific.

## Audit changes

- 2026-12-04: The message age limit was 120 seconds, the same as Core's own
  window, which Core checks again at queue admission, slightly later (Core
  `channel_transport.py`, `require_channel_message`). A message close to the
  limit could pass here and then be refused by Core. `routing.MAX_AGE_SECONDS`
  is now 100 seconds; `tests/test_routing.py` checks 90 and 110 seconds.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
python3.14 -B -m unittest discover -s tests -t .
node --test tests/messages.test.mjs
ruff check whatsapp_channel tests
```

Run the Python suite on macOS and on real Linux. Tests use a helper double and
temporary folders; none may start Node.js with Baileys, contact WhatsApp or read
real keys. Live linking and phone round trips are manual checks on the user's
own account. Report exactly what was and was not run, per platform.
