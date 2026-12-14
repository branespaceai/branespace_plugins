# shopify_admin.py command reference

This page lists every command the skill may run, in full, and nothing else.
Any other command word, option or script is forbidden.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument, `/usr/bin/python3`, as
  the program.
- `arguments`: literal argv entries. No shell parses them, so quotes,
  spaces, `$`, `;` and newlines inside an argument are passed as they are.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR), which is the turn's `work` folder.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input. The
script reads only `HOME`, to find the credential file, and checks that it is
the account's home folder. OpenSSL and the system's library loader still read
some variables despite `-I`, so the script refuses to run when any of them is
set (see the fixed prefix below). Never add `NAME=value` arguments.

Limits per command: at most 8,192 bytes per argument; stdout is cut off at
786,432 bytes, and the script itself prints less than 65,536; Branespace stops
a command after 120 seconds. The script aims to stop after about 80 seconds,
starts no request with less than 20 seconds left, and makes at most 7
requests. Each command also uses one unit of the Run's computer allowance
(often 16).

Placeholders: SCRIPT is `<workspace_path>/shopify_admin.py` from this
skill's own read, and WORK_DIR is the plan's working directory. In a tail,
SHOP, TEXT, NEXT, PRODUCT_ID, COLLECTION_ID, VARIANT_ID, ORDER_ID and N are
values you fill in, as SKILL.md says.

## Fixed prefix

Every command starts with these five arguments, in this order, each exactly
once:

| Argument | Why |
| --- | --- |
| `/usr/bin/python3` | The system's Python 3.9 or later, by its fixed path. |
| `-I` | Isolated mode: ignores `PYTHON*` variables and the user's site-packages and keeps the script's folder off the import path. |
| `-S` | Does not import `site`, so no `.pth` file or `sitecustomize` runs in the process that holds the secret. |
| `-B` | Writes no bytecode into the skill copy. |
| `SCRIPT` | This skill's own `shopify_admin.py`, never a path from anywhere else. It loads `shopify_model.py` from its own folder. |

Before it loads OpenSSL, touches any file or uses the network, the script
checks all three flags and the Python version (exit code 2, `bad_prefix`),
that none of `SSL_CERT_FILE`, `SSL_CERT_DIR`, `OPENSSL_CONF`,
`OPENSSL_CONF_INCLUDE`, `OPENSSL_MODULES`, `OPENSSL_ENGINES` or
`DEVELOPER_DIR`, and no variable whose name starts with `LD_` or `DYLD_`, is
set (exit code 2, `unexpected_environment`, naming the variable, never its
value), that it runs on a POSIX system, such as macOS or Linux
(`unsupported_platform`), and that `HOME` is the account's home folder
(`unexpected_environment`, `HOME`).

## Values

Options follow the command word, each once, in the order shown, written
`--name=value`. The script refuses a repeated option, an abbreviation, a
split `--name value`, a positional argument or anything else (exit code 2,
`bad_arguments`, naming the option).

- SHOP: the canonical `name.myshopify.com` domain in lowercase, one label of
  1 to 63 letters, digits and inner hyphens. Anything else, including an
  admin link, `https://` or uppercase, is `bad_shop`.
- PRODUCT_ID, COLLECTION_ID, VARIANT_ID, ORDER_ID: a GID of the exact kind,
  `gid://shopify/Product/`, `Collection/`, `ProductVariant/` or `Order/`,
  followed by 1 to 20 digits without a leading zero.
- TEXT: 1 to 150 characters in NFC, not only spaces, with no control, format,
  private-use, unassigned, line or paragraph separator character and no space
  other than the plain space. The script sends `title:"TEXT"` with backslashes
  and double quotes escaped.
- NEXT: the signed value the previous output printed in `next`, for the same
  command word. It names its command and page and is at most 7,700 bytes as
  a whole `--next=` argument.
- N: one digit from 2 to 5.

## 1. Check the setup

Contacts nobody. It reads the credential file to check it, but never prints
or sends its values.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "check", "--shop=SHOP"], "cwd": "WORK_DIR"}
```

Output `data`: `python`, `isolated`, `no_site`, `dont_write_bytecode`,
`utf8_mode`, `ssl_library`, `ca_certificates` (certificate authorities
loaded), `tls_minimum`, `credential` (`ok`, `missing`, `unsafe`, `invalid`
or `shop_mismatch`) and `credential_kind` (`client_credentials`,
`access_token` or null). Exit code 0 when the credential file is usable,
otherwise 3 with the same `data`.

## 2. Shop and access

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "whoami", "--shop=SHOP"], "cwd": "WORK_DIR"}
```

One token request (client credentials only), then the Identity query. Output
`data`: `shop` (`id`, `name`, `domain`, `currency`), `installation`,
`scopes`, `commands` (which commands the scopes allow), `credential_kind`,
`token_lifetime_seconds` and `api_version`. A granted scope outside
`read_products`, `read_inventory`, `read_locations` and `read_orders` stops
this and every other network command with exit code 4, `scope_excess`,
before its first resource query, naming the scopes to remove. By then the
credential has gone to Shopify, and client credentials have minted a token.

