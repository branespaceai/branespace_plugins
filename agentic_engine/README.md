# Branespace Agentic Engine

The first-party agent execution plugin for branespace. It composes explicitly
bound model, Memory, computer, image-generation, and web-search roles through
host-mediated contracts; it does not discover providers or call another plugin
directly.

The product philosophy and architectural north star live in `VISION.md` in the
Branespace Core repository. This repository documents only this plugin's
current behavior and development boundary.

## What it provides

Plugin identity: `ai.branespace.core.agentic_engine` (`0.3.49`).

| Provider | Capability | Execution profile |
| --- | --- | --- |
| `ai.branespace.core.agentic_engine.default` | `model.infer` | `model.infer.composite.single_hop.v1` |
| `ai.branespace.core.agentic_engine.agent_run` | `agent.run` | `agent.run.single_move.model_only.v1` |
| `ai.branespace.core.agentic_engine.agent_run` | `agent.run` | `agent.run.single_move.contextual.v1` |
| `ai.branespace.core.agentic_engine.agent_run` | `agent.run` | `agent.run.single_move.conversation_history.model_only.v1` |
| `ai.branespace.core.agentic_engine.agent_run` | `agent.run` | `agent.run.single_move.conversation_history.contextual.v1` |
| `ai.branespace.core.agentic_engine.agent_run.memory_aware` | `agent.run` | `agent.run.single_move.memory_aware.v1` |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.trusted_host.v1` |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.contextual_trusted_host.v1` |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.conversation_tools_trusted_host.v4` |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.conversation_contextual_tools_trusted_host.v5` |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.conversation_function_tools_trusted_host.v1` (development) |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.conversation_contextual_function_tools_trusted_host.v1` (development) |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.conversation_contextual_function_tools_trusted_host.v2` (development, optional attachments) |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.conversation_contextual_function_tools_trusted_host.v3` (development, explicit instructions) |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.conversation_contextual_function_tools_trusted_host.v4` (development, unified callable catalogue) |

The composite and single-move providers are narrow compatibility profiles.
The sequential provider is a separately staged, model-directed worker strategy. Its
generic text-only and contextual-input v1 profiles remain available for direct
callers. The text v4 and contextual v5 profiles add Core's closed turn, history
and workspace metadata for durable Web Shell sessions. All four profiles launch
the same worker strategy. Across all seven sequential conversation profiles,
the history descriptor carries a message count and coverage digest. The Engine
places each host-issued history handle once in the model input. Core checks the
count and digest and resolves the original sources under the saved Profile's
current model disclosure authority.
It treats only the current submitted turn as the operative goal; earlier conversation,
Memory, artifacts, workspace custody, and tool results remain context or evidence and
never independently reactivate completed work. It decomposes that goal, chooses among
its exact bound model, computer, image-generation, and web-search roles, feeds typed
operation results back as evidence, and continues until it emits a final result. The
v4 conversation profiles expose bounded image generation and web search and bind the
chunked 8 MiB `image.generate.v2` result. Core exposes native tools only when it bound
those provider-neutral roles; the generic v1 profiles do not advertise them.
When the only tool work was admitting image inputs, the model answers directly from those
images, just as it does for an attached image. For ordinary recognition it describes the
visible details and qualifies uncertain identifications. Requests for external verification
or sources can use Web search. The model can finish on the call that receives the requested
source. For other tool work, including unsuccessful file acquisition, the worker reviews
its draft against the current goal and the ordered observations.
In the unified profile, Web answers and sources reach that review through Core’s tool
exchange. The Engine adds only the search ordinals and source counts to its review notes.
When work remains, review can select the next bound action through the ordinary validation and
approval path, under unchanged budgets. It must not repeat confirmed completed
steps or fall back to the unchecked draft. Explicit recovery stops and insufficient
continuation budget keep review final-only. Incomplete or uncertain downstream
and physical-world effects remain reported honestly. No-tool turns keep the direct
path. Its action grammar and completion dossier are plugin-private; Core mediates typed callbacks
without interpreting the plan. JSON string content may contain Markdown code blocks.
A malformed action receives one format-repair attempt; a second consecutive
malformed action stops the Run without dispatching that action. A valid action
resets this format-repair budget, independently of the optional Move limit.
For function-tool profiles, host-proven no-effect proposal errors with repair
recovery permit two correction attempts between valid model responses. A third
rejected proposal makes all later calls final-only, including the existing
completion review; it does not change the recorded recovery or permit another tool
effect. Valid model responses reset the correction count before exhaustion. Other
failures neither consume nor reset the count and retain their existing recovery
rules; uncertain effects are never retried.
For function-tool profiles, planning reserves the last two available model rounds
for a final draft and its required review, and the Engine never attempts a callback beyond the captured
model allowance. The optional `max_moves` setting must be a
positive integer. If finite, the strategy reserves a tool Move, the next
planning Move, and the finalizer Move before dispatching an effect. If omitted,
the plugin imposes no private Move ceiling; the admitted computer allowance,
approved predicates, operation lifetime, and bound roles still constrain
execution.

When a Run binds the advertised Windows PowerShell Desktop dialect for per-operation
review, the Engine proposes the exact executable and working directory from the bound
plan. The proposal carries `-NoLogo`, `-NoProfile`, `-NonInteractive`, `-Command`,
and the complete script as five literal arguments. The user reviews each proposal
before Core can dispatch it.

The optional `preferred_computer_allowance` setting is a positive integer owned
by this engine. It has no implicit numeric default. When it exceeds the allowance
captured for a Run, the engine emits an advisory status before model work; the
Run retains its exact permitted allowance. This preference neither changes Core
policy nor grants computer authority. For example, a preference of 42 with a
captured allowance of 16 reports the mismatch and keeps 16 available actions.

The development function-tool profiles explicitly use Core's provider
context v2 and the exact tool-aware model contracts. They share the native
strategy but use a separate worker-only entrypoint. A validated proposal passes
unchanged to Core for approval and execution. Known failures remain ordinary
observations: the next model decision may repair, replan, use another selected
tool, or finish according to Core's recovery result. A stop observation prevents
every later tool action. Callback integrity failures and uncertain tool effects
stop immediately, with no retry or substitute success response.

In a standalone sequential run, the bound model also receives a quoted UTF-8 view
of complete, printable command output up to 4,096 bytes per stream. The view
comes from the settled command result and lasts only for the run. Conversation
profiles keep each result together for history compaction.

In the earlier function-tool profiles, the listed function definitions do not replace
the bound computer action. The
strategy keeps its computer plan visible after function results and treats a
tool's discovery instructions as conditional on that tool being relevant. When
the exact plan admits `/usr/bin/env`, it explains that launcher's literal argument
form without assuming installed programs or changing command approval, working
directory, or authority. These instructions guide model planning; they do not
guarantee that a model chooses the right operation or completes the user's goal.

The contextual function-tool v2 profile accepts a turn with zero to eight attachments.
Core pairs it with `model.infer.contextual_tools.v2`; the same selected profile can
therefore handle both text-only and attached turns. Earlier contextual function-tool
v1 and its attachment-required request contract remain unchanged. This does not
switch a saved Profile, migrate grants, or grant attachment disclosure authority.

The contextual function-tool v3 profile binds `model.infer.contextual_tools.v3`
and explicitly selects Engine-authored instruction handles separately from the
ordered context layout for planning and completion review. Core resolves each
selection independently. Goals, history, Memory, skills, workspace and computer
facts, tool evidence, and proposed final drafts remain context even if their text
imitates instruction markers. The profile requires the instruction-aware callback
and does not fall back to flattened input. Earlier profiles retain their exact
callback and text-composition behavior. Native action grammar and effect approvals
are unchanged; instruction separation does not guarantee model compliance.

The contextual function-tool v4 profile explicitly binds `model.infer.contextual_tools.v4`.
Core supplies one callable catalogue for the selected plugin tools and available native
computer, image, Web, file-acquisition and skill-read roles. When a person asks for a
specific plugin or skill that is missing from the catalogue, the Engine instructs the
model to explain where to enable it. Only a Core-validated typed
proposal selects an operation; assistant text is a proposed final response and is never
parsed as executable action JSON. The existing strategy still plans, dispatches its
exact bound callbacks and reviews completion. Core owns the correlated exchange;
the Engine retains the native completion dossier without duplicating action JSON in
model context. Earlier profiles, grants and saved selections are unchanged; using v4
requires exact compatible Core/model-provider sources and explicit profile selection
and permission review. There is no fallback to an older model contract.

When the bound catalogue contains both workspace document functions, the first
assistant-only draft receives a completion review even if no document operation
has run. An informational question can finish in that review without touching
the document. For an action request, the reviewer can propose a permitted next
step or explain a limit. A direct answer in this context uses one extra call
to the selected model. The Run needs room for a draft and its review. If it
cannot reserve the review, it fails before publishing the draft.

When Core explicitly offers local artifact acquisition to the contextual function-tool
v2, v3 or v4 profile, the engine can request one exact absolute file path through its optional
callback. Core governs the read review, canonical artifact admission, and separate
model disclosure. The engine receives safe metadata only; command output and base64
text never become attachment authority. Missing support is reported as unavailable.
Known denial can be explained or replanned; uncertain acquisition stops without retry.
For a text-only profile, the engine directs the operator to a file-capable profile when visual inspection is needed.

The instruction-aware v3 strategy refreshes its next-call recovery guidance from
Core's closed no-effect diagnostic and exact disabled aliases. Repeated identical
refusals reuse one guidance block; later success clears the repair detail while
disabled aliases remain unavailable. Raw tool results stay untrusted context.
This improves recovery feedback; it does not guarantee model choices or latency,
remove bound definitions, or change approvals, budgets or uncertain-outcome handling.

Core retains successful result material and the ordered function exchange.
The Engine receives only opaque handles and closed outcome metadata, and uses
the same transcript handle for each subsequent model callback, including
completion review. Review can continue unfinished work through the same validated
action and function-tool dispatch paths when existing budgets allow. It must not
repeat confirmed completed steps. Recovery stop and insufficient continuation
budget keep review final-only; uncertain effects still stop without retry.
Memory, computer, native image/Web, and workspace behavior retain their existing
independent callbacks. The strategy reserves two later model calls before a
tool operation within the captured `maximum_model_rounds` policy supplied by Core.
The engine does not impose a fixed model-round ceiling or grant additional calls;
Core checks current policy before each model disclosure.

Conversation profiles, MCP sign-in, and model-provider adapters depend on the Core interfaces in the recorded source baseline. For a release, use its compatibility lock to select matching Core and plugin versions.

Historical conversation-sequential v1, v2, and v3 package identities remain
readable by their owning Core lineage, but release 0.3.23 does not register
those retired profiles or worker handlers as current execution choices.

Current conversation workers also consume Core's optional Run-bound skills catalog.
Explicit `$name` and leading `/name` selections load before the first model call;
matching other skills and reading references use progressive disclosure through
`skill.read`. Skill guidance precedes the sole current goal, never grants tool
authority, and retains the exact revision chosen by Core for that Run. Generic
and historical single-move profiles do not acquire ambient skills.

## Boundaries

- Every downstream participant is selected and authorized by Core. Requests
  cannot supply provider identities, routes, or authority overrides.
- The plugin uses only the narrow callbacks supplied for the admitted
  operation. It never imports a model, Memory, computer, image-generation, or
  web-search provider, and it receives no provider identifiers through its
  native-tool callbacks.
- Image-generation callbacks return exact metadata only. The engine validates
  the raster media type, display-name suffix, digest, and an 8 MiB retained-file
  ceiling; generated bytes remain in Core custody.
- The conversation-history profiles read Core's already-authorized, bounded
  completed-turn text snapshot exactly once, preserve its issued order and
  object custody, add explicit user/assistant framing, and pass the complete
  ordered history-handle tuple to the one-shot model callback. Historical
  attachments, failed or unfinished turns, summarization, and ambient history
  are not admitted.
- The official plugin no longer claims the legacy task-specific single-move
  conversation-artifact profiles. Durable conversation artifacts are authored
  through the general sequential worker's bounded operation workspace; Core
  remains the owner of validation, storage, and publication.
- Core owns Jobs, Runs, Moves, operation lifetime, consent, authority,
  terminalization, and durable provenance.
- Goals, recalled text, prompts, computer command bytes, and raw failures remain
  transient under the admitted profiles. Sequential workspace output becomes
  durable only through Core's admitted publication contract.
- The sequential worker may emit bounded, transient status, user-safe reasoning
  summaries, and generic tool lifecycle items through Core's operation-scoped
  activity sink. Activity is never durable truth, and its absence or delivery
  failure cannot change Run execution. It excludes prompts, transcript, action
  JSON, executable paths, arguments, computer results, raw failures, and secrets.
- `agentic_engine_runtime/sequential.py` is worker-only and must never be
  imported by the parent runtime.
- The plugin supplies no CLI, HTTP route, Web Shell control, provider
  discovery, retry policy, or fallback policy. Those are host concerns.

## Source layout

- `plugin.json` is the installable manifest and settings contract.
- `agentic_engine_runtime/` contains seven staged runtime artifacts; the strategy,
  model context framing, and skills helper are worker-only.
- `agentic_engine_plugin/` is repository-only adapter/design material and is
  not copied into the production runtime package.
- `acceptance/adr123-core-baseline.json` is the current Core compatibility
  coordinate.

Branespace discovers plugin directories beneath an explicit source-catalog
root. For local development, stage this repository as:

```text
<catalog-root>/
  agentic_engine/
    plugin.json
    agentic_engine_runtime/
