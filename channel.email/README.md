# Branespace email channel

`ai.branespace.channel.email` 0.1.0 is a standalone R&D plugin for talking to a
Branespace Agent by email from one paired address, including one-use approvals.
It follows Accepted ADR-170 and the Telegram and Slack channel plugins'
boundaries. It is a conversation route: unlike the mail skills, which let an
Agent read a mailbox, it lets you write to an Agent and get its answers back.

Core provides local setup and pairing, managed listening, Agent session and Run
admission, action approval, canonical reply delivery and storage of the app
password. The plugin provides only the IMAP and SMTP transport and fixed setup
guidance. **It has not been run against a real mail account.** Unit tests use
in-process fake IMAP and SMTP servers.

For local development, install it with `branespace plugins install`, `enable`
and `activate`, passing this repository as an explicit `--plugin-source-root`
alongside Core's `plugins` folder. This checkout is not a published Registry
release (ADR-176) until its origin, immutable commit, license, CI and
publication qualification exist.

## What leaves this computer

- **To your IMAP server:** your sign-in name and app password, over verified
  TLS, and read-only commands for the one folder you configure. Choosing a
  conversation downloads a few header fields of the newest 100 messages there.
  While listening, every new message in that folder is downloaded once (up to
  256 KiB) to check its sender. Nothing is stored or passed on except what
  Core admits from your paired address.
- **To your SMTP server:** your sign-in and each reply, status notice and
  approval review, addressed only to your paired address. An approval review
  shows the action's complete arguments, so those pass through your mail
  providers too.
- Nothing goes anywhere else. The plugin announces itself as `[127.0.0.1]`
  instead of this computer's name, and its Message-IDs use the account's domain.

## Use a dedicated account

Use a mail account, or at least a mailbox, for Branespace alone:

- The plugin downloads every new message in the folder to check who sent it,
  so the folder should hold nothing else.
- The app password opens the whole account, not just one folder.
- Anyone who learns the address can send it mail. Only authenticated mail from
  your paired address counts, but everything else still lands there.
- Do not subscribe the account to mailing lists or use it for other mail.

## Setup

1. Configure a working saved Agent Profile in **System > Profiles**.
2. Install, enable and activate this plugin as described above.
3. At your mail provider, turn on IMAP for the account and create an app
   password for it. The provider must allow password sign-in for IMAP and SMTP;
   accounts that only allow OAuth sign-in cannot be used with this release.
4. From your own address, send the account a message. Open that message's
   source (often called "show original" or "raw message") in the account's
   webmail and find the topmost `Authentication-Results:` line. Its first
   word, before the first semicolon, is your provider's authserv-id, such as
   `mx.example.com`. If that line has no such name, or different messages name
   different servers, this plugin cannot authenticate mail at that provider.
5. In **System > Settings > Connections**, add an **Email Account** connection
   and make it the default:
   - the account address, and a sign-in name only if it differs;
   - the IMAP server (port 993, implicit TLS) and the folder to read, by
     default `INBOX`;
   - the SMTP server with `implicit_tls` (usually port 465) or `starttls`
     (usually port 587);
   - the authserv-id from step 4;
   - the app password, which Branespace stores as a connection secret.
     The **App password** field on the module page can replace it later.
6. Open **System > Modules > Email (IMAP and SMTP)**. Within a day of your
   message, choose **Another account**, **Choose a conversation**, your exact
   address and a saved Agent Profile. Review submission, replies and
   approval-detail disclosure separately. The new route starts inactive.
7. Review the Profile's existing authority requirements locally, enable
   listening, and use **Send test message** to check the round trip.

Keep the computer running Branespace awake and online, with the Core backend
running. Closing the module window does not stop the backend-owned listener.
There is no public listener, webhook or tunnel: the plugin only makes outbound
IMAP and SMTP connections.

