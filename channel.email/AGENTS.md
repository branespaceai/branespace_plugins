# AGENTS.md - Email channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 amendment and
   clarifications.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library
  (`imaplib`, `smtplib`, `email`, `ssl`). Never import another plugin, a
  Core-private module or a third-party SDK.
- Registration and import are inert: no network, credentials or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and the app password. Resolve it only through
  `context.require_default_connection` for this plugin's own connection type;
  never store, log, return or place it in settings. It travels only to the
  configured IMAP and SMTP servers, inside verified TLS.
- Every connection passes `mail_api.tls_context()`: imaplib and smtplib verify
  nothing when given no context. IMAP is implicit TLS only; SMTP is implicit TLS
  or a STARTTLS that must succeed before the password is sent. Never add a
  plain mode, a proxy, a certificate exception or a second host.
- Read-only mailbox: `EXAMINE` and `BODY.PEEK` only. Never `SELECT`, `STORE`,
  `COPY`, `MOVE`, `EXPUNGE` or `APPEND`, and never change a flag.
- Start at the live tail (`UIDNEXT`). Never backfill, replay, repeat a command,
  reconnect or restart after a refusal, loss, timeout or `UIDVALIDITY` change.
  Keep one listener per route in the process.
- A route is one account, one folder and one sender address. Trust only the
  topmost `Authentication-Results` field whose opening segment carries the
  configured authserv-id; a matched field that cannot be read refuses the
  message. Reject other senders, other recipients, `Sender` mismatches,
  automatic mail, stale or future dates and the account itself.
- Read only the one inline `text/plain` part; cut quoted history, forwards and
  the signature; refuse any text containing `[Branespace]`. Rewrite only Core's
  exact control shapes, and only on the first line.
- One SMTP submission per send to the route's address alone, threaded with
  `In-Reply-To` and `References`; uncertain outcomes stay `outcome_unknown`.
  Send plain text and never truncate.
- There are no setup actions: the closed list is empty.
- Any changed manifest or runtime-artifact byte requires a new plugin version,
  in `plugin.json` and `pyproject.toml`. Keep `runtime_artifacts` sorted and
  complete; `tests/test_manifest.py` enforces both, the canonical bytes and the
  file hygiene (printable ASCII and LF, at most 15 entries per directory and
  1,000 lines per file).

## Scope choices (proposed 2026-11-28, awaiting owner confirmation)

These are the builder's proposals for 0.1.0, not owner decisions:

- Bounded `NOOP` polling every 10 seconds (RFC 3501 6.1.2), not IDLE.
- IMAP over implicit TLS only; no IMAP STARTTLS.
- The app password is the only secret; no OAuth sign-in.
- Evidence: the topmost field with the configured id; DMARC pass for the From
  domain, or a DKIM pass with exactly that domain (strict alignment); any DMARC
  `fail`, `temperror` or `permerror` refuses; SPF alone never counts.
- Direct mail only: `To` is exactly the account, no `Cc` or `Bcc` addresses,
  and a `Sender` must equal `From`. `Auto-Submitted` other than `no` refuses.
- Freshness uses the server's INTERNALDATE (100-second window, after the live
  second); the `Date` header must lie within 15 minutes before and 2 minutes
  after arrival, to narrow DKIM replays. The external id is the SHA-256 of the
  `Message-ID`, so Core deduplicates repeats.
- The subject is ignored; the body up to the first quoted line, forward marker
  or `-- ` signature is the request. Controls are recognized only as the whole
  first line, case-insensitively, and the rest is dropped.
- Messages over 256 KiB are refused, attachments included. Pairing lists
  authenticated senders from the newest 100 messages of the last day.
- Replies reuse the sanitized subject (`Re:`), carry `Auto-Submitted`, are not
  saved to a Sent folder, announce `[127.0.0.1]` in EHLO, and thread to the
  latest admitted message, kept in process memory only.

## Platforms

- The plugin has no helper, subprocess, browser opener or files of its own, so
  every system runs the same code. It does not ship the channels' shared
  `native_process.py` and `native_open.py`, because it needs neither.
- Tests pass on macOS and on Linux (a `python:3.14-slim` container without
  network, with Core on `PYTHONPATH`). Windows has never run them: never
  describe it as tested.
- Use neutral wording ("this computer", "the computer running Branespace").

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check email_channel tests
```

Tests use in-process fake IMAP and SMTP servers over socket pairs, driving the
real stdlib clients; `tests/servers.py` replaces only the TLS wrap. None may
contact a mail server or use a real password. Write non-ASCII test values with
`chr()`, never `\u` escapes. Live mail checks are manual, on the user's own
dedicated account. Report exactly what was and was not run, and on which
systems.
