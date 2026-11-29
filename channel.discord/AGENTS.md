# AGENTS.md - Discord channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 amendment and
   clarifications.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. Pin Discord facts from its current documentation, cited in `README.md`.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin, a Core-private module or a third-party SDK.
- Registration and import are inert: no network, credentials or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and the bot token. Resolve it only through
  `context.require_default_connection` for this plugin's own connection type;
  never store, log, return or place it in settings. It travels only in the
  `Authorization` header to `https://discord.com/api/v10` and in Identify and
  Resume to a validated `wss://*.discord.gg` Gateway address.
- `rest.py` sends only its closed request set, with no proxies, redirects or
  retries. A wait Discord announced may delay the one attempt, never repeat it.
- Start at the live tail and never backfill or replay. Keep one Gateway session
  per bot in the process (`gateway.claim`). Only a Gateway Reconnect (opcode 7)
  may move the session, to a replacement opened before the old connection closes,
  resumed from the last processed sequence. Every other loss, Invalid Session,
  close, missed heartbeat acknowledgement or identity change ends intake without
  restart. Close with 1000 when intake ends, never when handing over.
- Never Identify when Discord reports no session starts left, and keep the
  five-second Identify spacing: exceeding Discord's daily limit resets the token.
- A route is one bot's direct-message channel with one human user. Reject
  servers, group chats, other people, bots, webhooks, replies, forwards, edits,
  files, stickers, polls, components, app commands and every non-default type.
- One Create Message per send; uncertain outcomes stay `outcome_unknown`. Escape
  every Markdown, mention, emoji, timestamp and link character, send with empty
  `allowed_mentions` and `SUPPRESS_EMBEDS`, and refuse text over 2,000 UTF-16
  units after escaping. Never truncate or split.
- Setup actions are a closed list that only opens fixed Discord pages, through
  `native_open.open_target` alone: never the `webbrowser` module, a shell or a
  relative executable.
- Any changed manifest or runtime-artifact byte requires a new plugin version, in
  `plugin.json`, `pyproject.toml` and both User-Agent strings.
- Files are printable ASCII with LF endings, at most 1,000 lines each and at most
  15 entries per directory; `tests/test_provider.py` enforces this.

## Scope choices (proposed 2026-11-28, awaiting owner confirmation)

- Pairing offers only the application's owner, from Get Current Application, and
  opens that DM with Create DM (idempotent, sends nothing). Discord's Gateway keeps
  no queue a setup peek could read, and inspection may not listen. A team-owned
  application offers nobody.
- Only the `DIRECT_MESSAGES` intent; Discord gives apps DM content without the
  privileged Message Content intent.
- Opcode 7 is treated as ADR-170's service-announced refresh: the old connection
  closes with 4000 after the replacement sent Hello, and Resume must finish
  (`RESUMED`) within 30 seconds. The replacement connects on a helper thread and
  is never resumed once the receiver is revoked. `RESUMED` may repeat or omit the
  last sequence (Discord does not document it); an earlier one ends intake. An
  Invalid Session ends intake even when Discord marks it resumable, and no
  automatic re-Identify follows. A heartbeat the Gateway requests restarts the
  interval, so its acknowledgement is not mistaken for a missing one.
- Inbound: type 0 only; flags limited to `SUPPRESS_EMBEDS` and
  `SUPPRESS_NOTIFICATIONS`; embeds are ignored because Discord adds link previews
  to plain text; freshness is 100 seconds and the live tail is the moment before
  Identify.
- Outbound: backslash escaping of a fixed ASCII set, so links are not clickable;
  the limit is counted in UTF-16 units after escaping; Discord's announced waits
  are honoured up to five seconds before the one attempt, otherwise refused.
- Core's fixed 3,500-character answer parts exceed Discord's limit, so long
  answers are refused, not split here. The README proposes a provider-declared
  per-message limit in Core.
- One setup action, the Developer Portal applications page. User-Agent
  `DiscordBot (https://branespace.ai, 0.1)`; Identify `os` is `sys.platform`.

## Platforms

- The plugin is written for macOS, Linux and Windows. Setup is identified on every
  computer, because nothing is installed. Only the Open Developer Portal action's
  availability depends on the computer, and it comes only from
  `native_open.opener_available()`, which starts nothing.
- The plugin keeps no files of its own; the token stays in Core.
- `native_process.py` and `native_open.py` are shared portable primitives, kept
  byte-identical across the Signal, Teams, Telegram, WhatsApp, Slack, Google Chat
  and Discord channel plugins. Change every copy together and compare their
  SHA-256 hashes; never let one copy diverge.
- Windows is implemented but has never run on real Windows; its branches are
  covered only by injected doubles. Never describe it as tested.
- Use neutral wording ("this computer", "the computer running Branespace").

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release qualification
only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH=/path/to/branespace:. python3.14 -B -m unittest discover -s tests -t .
ruff check discord_channel tests
```

Simulate an OS for the opener or setup only with `tests.support.on`. Tests use
in-process fakes; none may contact Discord, use a real token or open a real page.
Live bot checks are manual, on the user's own bot. Report exactly what was and was
not run, and on which systems.
