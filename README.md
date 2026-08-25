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
