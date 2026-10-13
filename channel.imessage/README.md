# Branespace iMessage channel

`ai.branespace.channel.imessage` 0.1.4 is a standalone R&D plugin for communicating
with a Branespace Agent from a paired iMessage chat, including one-use phone
approvals. It is based on the supplied iMessage experiment and Accepted ADR-170.

Core provides local setup and pairing, managed listening, original Agent session/Run
admission, action approval and canonical reply delivery. The complete installed
plugin rehearsal passes against a disposable `imsg` simulator. **Real Mac/iPhone
interoperability is still unverified; no helper build is qualified yet.**

## Setup

Use the matching development Core and follow its
`docs/design/channels/imessage-integration.md` guide. Open **System → Modules →
iMessage** in the matching Web Shell. The trusted host guides local setup:

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin through `branespace plugins`, using
   this folder's parent as an explicit `--plugin-source-root` alongside Core and
   the Profile's other catalogs.
3. Check this Mac. The plugin detects `imsg` and computes its resolved path and
   SHA-256 identity. If missing and Homebrew is installed at its standard macOS
   location, it offers a separately reviewed installation of `steipete/tap/imsg`.
   It never upgrades a detected helper or installs Homebrew. Identifying a helper
   does not establish live protocol compatibility.
4. Use the fixed controls to open Messages, Full Disk Access and Automation
   settings, or request Messages automation. Approve macOS access for the actual
   launcher. Fully quit and reopen that launcher after changing Full Disk Access.
   Setup inspection never reads chat metadata or sends a message.
5. Separately authorize transport inspection, choose one exact eligible direct
   conversation and direction, and select a saved Agent Profile. Review submission,
   outgoing replies and approval-detail disclosure separately. The new route starts
   inactive. Conversation inspection verifies actual helper access and rejects
   incompatible direct-chat metadata; it imports no message history.
6. Review the Profile's existing authority requirements locally, then enable
   listening. Individual tool/computer operations still require phone approval.

The CLI remains available through `channels --help` and the Core guide. Keep the
Mac signed into Messages, awake and online, with the Core backend running. Native
reads and sending need macOS Full Disk Access/Automation for the actual launcher.
Use normal macOS permission controls; no private bridge, SIP change, public
listener, tunnel, Apple credential capture or background login service is included.
Closing the module window does not stop the backend-owned listener. A macOS login
service and automatic prevention of system sleep are not included.

Native setup uses closed capability contracts: low-risk `channel.setup.inspect`
and critical-risk `channel.setup.action`. Each effect needs an exact local review.
The operation/action list is fixed; it accepts no arbitrary command, URL, script,
package or arguments. Processes have output limits and deadlines, raw output is
discarded, and uncertain installation/permission results are never automatically
retried. Homebrew automatic updates, formula upgrades, cleanup, dependent repair,
analytics and sudo are disabled for the helper installation invocation. Homebrew
and its formula remain trusted same-user software; this is not a sandbox.

The automation preflight reports permission for its current launch context. A
successful preflight is not proof that `imsg` can send: verify the actual phone
round trip separately. No helper build has yet passed that live qualification.

Version 0.1.2 corrects the Messages launch and permission target to
`com.apple.MobileSMS` for the supported macOS 14+ systems. Version 0.1.1 used
the obsolete `com.apple.iChat` target, which could report a launch failure as
"Open Messages manually and check sign-in." This error did not check sign-in.
Replace and activate the installed plugin through **System → Plugins → iMessage**
before retrying **Allow Messages automation**; editing source alone does not
replace the installed runtime.

Version 0.1.3 excludes individual chats with incomplete routing metadata from
the choices instead of discarding the entire catalog. Only direct iMessage chats
with exact account and participant evidence remain selectable. Missing identities
are never inferred; active-route revalidation stays strict. Native read/protocol
failures still fail the lookup instead of appearing as an empty account. Replace
the installed plugin and use the matching Core/Web Shell to get specific lookup
failure and empty-list guidance.

Version 0.1.4 accepts the native `any;-;` direct-chat GUID as well as
`iMessage;-;`, matching `imsg` 0.15.9. A chat still requires explicit iMessage
service, a direct marker, one matching participant, and complete account evidence.
The original GUID and native account login (including `E:`/`P:` prefixes) remain
unchanged for pairing and revalidation. No target rewriting or SMS fallback is
introduced. A redacted diagnostic confirmed the older GUID restriction excluded
the user's self-chat; the corrected Mac/iPhone round trip remains unverified.

## Phone interaction

Send ordinary text in the selected incoming DM. Self mode listens for outgoing
messages from devices on the shared Apple Account: select your own direct chat
and prefix every request with `!brane `. In that mode controls also require the
prefix. Replies begin with `[Branespace]` and cannot loop back as requests.

- `/status` reports the current task state.
- `/cancel` requests cancellation; an already dispatched action may still finish.
- `/new` starts a fresh conversation once the current turn is terminal.
- `/approve CODE` or `/deny CODE` decides only the complete displayed action.

The random eight-character code is single-use, expires within five minutes and
has a five-attempt limit. The phone cannot grant new permissions, remember future
approvals, select other Profiles or administer the node. Self mode trusts the
shared Apple Account, not an attested individual iPhone.

One turn runs at a time. Offline messages and busy messages are not queued for
later execution. Attachments, groups, reactions, thread replies and identified
forwards are refused. The first host supports function-tool conversation Profiles
with per-operation approval; run-wide delegation and response construction are
not admitted.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs. Import and registration do
not read Messages, launch a helper, grant permissions or send messages. The three
transport providers have registered high risk and require dedicated Core custody.
Core owns pairing, canonical events/branes, conversation history, Profile grants,
approval consumption and disclosure. The plugin never receives a Core bearer or
private service API.

Helper I/O is strict bounded JSON-RPC over stdio. Account, chat, participant and
direction evidence must match exactly; missing evidence fails closed. Attachment
metadata is requested only to reject attached messages. The native helper remains
trusted same-user code with its macOS permissions, not an OS-sandboxed component.

Subscriptions begin at the live tail. Loss, overflow, helper changes or account
drift stop intake. Sending uses the exact chat GUID, AppleScript, iMessage only,
and SMS fallback disabled. Acknowledgement means accepted, not delivered or read.
Uncertain sends/actions are never automatically retried. Inspect the local
conversation before retrying an uncertain task. Restart invalidates pending codes.

## Development evidence

Use Python 3.14 and the standard library with the matching Core available:

```sh
python3.14 -B -m unittest discover -s tests -v
ruff check imessage_channel tests
```

The plugin has 57 focused transport/provider/setup tests. Native setup tests use
injected fake process/OS adapters and, on supported macOS, compare the target
with the system Messages app metadata; transport tests use disposable subprocesses.
Core additionally tests route/grant fences, message deduplication, phone approval
consumption through original tool/computer owners, migration compatibility and a
complete installed-plugin conversation through simulated native I/O. See Core's
`docs/design/channels/imessage-rd-verification.md` for exact commands and limits.
These checks access no real Messages account and are not release qualification.
