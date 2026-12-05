# Local Windows computer — R&D candidate

Native one-attempt mechanics for the Accepted ADR-122 Windows CreateProcessW
contract. First-party source is AGPL-3.0-only under the repository LICENSE.

Version 0.1.4 supports a normal desktop launch by a member of the local Administrators group.
Core and the provider independently verify the non-elevated interactive token.
Version 0.1.3 added an optional Windows PowerShell Desktop profile. The provider
reads the inbox executable under the native Windows system directory, verifies
its PE product metadata, and identifies the observed bytes by SHA-256. Discovery
starts no process. Core binds the exact path, revision and dialect to the
selected resource. If the inbox image is unavailable, the resource can still
serve explicit executable requests.

Earlier direct-executable R&D covered Core startup, installation, activation,
command approval, execution and restart on the native test host. The same lifecycle
passed after acquisition from a disposable TUF-signed HTTP repository, including
offline receipt reconciliation and two fresh approvals in the real Windows
console.

The runner passes an explicit application path and Core's MSVCRT command-line
renderer to CreateProcessW, provides EOF stdin and a sealed environment, and
retains bounded binary stream prefixes. Exactly three standard handles are
inherited. A kill-on-close Job is attached atomically during creation, with a
final cancellation/deadline sample immediately before creation. Termination
uses retained process/Job handles. Ambiguous dispatch remains unknown without
retry; Job cleanup does not establish hostile-process containment.

Native R&D tests ran as an ordinary user on Windows Server 2025 Standard,
build 26100, x86-64, CPython 3.14.8. They cover literal argument transport,
binary output, EOF, nonzero exit, definite launch failure, cancellation before
and during execution, deadline, exact output prefixes, post-creation failure,
and parent death observed through a duplicated exact child handle. Five further
native integration cases stage the actual provider bytes and execute through
Core, check operation-specific cancellation and deadline, and refuse replay
after worker death or a completed invocation. These 19 provider tests passed.
Registration accepts final, non-debug, GIL-enabled 64-bit CPython 3.14 on
Windows NT workstation and server editions. It checks the interpreter ABI,
the native machine, and the current user's process token. It prepares and
closes an anonymous kill-on-close Job, three standard pipes, and the exact
handle and Job attribute list. Registration starts no child process. An
unavailable primitive or unsupported principal closes registration. The
machine's actual NT release, build and product type stay in the computer
resource used by Core for each operation. Windows reports its base build
here, so cumulative updates within that build can share the same identity.

Open Branespace normally from your Windows desktop for local computer tasks. The provider
checks its token whenever it resolves the resource.

Core separately owns native supervision, private artifact and Registry custody,
selected-storage bootstrap, approval and durable provenance. Downloaded bytes,
installation and activation grant no execution authority. The integrated
rehearsal verifies denial before approval, refusal of replay, durable terminal
results, and stable selection with a new transient reference after remount.
It uses ephemeral signing keys and a disposable selected SQLite database;
it does not establish production evidence or another storage adapter's support.

Use a disposable Python environment in which the matching Core source remains
importable with `python -I` (for example, an editable Core installation). The
supervisor's isolated worker ignores PYTHONPATH. From this project, expose the
provider source to the test runner and run the focused checks in PowerShell:

```powershell
$env:PYTHONPATH = (Resolve-Path '.\plugins\provider.computer.local_windows').Path
python -I -c "import branespace"
python -B -m unittest discover -s tests/windows -p "test_windows_*.py" -v
```

For Core's native lifecycle, set BRANESPACE_COMPUTER_PLUGIN_ROOT to this project's
absolute plugins directory and run from the matching Core source environment:

```text
python -B -m unittest tests.system.computer.windows.test_registry_lifecycle -v
python -B -m tests.system.computer.windows.rehearse_console --interactive --registry
```

The interactive run requires a foreground classic console with all three
standard handles attached and two separately typed approval phrases. Redirected
streams, pseudoconsoles, stale input and lost console custody fail closed.
Native tests skip on other operating systems. Full Windows onboarding still
needs credential-vault, Agent, workspace/skills and Web Shell work. The existing
exhaustive macOS verifier remains unchanged and was not used for this candidate.
