# AGENTS.md — HubSpot integration

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs: ADR-159 for Agent tools and ADR-160 with its OAuth
   companion, including the 2026-09-28 response-cookie amendment. Read the Core
   `.github/SECURITY.md` before changing trust or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The original demo is historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
  `register` declares exactly one public-metadata adapter and nothing else.
- The normalizer is pure. It admits only HubSpot's own protected resource,
  issuer and endpoints under `https://mcp.hubspot.com`. Never widen it to other
  hosts, make the issuer configurable, or alter a document it admits.
- This plugin never reads, stores or transmits the client secret or tokens.
  Core's vault and OAuth ceremony own them; the manifest names only the
  `client_secret` requirement.
- The README's terminal block reads the secret in `(` and `)`, starting with
  `set +x +a; unset HUBSPOT_CLIENT_SECRET`, in a `read -rs` loop that prompts
  and asks again after an empty line, and hands it to `branespace` with the
  shell's own `printf` on standard input (changed 2026-12-10, after the review
  of 2026-12-07): a shell without bracketed paste, such as macOS's bash 3.2,
  otherwise gave `read` the next pasted line and ran the secret pasted
  afterwards as a command, on screen and into the history. The README tells
  the user to paste the block, press Return and paste the secret only when
  asked. Its second line, `set +m; trap '' TSTP; trap - DEBUG`, turns off job
  control in the block and makes it ignore Control-Z (added 2026-12-10, after
  reviews the same day): a block stopped at the prompt and resumed with `fg`
  went on waiting in `read -rs` with the terminal's echo back on, so a secret
  pasted then showed on the screen. `set +m` comes first because zsh with
  `POSIX_JOBS` leaves job control on in the block, and then refuses the trap
  and ends the block before it asks. `trap - DEBUG` drops a DEBUG trap
  inherited from a bash with `functrace` or `extdebug` (bash-preexec can set
  them): in bash 5.1 and 5.2 (not 5.3) such a trap can give the terminal back
  to the user's shell partway through a block, for example after two outside
  commands (one is not enough). This block runs no outside command or pipeline
  before the read (only `branespace`, after it), so the line is a safeguard
  here: outside commands added before the read could otherwise let the trap
  stop the block. `branespace` runs only when a secret was entered, so
  Control-D at the prompt calls nothing. `test_setup.py` pastes the block on a
  pseudo-terminal in bash without bracketed paste (3.2 on macOS; also with a
  DEBUG trap under `functrace` or `extdebug`) and in zsh with and without
  bracketed paste and with `POSIX_JOBS`, with LF and CR line breaks, once
  pressing Control-Z at the prompt and once Control-C after pasting the
  secret, with a stand-in for `branespace`, and checks the screen, the history
  and what the stand-in receives.
- No typed static-bearer tools and no REST client: ADR-159 v1 excludes them.
  HubSpot's tools arrive only through its MCP server and MCP Gateway.
- A changed connection-type declaration changes `CONNECTION_TYPE_DIGEST`; the
  test recomputes it. Any changed manifest or runtime-artifact byte requires a
  new plugin version.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
```

Tests use HubSpot's captured public metadata; none may contact HubSpot or use
real credentials. Live account checks are manual, on the user's own HubSpot
connector. Report exactly what was and was not run.
