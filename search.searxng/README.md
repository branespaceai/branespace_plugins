# Branespace SearXNG search provider

Independent first-party Branespace provider for the exact high-risk
`web.search.v1` contract, backed by a [SearXNG](https://docs.searxng.org/)
metasearch instance that you run or choose. It needs no account or API key and
does not call or depend on an inference provider.

This plugin is independent: it is not made or endorsed by the SearXNG project.
Version 0.2.1 is an R&D candidate. It has not been run against a real SearXNG
instance; its tests use synthetic responses shaped like SearXNG's JSON output.

## What it does

For each search the runtime sends one `POST` request to the instance's `/search`
endpoint with two form fields: `q` (the query) and `format=json`. The instance's
own defaults apply to language, categories, engines and safe search.

The result has one to eight sources, never more than the request's
`max_sources`, taken in the instance's result order. Each source is a normalized
`http` or `https` URL and a title. The answer is made only from those results:
each source contributes its title and its snippet (SearXNG's `content` field).
SearXNG's `answers`, `infoboxes`, `suggestions` and `corrections` are not used.
Results without a usable URL, title and snippet are skipped.

The plugin owns one service target, `searxng-search-v1`.

## What leaves this computer

- The query goes to the SearXNG instance at the address you configure.
- The instance then sends the query to the search engines it is configured to
  use. Those engines receive the query from the instance, so they see the
  instance's network address: this computer's address when the instance runs
  here.
- Core therefore records this provider's data egress as an external provider,
  even when the instance runs on this computer.
- Nothing else is sent: no account, API key, cookie or other secret. The
  connection holds only the instance address.
- Titles, snippets and URLs come back as untrusted evidence for the Agent. Core
  does not fetch the URLs.

## Prepare a SearXNG instance

A self-hosted instance is recommended. SearXNG's documentation warns that many
public instances have JSON output disabled, and instances that run SearXNG's
limiter refuse automated clients such as this plugin. The plugin does not try to
get around either. Use a public instance only if its operator allows automated
JSON requests.

1. Run SearXNG. The documentation's container example publishes it at
   `http://localhost:8888`, which matches this plugin's default address.
2. Enable JSON output in the instance's `settings.yml`. SearXNG enables only
   `html` by default and answers `403 Forbidden` for a format that is not
   listed:

   ```yaml
   search:
     formats:
       - html
       - json
   ```

3. Keep `server.limiter` and `server.public_instance` off on an instance that
   this plugin uses; both are off by default. With either on, SearXNG's bot
   detection refuses requests whose `User-Agent` or `Accept` header does not
   look like a browser's, which includes this plugin's, with 429.

## Install and configure Branespace

Signed releases are in the
[Branespace Registry](https://registry.branespace.ai/plugins): install, enable
and activate one in the Web Shell under **System > Settings > Plugins Manager**.
Then add a **SearXNG** connection with your instance's address under **System >
Settings > Connections**, keeping **Use as the default connection for this
service** ticked.

For local development, install, enable and activate it with
`branespace plugins`, passing this repository as an explicit
`--plugin-source-root` alongside Core's `plugins` folder:

```sh
branespace plugins install ai.branespace.search.searxng --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.search.searxng --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.search.searxng --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then create the **SearXNG** connection, which holds only the instance URL and
no secret, and make it the default. `CONNECTION_ID` is the `connection_id`
that `connections create` prints:

```sh
branespace connections create --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS" \
  --connection-type-id ai.branespace.search.searxng.connection.instance \
  --display-name "SearXNG" --settings-json '{"base_url":"http://127.0.0.1:8888"}' \
  --secret-refs-json '{}'
branespace connections default-set --home "$BRANESPACE_DEV_HOME" \
  --connection-type-id ai.branespace.search.searxng.connection.instance \
  --connection-id CONNECTION_ID
```

Finally, select this search provider in a compatible profile and authorize
its use. Core's optional compatibility check sends one fixed synthetic query
through the instance. Profiles are under **System > Settings > Profiles** in the
Web Shell; after a checkout install, start Core (`branespace serve`) with the
same source roots so the Web Shell loads the plugin. On 2026-12-06 a SearXNG
connection was saved through the Web Shell's Connections screen and kept across
an update; no search ran through it, and the Profiles screen has not been
exercised with this plugin.

The address is the one you open in a browser, for example
`http://127.0.0.1:8888` or `https://search.example.org/searxng`. The plugin
appends `/search`; an address that already ends in `/search` is accepted.

- Plain `http` is accepted only on this computer: `localhost` (pinned to
  `127.0.0.1`), `127.0.0.1` or `[::1]`. Every other plain `http` address is
  refused, including other loopback forms such as `http://127.0.0.2` and
  private network addresses such as `http://192.168.1.10:8888`.
- Any other host needs `https`, verified with Python's default certificate
  and host name checks. There is no option to skip verification. Over `https`
  other loopback forms such as `https://127.0.0.2` are accepted, provided the
  certificate verifies.
- A path prefix such as `/searxng`, as in the documentation's NGINX example, is
  accepted. Each segment may use letters, digits, `.`, `_`, `~` and `-`.
- Always refused: user names or passwords, query strings, fragments,
  percent-encoding and numeric shorthand such as `127.1`.

For an instance elsewhere on your network, use `https` or reach it through
loopback, for example with an SSH tunnel. A refused address fails with
`provider_failed` before anything is sent.

## Failures

Core shows only a closed failure code. For this provider the codes mean:

| Code | Cause |
| --- | --- |
| `access_denied` | The instance answered 403. Most often `json` is missing from `search.formats`. |
| `rate_or_quota_limited` | The instance answered 429, for example from its limiter or bot detection. |
| `request_rejected` | The instance answered 400, 409 or 422, or the query was blank or longer than 2,048 characters (checked before sending). |
| `authentication_failed` | The instance answered 401, for example a password-protected proxy in front of it. This version has no credential. |
| `resource_unavailable` | The instance answered 404 (check the address and path), or no result had a usable URL, title and snippet. |
| `timeout` | No complete answer within 30 seconds after the query was handed to the HTTP child, or the instance answered 408 or 504. The query may already have reached the instance. |
| `provider_unavailable` | The instance answered another 5xx status, or could not be reached: a refused or unreachable connection, or a failed TLS handshake such as an untrusted certificate. |
| `transport_failed` | The connection failed with an error after it was established; the instance sent an interim 1xx status (the HTTP child reads no further) or an answer that ended before its declared length or last chunk; a 2xx answer that only the connection's close ended did not decode, since a cut answer ends the same way; or the HTTP child exited abnormally after it was handed the query. The query may already have reached the instance. |
| `provider_failed` | A refused address, a redirect, a status not listed here, a 200 answer that is not SearXNG JSON output (unless it did not decode and only the connection's close ended it), or a local failure before sending. |

Only `timeout` and `transport_failed` are reported as an unknown outcome.
Every other code is definite: the instance gave a final answer, or the query
was never sent. A definite failure after the instance answered can still
follow a search that ran on its engines, for example a 5xx, a redirect (such
as a 303 after a POST) or a 200 that is not usable SearXNG output. A
connection attempt that stalls until the deadline is still reported as
`timeout`, because the deadline is enforced from outside the HTTP child.

The plugin never retries and never reads error bodies. The 2,048-character
query bound is this plugin's own; SearXNG documents none.

## Limits

- One request per search, under one 30-second deadline that covers starting
  the HTTP child process, sending and receiving. Responses over 1 MiB fail.
- Proxy settings in the environment are ignored and redirects are refused.
  SearXNG answers a query with an external bang (the `!!` prefix, as in
  `!!wfr`) with a redirect instead of JSON, so such a query fails with
  `provider_failed`.
- Result URLs with user names or passwords, or with a host name outside ASCII,
  are skipped. Other non-ASCII characters in a result URL are percent-encoded
  as UTF-8.
- When two or more independent web-search providers are ready (for example
  Brave Search and this one) and the chat model's own provider has no search,
  Core's onboarding leaves Web search out of the default Agent profile, as
  ADR-148 describes. To use this provider next to another ready independent
  provider, select it explicitly in a custom Profile.

## Service facts and sources

The service facts were taken on 2026-11-27 from SearXNG documentation build
`2026.11.26+b5605b8f2` (commit `b5605b8f2fa2591108ab8e3f4fc16e88f7d66fe4`,
2026-11-26):

- [Search API](https://docs.searxng.org/dev/search_api.html): `/` and
  `/search` accept GET and POST; `q` is required; `format` is `json`, `csv` or
  `rss` and must be enabled under `search:`; a format that is not enabled is
  answered with 403 Forbidden.
- [`search:` settings](https://docs.searxng.org/admin/settings/settings_search.html):
  `formats` lists the result formats available; removing one denies access.
- [Container installation](https://docs.searxng.org/admin/installation-docker.html)
  and [NGINX](https://docs.searxng.org/admin/installation-nginx.html): the
  `http://localhost:8888` example and the `/searxng` path prefix.
- [Limiter](https://docs.searxng.org/admin/searx.limiter.html) and
  [bot detection](https://docs.searxng.org/src/searx.botdetection.html):
  the header checks and the 429 answer.
- [Search syntax](https://docs.searxng.org/user/search-syntax.html): the `!!`
  external bang prefix.

The documentation does not describe the JSON response fields. They come from
SearXNG's source at the same commit:
[`searx/webutils.py`](https://github.com/searxng/searxng/blob/b5605b8f2fa2591108ab8e3f4fc16e88f7d66fe4/searx/webutils.py)
(`get_json_response`: `query`, `results`, `answers`, `corrections`,
`infoboxes`, `suggestions`, `unresponsive_engines`),
[`searx/result_types/_base.py`](https://github.com/searxng/searxng/blob/b5605b8f2fa2591108ab8e3f4fc16e88f7d66fe4/searx/result_types/_base.py)
(each result's `url`, `title` and `content`), and
[`searx/webapp.py`](https://github.com/searxng/searxng/blob/b5605b8f2fa2591108ab8e3f4fc16e88f7d66fe4/searx/webapp.py)
(the 403 for a disabled format, the 400 for a missing query, and the redirect
for an external bang).

## Development

For local R&D against a Core checkout, from this directory:

```console
BRANESPACE_CORE_ROOT=/absolute/path/to/branespace
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" \
  -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```

The tests never contact a real instance. Loopback fixtures return synthetic
SearXNG-shaped JSON; the HTTPS tests create a disposable self-signed
certificate with `openssl` and are skipped when it is missing.

The HTTP child uses POSIX descriptor inheritance or a Windows explicit native
handle list for its parent-custody pipe. Requests remain on framed stdin; spawn,
transfer and response share one deadline. The parent and the child each check
the destination against the same rules. A late child receives no request, and
failed or uncertain calls are never retried.

Windows handle adoption and cleanup have portable contract tests. Native
Windows execution remains unverified; run the real-child and parent-death tests
on a Windows host before claiming support.

Find this search provider in the [Branespace Registry](https://registry.branespace.ai).

## License

This plugin is licensed under the GNU Affero General Public License v3.0 only
(`AGPL-3.0-only`). See `LICENSE`.