Core keeps the app password in this computer's secret store where it has one
(the macOS Keychain or the Linux Secret Service). Where Core cannot store it,
it can read a read-only `env:` reference instead. Set `EMAIL_APP_PASSWORD`
both where you run the command and in the Core backend's environment, then run
this with the same `--home` and `--plugin-source-root` options you use with
`branespace plugins`:

```sh
branespace connections onboard \
  --connection-type-id ai.branespace.channel.email.connection.account \
  --display-name "Email" --set-default \
  --settings-json '{"address":"brane@example.com","imap_host":"imap.example.com","smtp_host":"smtp.example.com","authserv_id":"mx.example.com"}' \
  --secret-refs-json '{"app_password":"env:EMAIL_APP_PASSWORD"}'
```

Other programs running as your user can read environment variables. This path
has not been exercised with this plugin.

## By email

Write to the account from your paired address:

- Put the request in the message body, as a new message or as a reply in the
  thread. The subject is ignored, so a message with an empty body is ignored.
- Address the account alone: no other To or Cc recipients. A message you
  only blind-copied to the account is not addressed to it and is ignored.
- Write above any quoted text. Everything from the first quoted line (starting
  with `>`), a forwarded or original-message marker, or a `-- ` signature line
  onwards is ignored. Only the plain-text part is read; HTML and attachments
  never are. A mail app that sends HTML only cannot be used.
- A control must be the whole first line: `/status`, `/cancel`, `/new`,
  `/approve CODE` or `/deny CODE`. Case does not matter, and the rest of the
  message is ignored, so a phone signature below it is harmless. Any other
  first line starting with `/` is refused by Core.

`/status` reports the current task state, `/cancel` requests cancellation (an
already dispatched action may finish) and `/new` starts a fresh conversation
once the current turn is terminal. `/approve CODE` or `/deny CODE` decides only
the action shown in the approval message. The random eight-character code is
single-use, expires within five minutes and has a five-attempt limit. Email
cannot grant new permissions, remember future approvals, select other Profiles
or administer the node.

Replies are plain text, one message each, in the same thread: `Re:` and your
subject, with `In-Reply-To` and `References` (RFC 5322 section 3.6.4) pointing
at your latest message. A reply with no known thread, such as the test message
or one sent after the backend restarted, starts a new message with the subject
`Branespace`. Replies carry `Auto-Submitted` (RFC 3834), so well-behaved
auto-responders do not answer them.

These messages are ignored without any reply: mail from anyone else, mail that
fails the check below, automatic replies and reports (`Auto-Submitted` other
than `no`), mail sent on someone's behalf (a different `Sender`), copies to
others, messages over 256 KiB, a `Date` more than 15 minutes before arrival or
more than 2 minutes after it, and mail that arrived more than 100 seconds
before the plugin read it, by this computer's clock. Keep that clock and the
mail server's within about 30 seconds of each other.

## How a sender is authenticated, and its limits

Anyone can type any address into `From`. The plugin therefore trusts only what
your provider's receiving server recorded: the topmost `Authentication-Results`
field (RFC 8601) whose first word is the authserv-id you configured. That field
must show `dmarc=pass` for your address's domain (RFC 7489), or `dkim=pass`
whose signing domain (`header.d`, or `header.i` without it) is exactly that
domain. A DMARC `fail`, `temperror` or `permerror` refuses the message even when
a DKIM signature passed. SPF alone never counts. Fields with other ids are
ignored, and so is any lower field with your id. If the field with your id
cannot be read in full, the message is refused rather than checked against
another field.

This relies on your provider adding such a field at the top of every received
message and deleting arriving fields that claim its id, as RFC 8601 section 5
requires. Branespace cannot check that it does. If it adds none, or keeps forged
ones, a forged field would be believed.

What this cannot protect against:

- DKIM and DMARC authenticate a domain, never a person or device. Anyone who
  can send mail as your address through your provider can send requests and
  approvals: someone with access to your account or a device signed in to it,
  or another user where your provider lets users send as each other. Pairing
  authorizes every such sender, as ADR-170's trust model describes.
