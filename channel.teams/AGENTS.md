# AGENTS.md — Microsoft Teams channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 push-delivery
   amendment. Read the Core `.github/SECURITY.md` before touching the listener.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The original demo is historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  `bot_auth.py` and `ingress_child.py` use the standard library only, because the
  child runs with `-I -S`. Never import another plugin or a Core-private module.
- Registration and import are inert: no network, credentials or listening.
- The listener binds loopback only, only within an inspection or receive call, in
  the isolated child process. The child never receives Core authority or the
  client secret. Never bind another interface, add a path, log requests or read a
  body before the Bot Framework token verifies.
- The child starts from an absolute interpreter with `closed_environment()`, the
  filesystem root as its directory and `child_process_options()`, and is stopped
  by EOF, then `kill_process_tree` with a bounded, guarded wait. Its stdout is
  closed only after the reader thread ends, since closing under a blocked read
  waits for whatever process still holds the pipe. Its socket keeps
  `allow_reuse_address = False`; `server_bind` sets `SO_EXCLUSIVEADDRUSE` on
  Windows and `SO_REUSEADDR` on POSIX. Never set `SO_REUSEPORT`, and never
  `SO_REUSEADDR` on Windows, where it lets another process bind the same port.
- Every Microsoft token check stays: RS256 with a published key, issuer, exact
  audience, validity with five minutes' skew, the `serviceUrl` claim matching the
  activity, and the channel endorsement. Never add a way to disable validation.
- Keys come only from Microsoft's fixed metadata URLs. The access token goes only
  to allowlisted Bot Connector hosts. No proxies, redirects or retries.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and the client secret. Resolve it only through
  `context.require_default_connection` for this plugin's own connection type.
- A route is one tenant's bot, one personal chat and one Entra user. Reject group
  chats, channels, cards, files, edits, reactions, replies and mentions.
- One plain-text send per call; uncertain outcomes stay `outcome_unknown`.
- Setup actions are a closed list that only opens fixed Microsoft pages, through
  `native_open.open_target`; never the `webbrowser` module or a shell. The
  plugin never creates, hosts or changes a tunnel or a bot.
- Setup is always identified: the listener needs no helper. Only the browser
  action depends on the computer, as `native_open.opener_available()` reports;
  never gate it on a platform list or on `native_open`'s private helpers.
  Without an opener, the action is unavailable and the guidance names the
  address. Dev Tunnel install hints are Microsoft's documented commands for
  each system; recheck them against Microsoft Learn before changing them.
- Any changed manifest or runtime-artifact byte requires a new plugin version.

## Platforms

The plugin runs on macOS, Linux and Windows. Windows is implemented but untested
on a real Windows computer; its branches are covered only by injected doubles
(`tests/platform_doubles.py`). Do not claim Windows behavior beyond that.

- `native_process.py` and `native_open.py` are shared portable primitives, kept
  byte-identical across the Signal, Teams, Telegram, WhatsApp, Slack and Google Chat channel
  plugins. Change every copy together and compare their SHA-256 hashes; never
  let one copy diverge.
  Their tests (`test_native_process*.py`, `test_native_open.py`) travel with them.
- `taskkill /T` cannot reach a descendant whose parent has already exited; Job
  Objects are out of scope. Keep that gap documented rather than implied away.
- The plugin keeps no files, so no folder permissions are involved. Use wording
  such as "this computer" or "the computer running Branespace", never "this
  Mac"; name macOS only for something truly macOS-specific.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check teams_channel tests
```

`PYTHONPATH` names the Core checkout, which provides `branespace.plugin_api`.

Tests sign tokens with a test-only key and fake Microsoft's endpoints; none may
contact Microsoft or use real credentials. Run the suite on macOS and on real
Linux (for example `python:3.14-slim` in a container without network) after
platform changes. Live tenant checks are manual, on the user's own bot. Report
exactly what was and was not run, and on which systems.
