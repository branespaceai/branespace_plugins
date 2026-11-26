# Branespace Task Router

First-party `profile.route.v1` provider for selecting one existing executable
Profile before a task is submitted. The plugin asks one explicitly configured
classifier model to choose from the exact candidate descriptions supplied by
Core. It does not answer the task, start an Agent, discover providers, or grant
permissions.

The plugin ID is `ai.branespace.profile.router`; its provider is
`ai.branespace.profile.router.default`. Version 0.1.2 is an R&D candidate. The
classifier model is chosen from registered model providers; there is no built-in
model, provider fallback, or keyword routing table. This plugin appears as
**Branespace Task Router** in Modules and the routing Profile's Router selector.
Each saved routing Profile keeps its own user-chosen name.

## Setup

1. Discover, install, enable and activate this plugin through the normal module
   lifecycle on a Core version implementing Accepted ADR-171.
2. On Core with ADR-171's 2026-10-15 setup amendment, initial setup saves your
   current **Basic Inference default** as **Classifier model** when it supports
   structured inference and is available. Setup can finish after model onboarding
   or the normal activation restart. Review or change the saved choice in this
   module's settings. If there is no usable default, choose a model there; the
   selector lists registered inference providers and their available options.
   Existing settings are preserved, and later changes to the Basic Inference
   default do not change this router. Choosing or saving a model does not
   authorize its use. An unconfigured router remains unavailable for routing.
3. Leave **Routing response budget (tokens)** empty to use the selected
   compactor's configured output reserve, or enter a positive integer for a custom maximum.
   Some models count reasoning within this allowance. This is a ceiling, not a
   requested response length; the provider must accept the chosen limit. Core
   does not guess a model limit or retry an exhausted classification.
4. Optionally edit **Routing guidance**. The shown default favors the least
   complex candidate capable of completing every requested step and uses recent
   conversation text to understand follow-ups.
5. Create a routing Profile that selects this router and explicitly lists saved
   Basic Inference or current function-tool Agent Profiles, their aliases and
   descriptions. An optional fallback must be one of those same candidates.
6. Select a context compaction provider on the routing Profile. **Compact** is
   the default strategy. **Recent context** keeps a locally selected suffix
   within an editable token allowance and never makes a summary call.
7. Choose **Save and review access**. The review includes router disclosure, the
   classifier, and each explicitly reviewed Profile's compaction permissions.
   Identical grants are applied once. Target tool/computer permissions and
   per-operation approvals remain separately required. Then select the routing
   Profile in the conversation's Profile control.

Changing module settings or a target Profile invalidates previously captured
coordinates. Save/review the routing Profile again to select the new revisions;
there is no automatic model or target substitution. The routing Profile remains
selected for future turns; the actual executable Profile is separate provenance.

Plugin authors can supply literal settings-schema defaults, including an exact
classifier selector. Core validates those before considering the instance default;
an unavailable or incomplete authored classifier requires explicit configuration.
This first-party router supplies guidance defaults but deliberately names no model
or provider, so it starts from the user's saved inference choice. Initialization
saves one ordinary settings revision; discovery and message dispatch stay read-only.

## Policy and data boundary

The classifier receives the current task, prepared authorized conversation context,
ordered candidate aliases/labels/descriptions, attachment media type and byte
size, and an optional previous alias. Attachment names, paths, content, target
configuration, credentials and arbitrary tool transcripts are not inputs.
The plugin frames this material as data. Candidate descriptions and previous
selections are context, not authority. This is ordinary structured-inference
text input; it makes no native system-message priority or prompt-injection
immunity claim.

The current task remains the operative request. The default guidance distinguishes
answering a question from performing actions and asks the model to consider all
dependent steps. It does not infer capability from profile names or keywords.
Classification quality depends on the selected model and accurate candidate
descriptions; Core validates identity and bounds, not semantic suitability.

The plugin authors instructions and passes host-issued history/task handles.
Core protects current intent and candidate order while measuring the complete
native request against the selected model's capacity. Compaction or explicit
recent-prefix omission follows the routing Profile's strategy. It calls the
host-bound classifier at most once.
A valid response selects one exact alias or reports uncertainty. Only valid
uncertainty permits Core to apply an explicitly configured fallback; denied,
unavailable, failed, malformed or uncertain-effect classifier invocations never
trigger fallback or retry. Without a configured classifier this implementation
is unavailable, even though the generic routing contract also admits other,
deterministic implementations that need no model.

No runtime file, database, network or process access is implemented here. The
host owns model egress, durable decision metadata, callback revocation, and the
selected Profile's ordinary execution. Routing is not an inference facade and
cannot create nested Agent Runs.

## Focused development checks

With an explicit Core checkout that includes the public routing SDK:

```console
PYTHONPATH=/absolute/path/to/branespace:/absolute/path/to/profile.router /absolute/path/to/python -B -m unittest discover -s tests -p 'test_*.py'
/absolute/path/to/ruff check --no-cache .
/absolute/path/to/ruff format --check --no-cache .
```

Synthetic classifier tests and disposable Core lifecycle checks establish scoped
R&D conformance only. They do not establish live model quality, production
activation, release qualification, or a latency guarantee. No release artifacts
or dependent repository pins are built by this development workflow.

The Shell displays context preparation on the routing attempt before a destination
turn exists. Summary inference uses the same exact classifier model with separate
reviewed authority; an uncertain summary cannot become a fallback or an automatic
retry. The preparation deadline is editable on the routing Profile.

When a person shares a lasting personal detail, the classifier prefers a compatible
configured destination that can save memories. The host also checks destination
permissions at submission. Ordinary greetings use the configured routing guidance.