- Anyone who can read your mailbox, or the account's, sees the Agent's replies
  and the approval codes.
- Someone holding a signed message you sent could send it again (a DKIM
  replay). Core admits each message identity once, and the plugin refuses an
  old `Date`, which narrows this but does not close it.
- Alignment is strict: if your domain signs with a parent domain and publishes
  no DMARC record, its mail is not authenticated.
- Fields without an authserv-id, which some providers write, never match.
- Email is usually not end-to-end encrypted, so your providers can read it.
  TLS protects only the connections between this computer and your servers.
- A compromised computer or mail account is outside what this check covers.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs and the Python standard
library (`imaplib`, `smtplib`, `email`, `ssl`). Every connection verifies the
server's certificate and host name with TLS 1.2 or later; these modules verify
nothing when no TLS context is given, so the plugin always passes its own. IMAP
uses implicit TLS only (RFC 8314 section 3.2). SMTP submission (RFC 6409) uses
implicit TLS (RFC 8314 section 3.3) or STARTTLS, which must be offered before
any password is sent. Plain IMAP or SMTP is refused. No password, server text
or raw error appears in any result, log or error. Import and registration make
no network calls.

Under ADR-170's 2026-09-28 amendment, the inspection, receive and send calls
resolve the default connection of this plugin's own **Email Account**
connection type through Core's connection lifecycle. Setup calls receive no
credentials. Route settings hold the connection's non-secret settings, so a
changed connection refuses the route until you pair again.

Choosing a conversation opens the folder read-only (`EXAMINE`) and reads only
the `From`, `Sender`, `To`, `Cc`, `Bcc`, `Auto-Submitted` and
`Authentication-Results` fields of the newest 100 messages, never a body. It
lists senders from the last day that pass the check above, by exact address
first; display names lose any character that could imitate an address.

Listening opens the folder read-only, so no flag changes and your messages stay
unread in your mail app. It starts at the folder's `UIDNEXT`: nothing that
arrived earlier is ever offered. Every 10 seconds a `NOOP`, the periodic poll
RFC 3501 section 6.1.2 recommends, and a `UID SEARCH` find newer messages, at
most 20 per poll, read with `BODY.PEEK`. The next poll waits until each fetched
message was handed to Core. A lost connection, a server `BYE`, a refusal, a
30-second timeout or a `UIDVALIDITY` change stops intake and pauses the route,
with no reconnect, repeat or backfill; re-enable it locally after checking the
cause. Providers may end long sessions, which also pauses the route. One
listener per paired address can run on this computer.

Each reply is one SMTP submission: one sign-in, one `MAIL FROM`, one `RCPT TO`
and the data. A success answer after the data (usually `250`) means your
provider accepted it, not that it was delivered or read. A refusal, or a failure before any message data was
sent, dispatches nothing. A connection lost or an unreadable answer after the
data stays `outcome_unknown` and is never resent (RFC 5321 section 6.1 explains
the duplicate risk). The plugin saves no copy to a Sent folder; some providers
do that themselves.

## Platforms

The plugin is standard-library Python with no helper, no subprocess, no browser
opener and no files of its own, so it behaves the same on macOS, Linux and
Windows. Its unit tests pass on macOS and on Linux (a `python:3.14-slim`
container without network); it has not been run on Windows. The notes about
Core's secret store under Setup apply.

## Development evidence

Use Python 3.14 with the matching Core on `PYTHONPATH`:

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check email_channel tests
```

The tests cover Authentication-Results parsing and trust, admission and text
rules, the outgoing message, the IMAP and SMTP clients against in-process fake
servers, polling, the registered handlers, setup guidance and the manifest. Run
the same command on Linux too. No test contacts a mail server or uses a real
password. These are R&D checks, not release qualification.
