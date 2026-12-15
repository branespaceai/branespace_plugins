# MCP gateway R&D

This plugin owns the concrete MCP wire protocol behind the existing
`mcp.catalog.read.v1` and `mcp.tool.invoke.v1` capability contracts. It has no
connection settings, credentials, default endpoint, or automatic source selection.
Each call requires a host-created remote connection context.

## Runtime behavior

The gateway registers one inert client for five explicit connection types: the
three owned by MCP Connections (public HTTPS, static Bearer HTTPS, and OAuth),
`ai.branespace.integration.hubspot.mcp`, and
`ai.branespace.integration.salesforce.mcp`. Core offers the client only to a
connection whose type is a literal member of that list. Naming a type installs,
activates or grants nothing, and a type whose plugin is absent never matches.
Core derives the client's catalog and invocation policy digests from the exact
mounted provider pair. The connection owners and gateway activate independently,
with no cross-plugin import. Registration does not select the sole client or
grant connection access.

The two providers explicitly target MCP **2026-07-28** Streamable HTTP. They send
the version and request metadata on every POST, accept JSON or request-scoped
SSE, and make no initialization, session, alternate-version, callback, or replay
request. The protocol reference is the official
[Streamable HTTP specification](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http).

Discovery starts at page one and admits a complete catalog of at most 128 tools,
16 pages and one MiB of total operation traffic. Since 0.1.9 the gateway allows
up to 65,536 JSON nodes per discovery message, counting keys, containers and
values. Large output schemas count toward this limit even when omitted from
the published tools. Tool calls retain the 4,096-node limit.
Published definitions fit Core's closed argument dialect. The gateway recognizes
the 2020-12, 2019-09 and draft-07 root dialects and offers only declared object
properties. Version 0.1.11 converts exclusive integer bounds to equivalent
inclusive limits. Wider integer, string and array limits are capped at the
host limits. Large enumerations or unsigned 64-bit limits in one schema
no longer prevent discovery of the other tools.
For optional parameters that accept one type or null, the gateway offers
that type or omission. It never substitutes null for an omitted field.
Unsupported constraints still exclude the tool.

Parameter descriptions include their paths in the 2048-byte public tool
description. Display titles fit 128 UTF-8 bytes and the exact remote tool
name remains the invocation identity. Truncated text carries a marker.
Version 0.1.11 reserves space for a complete closing paragraph, often a
usage example, when it fits in half the budget and leaves room for a
substantial lead or two introductory paragraphs. Parameter notes keep
their existing space.

