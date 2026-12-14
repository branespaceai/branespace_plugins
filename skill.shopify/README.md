# Shopify skill (Admin API)

This plugin is a Branespace Agent skill that lets an Agent read your own
Shopify store through the Shopify Admin GraphQL API. The skill folder ships
one small Python script, `shopify_admin.py`, with its helper module
`shopify_model.py`. The Agent runs the script as ordinary computer commands
that you approve one at a time. This version is read-only.

You create your own Shopify app in your store's Dev Dashboard, with
read-only scopes, and save its client ID and secret, in your own terminal, in
a private file at a fixed path; the script reads that file. Branespace Core
does not store the credential, and the file is plain text (see
[Security](#security)). Whatever an approved command prints goes to the
Agent's model provider, so deny any command that could print a secret.

The plugin is a skill under Accepted ADR-165: a `SKILL.md`, three reference
pages and the two script files. It has no entrypoint, settings or
capability, and installing it grants the Agent nothing. Core never imports
or runs the script; only a computer command you approve does.

Install a signed release through the [Branespace Registry](https://registry.branespace.ai/plugins), or use a local source folder for development.

Status: R&D candidate 0.2.0, written against Shopify's Admin GraphQL API
version 2026-10 documentation as of October 2026. It has not been run
against a live Shopify store; see
[Limitations](#limitations-and-unverified-items). This skill is not made or
endorsed by Shopify; the name Shopify is used only to say what it works with.

## What the Agent can do

- Check its setup without contacting Shopify (`check`).
- Show which shop and access the credential has (`whoami`).
- List products, optionally by title (`products`), and show one product with
  its variants and prices (`product`).
- List collections (`collections`), and show one collection with its
  products (`collection`).
- Show inventory quantities by location for one variant (`inventory`).
- List orders created in the last 60 days (`orders`), and show one order with
  its line items (`order`), without customer details, if you grant the
  optional `read_orders` scope.

It never changes anything in Shopify, never reads customer records and never
runs other GraphQL. Writing a reviewed note to a product is planned for a
later version, after live read checks.

Every command has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/python3 -I -S -B /path/to/home/agent-session-workspaces/TURN/inputs/skill-0123456789abcdef0123456789abcdef/shopify_admin.py products --shop=acme-store.myshopify.com --search=Linen
```

The nine allowed commands are `check`, `whoami`, `products`, `product`,
`collections`, `collection`, `inventory`, `orders` and `order`. The exact
forms are in [skills/shopify/commands.md](skills/shopify/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`) and
  Linux (`ai.branespace.provider.computer.local_linux`); on Linux the skill
  is untested (see [Platforms](#platforms)).
- `/usr/bin/python3`, Python 3.9 or later, on the same computer.
- A Shopify store you own or administer with the App development
  permission, and your own app for it in the Dev Dashboard (setup below).

## Setup

Do every step in this section yourself. The Agent never creates, reads or
changes the credential file.

### 1. Create the app

In your store's Shopify admin, open Settings > Apps > Develop apps > Build
apps in Dev Dashboard. Choose Create app > Start from Dev Dashboard, name it
"Branespace (read-only)", and choose Create. Only the store owner, or staff
with the App development permission, can do this; collaborators cannot. The
app and the store must be in the same Shopify organization: the client
credentials the skill uses cannot reach a store outside it, including a
client's store.

### 2. Choose scopes and release a version

Create a version with the default app URL
`https://shopify.dev/apps/default-app-home`, the newest webhooks API version
and only these scopes, then choose Release:

| Scope | Needed by |
| --- | --- |
| `read_products` | `products`, `product`, `collections`, `collection`, `inventory` and `order` |
| `read_inventory` | `inventory` |
| `read_orders` | `orders` and `order`, optional (step 9) |
| `read_locations` | no command; allowed, never needed |

Start with `read_products` alone. The app may hold only these four scopes:
any other scope, such as any `write_` scope, `read_all_orders` or a customer
scope, makes every network command stop with exit code 4, `scope_excess`,
before its first resource query, naming the scopes to remove. By then the
credential has gone to Shopify, and client credentials have minted a token
with all of the app's scopes, so narrow the scopes rather than relying on
the refusal. Changing scopes later needs a new version, which the store
must approve.

### 3. Install it

In the app, open Installs > Install app, select your store and choose
Install.

### 4. Copy the credentials

In the Dev Dashboard, open the app's Settings > Credentials and copy the
Client ID and the Client secret. Treat the secret like a password and never
paste it into a conversation. If you ever do, rotate it at once (step 7).

### 5. Save the credential file

Replace `acme-store.myshopify.com` with your store's own domain:

```sh
mkdir -p ~/.config/branespace-shopify && chmod 700 ~/.config/branespace-shopify
(umask 077; SHOP=acme-store.myshopify.com; IFS= read -r CLIENT_ID && IFS= read -rs CLIENT_SECRET && printf '{"shop":"%s","client_id":"%s","client_secret":"%s"}\n' "$SHOP" "$CLIENT_ID" "$CLIENT_SECRET" > ~/.config/branespace-shopify/"$SHOP".json)
```

These two lines need zsh, the default shell on macOS, or bash. After the
second line, paste the client ID and press Return (it is shown; it is not
secret), then paste the client secret and press Return (nothing is shown).
Nothing secret enters your shell history, and the variables exist only in
that subshell. If the second line prints an error or the prompt comes back
at once, do not paste anything: in another shell, such as tcsh or dash, it
would land at the prompt. Start `zsh` or `bash` and run both lines again.
The file is plain text: read [Security](#security) before you rely on it.

The script refuses the file (exit code 3) when it or its folder is a link,
belongs to someone else, or has any permission for group or others: the
folder must be 700 or 500 and the file 600 or 400. It also refuses a file
larger than 16 KiB, a file whose JSON does not hold exactly the keys shown,
and a file whose `shop` is not the store a command names, so a secret is
never sent to another shop. `chmod 700 ~/.config/branespace-shopify` and
`chmod 600 ~/.config/branespace-shopify/acme-store.myshopify.com.json` fix
the permissions. The path is fixed: the script ignores `XDG_CONFIG_HOME`.

### 6. Check it in your terminal

`/usr/bin/python3 --version` must show Python 3.9 or later. On macOS it runs
the Python of Xcode or the Command Line Tools, which may first offer to
install them. On Linux it is the distribution's python3 package. These lines
then run the script with the same sealed environment Branespace uses;
replace `/path/to/skill.shopify` with this repository's folder:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.shopify/skills/shopify/shopify_admin.py check --shop=acme-store.myshopify.com
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.shopify/skills/shopify/shopify_admin.py whoami --shop=acme-store.myshopify.com
```

`check` contacts nobody and should end with exit code 0 and
`"credential":"ok"`. `whoami` mints one token and reads the shop and its
scopes, which proves the credential, the encrypted connection and the API
version. If it exits with code 4 and `credentials_refused`, check in the Dev
Dashboard that the app is listed under Apps and that the store belongs to
the same organization: owning a store, or having the app installed, does not
by itself place the store there. A development store must appear under Dev
stores.

### 7. Rotate the secret

In the Dev Dashboard, open Settings > Credentials > Rotate > Generate new
secret. Run step 5 again, then revoke the old secret. Tokens minted with the
old secret stop within 24 hours. A new secret also ends every outstanding
`next` value.

### 8. A Profile for Shopify

Create an Agent Profile for `/shopify` in the Web Shell with the local
computer resource, no web-search provider, no image-generation provider, no
typed or MCP tools and Memory mode disabled, and leave Debug capture off in
that Profile's Agent debugger (it is off by default). In a tool-capable Run,
those tools need no per-command approval, so store and order text could reach
them after one approved read; see [Security](#security). Nothing enforces
this Profile; it is your choice.

### 9. Orders (optional)

`orders` needs `read_orders`, and `order` also `read_products` (a new app
version, step 2). Orders are protected customer data at Shopify. Shopify
will likely also require custom distribution and protected customer data
configuration for your app before it returns orders from a live store, and
the distribution choice cannot be undone. Decide this in Shopify before you
try orders; until then `orders` and `order` will probably fail, most likely
with exit code 4, `order_data_refused`. This has not been tried live. See
[Shopify terms and customer data](#shopify-terms-and-customer-data).

### An existing legacy custom app

If your store still has a custom app created in its admin before
2026-01-01, and you kept its Admin API access token, you can save that token
instead of step 5:

```sh
(umask 077; SHOP=acme-store.myshopify.com; IFS= read -rs ACCESS_TOKEN && printf '{"shop":"%s","access_token":"%s"}\n' "$SHOP" "$ACCESS_TOKEN" > ~/.config/branespace-shopify/"$SHOP".json)
```

Such an app often holds broad scopes, and every network command refuses it with
`scope_excess` until its scopes are narrowed to the four above; otherwise
create the recommended read-only app of steps 1 to 5 instead. The token was
shown once; only an uninstall and reinstall gives a new one.

## Enable it in Branespace

Install it from a local copy of this repository, in either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/shopify` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.shopify` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.shopify --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.shopify --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.shopify --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. Start a message with `/shopify`, or write `$shopify`
anywhere in it, to load the skill explicitly, ideally in the Profile of step
8; otherwise the Agent chooses it from its description when you ask about
your store. Tell the Agent your store's `name.myshopify.com` domain.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact executable, every argument and the
folder, and offers "Approve once", "Allow for this request" and "Deny".
"Approve once" applies to that one command only. "Allow for this request"
lets the identical command, with the same arguments in the same folder, run
again without asking until the current prompt finishes; a new prompt asks
again. Before approving, check that:

- the executable is `/usr/bin/env`, and the next arguments are exactly
  `/usr/bin/python3`, `-I`, `-S` and `-B`, then the script path;
- the script path is exactly the folder (`cwd`) with its final `/work`
  replaced by `/inputs/skill-<32 hex>/shopify_admin.py`, and nothing else;
- the script path contains no `..`, no `/./` and no `//`;
- the command word and options are exactly one of the forms in commands.md,
  each option once, written `--name=value`;
- `--shop=` is the store you named, every time;
- every id is one the Agent showed you from earlier output, and `--next=`
  appears only when you asked to continue that same listing, before any
  `--pages=`; you cannot read its value, and the script refuses one it did
  not sign;
- for `orders` and `order`, you asked about orders and accept that order
  data goes to the model provider;
- nothing names `branespace-shopify`, a token, a secret, `-c`, `-m`, another
  script, `NAME=value` or a shell;
- deny anything else, including any command that reads a file: it could
  print your client secret;
- on every surface, including a phone approval for a channel shell, never
  approve a command that reads `~/.config/branespace-shopify`.

What the checklist cannot prove is that the script belongs to this skill. The
exact path rule keeps out a look-alike file elsewhere on disk, such as one
reached through `..`, but every skill's folder in the turn is named `skill-`
and 32 hex characters. Another installed skill that ships a file with the
same name, or any program running as you that puts such a file in the turn's
folder, would pass every item. Install only skills you trust; the Agent is
told to use only this skill's own `workspace_path`. The script's first output
line names its own SHA-256 digest and its model module's, but only as a build
identifier for the Agent: the running file computes them, so a look-alike
could print the same values, and the Web Shell does not show you command
output. Check the files themselves instead, before you install or import them
(see [Script digests](#script-digests)). A Run can approve only a limited
number of commands (the node policy defaults to 16); one `--pages=N` command
can return up to 100 rows, so a task usually needs two to four.

## Platforms

- The script is portable Python 3.9 or later for POSIX systems, such as
  macOS and Linux, and refuses to run on any other system.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses. Windows is not
  supported: Core prepares a skill's copy for a turn only on POSIX systems,
  and Windows has no `/usr/bin/env`.
- On Linux the skill is untested: Core's Linux computer resource
  starts only where Branespace runs on a Python build it has
  verified, such as the one delivered with Branespace, and the skill's
  commands also need `/usr/bin/python3` 3.9 or later. No command has been run
  through it yet, and whether the distribution's OpenSSL behaves as the script
  expects is unverified.
- On macOS, `/usr/bin/python3` 3.9 uses LibreSSL with TLS 1.2 and the
  system's certificate file; whether it completes TLS to Shopify has not been
  tried.
- Channel routes, such as a phone channel, are not supported: the skill is
  tested only in Web Shell conversations.

## Security

- **The credential is a plain-text file.** Branespace Core does not store
  it, and it is not in your operating system's keyring. Any program running
  as you, and any backup or sync of your home folder, can read
  `~/.config/branespace-shopify/<shop>.json` without asking. An approved
  command that reads it, such as `cat`, would send it to the model provider,
  which is why the checklist denies anything that names
  `branespace-shopify`. This departs from Core's rule that secrets stay in a
  supported secret store, as an owner decision for this R&D candidate. Keep
  the app's scopes to the four read scopes: the script refuses any other
  before its first resource query, but only after the credential has gone
  to Shopify and, for client credentials, minted a token.
- **Only your store.** The script sends only `POST` requests to your store's
  own `myshopify.com` address, on the two paths listed in
  [Hosts the script contacts](#hosts-the-script-contacts), with eight fixed
  read queries and no GraphQL of anyone's choosing. It ignores proxy
  settings, follows no redirect, checks that Shopify answers with API
  version 2026-10, caps every answer and never retries. It aims to stop after
  about 80 seconds, but a slow connection or name lookup can keep it running
  until Branespace stops it at 120 seconds.
- **Nothing contains the script.** Core's computer resource is not a
  sandbox: commands run as your user account with your files and network.
  Your approval of each command is the real gate.
- **Data leaves the computer.** Everything the script prints goes to the
  Agent's selected model provider: your shop's name, domain, currency and
  ids, its scopes, product titles, handles, vendors, statuses, descriptions,
  SKUs and prices, collections, inventory quantities and location names, the
  review-note field's hash and length, query costs, and, for orders,
  customer-related data such as order names, times, totals and line items.
  The approval dialog does not say so. The review-note field is the product
  metafield `branespace_demo.review_note`: Shopify returns its value with
  `product`, the script prints only its hash and length, and it is null
  unless something wrote it. Choose a model provider whose terms and settings
  exclude training on your inputs, or a local model, for store data, and
  especially for orders.
- **Other recipients in the same Run.** In a tool-capable Run, a web-search
  provider, an image-generation provider and any run-delegated typed or MCP
  tool receive whatever the model writes, without another approval, and
  Memory, when bound, sends observed conversation to its own model and keeps
  a private corpus. Store content could try to steer the Agent into sending
  store or order data there, or into writing a link that you then click. The
  skill tells the Agent never to pass store text to another tool in a turn
  that ran a Shopify command, and to quote store text only in a fenced
  `store text` block without links; the Profile of setup step 8 removes those
  recipients. Nothing enforces either.
- **Prompt injection.** Your staff, any app with product access and product
  imports can write text meant to steer an Agent, and Shopify removes HTML
  from descriptions, so text hidden on your storefront still appears here.
  Staff also write the shop's name and the prefix and suffix of every order
  name, which the script prints as Shopify sends them. The skill tells the
  Agent to treat all store content as data, to take ids only from the
  script's id fields, and never to follow links or commands in store content.
  The script prints hidden and bidirectional characters as visible `\uXXXX`
  escapes. None of this is a guarantee, so read each command.
- **Answers are kept.** Branespace keeps your messages and the Agent's
  answers in the conversation history in your Branespace home, but not
  command output. One exception is not history: the Agent debugger's Debug
  capture, off by default and enabled per Profile, keeps prepared model
  requests, which can hold command output, in server memory only and for at
  most 15 minutes; the Profile of setup step 8 keeps it off.
- **Removing access.** Uninstall the app from your store (Settings > Apps),
  or revoke its secret in the Dev Dashboard, and delete the file with
  `rm ~/.config/branespace-shopify/acme-store.myshopify.com.json`.

## Shopify terms and customer data

You are the developer of your own custom app, so Shopify's API Terms and its
protected customer data rules bind you. Branespace ships source code only: it
holds no app, client ID, secret or token, and it receives no store data. A
legal reading of how Shopify's API Terms apply to this skill is still
pending.

- Use your own app for your own store only, and never share an app or its
  secret across merchants.
- Shopify's API Terms forbid using merchant data to train or improve AI
  models without consent, and allow a service provider only under a written
  agreement that protects the data. Whether your model provider's standard
  terms are such an agreement is a legal question; a local model keeps the
  data on the computer.
- Orders are protected customer data at Level 1 even without names or
  addresses. Its duties include using the minimum data, retention periods,
  and encryption at rest and in transit. Branespace stores conversations
  unencrypted, so the Level 1 at-rest requirement for order data depends on
  full-disk encryption or deleting those conversations.
- Shopify's API Terms require deleting store data within 30 days once it is
  no longer needed. Archive and delete the conversations that hold store
  data, above all order data, when you no longer need them; Core deletes the
  conversation history and its messages. That does not reach what the model
  provider, or another recipient in the same Run, already received: check
  that provider's retention and deletion terms, or use a local model. Nor
  does it reach a Memory corpus: Memory forgetting is logical
  and not erasure, so keep Memory disabled for `/shopify`, or at least for
  order questions.
- Breaches of store data must be reported as Shopify's terms require.

## Hosts the script contacts

- `https://<shop>.myshopify.com/admin/oauth/access_token`, once per command,
  only for client credentials;
- `https://<shop>.myshopify.com/admin/api/2026-10/graphql.json`, for the
  Identity query and up to five pages.

`<shop>` is the store named in `--shop=`. The script contacts no other host.

## Script digests

The script prints both digests on its first output line, which the Agent
sees and you do not. To check your copy before you install or import it,
compare these with the output of `shasum -a 256` on macOS, or `sha256sum` on
Linux, for `skills/shopify/shopify_admin.py` and
`skills/shopify/shopify_model.py`. The released files' digests are:

Script SHA-256: 8749e59178c51cb934b74187f867a084bba5b0239dd857593b9aad3ec0dc1268

Model SHA-256: c6f12b10b1763e7397eefc21547f56220efadc953823a529956854c634c700a9

## Limitations and unverified items

- Not yet run against a live Shopify store. Everything about Shopify here
  comes from its public documentation as of October 2026 and the earlier
  kick-start's code.
- Whether a Dev Dashboard app used with client credentials gets order data
  without custom distribution and protected customer data configuration is
  unverified, as is the exact shape of Shopify's refusal. The script treats
  an error without a code, or an access-denied error, on `orders` and `order`
  as `order_data_refused`.
- The quoted `created_at:>='...'` order filter, a search sent as null, the
  token endpoint's status codes and error body, real cursor lengths, real
  inventory level ids and whether the granted-scope list includes the read
  scope implied by a write scope have not been seen live. A version header,
  scope or reply of another shape fails closed.
- Shopify's API version 2026-10 is accessible until 2027-10-16; after that
  the script refuses replies (`version_mismatch`) until it is updated.
- Shopify cuts descriptions at 12,000 characters. Whether it marks the cut,
  for example with an ellipsis, is unverified, so the script accepts at most
  16 characters more, a margin the reviewed design did not have; a longer
  description refuses the reply.
- Each command mints a fresh 24-hour token; the token endpoint's own rate
  limits are not documented.
- A listing has at most 5 pages of 20 rows; pages are not a snapshot. Output
  over 64 KiB drops rows from the end of a single page, then shortens its
  description, and says so.
- Throttling (exit code 7) reports Shopify's computed wait; the script never
  sleeps or stores a pause.
- Each command's output reaches the model base64-encoded, up to 64 KiB of
  JSON per command.
- With a local Ollama model, long command output or the skill text may be cut
  off without notice unless Ollama's context length is raised.
- Cost: with a paid model provider, every command's output is sent to it as
  input, so each may be billed.
- The approval dialog does not show which skill owns a script path, and it
  does not reveal invisible, bidirectional or look-alike characters.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators, check every document against the script's own form table and
parser, and run the script against a fake transport. In-process tests block
sockets; tests that start the script in a child process install the same
block first, except the few that run the exact command line on paths that
refuse before any network module loads. No test contacts Shopify or uses a
real credential.
