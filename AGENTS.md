# Branespace Task Router

This is a standalone `profile.route.v1` provider under Core's Accepted ADR-171.
The Core ADR register is the architecture authority. Read the manifest, affected
runtime/tests and README before changing this plugin.

- Keep classification policy and instructions here; Core owns exact candidate
  Profiles, grants, disclosure, decision custody and ordinary execution.
- Use only the public plugin SDK and the supplied one-attempt classifier callback.
  No concrete provider/Engine imports, discovery, private Core APIs, SQL, network,
  process, filesystem, secret or durable-state effects in runtime code.
- Preserve all admitted current task/context text and ordered candidate metadata.
  Never silently truncate input or disclose attachment bytes/configuration.
- Propagate classifier denial, failure, malformed or unknown outcomes. Only a
  valid uncertain response permits the host's explicitly configured fallback.
- Do not hardcode models, infer permission, execute a target, or retry a child.
- Default to R&D: Python 3.14, unittest and Ruff; focused disposable checks only.
  No release repins/builds or qualification without explicit authorization.
