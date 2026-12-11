# AGENTS.md - Salesforce integration

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs: ADR-159 for Agent tools and ADR-160 with its OAuth
   companion, including the 2026-09-28 response-cookie amendment. Read the Core
   `.github/SECURITY.md` before changing trust or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. Research notes and rehearsal scripts are historical input, not
   authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
  `register` declares exactly one public-metadata adapter and nothing else.
- The normalizer is pure. It raises `ValueError` on refusal and never raises
  another exception type for bad input. It never alters a document it admits.
- One connection is exactly one hosted server: the protected resource is an
  exact URL under `https://api.salesforce.com/platform/mcp/v1/`, with one or two
  segments after an optional `sandbox/`, and it equals the discovered endpoint.
  Never admit a namespace ancestor.
- Keep the pairing rule: a `/v1/sandbox/` resource names only
  `https://test.salesforce.com`; every other resource names only
  `https://login.salesforce.com`. Never widen the issuers. Never admit My
  Domain, Experience Cloud or a configurable issuer without an owner decision.
- The scopes the protected resource asks for, from `scopes_supported` or a
  challenge, always include `mcp_api` and never go beyond `mcp_api` and
  `refresh_token`. Core itself adds `offline_access` when background refresh
  is allowed. Authorization and token endpoints are exactly the issuer's
  `/services/oauth2/authorize` and `/services/oauth2/token`.
- The README registers the client with `--default-scope mcp_api
  --allowed-scope mcp_api`. Core names and caps the requested scopes only when
  the registration has a default scope; without one it requests no scopes and
  accepts any grant (found 2026-12-04). With one, a token response whose
  `scope` names anything else fails sign-in (`scope_changed`), so the README's
  Postman pre-check requests exactly the scopes Core will request.
- This plugin never reads, stores or transmits the consumer secret or tokens.
  Core's vault and OAuth ceremony own them; the manifest names only the
  `client_secret` requirement.