Every command below sends the same token request and Identity query first.
A missing scope stops a command before its own query (`scope_missing`).

## 3. Products

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "products", "--shop=SHOP"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "products", "--shop=SHOP", "--search=TEXT"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "products", "--shop=SHOP", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Needs `read_products`. Products sorted by title, 20 per page. Output `data`:
`search`, `rows` (each `id`, `title`, `handle`, `status`, `vendor`,
`updated_at`), `page` and `pages_fetched`.

## 4. One product

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "product", "--shop=SHOP", "--product=PRODUCT_ID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "product", "--shop=SHOP", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Needs `read_products`. Output `data`: `product` (the row fields, the
`description` on page 1 only, up to 12,000 characters as Shopify cuts it plus
a 16-character margin in case Shopify marks the cut, which is unverified, and
`note`), `variants` (each `id`, `title`, `sku`, `price` with `amount` and
`currency`), `page` and `pages_fetched`. `note` is the product's
`branespace_demo.review_note` field: null, or its `id`, `type`,
`value_sha256` and `value_chars`. Its value is never printed. Pages are not a
snapshot: a variant changed between pages may be missing or repeated, but a
changed title, status or note stops the next page (`source_changed`).

## 5. Collections

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "collections", "--shop=SHOP"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "collections", "--shop=SHOP", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Needs `read_products`. Output `data`: `rows` (each `id`, `title`, `handle`,
`updated_at`), `page` and `pages_fetched`.

## 6. One collection

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "collection", "--shop=SHOP", "--collection=COLLECTION_ID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "collection", "--shop=SHOP", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Needs `read_products`. Output `data`: `collection` (`id`, `title`, `handle`,
`updated_at` and the `description` on page 1 only), `products` (the
`products` row shape), `page` and `pages_fetched`. A collection updated
between pages stops the next page (`source_changed`).

## 7. Inventory of a variant

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "inventory", "--shop=SHOP", "--variant=VARIANT_ID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "inventory", "--shop=SHOP", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Needs `read_products` and `read_inventory`. Output `data`: `variant`,
`inventory_item`, `tracked`, `levels` (each `id`, `location` with `id` and
`name`, and `quantities` with `available`, `on_hand` and `committed` as
Shopify gives them), `page` and `pages_fetched`. A quantity Shopify did not
give is absent, never 0; negative values are kept. Pages are not a stock
snapshot, and nothing is reserved or adjusted.

## 8. Recent orders

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "orders", "--shop=SHOP"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "orders", "--shop=SHOP", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Needs `read_orders`. Orders created in the last 60 days, newest first: the
script sends `created_at:>='CUTOFF'` with CUTOFF its own clock minus 60
days, and keeps that cutoff in `next`. Output `data`: `cutoff`, `rows` (each
`id`, `name`, `created_at`, `updated_at`, `financial_status`,
`fulfillment_status`, `total` with `amount` and `currency`), `page` and
`pages_fetched`. No customer, email, phone, address, note, tag or custom
attribute is requested. If any order created before the cutoff comes back,
nothing is kept (exit code 1, `outside_window`).

## 9. One order

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "order", "--shop=SHOP", "--order=ORDER_ID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "order", "--shop=SHOP", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Needs `read_products` and `read_orders`: the line items' variant and product
ids need `read_products`. Output `data`: `cutoff`, `order` (the `orders` row
fields), `lines` (each `id`, `title`, `sku`, `quantity` and `variant` with
`id` and `product`), `page` and `pages_fetched`. A line without a variant,
such as a custom item, prints only `id`, `quantity`, `variant: null` and
`title_withheld: true`: its title and SKU may name a person. An order
created more than 60 days ago is refused (`outside_window`), on every page.

## Paging

- A listing has at most 5 pages of 20 rows. `--pages=N` fetches up to N
  pages in one command, but from page P at most 6 - P.
- `next` is printed only when Shopify has more, the last page fetched is
  below 5, Shopify's cursor moved and the whole `--next=` argument fits in
  7,700 bytes. It is signed with a key derived from the credential, so it
  works only for the same command, shop, app installation and credential,
  and only for 15 minutes; a new credential or a reinstalled app ends every
  outstanding value (`next_invalid`, `next_expired`).
- `next_status`: `more`, `none`, `window_end`, `repeated`, `too_long`,
  `budget` (the next page would not fit the output, so `next` starts at it),
  `deadline` (no time for the next page, so `next` starts at it), or
  `truncated` (one page alone did not fit, rows were dropped from its end,
  and `next` is null so that no row is skipped).
- Any error on any page discards every page of the command.

## Output

stdout holds two lines: the script's own line, then the result. A refusal
by the prefix checks prints only the result line.

