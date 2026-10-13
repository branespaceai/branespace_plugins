# Branespace Brave Search provider

Independent first-party Branespace provider for the exact high-risk
`web.search.v1` contract. The runtime calls only Brave Search's official LLM
Context endpoint and returns its bounded extracted grounding context as the
contract answer plus one to eight normalized source records. It does not call
or depend on an inference provider.

The plugin owns one exact service target, `brave-llm-context-v1`. Configure the
`ai.branespace.search.brave.connection.account` connection with the required
`api_key` secret. Core retains connection selection, secret custody, policy,
authority, and capability validation; the plugin resolves the connection only
inside an authorized operation and never logs or returns the secret.

The endpoint, authentication header, request limits, and response shape follow
Brave's [LLM Context API documentation](https://api-dashboard.search.brave.com/documentation/services/llm-context).
The runtime pins the current `Api-Version: 2026-07-31` content pipeline, uses
Brave's standard 20-result candidate pool, and independently limits returned
URLs to the contract's requested one-to-eight source bound.

For local R&D against a Core checkout:

```console
BRANESPACE_CORE_ROOT=/absolute/path/to/branespace
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" \
  -B -m unittest discover -s tests -t . -v
"$BRANESPACE_CORE_ROOT/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE_ROOT/.venv/bin/ruff" format --check --no-cache .
```

The HTTP child uses POSIX descriptor inheritance or a Windows explicit native
handle list for its parent-custody pipe. Requests and credentials remain on
framed stdin; spawn, transfer, and response share one deadline. A late child
receives no request, and failed or uncertain calls are never retried.

Windows handle adoption and cleanup have portable contract tests. Native
Windows execution remains unverified; run the real-child and parent-death tests
on a Windows host before claiming support. The loopback fixtures send only
synthetic data and never contact Brave.

This R&D checkout is not a qualified registry release until it has an origin,
an immutable commit, independent CI, and canonical compatibility evidence.

## License

This plugin is licensed under the GNU Affero General Public License v3.0 only
(`AGPL-3.0-only`). See `LICENSE`.