```

## Develop

Run the smallest tests for the behavior being changed. For example:

```bash
BRANESPACE_REPO=/path/to/branespace \
  /path/to/branespace/.venv/bin/python -m unittest \
  tests.test_runtime_provider tests.test_sequential_runtime_provider
```

The function-tool development scenarios use the same explicit Core selection
with `tests.test_function_tool_runtime_provider`. They cover recovery strategy
and exact staged Engine bytes over real v2 IPC with private Core custody. Their
model and tool observations are deterministic; no external model or tool is
contacted.

From the Engine project in the Plugins checkout, run the current deployment
check with an explicit Core and Plugins source catalog.

```bash
BRANESPACE_REPO=/path/to/branespace \
  /path/to/branespace/.venv/bin/python -B scripts/check_development_deployment.py \
  --plugins /path/to/branespace_plugins
```

The check installs Ollama, Context Compaction, and the Engine with the Core
CLI in a temporary home. A fresh Core process verifies the recorded activation.
Runtime inspection then checks the staged Engine revision, its three bound
handlers, and each sequential profile in its manifest. It runs offline.
The frozen source tier below also contains the historical ADR-123 deployment
and predecessor-release assertions against its recorded Core revision.

## Qualify a release

`scripts/verify.py` has two release tiers with explicit test inventories. The
Git checkouts for the Engine, Context Compaction, OpenAI, and Ollama must be clean, including ignored files and bytecode. Each tier checks the exact test count, requires every case to pass, and runs Ruff lint and format checks.

The source tier runs 255 tests against one exact, clean Core checkout. Release qualification
supplies its frozen runtime commit through `--core-commit`. Omitting this option
selects the tested development baseline in `acceptance/adr123-core-baseline.json`.

```bash
BRANESPACE_REPO=/path/to/exact-clean-branespace \
BRANESPACE_OPENAI_PROVIDER_REPOSITORY=/path/to/exact-clean-provider.openai \
BRANESPACE_OLLAMA_PROVIDER_REPOSITORY=/path/to/exact-clean-provider.ollama \
  python3 scripts/verify.py --core-commit "$CORE_RELEASE_COMMIT"
