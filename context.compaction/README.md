# Context Compaction

A shared `context.compact.v1` provider for Branespace Basic Inference, Agent and router
Profiles. It selects ordered, settled context for progressive summarization and
uses host-mediated model calls. It contains no private database, model adapter,
network client or cross-plugin runtime import.

Select this provider in the Profile and review its source-retention and summary
model permissions. First-run onboarding selects it for the managed Basic and
Agent Profiles. Summaries remain private in the selected Core database; original
messages and exact coverage remain available there. Summarization uses the
Profile's exact model and may incur additional provider usage.

System → Modules → Context Compaction contains the fallback policy. The initial
unknown-capacity assumption is 32,000 tokens; it is editable. Add a provider ID,
exact model name/router alias and token window to override an unknown model.
Optionally restrict an entry to one connection. A matching connection-specific
entry takes precedence; known provider limits always prevail.

The response reserve, response share, estimate margin and reduction target are
also editable. The default response allowance is capped at both 4,096 tokens and
50% of effective context capacity, so small models retain room for input.
Explicit per-request output limits are validated without silent adjustment.
No fixed message-count or character window chooses history. If protected input
cannot fit, a summary does not reduce context, or an effect has an uncertain
outcome, the operation stops with a typed failure instead of dropping history or
repeating an effect. Core projects progress to HTTP and the Web Shell.

The runtime consumes only operation-scoped handles. Core supplies native request
measurement, source splitting, separately authorized summary inference, exact
coverage validation and atomic publication. Replacing the strategy does not
replace those shared rules. Source bodies are deferred and progressively read
under the editable preparation source budget (initially 32 MiB). This bounds
selected source text per attempt, not total process memory. This is an R&D
implementation verified with disposable homes and native databases. It is not
release qualification. Standard Agent completed native/computer observations use
host-issued settled-result handles; pending or uncertain effects stay protected.

Routing Profiles choose **Compact** (default) or **Recent context**. Recent mode
uses the editable token allowance to select a suffix locally before remote
counting. It records omitted coverage and never invokes a summarizer. The router
and explicitly reviewed destination compaction permissions are presented in one
Save and review access flow. Numerical policy changes invalidate preparation and
cache reuse while preserving unchanged disclosure and retention consent.
