# Branespace Lark channel

`ai.branespace.channel.lark` 0.1.0 lets you talk with a Branespace Agent in
one-to-one chats with the bot of a custom app in your Lark or Feishu tenant,
including one-use approvals. Lark (`open.larksuite.com`) and Feishu
(`open.feishu.cn`) are the same product on two separate platforms: Feishu in
mainland China, Lark elsewhere. It is built under Accepted ADR-170 on the design
of the Mattermost channel plugin. This plugin works with Lark and Feishu. It is
not made or endorsed by Lark, Feishu or ByteDance.

Core provides local setup and pairing, managed listening, Agent session and Run
admission, action approval, canonical reply delivery and storage of the app's
secret. The plugin provides only the Lark transport and fixed setup guidance.
**It has not yet been run against a live Lark or Feishu account or app.** Its
tests use synthetic responses shaped like Lark's documented ones and frames
built by hand from the official SDKs' frame schema, and never contact Lark or
Feishu.

## Install

Signed releases are in the
[Branespace Registry](https://registry.branespace.ai/plugins): install, enable
and activate one in the Web Shell under **System > Settings > Plugins Manager**.

For local development, follow Core's
`docs/development/plugin-workspace-and-local-registry.md`. In a clean home,
finish first-run onboarding first: that guide says not to run manual `plugins`
commands before it. Then, with the variables the guide sets, install, enable
and activate this plugin with `branespace plugins`, passing Core's `plugins`
folder and the root of this plugins repository as explicit source roots:

```sh
branespace plugins install ai.branespace.channel.lark --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.channel.lark --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.channel.lark --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Keep both roots on every `branespace` command that loads plugins, including
`branespace serve`. Core's `plugins` folder supplies the
`ai.branespace.core.conversations` steward that owns the channel contracts.

## What leaves this computer

Everything goes to one platform, the one named in the connection: Lark's Open
Platform at `https://open.larksuite.com` and a long-connection host under
`larksuite.com`, or Feishu's at `https://open.feishu.cn` and a host under
`feishu.cn`. Each HTTPS request names this plugin's release in its `User-Agent`
header (`Branespace-Lark-Channel/0.1`).

- The App ID and App Secret, in the JSON body of two requests only: a tenant
  access token request (`POST /open-apis/auth/v3/tenant_access_token/internal`)
  and a long-connection endpoint request (`POST /callback/ws/endpoint`). The
  token Lark returns, valid for up to two hours, goes only in the
  `Authorization` header of the other calls and is never stored; a new one is
  requested each time.
- To pair: a token request, a read of the app's bot (`GET /open-apis/bot/v3/info`)
  and a read of the app itself
  (`GET /open-apis/application/v6/applications/me?lang=en_us`), whose answer
  names the app's creator.
- While listening: the same three, one endpoint request, and one WebSocket to
  the `wss` address Lark answers with, whose query holds Lark's one-time
  connection credentials. Over it go a ping frame at once and then every ping
  interval Lark names (kept within 10 to 120 seconds; Lark's SDKs default to
  120) and an acknowledgement of each event, naming how many milliseconds
  handling took. Lark delivers every event the app subscribes to, including
  messages from other people; the plugin hands Core only new one-to-one text
  messages from the paired person and acknowledges and drops the rest. If
  listening stops while it is starting, or has not started within 30 seconds,
  the plugin notices within a quarter of a second and starts no new request
  after that: one already under way finishes and its answer is dropped, and a
  connection that opens after that is closed at once.
- Each reply, status notice and approval review, including the details of an
  action awaiting approval and its approval code, as one message from the bot
  to you (`POST /open-apis/im/v1/messages?receive_id_type=open_id`), after one
  more token request and bot read.

Lark or Feishu stores your messages and the bot's, so the Agent's output and
approval codes are stored there too. Feishu keeps personal information collected
or generated in its operations in China inside mainland China (its privacy
policy, section 4.1.1). Lark keeps an organization's data in its data residency
location, which administrators see under Admin Console > Settings >
Organization Info > Data residency (one per organization, unless it buys Lark's
Multi-Geo service), on servers in regions that include Singapore, Japan and the
United States (Lark's Help Center and privacy policy). The sources are listed
under "Lark facts this plugin relies on".

Your tenant's administrators may be able to read or export these messages,
depending on its plan and settings (unverified: the pages read do not say), and
your tenant's data loss prevention may refuse a reply that holds, for example,
a phone number or a personal email address (error 230028; that reply is not
delivered). Lark's apps show new messages as notifications on your phone and
computer; on a phone they reach the app through the phone's push service
(Apple's, or on Android Google's or the phone maker's), and a notification can
show the message, approval codes included. Lark does not document its push
route, so that route is unverified; turn off message previews in the app's
notification settings if you do not want them.

Anyone holding the App Secret can act as the app: receive the events it
subscribes to, including your messages, and send messages as the bot. Whoever
can open the app's Credentials & Basic Info page in the developer console can
copy the secret (its creator, and its collaborators, unverified), and your
tenant's administrators approve each version and its scopes. Branespace
trusts Lark's word for who sent each message.

Lark delivers messages from other people over the same connection; they cost
the app no API calls, and the plugin drops them. Lark limits sending to 5
messages a second to one person and 50 a second or 1,000 a minute per app. A
reply refused with error 230020 ("This operation triggers the frequency limit")
fails; the per-app limit answers HTTP 429 with code 99991400 instead, which
leaves the reply `outcome_unknown`. Neither is resent. Anyone who can message
the bot can still keep the connection busy with messages the plugin must read
and drop, and Lark documents no limit on event delivery, so how a flood behaves
is unverified. It fails closed: a message of yours delayed past 100 seconds is
dropped rather than acted on late, and listening ends when more than 4 split
events wait for their parts at once, or when one split event names more than 16
parts or holds more than 1 MiB. Set the app's availability to yourself alone so
that no one else in your tenant can message it.

Setup sends nothing; its two buttons open Lark's or Feishu's developer console
in your browser.

## Setup

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin as described above.
3. In the developer console (https://open.larksuite.com/app for Lark,
   https://open.feishu.cn/app for Feishu; the module page's two buttons open
   them), create a **custom app** for Branespace alone. Your tenant may let only
   some people create apps. You are its creator, and only the creator can pair
   with it.
4. Add the **Bot** feature. Under **Permissions & Scopes** add only
   `im:message.p2p_msg:readonly` (read the one-to-one messages people send the
   bot), `im:message:send_as_bot` (send messages as the app) and
   `application:application:self_manage`, listed as "Manage app's own
   resources": every API documented to accept it only reads, and it is the
   smallest scope that names the app's creator. Set the app's availability to
   yourself, then create and publish a version; your tenant's administrators may
   need to approve it.
5. From **Credentials & Basic Info**, copy the App ID and App Secret.
6. In **System > Settings > Connections**, add a **Lark or Feishu App**
   connection with the platform (`lark` or `feishu`), the App ID and the App
   Secret. Keep **Use as the default connection for this service** ticked.
   After a checkout install, start `branespace serve` with the same source roots
   first. Branespace stores the secret as a connection secret; the plugin's
   setup never sees it.
7. Choose **Another account**, then **Choose a conversation**. It lists only the
   app's creator, as "Creator of App name (open_id) - Lark" (or Feishu): reading
   your name would need a contacts scope. Select yourself and a saved Agent
   Profile, then **Review pairing**, which reviews submission, replies and
   approval-detail disclosure separately. The new route starts inactive. You
   need not message the bot first.
8. Review the Profile's existing authority requirements locally, then
   **Review and enable** listening. This opens the long connection.
9. While Branespace listens, open **Events & Callbacks** in the console, choose
   to receive events through a persistent connection and save (the console
   saves this only while a long connection is open), add the event
   `im.message.receive_v1`, then create and publish a new version. Then use
   **Send test message** to check the round trip in Lark.

For a checkout, the block below also creates the connection from bash or zsh
(macOS and Linux); on Windows, add it in the Web Shell as in step 6. With
`--secret-values-json-stdin`, the command reads `{"app_secret": "..."}` from
standard input, so the secret never appears in a command line. The plugin
accepts an App Secret of 16 to 128 letters, digits, `-` and `_`, which needs no
JSON escaping; one with other characters is refused. Replace `APP_ID` with the
App ID and `lark` with `feishu` if that is your platform. Use bash or zsh only:
in ksh93, `read -s` saves what it reads to the shell's history, and the secret
shows as you paste it. Paste the whole block and press Return. When it asks for
the App Secret, paste the secret and press Return; nothing is shown. Never
paste the secret before the block asks for it. At the prompt, Control-Z does
nothing and Control-C cancels.

```sh
(
set +x +a; unset LARK_APP_SECRET
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
LARK_APP_SECRET=
while [ -z "$LARK_APP_SECRET" ]; do
  printf 'App Secret (hidden), then Return: '
  read -rs LARK_APP_SECRET || { LARK_APP_SECRET=; break; }
  printf '\n'
  case $LARK_APP_SECRET in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-]*) LARK_APP_SECRET= ;; esac
  [ ${#LARK_APP_SECRET} -ge 16 ] && [ ${#LARK_APP_SECRET} -le 128 ] || LARK_APP_SECRET=
done
trap - TSTP
[ -n "$LARK_APP_SECRET" ] && printf '{"app_secret":"%s"}' "$LARK_APP_SECRET" | branespace connections onboard \
  --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS" \
  --connection-type-id ai.branespace.channel.lark.connection.app \
  --display-name "Lark" --set-default --secret-values-json-stdin \
  --settings-json '{"app_id":"APP_ID","platform":"lark"}'
[ -n "$LARK_APP_SECRET" ] || printf '\nNo connection was made.\n'
)
```

Shells take a pasted block differently: macOS's bash 3.2 runs a block that ends
in a line break as soon as it is pasted, while zsh, the macOS default, waits
for Return. The parentheses make the shell read the whole block before it runs
any of it, and the loop asks again after an empty line, so the Return you press
after pasting does no harm either way. Once the prompt appears, `read -rs`
keeps the secret off the screen and out of the shell history; a secret pasted
before it would be shown, could run as a command and would be kept in the
history. `printf` is built into bash and zsh, so the secret is in no program's
command line. The parentheses also run the block in a subshell, so the secret
is gone from the shell when the block ends, even if you press Control-C while
the connection is being created. Pressing Control-D at the prompt ends the
block without creating the connection, also after a secret pasted without
Return (twice in bash).

Inside the parentheses, the first two lines act in the block only.
`set +x +a; unset LARK_APP_SECRET` keeps a shell that traces its commands from
showing the secret and one that exports every variable from handing it to
`branespace`, and drops any variable of the same name, such as one exported for
the `env:` reference below. `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`
turns off job control in the block, so that zsh accepts the trap even with its
`POSIX_JOBS` option set (zsh would otherwise refuse the trap and end the block
before the prompt appears); makes Control-Z do nothing while the block waits
(stopped there and resumed with `fg`, the block would keep waiting while the
terminal showed the secret as you paste it); and drops a DEBUG trap that the
block inherited, as bash's `set -T` or `extdebug` passes one on. In bash 5.1
and 5.2, such a trap gives the terminal back to your shell once a block has
started two programs: the prompt still appears, but a secret pasted then goes
to your shell. This block starts no program before it asks, so here dropping
the trap is a safeguard. Last, `ulimit -c 0` turns off core dumps in the block
and the programs it starts: where your shell allows them
(`ulimit -c unlimited`), Control-\ while the connection is created would
otherwise leave a core dump holding the secret, such as a `core` file in the
current folder on Linux.

Inside the loop, the block checks that what it reads looks like an App Secret
the plugin accepts, 16 to 128 ASCII letters, digits, `-` or `_`, and asks again
if it does not. So `fg`, typed because Control-Z seemed to do nothing, is not
taken as the secret, and neither is the block pasted a second time: each of its
lines is read as a wrong secret, and none runs in your shell. The accepted
characters are listed one by one because macOS's bash 3.2 lets accented letters
through a range such as `A-Z` in a UTF-8 locale. Whenever the loop ends without
a secret, as after Control-D or when bash's `TMOUT` ends the wait, the block
prints "No connection was made." and ends: paste the block again before the
secret, which would otherwise go to your shell, shown and kept in its history.
If bash's `TMOUT` ended the wait after you had pasted the secret but before you
pressed Return, the secret is now on your shell's command line, shown: press
Control-C, not Return, to drop it (Control-U would keep it in the shell's kill
ring, from which Control-Y brings it back), then paste the block again.
`trap - TSTP` after the loop gives Control-Z back while the connection is
created, so that it suspends the block and `fg` resumes it; with the trap still
set, bash would ignore it there and zsh would hang until Control-C.

In zsh 5.9, now and then your shell's prompt does not come back after `fg`,
because of a race in zsh between the block's shell and `branespace`, which both
stopped. `branespace` still finishes, and its output says whether it created
the connection; Control-C then ends the block, whose shell is left busy, and
brings your shell's prompt back. After `bg` instead of `fg`, your prompt comes
back, but `jobs` may still show the block running once `branespace` has
finished: `kill %1`, with the number `jobs` shows, ends it. Before you paste
the block again, check with
`branespace connections list --home "$BRANESPACE_DEV_HOME"` that you would not
create a second connection.

Keep the computer running Branespace awake and online, with the Core backend
running. Closing the module window does not stop the backend-owned listener.
There is no public listener, webhook, tunnel, login item or background service:
the plugin only connects outbound, over HTTPS and one WebSocket.

## In Lark

Write ordinary requests as new messages in your one-to-one chat with the bot:
`Plan my afternoon` starts a turn. Type these controls as they are:

- `/status` reports the current task state.
- `/cancel` requests cancellation; an already dispatched action may finish.
- `/new` starts a fresh conversation once the current turn is terminal.
- `/approve CODE` approves the displayed action once; `/deny CODE` refuses it.
  An approval message ends with both, its code filled in.

Whether a Lark app offers its own menu when a message starts with `/` is
unverified; send the text as typed. The random eight-character code is
single-use, expires within five minutes and allows five attempts. From Lark you
cannot grant new permissions, select another Profile or administer Branespace.
Read the whole approval message before approving.

Pairing authorizes one exact platform, app, bot and person: the app's creator.
Messages from anyone else are ignored without any reply. Group chats, replies
and messages in threads, messages that mention anyone, rich text, images,
files, stickers, cards and merged forwards are never requests, so write
requests as plain text. A text message you forward to the bot may arrive as
text from you, and then counts as your own (unverified).

Replies are sent as one code block without a language, which Lark documents as
plain text, so Markdown, links, mentions and emoji in the Agent's output should
show as typed instead of being formatted or linked, and a reply should not be
able to hide where a link points; how Lark's apps show a code block is
unverified. A reply holding a control character other than tab and line feed is
refused and not delivered, because how Lark's apps show them is not documented.
Core splits long answers into parts of at most 3,500 characters; an approval
review is one message that must show the action's complete details. Lark refuses
a rich-text request larger than 30 KB; the plugin refuses one over 30,000 bytes
instead of letting it be shortened. That is about 29,800 plain ASCII characters
or 9,900 Chinese characters, fewer with many line breaks or quotation marks, so
a longer review cannot be delivered, and its action is not approved.

Core accepts only messages less than two minutes old, judged by Lark's
timestamps, so Lark's clock and this computer's must agree to within a few
seconds. The plugin drops a message sent before listening started or more than
100 seconds old.

## Platforms

The plugin is written for macOS, Linux and Windows. It installs nothing and
keeps no files of its own: the transport is standard-library Python, with its
own WebSocket client and protobuf frame codec. Setup is ready on every
computer. Only the console buttons depend on the computer running Branespace:
`/usr/bin/open` on macOS; `xdg-open` on Linux, only inside a desktop session
(`DISPLAY` or `WAYLAND_DISPLAY` set); the shell's default handler on Windows,
without a child process. Where none is available, the page shows the console's
address instead and setup continues.

The unit tests pass on macOS and in an offline Linux container (bash 5.2, no
zsh). The plugin itself has not run on Linux or on Windows; the Windows
branches are covered only by tests that simulate it.

Core itself, outside this plugin, stores typed secrets in the macOS Keychain, in
an encrypted vault for your account on Windows or, on Linux, in an unlocked
desktop Secret Service. Where it cannot, such as on a Linux server without one,
Core accepts a read-only `env:` reference instead. Set `LARK_APP_SECRET` both
where you run the command and in the Core backend's environment, then run this
in place of the block above, with the same replacements:

```sh
branespace connections onboard --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS" \
  --connection-type-id ai.branespace.channel.lark.connection.app \
  --display-name "Lark" --set-default \
  --settings-json '{"app_id":"APP_ID","platform":"lark"}' \
  --secret-refs-json '{"app_secret":"env:LARK_APP_SECRET"}'
```

Other processes running as the same user can read environment variables. This
path has not been exercised with this plugin.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs and the Python standard
library: a strict HTTPS client for a closed list of five Open Platform calls,
and a WebSocket client for the one long connection. Both use TLS 1.2 or later
with a verified certificate and no proxy; the HTTPS client follows no
redirects. The certificate is checked against the trust store of the Python
that runs Core. The long-connection address must be `wss` on port 443 at a host
under the platform's own domain, without userinfo, fragment, percent-encoded or
dot path segments, and must name one `service_id`; anything else is refused
before a socket opens. No URL, secret, token or server error text appears in
any result, log or error. Import and registration make no network calls.

Under ADR-170's 2026-09-28 amendment, the inspection, receive and send calls
resolve the default connection of this plugin's own **Lark or Feishu App**
connection type through Core's connection lifecycle. Setup calls receive no
credentials, and route settings contain only non-secret identities: the
platform, the App ID, the bot's `open_id` and the transport. Changing the
connection's platform or App ID pauses the route instead of following it.

Pairing, listening and sending each first read the app's bot, which must be
enabled in the tenant. Pairing and listening also read the app, which must be a
custom app whose creator is the paired person; listening and sending require
the paired bot. A change of creator takes effect when listening next starts,
and then pauses the route.

One connection per app listens on this computer. Lark delivers each event to
one connection of the app chosen at random, up to 50 connections, so another
program listening with the same app would receive some of your messages
instead: use the app for Branespace alone. Listening starts at the live tail:
the plugin never asks for earlier events, and it drops any message sent before
listening started or more than 100 seconds old. It acknowledges every event it
reads, once Core has queued any message it admits, so Lark does not push it
again; Lark pushes an event that is not acknowledged within 3 seconds again
(after 15 seconds, 5 minutes, 1 hour and 6 hours, as documented for webhook
delivery), and Core's deduplication by message id or the age rule drops such a
copy. Core's queue is in memory (up to 128 messages, emptied when listening
stops), so a message acknowledged but still queued when Core pauses, stops or
crashes is lost, and Lark does not push it again. Events split into parts are
joined for at most 5 seconds; more than 4 waiting at once, more than 16 parts or
more than 1 MiB in one event ends listening.

The plugin never reconnects. A closed or lost connection, a frame that breaks
the protocol, a refused endpoint request, or silence for longer than two ping
intervals and five seconds (at most 245 seconds, plus a quarter-second read,
or up to 10 seconds more while a frame that cannot be written times out) stops
intake and pauses the route. Lark may also close a connection on its own,
for example for maintenance; how often is unverified. Re-enable the route
locally after checking the cause.

Each reply is one `POST /open-apis/im/v1/messages`. An answer naming the new
message's id means stored, not read. An HTTP 400 answer with one of the codes
Lark documents for that call (230001, 230002, 230006, 230013, 230015, 230017,
230018, 230019, 230020, 230022, 230025, 230027, 230028, 230029, 230034, 230035,
230036, 230038, 230053, 230054, 230055, 230075 and 230099) dispatched nothing.
Anything else, including 230049 ("The message is being sent"), another code or
status, a timeout, a lost or cut-short response or a malformed answer, remains
`outcome_unknown` and is never resent; check the chat before asking again.

## Lark facts this plugin relies on

Read on 2026-12-06 from Lark's documentation (each also at the `.md` address):

- Long connection: custom apps only, handling within 3 seconds or the event is
  pushed again, at most 50 connections per app, delivery to one random
  connection, and the console saving the mode only while a connection is open:
  https://open.larksuite.com/document/ukTMukTMukTM/uYDNxYjL2QTM24iN0EjN/event-subscription-configure-/use-websocket
  and, for Feishu,
  https://open.feishu.cn/document/server-docs/event-subscription-guide/event-subscription-configure-/request-url-configuration-case
- Event structure, the 15-second to 6-hour retry schedule, uniqueness by
  `event_id`, ordered events, and publishing a version after adding scopes:
  https://open.larksuite.com/document/server-docs/event-subscription/overview-of-event-subscription
- `im.message.receive_v1`, its fields, millisecond `create_time` and the scopes
  that allow it:
  https://open.larksuite.com/document/server-docs/im-v1/message/events/receive
- Sending, `receive_id_type`, the 30 KB rich-text limit, the per-person and per-app
  limits and the error codes:
  https://open.larksuite.com/document/server-docs/im-v1/message/create
- Rich-text content, at least one language, and the `code_block` element without
  a language being plain text:
  https://open.larksuite.com/document/server-docs/im-v1/message-content-description/create_json
- The tenant access token for a custom app and its expiry:
  https://open.larksuite.com/document/server-docs/getting-started/api-access-token/auth-v3/tenant_access_token_internal
- The bot's `open_id` and `activate_status`, with no scope:
  https://open.larksuite.com/document/client-docs/bot-v3/obtain-bot-info
- The app's `creator_id`, `scene_type` and the two scopes that allow reading it,
  `me` for the app itself:
  https://open.larksuite.com/document/server-docs/application-v6/application/get-2
  (the other, `admin:app.info:readonly`, covers every app in the tenant and also
  lists other apps awaiting review,
  https://open.larksuite.com/document/server-docs/application-v6/application/underauditlist)
- The chat list leaving out one-to-one chats:
  https://open.larksuite.com/document/server-docs/group/chat/list

Read on 2026-12-09:

- Where each platform stores data: Feishu's privacy policy (updated
  2026-11-18), section 4.1.1, https://www.feishu.cn/privacy; Lark's Help Center,
  https://www.larksuite.com/hc/en-US/articles/656279203958-admin-decide-member-data-location
  and
  https://www.larksuite.com/hc/en-US/articles/360048488362-admin-trusted-party;
  Lark's privacy policy (updated 2026-11-13),
  https://www.larksuite.com/en_us/privacy-policy; and Lark's Trust Center,
  https://www.larksuite.com/en_us/trust
- The per-app limit's answer, HTTP 429 with code 99991400 (also at the `.md`
  address): https://open.larksuite.com/document/ukTMukTMukTM/uUzN04SN3QjL1cDN
- `application:application:self_manage`, labelled "Manage app's own
  resources", is accepted by 5 of the 775 server API pages that Lark's
  documentation indexes list, all reads: get-2 above, the app
  version get and list
  (https://open.larksuite.com/document/server-docs/application-v6/application/get
  and
  https://open.larksuite.com/document/server-docs/application-v6/application/list),
  https://open.larksuite.com/document/server-docs/application-v6/application/contacts_range_suggest
  and the visibility check, a `POST` that only queries,
  https://open.larksuite.com/document/server-docs/application-v6/admin/check_white_black_list

The documentation does not describe the long-connection protocol, so it was read
in the official SDKs' source, as documentation only (nothing was vendored or
run): `ws/` in https://github.com/larksuite/oapi-sdk-go at commit
096eb92a220ce1a42a4c558887f2024a4889abf0 (`pbbp2.pb.go` for the frame schema
and its field order, `const.go`, `model.go`, `client_transport.go` for the
endpoint request, `client_session.go` for pings, pongs and the silence limit,
`client_message.go` for split events and acknowledgements), and `lark_oapi/ws/`
in https://github.com/larksuite/oapi-sdk-python at commit
2bff3fbf434a9b6514fc882f7e4bc36ade355bcf (`client.py`, `pb/pbbp2_pb2.py`).
Public issues name `msg-frontier.feishu.cn` as Feishu's long-connection host:
https://github.com/larksuite/oapi-sdk-python/issues/169 and
https://github.com/larksuite/oapi-sdk-java/issues/176. Other projects' public
reports show Lark's long connection at `wss://msg-frontier-sg.larksuite.com/ws/v2`
(read 2026-12-09): https://github.com/NousResearch/hermes-agent/issues/161185
and https://github.com/xnetsc/nullclaw/pull/48.

Not verified anywhere: any behavior of a real tenant, app, account or Lark app;
Lark's long-connection hosts beyond those reports; that Lark answers every
ping; how Lark's apps show a code block and the characters in it; the retry
schedule for the long connection; the format of App Secrets; what
`application:application:self_manage` allows beyond its documented APIs (other
reads, no documented writes; the console's scope list is not readable without
JavaScript); the push route; whether a message forwarded to the bot carries a
marker; and the secret block in a real terminal app (it ran only on an emulated
terminal).

## Development evidence

Use Python 3.14 with the matching Core on `PYTHONPATH`, from this folder:

```sh
PYTHONPATH=/path/to/branespace:. python3.14 -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

The plugin has focused tests for identities, routes and admission, literal
replies and their size limit, the HTTPS client and its handling of short
answers, the protobuf frame codec against frames built by hand from the schema,
the WebSocket client on a real socket pair, the long connection's pings,
silence limit, split events and acknowledgements, provider contracts, setup
guidance with the opener chosen per system, the bounded process runner and page
opener, this README's commands run against a stand-in `branespace` (the secret
block pasted on an emulated terminal into bash without bracketed paste, bash
with a DEBUG trap under `set -T` or `extdebug`, bash with bracketed paste where
bash 4.4 or later runs, and zsh with and without bracketed paste and with
`POSIX_JOBS`, with and without its final line break, pressing Control-Z at the
prompt and then typing `fg`, pasting the block again at the prompt, ending
there with Control-D or Control-C or letting bash's `TMOUT` end the wait,
pressing Control-Z or Control-C while the connection is created, and pressing
Control-\ then with core dumps on where Linux writes them to the current
folder; that, with core dumps on, the programs it starts inherit none; the
block run with tracing and exporting on, fed wrong secrets, and ended without
Return, also under `set -eu`; and its size, kept within 1,024 bytes), and the
folder's own text hygiene. `native_process.py` and `native_open.py` are copies
of a shared portable reference used by the other channel plugins. No test
contacts Lark or Feishu. The tests ran on macOS (bash 3.2, zsh 5.9) and in an
offline Linux container (bash 5.2, no zsh).