```

The installed-artifact tier runs 19 runtime tests, eight production-harness tests, and one integration test using the real OpenAI and Ollama adapters with local test responses.
The ten verifier self-tests remain in the
source/freeze tier and the focused R&D loop; they do not expand the installed
artifact boundary. The installed tier derives the
`branespace` package root from the selected Python's canonical `purelib`
beneath `sys.prefix`, rejects every Core source-path environment variable, and
proves every loaded `branespace.*` module—including restart-probe modules—came
from beneath that package root.

Core release tooling must materialize a closed contract-data catalog from the
same frozen Core input. Its recursive inventory is exactly:

```text
<catalog>/
  core.agent_runtime/plugin.json
  core.context_assembly/plugin.json
  core.models/plugin.json
  core.tools/plugin.json
```

Those four files are admitted only as inert contract-steward data; no Python
source from that catalog is imported or executed. Run the installed tier with:

```bash
BRANESPACE_AGENTIC_ENGINE_CORE_CONTRACT_CATALOG=/path/to/exact-four-file-catalog \
BRANESPACE_OPENAI_PROVIDER_REPOSITORY=/path/to/exact-clean-provider.openai \
BRANESPACE_OLLAMA_PROVIDER_REPOSITORY=/path/to/exact-clean-provider.ollama \
  /path/to/artifact-venv/bin/python -I -B scripts/verify.py --installed-core
