# Branespace public-text link filter

Independent first-party Branespace response-transform plugin. It is kept
outside Core because its concrete transformation behavior has its own release
and compatibility lifecycle.

For local development, pass the parent `branespace_plugins` directory as an
explicit plugin source root. This checkout is not a publishable registry
release until an origin, immutable commit, license, CI, and publication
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
