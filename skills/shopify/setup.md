# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with exit code 3 or 4, walk them through the
relevant steps and let them do them themselves. The plugin's README has the
same steps in more detail.

## 1. Create the app

In the store's Shopify admin, the user opens Settings > Apps > Develop apps >
Build apps in Dev Dashboard, then Create app > Start from Dev Dashboard,
names it "Branespace (read-only)" and chooses Create. Only the store owner,
or staff with the App development permission, can do this; collaborators
cannot. The app and the store must be in the same Shopify organization.

## 2. Choose scopes and release a version

In the app, the user creates a version with the default app URL
`https://shopify.dev/apps/default-app-home`, the newest webhooks API version
and only these scopes, then chooses Release:

| Scope | Needed by |
| --- | --- |
| `read_products` | `products`, `product`, `collections`, `collection`, `inventory` and `order` |
| `read_inventory` | `inventory` |
| `read_orders` | `orders` and `order`, optional (step 9) |
| `read_locations` | no command; allowed, never needed |

Start with `read_products` alone. The app may hold only these four scopes:
any other scope, such as any `write_` scope, `read_all_orders` or a customer
scope, makes every network command stop with exit code 4, `scope_excess`,
before its first resource query. The credential has gone to Shopify by
then, so the user narrows the scopes rather than relying on the refusal.
Changing scopes later needs a new version, which the store must approve.

## 3. Install it

In the app, the user opens Installs > Install app, selects the store and
chooses Install.

## 4. Copy the credentials

In the Dev Dashboard, the app's Settings > Credentials show the Client ID
and the Client secret. The user copies them for the next step and never
pastes them into a conversation. The secret is a password.

## 5. Save the credential file

Replace `acme-store.myshopify.com` with the store's own domain:

```sh
mkdir -p ~/.config/branespace-shopify && chmod 700 ~/.config/branespace-shopify
(umask 077; SHOP=acme-store.myshopify.com; IFS= read -r CLIENT_ID && IFS= read -rs CLIENT_SECRET && printf '{"shop":"%s","client_id":"%s","client_secret":"%s"}\n' "$SHOP" "$CLIENT_ID" "$CLIENT_SECRET" > ~/.config/branespace-shopify/"$SHOP".json)
```

These two lines need zsh, the default shell on macOS, or bash. After the
second line, the user pastes the client ID and presses Return (it is shown;
it is not secret), then pastes the client secret and presses Return
(nothing is shown). Nothing secret enters the shell history. If the second
line prints an error or the prompt comes back at once, the user does not
paste anything: in another shell, such as tcsh or dash, it would land at the
prompt. They start `zsh` or `bash` and run both lines again. The file is
plain text: any program running as the user, and any backup of the home
folder, can read it.

The script refuses the file (exit code 3) when it or its folder is a link,
belongs to someone else, or has any permission for group or others: the
folder must be 700 or 500 and the file 600 or 400. It also refuses a file
larger than 16 KiB, a file whose JSON does not hold exactly the keys shown,
and a file whose `shop` is not the store the command names.
`chmod 700 ~/.config/branespace-shopify` and
`chmod 600 ~/.config/branespace-shopify/acme-store.myshopify.com.json` fix
the permissions.

## 6. Check it

`/usr/bin/python3 --version` must show Python 3.9 or later. On macOS it runs
the Python of Xcode or the Command Line Tools, which may first offer to
install them. On Linux it is the distribution's python3 package. Then, with
the plugin's folder in place of `/path/to/skill.shopify`:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.shopify/skills/shopify/shopify_admin.py check --shop=acme-store.myshopify.com
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.shopify/skills/shopify/shopify_admin.py whoami --shop=acme-store.myshopify.com
```

`check` contacts nobody and should end with exit code 0 and
`"credential":"ok"`. `whoami` mints one token and reads the shop and its
scopes. If it exits with code 4 and `credentials_refused`, the user checks in
the Dev Dashboard that the app is listed under Apps and that the store
belongs to the same organization: owning a store, or having the app
installed, does not by itself place the store there. A development store
must appear under Dev stores.

## 7. Rotate the secret

In the Dev Dashboard, Settings > Credentials > Rotate > Generate new secret.
The user runs step 5 again, then revokes the old secret. Tokens minted with
the old secret stop within 24 hours.

## 8. A Profile for Shopify

The user creates an Agent Profile for `/shopify` in the Web Shell with the
local computer resource, no web-search provider, no image-generation
provider, no typed or MCP tools and Memory mode disabled, and leaves Debug
capture off in that Profile's Agent debugger (it is off by default). In a
Profile with those tools, store and order text could reach them without
another approval. Nothing enforces this Profile.

## 9. Orders (optional)

`orders` needs `read_orders`, and `order` also `read_products` (a new app
version, step 2). Orders are protected customer data. Shopify will likely
also require custom distribution and protected customer data configuration
for the app before it returns orders from a live store, and the
distribution choice cannot be undone. The user decides this in Shopify
before trying orders; until then `orders` and `order` will probably fail,
most likely with exit code 4, `order_data_refused`. This has not been tried
live.

## An existing legacy custom app

A store that still has a custom app created in its admin before 2026-01-01,
with its Admin API access token, can save that token instead of step 5:

```sh
(umask 077; SHOP=acme-store.myshopify.com; IFS= read -rs ACCESS_TOKEN && printf '{"shop":"%s","access_token":"%s"}\n' "$SHOP" "$ACCESS_TOKEN" > ~/.config/branespace-shopify/"$SHOP".json)
```

Such an app often holds broad scopes; every network command refuses it with
`scope_excess` until its scopes are narrowed to the four above, or the user
creates the recommended read-only app of steps 1 to 5 instead.

## Removing access

- Uninstall the app from the store (Settings > Apps), or revoke its secret.
- Delete the file with `rm ~/.config/branespace-shopify/acme-store.myshopify.com.json`.