```

The catalog and provider paths may equivalently be supplied with
`--core-contract-catalog`, `--openai-provider-repository`, and
`--ollama-provider-repository`. Each provider path selects its project directory.
Projects may be standalone Git checkouts or the exact `agentic_engine`,
`provider.openai` and `provider.ollama` directories in one shared checkout.
The verifier checks each whole repository before and after execution, while
tests and staging use the selected project paths. The closed Core catalog
must remain outside every plugin repository. Provider staging copies the
manifest and its declared runtime files, including package subdirectories.
The Engine’s declared Context Compaction dependency comes from the exact `context.compaction`
project in the same locked monorepo. For a standalone Engine checkout, supply
`--compaction-provider-repository` or `BRANESPACE_CONTEXT_COMPACTION_REPOSITORY`.
Canonical release tooling separately locks and revalidates the
exact source commits and must preserve the reported catalog digest.

Run `python -I -B scripts/test_verify_project.py` to check the supported Git layouts and the files staged from each project.

The installed verifier produces standalone conformance evidence. Core’s release runner binds that result to the artifact digest and compatibility lock in its qualification receipt.

Run this gate only after focused and integrated development checks pass and
the release candidate is frozen. Prefer a qualification host with no loaded
local LLMs or competing model workload. Core qualification preflight owns any
load-state warning; this plugin harness does not inspect Ollama. An approved
external rehearsal that must share a contended host may set
`BRANESPACE_AGENTIC_ENGINE_TEST_TIMEOUT_MULTIPLIER=5`; the variable may
otherwise be absent or exactly `1`, and no other value is accepted.

For a live Ollama rehearsal, run `scripts/smoke_local_ollama.py --help`. Supply the path to `provider.ollama`, an installed model on a running loopback Ollama service, and the target Core revision with `--core-commit`. The harness stages Context Compaction from the same Plugins checkout. For separate checkouts, pass its path with `--compaction-provider-repository` or `BRANESPACE_CONTEXT_COMPACTION_REPOSITORY`.

## License

This official first-party Branespace plugin is licensed under the **GNU Affero
General Public License, version 3 only** (`AGPL-3.0-only`). See
[`LICENSE`](LICENSE).

## Current limitations

The compatibility profiles do not provide autonomous provider selection,
retries, migration, a generic tool dispatcher, or open-ended computer access.
The sequential profiles support only their closed admitted workflows and exact
available host-bound roles; the v4 conversation profiles add only the typed
`image.generate` and `web.search` operations.

The annotated tag `docs-baseline-2026-08-13` preserves the completed design and
feasibility records removed from the default branch after this production
milestone. Git history is the archive; those records are not current authority.