```text
{"event": "script", "version": "0.2.0", "sha256", "model_sha256"}
{"schema": "branespace.skill.shopify.result.v1", "command", "status": "ok", "exit": 0,
 "calls": [{"endpoint", "cost"}], "untrusted", "data", "coverage", "next", "next_status",
 "truncated"}
{"schema", "command", "status": "error", "exit", "calls", "untrusted": false,
 "error": {"code", "message", ...}, "truncated": false}
```

Every non-ASCII, bidirectional or invisible character appears as a
`\uXXXX` escape. `cost` holds Shopify's `requestedQueryCost`,
`actualQueryCost` and `throttleStatus` when Shopify reports them; a null
number, such as the actual cost of a throttled query, is left out. When one
page would pass the output limit, rows are dropped from its end, then the
description is shortened; `truncated` is true and `data.omitted` counts
what was dropped. A value longer than its limit is never cut silently:
titles, vendors, variant titles and location names allow 2,000 characters,
handles and SKUs 1,000, statuses 60, order names 200 and order statuses 80,
and a longer one refuses the reply.

Some errors add fields to `error`, each listed before the codes that may
carry it; no other error adds any:

- `option`, the option's name: `bad_arguments`.
- `variable`, the variable's name, never its value: `unexpected_environment`.
- `scope`, the missing scope: `scope_missing`.
- `scopes`, at most 50 scope handles to remove: `scope_excess`.
- `codes`, at most 5 enum-shaped GraphQL codes, never a message: `graphql_error`.
- `http_status`: `credentials_refused`, `unauthorized`, `route_not_found`,
  `shop_frozen`, `shop_forbidden`, `shop_locked`, `security_rejected`,
  `rate_limited`, `shopify_unavailable` and `graphql_error`.
- `oauth_error`, a known OAuth error name in the token reply, one of the six
  from the OAuth standard or `shop_not_permitted`; Shopify documents none of
  them in this form for this endpoint, so it is unverified: `credentials_refused`.
- `retry_after_seconds`: `rate_limited` and `throttled`.
- `throttle`, Shopify's throttle status numbers: `throttled`.
- `type`, the error's class name: `internal_error`.

No error carries a secret, token, URL, path or Shopify's error text.

## Exit codes and failures

| Exit | `error.code` | Meaning | What to do |
| --- | --- | --- | --- |
| 0 | none | Success. | Read `data`, `coverage` and `next`. |
| 1 | `bad_response`, `graphql_error`, `request_too_costly`, `request_refused`, `outside_window`, `output_too_large`, `internal_error` | Shopify sent something the script does not accept, or GraphQL errors (all data discarded), or the script failed. | Stop and report it. For `outside_window`: the skill reads only orders created in the last 60 days, and nothing from that reply is shown. |
| 2 | `bad_prefix`, `unexpected_environment`, `unsupported_platform`, `bad_arguments`, `bad_shop`, `next_invalid`, `next_expired`, `source_changed`, `version_mismatch` | Refused locally, or the listing or the API version no longer fits. | Fix the command only within the forms above. For `next_invalid`, `next_expired` or `source_changed`, start the listing again from page 1. For `version_mismatch`, stop: the skill needs an update. |
| 3 | `credential_missing`, `credential_unsafe`, `credential_invalid`, `credential_shop_mismatch` | The credential file is missing, a link, not private to the user, not one accepted credential, or for another shop. | Stop. The user repeats setup in their own terminal ([setup.md](setup.md)). Never read or list the folder. |
| 4 | `credentials_refused`, `unauthorized`, `scope_missing`, `scope_excess`, `access_denied`, `order_data_refused`, `route_not_found`, `shop_inactive`, `shop_frozen`, `shop_forbidden`, `shop_locked`, `security_rejected` | Shopify refused the credential, a scope or the data, or the shop is unavailable. | Stop and explain the code. For `credentials_refused`, the user runs the organization checks in setup.md; with `oauth_error` `shop_not_permitted`, the app and the store are in different organizations. For `scope_excess`, the user removes the named scopes from the app. For `order_data_refused`, Shopify refused order data, most likely protected customer data; its message is withheld. |
| 6 | `not_found` | Shopify returned no object with this id. | Check that the id came from the script's output or the user. |
| 7 | `throttled`, `rate_limited` | Shopify throttled the query cost, or rate-limited the request. | Stop every Shopify command for this request and tell the user `retry_after_seconds`. Run again only if the user asks. |
| 8 | `network_error`, `tls_failed`, `deadline_exceeded`, `shopify_unavailable` | Network, certificate check, timeout, a redirect or a server error. No retry was made. | Try once more only if the user agrees; for `tls_failed`, stop. |
| deadline exceeded | none | Branespace stopped the command after 120 seconds. | Tell the user; do not repeat it. |
| 127 or 126, stderr starts with `env:` | none | `/usr/bin/env` could not start `/usr/bin/python3`. | Tell the user: setup step 6 in setup.md. |
| 1 or another code, stdout empty, stderr starts with `xcrun:` or `xcode-select:` | none | On macOS, `/usr/bin/python3` hands off to Xcode or the Command Line Tools, which are missing or not set up; the script never started. | Do not retry. Tell the user: setup step 6 in setup.md. |