JSON Schema `default` and `examples` are annotations.
Omitted arguments stay omitted in the request. [JSON Schema annotations](https://json-schema.org/understanding-json-schema/reference/annotations)

Each unique tool must support ordinary synchronous calls. A descriptor with
optional task augmentation can supply one of these calls. Task-only tools and
tools requiring parameter headers, unsupported constraints such as `pattern`,
or other unrepresented features are excluded individually. Every listed name
counts toward the catalog cap and the duplicate check across pages. A missing
or duplicate identity, incomplete pagination, or a nonempty catalog with no
compatible tools prevents publication. A server’s HTTP 401 or 403 is reported
as an access refusal.

Advertised `outputSchema` objects, icons and annotations supply no routing,
authority or risk facts. Output schemas are not sealed or enforced as result
contracts; invocation results still pass the existing bounded text/JSON contract.
There is no gateway cache. Version 0.1.3 includes this catalog normalization.
Version 0.1.4 also preserves finite decimal structured results as labelled JSON
text, without rounding their numeric tokens. Canonical-compatible results keep
their existing canonical field. Both paths retain the combined 64 KiB result
limit and credential checks; rendered text cannot satisfy a sealed result schema.
This follows the selected revision's [structured-result shape](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#structured-content).
Version 0.1.8 validates every response header line and discards unused fields,
including repeated cookies and list fields such as `Vary`. Media and framing
fields must be single-valued. Credential reflection checks still cover the
complete raw response.
Version 0.1.6 adds the HubSpot and Salesforce connection types to the client's
list, so their sources can select this gateway; earlier versions offer those
sources no client. Wire, transport and credential behavior are unchanged.
Another integration's connection type needs a gateway version that names it.
Update the plugin through its normal lifecycle to
activate these source changes; restarting alone retains staged plugin bytes.

One invocation sends the exact host-selected tool name and canonical arguments.
The gateway validates the operation's schema before the dispatch marker, adopts
the marker acknowledgement's exact monotonic cutoff before credential access
or connection establishment, and keeps that cutoff across every catalog page.
It obtains an optional bearer only after that marker and submits all observed raw response
bytes to the host's conditional bearer admission method. The host still owes the
separate normalized-response scan and settlement check. Only text and bounded
structured JSON can cross the result contract. Remote errors are correlation
evidence; they do not prove absence of effects. A post-marker transport, parsing,
admission or timeout failure raises the fixed `mcp_outcome_unknown` error and is
never retried.

After response admission, the gateway can log a fixed diagnostic category
for a tool-reported error. Version 0.1.11 recognizes SDK input and output
validation messages, resource limits and null object conversion errors. These unverified
hints never establish whether a tool ran or change dispatch or recovery.
The gateway omits arguments and server text from the log.

Version 0.1.2 accepts bounded opaque bearer tokens, including punctuation such
as colons, using Core's shared HTTP credential validator. Whitespace, controls,
non-ASCII characters and tokens larger than 8192 bytes remain rejected. The
token is sent unchanged only after the same dispatch and authority checks.
Update Core and activate this plugin version together; previously staged
runtime artifacts are immutable and are not replaced by restarting Core.

Production transport accepts only one fixed public HTTPS endpoint with an exact
nonempty path. It rechecks all observed A/AAAA addresses before each connection,
rejects mixed or changed sets, connects to the first approved numeric address
in system resolver order, and preserves TLS certificate and hostname verification.
It uses no proxy, redirect, address fallback, compression or retry. HTTP framing, headers, control
messages, pages and bodies share finite byte and time budgets. Timed-out DNS work
cannot be cancelled by Python; its bounded resolver slot remains occupied until
it returns. This is not a process sandbox or a remote rollback guarantee.

The provider tests use an explicit loopback test seam and verify a real TLS
handshake and wrong-hostname rejection. Core separately exercises the staged
runtime against its host contracts. Synthetic bearer contexts do not establish production grants, vault
custody, OAuth lifecycle, catalog publication, or Run authority. Those joins are
owned by Core's source/client selection, OAuth, catalog, Profile, and Run
services. See the [R&D setup guide](../../branespace/docs/development/agent-tools-and-mcp.md)
for the combined workflow. No live account or installed home is needed for
the disposable tests.

## Source checkout and activation

This independent repository keeps its existing plugin ID, version, contracts and
runtime artifacts. Place the checkout at `branespace_plugins/provider.mcp` and supply
that parent directory explicitly alongside Core's `plugins` source root.
Discovery never installs or activates it automatically.

For a new installation or replacement of the old Core-local source, stop Core
using the home, then run these normal lifecycle commands with absolute paths:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home

"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.provider.mcp --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.provider.mcp --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.provider.mcp --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Restart Core with the same home and both explicit source roots. Existing
connections remain durable. A path change replaces the installed release
identity, so follow any fresh selection or permission review requested by Core.
Restarting alone cannot rebind the saved manifest path or grant authority.

## Development checks

Use Python 3.14 and Core's development environment, with `BRANESPACE_CORE` set as
above. From this repository root:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
```

Tests use only the public plugin API and disposable fixtures. Core retains
byte-exact test-only snapshots for staged interoperability checks; implementation
changes and provider conformance tests belong here. No live service or account
is required. These checks are R&D evidence, not release qualification.
