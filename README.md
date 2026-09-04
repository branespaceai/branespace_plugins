# Branespace public-text link filter construction operator

Independent first-party Branespace construction-flow operator. It removes
lexical HTTP(S) spans from the current public-text candidate immediately before
an explicitly selected sequential Agent response is disclosed.

The construction flow is sometimes described as a linear operator stack
(LOS). `Construction flow` is the normative term. This plugin does not subscribe
to a response event, intercept all Agent output, or receive a durable
construction history.

## How this plugin opts into construction

Construction participation has three separate parts. Keeping them separate is
the important pattern this repository demonstrates.

### 1. The manifest declares an eligible contribution

`plugin.json` contains the static role marker:

```json
{
  "name": "agent.run.sequential.response.transform",
  "risk_class": "high",
  "contract_references": [
    {
      "steward_plugin_id": "ai.branespace.core.agent_runtime",
      "contract_id": "agent.run.sequential.response.transform.public_text.v1",
      "contract_digest": "sha256:7ed9728c3260937476d825bd7b03d7756ca33e2e44fd264272e4039a1c0f716b"
    }
  ]
}
```

The capability and exact contract reference identify the operator protocol
accepted by the host-owned response-construction port. They say which subject
and transformation protocol this provider implements. `high` is the required
risk class because revealing a candidate to an operator is itself a content
disclosure.

There is deliberately no plugin-wide `uses_los` Boolean. One plugin may contain
unrelated frontend views and several independently selectable providers, so the
construction role belongs to this exact contribution.

### 2. Runtime registration proves the executable contribution

`public_text_link_filter_provider.register()` publishes:

1. the exact provider id, capability, risk, and contextless handler through
   `provide_capability()`; and
2. the matching steward, contract id, and digest through
   `declare_provider_contract()`.

This is the specialized ADR-125 sequential-response contract. Do not replace
these calls with `provide_construction_operator()`: that typed method is for the
separate generic ADR-141 `construction.transform` capability, and the two
contract families are intentionally not aliases.

The runtime remains Core-independent. Core joins the manifest declaration,
runtime provider, contract sidecar, activated manifest, and runtime artifact
revision before a selected provider can receive content.

### 3. Each operation explicitly selects the provider

Registration is eligibility, not participation. A sequential Agent operation
must include this provider id in its ordered construction selection before the
challenge is prepared:

```json
{
  "schema_id": "agent.run.sequential.response_construction_selection.v1",
  "schema_version": 1,
  "operator_provider_ids": [
    "ai.branespace.provider.public_text_link_filter.default"
  ]
}
```

If that provider id is absent, this plugin receives nothing and the host does
not invoke it. Installation, enablement, activation, registration, load order,
or being the only compatible provider never selects it automatically.

## What the handler can see

For each selected ordinal, Core passes only the current immutable candidate:

```json
{
  "schema_version": 1,
  "blocks": [
    {"type": "text", "text": "See https://example.test"}
  ]
}
```

The handler returns a fresh value of the same exact subject type:

```json
{
  "schema_version": 1,
  "blocks": [
    {"type": "text", "text": "See [link removed]"}
  ]
}
```

It receives no previous candidate, whole history, Agent Run, conversation,
model provider result, lifecycle identifiers, authority object, registry,
callback, next stage, gate, or sink. Core validates the replacement, creates
the next transient generation, and retains control of ordering and final
disclosure.

## Which pattern should another plugin copy?

- To transform this exact sequential Agent public-text subject, implement the
  Core-stewarded `agent.run.sequential.response.transform.public_text.v1`
  contract as this plugin does.
- To define a new plugin-owned construction subject, declare the generic
  `construction.transform` capability and its exact request/response contract,
  then register each provider with `provide_construction_operator()`.
- To contribute only a frontend application, declare `view_types` and its
  verified JavaScript/CSS artifacts. Declare no construction capability and
  register no construction provider.

In every case, the host operation must support the subject and construction
port, and an exact ordered provider selection must name the operator. A plugin
cannot opt itself into arbitrary capability responses or durable events.

## Development

For local development, pass the parent `branespace_plugins` directory as an
explicit plugin source root. This checkout is not a publishable registry
release until an origin, immutable commit, CI, and publication
qualification are established.

Provider-owned conformance is deliberately Core-independent:

```console
python3.14 -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```

The repository-owned installed-Core conformance gate accepts only a
non-editable Core installation under the selected Python 3.14 virtual
environment:

```console
<venv>/bin/python -I -B scripts/verify.py --installed-core
```

The gate requires one exact clean Git checkout with no untracked or ignored
material. It validates the manifest with the installed Core activation schema,
binds the manifest and runtime artifact to their exact bytes and registration,
fences every loaded `branespace` module to the canonical
`purelib/branespace` package, runs the frozen 15-test inventory with no skipped
or expected outcomes, and runs the sibling Ruff executable with caches
disabled. Repository inspection uses authenticated literal `/usr/bin/git`, a
closed Git environment, and rejects Git metadata redirection, alternate object
stores, grafts, and replacement refs. `BRANESPACE_CORE_ROOT`,
`BRANESPACE_REPO`, `PYTHONPATH`, and `PYTHONHOME` are forbidden; credentials,
proxies, loader injection, ambient Git configuration, and ambient command paths
are not forwarded to verifier children. All children share one verifier-owned,
private `0700` temporary root. Test and Ruff phases run in new process groups;
timeouts terminate the complete process group and reap the direct phase child.
Its worst-case subprocess budget is 220 seconds (11 Git calls at 5 seconds, 90
seconds for tests, 30 seconds for each Ruff phase, and 10 seconds of bounded
termination plus 5 seconds of bounded descendant-drain verification), within
its 225-second composite-gate allocation.

Passing this command is provider conformance evidence, not complete production
release evidence. The Core release procedure must additionally bind the exact
Core and provider commits, prove the installed Core artifact and repository
coordinates are current, and emit the canonical compatibility lock. A direct
verifier result alone does not establish those release facts. A source-checkout
rehearsal is development evidence only and cannot satisfy the installed-Core
gate.
