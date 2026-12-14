# Branespace Google Chat channel

`ai.branespace.channel.googlechat` 0.2.0 is a standalone R&D plugin for talking
to a Branespace Agent from a direct message with your own Google Chat app,
including one-use approvals. It follows Accepted ADR-170 and the Telegram, Teams
and Slack channel plugins' boundaries. The owner's Google Chat demo 0.1.0 was
background only; none of its code or dependencies are used.

The plugin is a classic (not add-on) Google Chat app. Google Chat publishes the
app's interaction events to a Cloud Pub/Sub topic in your project; the computer
running Branespace pulls them from one subscription over outbound HTTPS and
replies through the Chat REST API as the app. There is no public listener,
webhook, tunnel, helper process or third-party package: only the Python standard
library, including a small RS256 signer for the service-account key.

Core provides local setup and pairing, managed listening, original Agent
session/Run admission, action approval, canonical reply delivery and custody of
the service-account key. The plugin provides only the Google transport and fixed
setup guidance. **A live Google Workspace, Chat app and Pub/Sub subscription
have not been connected yet.** Unit tests and a Core rehearsal use in-process
fakes of Google's APIs; see the live-test checklist below.

Find this plugin in the [Branespace Registry](https://registry.branespace.ai).
To install from a development checkout, pass the parent `branespace_plugins`
directory and Core's `plugins` directory as explicit source roots.

## Requirements

- A Business or Enterprise Google Workspace account. Personal Gmail accounts
  cannot build or use a private Chat app, and the people who can see the app
  must be in the same Workspace organization. Chat apps must be allowed to be
  installed in your organization.
- A Google Cloud project with billing enabled, dedicated to Branespace alone.
  Pub/Sub needs billing even though this traffic fits its free tier. The
  project must be dedicated because every service account in it may be able to
  act as the Chat app, anyone who can publish to its topic can speak as you, and
  anyone who can attach a subscription to it reads your messages (see Security).
- In Cloud organizations created on or after 3 May 2024, two default
  organization policies block this setup until an administrator allows them
  for the dedicated project: domain-restricted sharing
  (`iam.allowedPolicyMemberDomains`) refuses the publisher grant to Google
  Chat's own account `chat-api-push@system.gserviceaccount.com`, and
  service-account key creation is disabled
  (`iam.managed.disableServiceAccountKeyCreation`). These are deliberate
  security defaults. Ask your organization policy administrator to allow them
  for that one project; Branespace never changes or works around them.
- A current Branespace Core with ADR-170's 2026-09-28 connection amendment, and
  an Agent Profile with a computer resource for pairing (see Platforms).

## Setup

Open **System > Modules > Google Chat** in the matching Web Shell. The page
repeats these steps; setup itself never contacts Google or sees the key.

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin through `branespace plugins`, using
   this folder's parent as an explicit `--plugin-source-root` alongside Core and
   the Profile's other catalogs.
3. In Google Cloud Shell (recommended: it behaves the same from any computer) or
   with the gcloud CLI, replace `PROJECT_ID` with your dedicated project's ID
   and run:

   ```sh
   gcloud config set project PROJECT_ID
   gcloud services enable chat.googleapis.com pubsub.googleapis.com
   gcloud iam service-accounts create branespace-google-chat
   gcloud pubsub topics create branespace-google-chat
   gcloud pubsub topics add-iam-policy-binding branespace-google-chat \
     --member=serviceAccount:chat-api-push@system.gserviceaccount.com \
     --role=roles/pubsub.publisher
   gcloud pubsub subscriptions create branespace-google-chat \
     --topic=branespace-google-chat --ack-deadline=10 \
     --message-retention-duration=10m --expiration-period=never
   gcloud pubsub subscriptions add-iam-policy-binding branespace-google-chat \
     --member=serviceAccount:branespace-google-chat@PROJECT_ID.iam.gserviceaccount.com \
     --role=roles/pubsub.subscriber
   gcloud pubsub subscriptions add-iam-policy-binding branespace-google-chat \
     --member=serviceAccount:branespace-google-chat@PROJECT_ID.iam.gserviceaccount.com \
     --role=roles/pubsub.viewer
   ```

   The names are fixed: the plugin always uses the topic and subscription
   `branespace-google-chat` in the key's own project. The service account gets
   subscriber and viewer on that subscription only, nothing else, and never the
   publisher role. A policy error on the publisher grant or on key creation
   means the organization policies under Requirements apply.
4. Create one JSON key, and keep exactly one:

   ```sh
   gcloud iam service-accounts keys create key.json \
     --iam-account=branespace-google-chat@PROJECT_ID.iam.gserviceaccount.com
   cloudshell download key.json   # Cloud Shell only
   rm key.json                    # Cloud Shell only, after the download
   ```

   On every system, open the downloaded file in a text editor, copy all of it
   and paste it into the key field on the Google Chat module page; Branespace
   stores it in Core's credential vault (see Platforms) as the default **Google
   Chat App** connection secret. Then delete the file and clear the clipboard.
   Clipboard history and clipboard sync to other devices keep copies: turn them
   off first, or clear them too. Only if the field cannot save the key, because
   the vault is unavailable on that computer, clear the clipboard anyway, keep
   the file for the launcher described under Platforms and delete every other
   copy.
5. Use **Open Chat API configuration** (or open
   `https://console.cloud.google.com/apis/api/chat.googleapis.com/hangouts-chat`)
   and configure the app:
   - First **clear** "Build this Chat app as a Google Workspace add-on" and
     choose **Disable** in the dialog that opens. Turning an app into an add-on
     cannot be undone, and an add-on sends a different event envelope that this
     plugin ignores.
   - Enter the app's name, avatar URL and description.
   - Turn **Enable interactive features** on; without it the app receives no
     messages.
   - Under Connection settings, choose **Cloud Pub/Sub** and enter
     `projects/PROJECT_ID/topics/branespace-google-chat`.
   - Under Visibility, make it available to specific people and add only
     yourself, by your own email address. Never add a Google Group: a group
     makes the set of people who can message the app unbounded.
   - Leave "Join spaces and group conversations" off.
   - Under Logs, choose "Log errors to Logging", then save.

Keep the computer running Branespace awake and online, with the Core backend
running. Closing the module window does not stop the backend-owned listener.

## Pairing

1. Use **Open Google Chat** (or open `https://chat.google.com/`), start a new
   chat with the app by its name and send it any message. Google lists a direct
   message only after its first message. That first message is not offered to
   the Agent: nothing sent before listening starts ever is.
2. Choose **Another account**, **Choose a conversation**, your conversation and
   a saved Agent Profile. The key is checked now: the subscription must be the
   fixed pull subscription on the fixed topic, with the 10-second
   acknowledgement deadline and no push, export, filter, transform, dead-letter
   policy, exactly-once delivery or retained acknowledgements, and the service
   account must be able to consume it. The conversation is listed by the
   person's display name and full `users/` id. The name is whatever that person
   chose and proves nothing: punctuation and symbols are removed, but letters
   that look alike across scripts cannot be told apart, so the `users/` id is
   the only anchor. If anyone other than you has a direct message with the app,
   nothing is listed and Core reports that the conversation list could not be
   read (its message currently suggests checking read access and the channel
   helper, which does not apply here): restrict the app's visibility to
   yourself, and have the others remove the app from their chat.
3. Review submission, replies and approval-detail disclosure separately. The new
   route starts inactive; review the Profile's authority locally, enable
   listening, and use **Send test message** to check the round trip. If the
   test message does not arrive in your own direct message, the route belongs to
   someone else: stop listening and remove it.

One subscription serves one listening conversation, on one computer. A second
route on the same subscription cannot listen in the same Branespace, and another
program or another Branespace reading the subscription would silently take some
of your messages. Never run another reader on it.

## In Google Chat

Send ordinary requests as new messages in your direct message with the app:

- `Plan my afternoon` starts a turn.
- `/status` reports the current task state.
- `/cancel` requests cancellation; an already dispatched action may finish.
- `/new` starts a fresh conversation once the current turn is terminal.
- `/approve CODE` or `/deny CODE` decides only the displayed action.

The random eight-character code is single-use, expires within five minutes and
has a five-attempt limit. Google Chat cannot grant new permissions, remember
future approvals, select other Profiles or administer the node. Attachments,
GIFs, cards, quoted replies, slash commands, spaces, group chats and other
people's messages are never requests; they are dropped without a reply.

Replies are plain text that should render literally, glyph for glyph. Chat has
no escape syntax, so the plugin inserts an invisible WORD JOINER (U+2060) that
breaks every markup trigger: around each `*`, `_`, `~` and backtick, after each
`<`, inside `](`, and before a line-leading `>`, `*` or `-` (after any line
break, including carriage return, U+2028 and U+2029, and a `*` or `-` followed
by any space). It breaks links the same way (after `:` in `://` and after each
dot, ideographic or fullwidth full stop with a non-space on both sides), so no
link preview is fetched. Adjacent joiners are merged into one. Copied text
therefore contains these invisible characters. **That Chat renders this
literally, without previews, on web, Android and iOS has not been verified
live.** Chat limits a message to 32,000 bytes; a longer reply is refused rather
than shortened. Core sends an approval review of up to 12,000 bytes as one
message, so a review in which more than about a quarter of the characters are
isolated `*`, `_`, `~` or backticks exceeds the limit and cannot be approved
remotely; approve it locally instead.

## Platforms

The plugin is written for macOS, Linux and Windows. It installs nothing and
keeps no files of its own. Setup is ready on every computer; only the two
**Open** buttons depend on the computer running Branespace: `/usr/bin/open` on
macOS, `xdg-open` inside a graphical desktop session on Linux, and the Windows
shell's default handler. Without an opener the buttons are unavailable and the
page shows the addresses instead. The unit tests pass on macOS and on Linux (a
`python:3.14-slim` container); Windows branches run only against injected
doubles and have never run on a real Windows computer.

Pairing needs an Agent Profile whose computer resource is ready and advertises
a shell. Core provides one on macOS, Linux and Windows; on Linux, Core's
computer resource starts only where Branespace runs on a Python build it has
verified.

The key field on the module page stores the key in Core's credential vault: the
macOS Keychain, an encrypted vault for your account on Windows, and on Linux
the Secret Service of the desktop session that the Branespace backend runs in.
On Linux that service must already be running with its default collection
unlocked, and libsecret must be installed; Branespace never starts or unlocks
it, and the module page says so for your computer.

Where the vault is unavailable, such as on a Linux server without a desktop
session, Core can read a read-only `env:` reference instead, such as
`env:GOOGLE_CHAT_KEY`, entered under **System > Settings > Connections**, **Use
an existing vault reference**. Keep the key file where only you can read it and
start the Branespace backend from a small launcher that sets the variable for
that one process. On Linux, `chmod 600` the file and have the launcher run
`export GOOGLE_CHAT_KEY="$(cat FILE)"` and then `exec` only the backend
(`$(...)` drops the final newline; Core refuses a value with leading or trailing
whitespace). On Windows, restrict the file to your account and have a
PowerShell launcher set `$env:GOOGLE_CHAT_KEY = (Get-Content -Raw FILE).Trim()`
before starting the backend. Never use a systemd unit's `Environment=` line,
which systemd documents as unsuitable for secrets because other local users can
read it, and never set the variable at user scope, machine-wide (`setx`, System
Properties) or in a shell or profile script. Programs running as your user can
read that environment, and helper processes that Branespace or other plugins
start may inherit it, so this is weaker custody than the vault. This path has
not been exercised with this plugin.

Core installs plugins on Windows, but this plugin has not yet run there.

## Security

**Inbound provenance.** Pub/Sub events carry no signature from Google Chat, and
a Pub/Sub message names no publisher. Anyone who can publish to the topic
`projects/PROJECT_ID/topics/branespace-google-chat` can inject events that look
like your messages: start tasks and send `/status`, `/cancel` or `/new`. They
can also forge a removal of the app from your direct message, which stops
listening until you resume the route locally. That includes project owners and
editors, anyone granted Pub/Sub Publisher on the topic, project, folder or
organization, and possibly other Chat apps, if Google does not check that a
configured topic belongs to the configuring project (unverified). Every event
that does not name your exact direct message and Workspace user is dropped.
This is weaker than the other channels, whose inbound messages come from the
service itself or carry its signature; the owner accepted it with this
disclosure.

**Inbound confidentiality.** Anyone who can attach a subscription to the topic
(`pubsub.topics.attachSubscription`, held by owners, editors and Pub/Sub
Admin, Editor or Subscriber on the topic, project, folder or organization, from
any project) silently receives a copy of every message you send the app. The
plugin cannot detect this: the service account can see only its own
subscription.

**Approvals.** Approving an action needs the one-use code Branespace sends only
in your direct message, so a topic publisher alone cannot approve. The code
also appears in your own `/approve CODE` or `/deny CODE` reply, which passes
through the topic: someone who can both read and publish to the topic could see
it there and race a forged opposite decision, which wins if it arrives first
(for example while your reply's lease is waiting out its acknowledgement
deadline). Keep topic publishers and subscribers to yourself, and review them:
`gcloud pubsub topics get-iam-policy branespace-google-chat` and
`gcloud pubsub topics list-subscriptions branespace-google-chat`, plus roles
inherited from the project, folder and organization. Inspection and listening
refuse when the service account itself reports publish permission on the topic.
That check is advisory: Google's permission test may fail open, which only
causes a false refusal, and it says nothing about other principals.

**A stolen key** lets its holder, until the account is disabled:

- read the subscription: pull your incoming messages, and acknowledge or hold
  them so that Branespace never sees them, including `/deny` and `/cancel`;
- act as the Chat app in its direct messages: post messages, read messages the
  app can access, list its direct messages and their members, and patch or
  delete the app's own messages, including rewriting an approval review already
  delivered while its code stays valid.

Google's setup links no service account to the app, only the project, so
assume every service account in the project can act as the app (inferred, not
verified): another reason the project must be dedicated. The key cannot
publish to the topic unless someone grants that.

**If you suspect the key was stolen**, first **disable** the service account
(`gcloud iam service-accounts disable
branespace-google-chat@PROJECT_ID.iam.gserviceaccount.com`). Deleting a key
does not revoke access tokens already minted from it; disabling the account
blocks them while it stays disabled. Then delete its keys
(`gcloud iam service-accounts keys list` and `keys delete`) and remove the
connection in Branespace. Wait at least an hour, the longest life of an access
token, before re-enabling the account, because re-enabling may restore tokens
minted before it was disabled; then create a single new key. Keys never expire
by default; where your organization allows it, a key-expiry policy limits the
damage. Keep exactly one key.

**Key custody.** The whole JSON key is the plugin's single Core connection
secret. Under ADR-170's 2026-09-28 amendment only inspection, receive and send
resolve it; setup calls receive no credentials, and route settings hold only
the project, the fixed subscription name and the transport. The key is checked
strictly: a `service_account` key for `oauth2.googleapis.com/token`, an
unencrypted 2048- to 4096-bit RSA PKCS#8 key with e = 65537, an email of the
form `name@PROJECT_ID.iam.gserviceaccount.com` for exactly the key's project,
and a 40-hex-digit key id. Every transport call checks that the key still
belongs to the route's service account and project. A listener reveals the key
once when it starts, keeps it for its life, as the Telegram plugin keeps its
token, and drops its reference and the key's cached tokens when it stops;
Google still honors tokens already issued until they expire, within the hour.
Rotating or revoking the connection in Core reaches a running listener only
when its route stops. A send rechecks the connection after resolving it, and
again after any new token grant, immediately before its one post.

Each token grant signs a JWT valid for five minutes, sent only to
`https://oauth2.googleapis.com/token`. Two tokens are cached in memory, one per
scope: `chat.bot`, sent only to `chat.googleapis.com`, and `pubsub`, sent only
to `pubsub.googleapis.com`, so a token exposed at one host carries no other
authority. Requests use TLS 1.2 or later with the default verified context, no
proxies and no redirects, and bounded responses. No key, token, URL, message or
Google error text appears in any result, log or error.

The RS256 signer is standard-library Python: strict PEM and DER parsing, key
consistency checks and a sign/verify self-test at load, base and exponent
blinding, and verification of every signature before it leaves the signer
(against the CRT fault attack). CPython's integer arithmetic is not
constant-time; blinding is the mitigation, and a local attacker able to measure
it could already read the vault or the process. The signer's output matches
OpenSSL byte for byte in the tests, but it has had no independent security
review yet.

## Ownership and failure behavior

Listening starts at the live tail: an event older than the listener's start is
acknowledged and dropped, never offered. Each pull asks for one message.
Everything that is not admitted (malformed, oversized, an add-on envelope, a
foreign route, stale, a duplicate, or anything but a plain text message) is
acknowledged and dropped, never fatal, so no single message can wedge intake:
a pull response may be up to 16 MiB, above Pub/Sub's own 10 MB message limit.
An admitted message is offered to Core and then acknowledged. Pub/Sub delivers
at least once and may redeliver after an acknowledgement, so each listener drops
a message name it has already seen; Core also deduplicates durably. Freshness
uses both the event's time and Pub/Sub's own publish time: both at or after the
listener's start, no more than 30 seconds ahead or 100 seconds old (inside
Core's 120-second window, which Core rechecks a moment later), and within 10
seconds of each other. If Core's recheck still finds a message stale, it is
acknowledged and dropped. If Core refuses a message for any other reason
(revoked or full), intake stops without acknowledging it; Pub/Sub returns it
after the 10-second acknowledgement deadline, and a later listener drops it as
older than its start. Nothing is replayed. Removing the app from your direct
message ends intake.

A client read timeout on an idle long pull (30 seconds) is a normal idle round,
not a failure: any message that pull may have leased returns after the
10-second acknowledgement deadline, which inspection and listening require, so
nothing is lost or replayed. Only the pull itself idles: a timed-out token grant
before a pull is a failed pull. Pulls that Google answers empty at once are
spaced at least a second apart.

**Retry policy.** A failed pull or acknowledgement (a network error, an HTTP
error or a malformed response), a refusal, a revoked key or a removal ends
intake and pauses the route; resume it locally after checking the cause. The
loop can repeat a failed pull or acknowledgement briefly (at most three times,
after 1, 2 and 4 seconds) as the Telegram plugin repeats a failed read, and a
test proves that setting works. It ships switched off (`RETRY_DELAYS = ()`)
until the owner approves an in-place, transport-neutral rewording of ADR-170's
2026-09-28 polling clarification, which today covers only services that confirm
by a later read at the same position.

Inspection is metadata only: `subscriptions.get` and `testIamPermissions` on
Pub/Sub, and the app's direct messages and their human members on Chat. It
never pulls, acknowledges or returns anything to the backlog, so it can run
while a conversation listens. Labels are held for five minutes so that Core's
three inspections of one pairing list identical conversations.

Each reply is paced at least 1.1 seconds after the previous send to that direct
message (Chat allows one write per second per space); this is a delay before
the one attempt, never a retry. The pause comes before the key is resolved,
which is Core's authority recheck, so a Stop or Disable during it fences the
send; a new token grant is followed by the same recheck. Then the plugin posts
once, with no message id or request id for a retry.
Only a 2xx answer naming a message in that direct message is `accepted`, which
means stored by Google, not read. A definite refusal (a 4xx other than 408 or
499) dispatches nothing; a timeout, a lost response, any other status or an
unexpected answer is `outcome_unknown` and never resent. Core records every
result other than `accepted` as `outcome_unknown`.

Messages you exchange with the app pass through Google's cloud and are not
end-to-end encrypted.

## Live-test checklist

None of these has been verified. Use a disposable dedicated project and your
own Workspace account; report the results before relying on the plugin.

- [ ] The standard-library assertion mints `chat.bot` and `pubsub` tokens, and
      Chat and Pub/Sub accept them.
- [ ] A newly created classic app (add-on box cleared) publishes events through
      `chat-api-push@system.gserviceaccount.com`, and the saved configuration
      stays classic.
- [ ] How long Google holds an idle REST pull, compared with the 30-second read
      timeout; idle rounds cause no pause.
- [ ] `spaces.list` shows your direct message after its first message, and
      `spaces.members.list` returns your display name under app authentication.
- [ ] Real events carry the fields admission checks (`user.type`,
      `message.sender`, `space.spaceType` or `type`) and a publish time within 10
      seconds of the event time.
- [ ] Typed `/approve CODE`, `/deny CODE`, `/status`, `/cancel` and `/new` reach
      a classic app with no slash commands as plain messages.
- [ ] Replies render literally on web, Android and iOS: no bold, italics,
      strike-through, code, lists, quotes, mentions, links or preview chips, and
      `MARKUP_SYNTAX_CHAT` is accepted. Include quotes and `-` lists after a
      carriage return, U+2028 and U+2029, and domains written with an
      ideographic or fullwidth full stop or ending in a combining mark.
- [ ] `subscriptions.get` reports `ackDeadlineSeconds` 10 for the subscription
      created by the setup commands.
- [ ] With a second person's direct message present, Core's pairing page shows
      its generic "could not be read" message; its wording about read access
      and the channel helper is misleading here (a Core follow-up).
- [ ] Whether a service account other than `branespace-google-chat` in the
      project can post as the app.
- [ ] Long answers sent in chunks are not refused by Chat's rate limit.
- [ ] Removing or blocking the app produces `REMOVED_FROM_SPACE`, which pauses
      the route.
- [ ] A Chat app in another project cannot deliver events into this topic.
- [ ] The module page's key field accepts the pasted JSON key (about 2.3 KB).
- [ ] On Linux, an `env:` reference to the key resolves in the backend and
      passes key validation.
- [ ] The organization-policy guidance matches what an administrator sees.
- [ ] Windows: never run.

## Development evidence

Use Python 3.14 with the matching Core available:

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check googlechat_channel tests
```

Run the same command on Linux to cover the Linux branches for real. The tests
cover routing and admission, freshness, labels, literal outgoing text, the
Google client, key validation and the grant, the RS256 signer (checked against
the system's `openssl` when one is installed), the Pub/Sub loop with its
acknowledgement order and bounded repeats, send pacing and outcomes, setup
guidance per platform, the manifest, and the shared process runner and page
opener. `native_process.py` and `native_open.py` are copies of a shared portable
reference used by the other channel plugins. No test contacts Google, uses a
real key or opens a real page, and the test package refuses every network
connection. These are R&D checks, not release qualification.