- The README's terminal block reads the secret in `(` and `)`, starting with
  `set +x +a; unset SALESFORCE_CONSUMER_SECRET`, in a `read -rs` loop that
  prompts and asks again after an empty line, and hands it to `branespace`
  with the shell's own `printf` on standard input (changed 2026-12-10, after
  the review of 2026-12-07): a shell without bracketed paste, such as macOS's
  bash 3.2, otherwise gave `read` the next pasted line and ran the secret
  pasted afterwards as a command, on screen and into the history. The README
  tells the user to paste the block, press Return and paste the secret only
  when asked. Its second line,
  `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns off job control in
  the block and makes it ignore Control-Z (added 2026-12-10, after reviews the
  same day): a block stopped at the prompt and resumed with `fg` went on
  waiting in `read -rs` with the terminal's echo back on, so a secret pasted
  then showed on the screen. `set +m` comes first because zsh with
  `POSIX_JOBS` leaves job control on in the block, and then refuses the trap
  and ends the block before it asks. `trap - DEBUG` drops a DEBUG trap
  inherited from a bash with `functrace` or `extdebug` (bash-preexec can set
  them): in bash 5.1 and 5.2 (not 5.3) such a trap can give the terminal back
  to the user's shell partway through a block, for example after two outside
  commands (one is not enough). This block runs no outside command or pipeline
  before the read (only `branespace`, after it), so the line is a safeguard
  here: outside commands added before the read could otherwise let the trap
  stop the block. `branespace` runs only when a secret was entered, so
  Control-D at the prompt calls nothing. Since a review of 2026-12-10, the
  loop also asks again after anything that cannot be the secret: with
  Control-Z ignored, `fg` and Return typed at the prompt became the secret,
  and a second paste of the block gave the loop its own lines one by one, so
  the secret pasted next ran as a command. So the loop refuses a value with a
  space, a tab, a quote, a parenthesis, `;`, `$`, `|`, `&`, `<`, `>`, a
  backslash or a backtick, or with fewer than 16 characters (the secret's
  format is not checked), and
  `read -rs SALESFORCE_CONSUMER_SECRET || { SALESFORCE_CONSUMER_SECRET=; break; }`
  drops what a Control-D after a paste without Return hands over. The same
  review added `trap - TSTP` after the loop: in zsh, Control-Z while
  `branespace` ran under the trap left the block neither stopped nor finished.
  A review the same day found a limit of macOS's bash 3.2: once the user's
  shell has run any `trap` naming TSTP, the block's `trap '' TSTP` has no
  effect, and no `trap` form overrides it, so Control-Z at the prompt stops
  the block and after `fg` the secret shows as it is pasted (checked on a pty
  with a fake secret; bash 5 and zsh are not affected). A second paste of the
  block, which ran the trap line in the user's shell, was the block's own way
  into that state, and the check in the loop closes it; the rest is a known
  limit, recorded in the README, which also tells the user that Control-Z does
  nothing at the prompt and Control-C cancels. A review the same day found
  that, with core files on in the user's shell, Control-\ while the block ran
  a command after the read ended its subshell with a core file holding the
  secret in the current folder (seen with bash 5.2 on Linux); `ulimit -c 0` at
  the end of the second line turns core files off for the block and its
  commands. A second review that day found that bash's `TMOUT`, if the user's
  shell sets it, ended the read after that many seconds, and the block then
  ended without a word, leaving the user at the prompt to paste the secret
  there; the line after `trap - TSTP` now prints "Nothing was sent." whenever
  the loop ends without a secret. It also found that the `case` kept a value
  with a control character, such as the Escape that an arrow key sends at the
  hidden prompt, so a wrong secret could be sent; `[:cntrl:]` in its list now
  refuses one. `test_setup.py` pastes the block on a pseudo-terminal in bash
  without bracketed paste (3.2 on macOS; also with a DEBUG trap under
  `functrace` or `extdebug`; with it where bash is 4.4 or later) and in zsh
  with and without bracketed paste and with `POSIX_JOBS`, with LF and CR line
  breaks, once pressing Control-Z at the prompt and typing `fg` before pasting
  the secret, once pasting the block a second time before it, once pressing
  Control-C or Control-D after pasting it, once pressing Control-Z while
  `branespace` runs and, where core files go to the current folder (in a
  container, that depends on the Docker host's core_pattern, which is `core`
  on Docker Desktop), once pressing Control-\ there, with a stand-in for
  `branespace`, and checks the screen, the history and what the stand-in
  receives. That stand-in ignores Control-Z, so only the block's shell stops:
  when a zsh 5.9 subshell and its child both stop, `fg` now and then resumes
  the subshell first, which then spins at full CPU without reaping the child,
  with or without the block's traps (a race in zsh, reproduced every time by
  resuming the subshell before the child; Control-C ends it). The stand-in
  also leaves no core file: Control-\ reaches it too, and of two dumps to
  `core` at once one can fail, which could be the block's. The tests also run
  the block in bash with `TMOUT` set while no secret comes, and check that the
  block then says that nothing was sent. A test keeps the block within 1,024
  bytes: without bracketed paste, macOS's bash 3.2 now and then garbled a
  longer pasted block. After Control-D the block prints "Nothing was sent." on
  a line of its own, and after Control-C nothing; the test looks for that
  line, since the echo of the pasted block shows the words too. Reviews later
  that day found more. The last line ran `branespace` after `&&`, so a block
  that ended without a secret ended with status 1, which closes a shell that
  has `errexit` on; it now runs after `||`, so the block ends with status 0
  then. A secret pasted without Return before bash's `TMOUT` ended the read
  stays on the shell's command line, shown, where Return would run it and keep
  it in the history (checked on a pty with bash 3.2 and 5.2 and a fake secret;
  zsh is not affected), so the README tells the user to drop it with
  Control-C, not Return, and to paste the block again: Control-U would keep it
  in bash's kill ring, from which Control-Y brings it back, even prompts
  later, and Return then runs it into the history (checked the same way).
  Giving `read` a timeout of its own would keep `TMOUT` from ending it, but
  `TMOUT` is an idle-logout control that an administrator sets, often
  read-only, and a terminal left at the hidden prompt for that long, where
  Control-C gives a live shell, is what it exists to prevent, so the block
  leaves it alone. In ksh, `read -rs` shows the line and saves it in the
  history (checked with macOS's ksh 93u+ and a fake secret), so the README
  says that the block is for bash and zsh. After `bg` instead of `fg`, the zsh
  race above can leave the block spinning in the background, where `kill` with
  its job number ends it, as the README now says. In zsh, `ulimit -c 0` lowers
  only the soft limit for core files. The tests now also run the secret lines
  and the end of the input under `errexit` and `nounset`; the DEBUG trap of
  the bash variants appends `$_` and the secret's variable to a file, which
  must exist, and no file but the fake Core's record of its standard input may
  hold the secret (`$_` never holds it in this block, whose `printf` runs in a
  pipeline, but the variable does once read, wherever the block inherits the
  trap and has not dropped it; with extdebug alone, bash 3.2 does not pass the
  trap on); and the stand-in records the soft limit for core files that it
  inherits, which must be 0 although the shell's own is one block where the
  hard limit is unlimited (elsewhere the test skips that check: on hardened
  hosts the hard limit is 0, and raising the soft limit fails): a stand-in
  that turns its own core files off cannot show that the block's `ulimit -c 0`
  reaches `branespace`.
- No typed static-bearer tools and no REST client: ADR-159 v1 excludes them.
  Salesforce's tools arrive only through its hosted MCP server and MCP Gateway.
- A changed connection-type declaration changes `CONNECTION_TYPE_DIGEST`; the
  test recomputes it. Any changed manifest or runtime-artifact byte requires a
  new plugin version.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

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
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

Tests use Salesforce's captured public metadata; none may contact Salesforce or
use real credentials. Never sign in to or create anything in a Salesforce org
from an automated check. Live org checks are manual, on the user's own External
Client App. Report exactly what was and was not run.
