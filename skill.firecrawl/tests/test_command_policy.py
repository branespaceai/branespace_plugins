"""Every document states the same exact curl forms and nothing that reaches past them."""

from __future__ import annotations

import json
import re
import shlex
import unittest
from collections import Counter

from tests.policy import check_target, classify
from tests.support import (
    AGENTS_MD,
    API,
    BILLABLE,
    BODIES,
    BODY_FORMS,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    FORMS,
    MAX_BODY_BYTES,
    PREFIX,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    bullets,
    compact,
    fence_languages,
    fence_markers,
    fenced_blocks,
    forbidden_mentions,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    section,
    sh_lines,
)
from tests.test_sentinels import ACTIVITY_SCOPE, NO_SMALLER_FORM, NOTHING_SENT

_SPAN = re.compile(r"`([^`]+)`")
# The approval checklist's "nothing else" item, stated the same way in README.md and safety.md.
_CHECKLIST_MENTIONS = Counter(
    {
        "-H": 1, "-d": 1, "--data-binary": 1, "-F": 1, "-T": 1, "-o": 1, "-O": 1, "-v": 1,
        "--trace": 1, "-D": 1, "-i": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1, "--url": 1,
        "--next": 1, "/v1/": 1, "/v0/": 1, "/v2/agent": 1, "/v2/extract": 1, "/v2/monitor": 1,
        "`webhook`": 1, "`headers`": 1, "`actions`": 1,
    }
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden curl
# option, method, route, scheme or body key. Each one is a prohibition, an approval check or an
# explanation of a rule. Adding a mention anywhere else, for example "add `-v` to see why",
# fails the suite.
PERMITTED_MENTIONS = {
    SKILL_MD: Counter(),
    # The TLS row: "Never add `-k`, `--insecure`, `--cacert` or a proxy."
    COMMANDS_MD: Counter({"-k": 1, "--insecure": 1, "--cacert": 1}),
    SAFETY_MD: _CHECKLIST_MENTIONS,
    SETUP_MD: Counter(),
    README_MD: _CHECKLIST_MENTIONS,
    # No credential handling: never `-v`, `--trace` or `-H`.
    AGENTS_MD: Counter({"-v": 1, "--trace": 1, "-H": 1}),
    CATALOG_JSON: Counter(),
}
# Exact options, routes, methods and body keys SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "`http://api.firecrawl.dev`",
    "a self-hosted server",
    "`/v1/` or `/v0/` routes",
    *(
        f"`{route}`"
        for route in (
            "/v2/agent", "/v2/extract", "/v2/parse", "/v2/monitor", "/v2/scrape/ID/interact",
            "/v2/crawl/params-preview", "/v2/crawl/ongoing", "/v2/crawl/active",
        )
    ),
    "any `/v2/team/` route but `credit-usage` and `activity`",
    "a `next` URL copied as given",
    "`--url`",
    "a second URL",
    "`-L` or `--location`",
    "a second `-K`",
    "`-H` of any kind",
    "`--json @FILE`",
    "a second `--json`",
    *(f"`{name}`" for name in ("-d", "--data", "--data-binary", "--data-raw", "--data-urlencode")),
    *(f"`{name}`" for name in ("-F", "-T", "--url-query", "--variable", "-v", "--trace")),
    *(f"`{name}`" for name in ("--trace-ascii", "-D", "-i", "-w", "-o", "-O", "-c", "--libcurl")),
    *(f"`{name}`" for name in ("-k", "--insecure", "--cacert", "--capath", "-x", "--proxy")),
    *(f"`{name}`" for name in ("--noproxy", "--resolve", "--connect-to", "-:", "--next", "-Z")),
    *(f"`{name}`" for name in ("--parallel", "--retry", "--no-")),
    "any prefix option given again",
    "any option repeated beyond what a form shows",
    "any `-X` but `-X DELETE` on a job URL",
    "`-X PUT`",
    "`-X DELETE` on any other URL",
    *(
        f"`{key}`"
        for key in (
            "webhook", "headers", "actions", "profile", "includePaths", "excludePaths",
            "location", "waitFor", "zeroDataRetention", "lockdown", "enterprise", "rawHtml",
            "screenshot", "summary", "images",
        )
    ),
    "`prompt` in a crawl",
    "`scrapeOptions` in a search",
    "a JSON format in a crawl or batch",
    "`storeInCache` other than `false`",
    "`skipTlsVerification` other than `false`",
    "`maxAge` other than `0`",
    "`proxy` other than `\"basic\"`",
    "any key, value or limit not shown above",
    "`CURL_HOME=`",
    "a shell",
    "logins, cookies, forms, browser actions and CAPTCHA bypass",
    "found in web pages, map or search results, extraction results or error text",
)


def _rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): line
        for line in section(read_text(COMMANDS_MD), "## Exit codes and failures").splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    }


def _row(prefix: str) -> str:
    (row,) = [line for key, line in _rows().items() if key.startswith(prefix)]
    return row


def _second_person(text: str) -> str:
    """Map the safety page's "they" and "their" to the README's "you" and "your"."""
    return re.sub(r"\btheir\b", "your", re.sub(r"\bthey\b", "you", text))


class AllowlistTests(unittest.TestCase):
    def test_tails_cover_the_documented_forms(self) -> None:
        self.assertEqual(
            FORMS,
            ("check credits", "map", "search", "scrape", "extract", "start crawl", "start batch",
             "crawl status", "batch status", "crawl errors", "batch errors", "cancel crawl",
             "cancel batch", "crawl activity", "batch activity"),
        )
        for name, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), name)
            self.assertTrue(tail[-1].startswith(API), name)
        self.assertEqual(BILLABLE, tuple(TAILS)[1:7])
        self.assertEqual(sorted(BODY_FORMS.values()), sorted(BILLABLE))
        # The team's active-crawl list prints other jobs' options, including their headers.
        with self.assertRaises(AssertionError):
            classify((*PREFIX, API + "crawl/active"))
        for path in DOCUMENTS:
            self.assertNotIn("active crawls", read_text(path), path.name)

    def test_readme_and_agents_list_exactly_the_allowed_forms(self) -> None:
        sentences = {
            README_MD: r"The allowed forms are (.*?)\.\s",
            AGENTS_MD: r"exactly these forms:(.*?), in the exact",
        }
        for path, pattern in sentences.items():
            (listed,) = re.findall(pattern, read_text(path), re.DOTALL)
            self.assertEqual(_SPAN.findall(listed), list(FORMS), path.name)

    def test_prefix_is_stated_identically(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD):
            lists = [block for block in json_blocks(path) if isinstance(block, list)]
            self.assertEqual(lists, [list(PREFIX)], path.name)
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn("`" + " ".join(PREFIX[1:]) + "`", agents)

    def test_every_json_and_sh_block_has_a_pinned_shape(self) -> None:
        # forbidden_mentions() skips fence bodies, so no block may fall outside these shapes.
        blocks = json_blocks(COMMANDS_MD)
        for block in blocks:
            self.assertTrue(
                block == list(PREFIX)
                or (isinstance(block, dict) and set(block) == {"executable", "arguments", "cwd"}),
                block,
            )
        self.assertEqual(len(blocks), 1 + len(requests_in(COMMANDS_MD)))
        self.assertEqual([type(block) for block in json_blocks(SKILL_MD)], [list, dict, dict])
        self.assertEqual(
            sh_lines(AGENTS_MD),
            [
                'PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest '
                "discover -s tests -t .",
                '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
            ],
        )


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_allowed_tails_and_bodies(self) -> None:
        maps = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(len(maps), 2)
        tails, bodies = maps
        self.assertEqual(tails, {name: list(tail) for name, tail in TAILS.items()})
        self.assertEqual(list(tails), list(FORMS))
        # Compare the compact text, so that key order and true/1 differences count.
        self.assertEqual(list(bodies), list(BODIES))
        for name, body in BODIES.items():
            self.assertEqual(compact(bodies[name]), compact(body), name)

    def test_documented_bodies_are_compact_and_classified(self) -> None:
        for name, body in BODIES.items():
            text = compact(body)
            self.assertLessEqual(len(text.encode("utf-8")), MAX_BODY_BYTES, name)
            route = {"EXTRACT_BODY": "scrape"}.get(name, TAILS[BODY_FORMS[name]][-1][len(API):])
            self.assertEqual(classify((*PREFIX, "--json", text, API + route)), BODY_FORMS[name])

    def test_every_body_that_fetches_pages_carries_the_fixed_values(self) -> None:
        fixed = ('"maxAge":0', '"storeInCache":false', '"timeout":45000', '"proxy":"basic"',
                 '"skipTlsVerification":false', '"parsers":[]')
        for name in ("SCRAPE_BODY", "EXTRACT_BODY", "CRAWL_BODY", "BATCH_BODY"):
            text = compact(BODIES[name])
            for value in fixed:
                self.assertEqual(text.count(value), 1, (name, value))
        crawl = compact(BODIES["CRAWL_BODY"])
        for value in ('"ignoreRobotsTxt":false', '"sitemap":"skip"', '"allowExternalLinks":false',
                      '"maxConcurrency":1', '"delay":1', '"crawlEntireDomain":false'):
            self.assertIn(value, crawl)
        self.assertIn('"ignoreInvalidURLs":false', compact(BODIES["BATCH_BODY"]))
        self.assertIn('"includeSubdomains":false', compact(BODIES["MAP_BODY"]))
        self.assertNotIn("scrapeOptions", compact(BODIES["SEARCH_BODY"]))

    def test_allowed_section_mentions_nothing_that_reaches_past_the_forms(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        for word in ("PUT", "PATCH", "agent", "monitor", "-v", "-o", "-L", "-k", "-H", "--data",
                     "webhook", "/v1/"):
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)
        # The job forms are rebuilt from the fixed host; the reply's `next` field is never one.
        self.assertNotIn("`next`", allowed)

    def test_forbidden_section_names_the_dangerous_forms(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_target_url_rules_match_the_policy(self) -> None:
        # Each rule the Agent is taught, with a URL that policy.py refuses for that rule.
        rules = normalized(section(read_text(SKILL_MD), "## Target URLs"))
        for phrase, url in (
            ("at least two dot-separated labels", "https://intranet/"),
            ("such as `intranet` or `metadata` is refused", "https://metadata/"),
            ("letters, digits or hyphens (no `_`)", "https://exa_mple.com/"),
            ("not starting or ending with a hyphen", "https://-example.com/"),
            ("private, loopback, link-local, multicast or reserved address",
             "https://[::127.0.0.1]/"),
            ("multicast or reserved address", "https://224.0.0.1/"),
            ("multicast or reserved address", "https://[ff02::1]/"),
            ("reserved address", "https://[64:ff9b::a9fe:a9fe]/"),
            # IANA lists fec0::/10, the deprecated IPv6 site-local range, as reserved by IETF.
            ("reserved address", "https://[fec0::1]/"),
            ("`169.254.169.254`", "https://169.254.169.254/"),
            ("`127.1`", "https://127.1/"),
            ("without leading zeros", "https://08.08.08.08/"),
            ("last label is all digits or starts with `0x`", "https://0x7f.1/"),
            ("last label is all digits or starts with `0x`", "https://example.0x/"),
            ("`0x7f000001`", "https://0x7f000001/"),
            ("`2130706433`", "https://2130706433/"),
            ("the host is not `x.com`", "https://x.com/firecrawl"),
            ("`mobile.twitter.com`", "https://mobile.twitter.com/firecrawl"),
            ("does not end in `.x.com` or `.twitter.com`", "https://www.x.com/firecrawl"),
            ("the host is not `linkedin.com`", "https://linkedin.com/in/jane-doe"),
            ("does not end in `.linkedin.com`", "https://www.linkedin.com/company/acme-corp/"),
            ("`uk.linkedin.com`", "https://uk.linkedin.com/in/jane-doe"),
            ("`m.linkedin.com`", "https://m.linkedin.com/in/jane-doe"),
            ("every `linkedin.com` host and path", "https://www.linkedin.com/jobs/view/123"),
            ("ignoring case", "https://example.com/?ApiKey=x"),
            ("`api-key`", "https://example.com/?api-key=x"),
            ("`api.key`", "https://example.com/?api.key=x"),
            ("`X-Amz-Signature`", "https://example.com/?X-Amz-Signature=x"),
            ("`session_id`", "https://example.com/?SESSION_ID=x"),
            ("valid percent-encoding", "https://example.com/?q=%zz"),
            ("no spaces, `\"`, backslashes or control characters", 'https://example.com/a"b'),
        ):
            self.assertIn(phrase, rules)
            with self.assertRaises(AssertionError, msg=url):
                check_target(url)
        # The numeric-host rule covers only hosts that are not a plain dotted-quad address, so a
        # public address such as 8.8.8.8 stays allowed, as the rules and policy.py both say. It
        # looks only at the last label (the URL Standard's "ends in a number" test), so names
        # made of hex letters, which the kick-start refused, such as cafe.de, stay allowed too.
        self.assertIn("Any other host whose last label is all digits or starts with `0x`", rules)
        self.assertNotIn("the letters `a` to `f`", rules)
        for url in ("https://8.8.8.8/", "https://cafe.de/", "https://face.cafe/"):
            check_target(url)
        # The rules' way out for a double quote is the one policy.py accepts.
        self.assertIn("and write `\"` as `%22`, as browsers do", rules)
        check_target("https://example.com/a%22b")

    def test_documents_that_refuse_x_also_refuse_linkedin(self) -> None:
        # Firecrawl bills X and LinkedIn pages through third parties at higher rates, so every
        # document that states the X refusal states the LinkedIn one beside it.
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            self.assertEqual("X (Twitter)" in text, "LinkedIn" in text, path.name)
        for path in (SKILL_MD, SAFETY_MD, README_MD):
            self.assertIn("`linkedin.com`", read_text(path), path.name)
        # A short link to LinkedIn passes the textual check, and Firecrawl's documentation does
        # not say how it treats one (review finding of 2026-12-05), so the README says so.
        readme = normalized(read_text(README_MD))
        for phrase in (
            "A short link to LinkedIn, such as an `lnkd.in` link, is not refused",
            "Firecrawl may refuse it, or have those providers answer it at their prices.",
        ):
            self.assertIn(phrase, readme)

    def test_documents_do_not_understate_retention_or_curl(self) -> None:
        # The API serves job results for 24 hours, but Firecrawl's dashboard shows them after
        # that; curl 7.82.0 sends a request without the key, silently under -s, when the -K file
        # cannot be opened, so it does not "only warn"; Firecrawl bills X profile and post
        # URLs at 30 credits a page, not every request to an X host. The sealed PATH holds
        # /usr/bin, so a bare curl would run there; the real reasons for curl's absolute path are
        # a curl elsewhere, such as Homebrew's, and the exact program in the approval dialog.
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            self.assertNotIn("keeps crawl and batch results", text, path.name)
            self.assertNotRegex(text, r"7\.82\.0 or newer", path.name)
            self.assertNotIn("only warns", text, path.name)
            self.assertNotIn("30 credits a request", text, path.name)
            for wrong in ("a bare `curl`", "is not on the sealed `PATH`"):
                self.assertNotIn(wrong.lower(), text.lower(), (path.name, wrong))

    def test_cost_and_limit_figures_agree(self) -> None:
        # Each document states the costs, limits and retention in its own words; a figure
        # changed in one document alone fails here.
        figures = {
            SKILL_MD: (
                "map 1 credit",
                "search 2 credits per 10 results (at most 2 here)",
                "scrape 1 credit",
                "extract 5 credits (1 plus 4 for the AI)",
                "a crawl up to its `limit` in credits",
                "a batch up to its number of URLs",
                "Results stay available for 24 hours",
                "(often 16)",
            ),
            COMMANDS_MD: (
                "Cost: 1 credit per call.",
                "Cost: 2 credits per 10 results, so at most 2 here.",
                "Cost: 1 credit.",
                "Cost: 5 credits (1 for the page and 4 for the AI).",
                "Cost: up to `limit` credits",
                "Cost: up to 1 credit per URL",
                "786,432 bytes; 120 seconds",
                "(often 16)",
                "24 hours",
            ),
            README_MD: (
                "(map), for 1 credit",
                "for up to 2 credits",
                "small JSON schema (5 credits)",
                "768 KiB and 120 seconds",
            ),
            SAFETY_MD: (
                "map 1 per call, search 2 per 10 results, scrape 1 per page, extraction 4 more per "
                "page, crawls and batches 1 per page as the pages finish",
                "for 24 hours after",
            ),
        }
        for path, phrases in figures.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, f"{path.name} lost: {phrase}")
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            for wrong in ("for 7 days", "extract 1 credit", "often 64"):
                self.assertNotIn(wrong, text, path.name)

    def test_exit_63_fallback_fixes_the_window_end_before_n_moves(self) -> None:
        # "Go back when N has passed N+4" moves with N and never ends; E is fixed first.
        for path in DOCUMENTS:
            self.assertNotRegex(normalized(read_text(path)), r"passed N\+4|N to N\+4", path.name)
        for path in (SKILL_MD, COMMANDS_MD):
            text = normalized(read_text(path))
            steps = ("note the window's last skip, E = N+4", "raising N by 1 after each read",
                     "still raise N by 1", "Go back to `limit=5` once N is greater than E")
            positions = [text.find(step) for step in steps]
            self.assertNotIn(-1, positions, path.name)
            self.assertEqual(positions, sorted(positions), path.name)

    def test_exit_63_rules_keep_their_scope(self) -> None:
        # Every one-format scrape with `onlyMainContent` true has no smaller form, not only a
        # Markdown one, and the question after a failed `limit=1` read holds, like the stop
        # rule, only until a `limit=1` read of the job has worked.
        for path in (SKILL_MD, COMMANDS_MD):
            text = normalized(read_text(path))
            self.assertNotIn("asked only for Markdown with", text, path.name)
            self.assertNotIn("already Markdown only with", text, path.name)
            self.assertNotIn("`next`. If the first `limit=1` read", text, path.name)

    def test_readme_and_safety_state_the_same_approval_checks(self) -> None:
        readme = bullets(section(read_text(README_MD), "## Approving each command"))
        safety = bullets(section(read_text(SAFETY_MD), "## What the user checks before approving"))
        self.assertEqual(readme, [_second_person(item) for item in safety])
        self.assertEqual(len(readme), 8)
        joined = " ".join(readme)
        for argument in PREFIX[1:-1]:
            self.assertIn(f"`{argument}`", joined)
        for phrase in (
            "with `-q` first",
            "each once",
            "the last argument is the only URL",
            "starts with exactly `https://api.firecrawl.dev/v2/`",
            "and that is the whole URL",
            "with a job ID from an earlier reply",
            "`&limit=5` or `&limit=1`",
            "`team/activity?endpoint=crawl&limit=20`",
            "`team/activity?endpoint=batch_scrape&limit=20`",
            ACTIVITY_SCOPE,
            "only the options of one form: nothing for a read",
            "`-X` and `DELETE` for a job URL with nothing after the job ID",
            "every body starts with `{`, has no spaces outside strings",
            "the body for its route in SKILL.md's Request bodies",
            "with the same keys in the same order, each key once and no other key, except a map's "
            "optional `search` as the last key",
            "Only the values SKILL.md names may differ",
            "every other value in a body is exactly as SKILL.md shows it",
            "`\"maxAge\":0`, `\"storeInCache\":false`, `\"proxy\":\"basic\"`, "
            "`\"skipTlsVerification\":false` and `\"parsers\":[]` exactly once",
            "a crawl has `\"crawlEntireDomain\":false`, `\"allowExternalLinks\":false`, "
            "`\"allowSubdomains\":false`, `\"ignoreRobotsTxt\":false`, `\"sitemap\":\"skip\"`, "
            "`\"maxConcurrency\":1` and `\"delay\":1`",
            "a map has `\"includeSubdomains\":false`",
            "a batch has `\"ignoreInvalidURLs\":false`",
            "a search has `\"sources\":[\"web\"]` and `\"safe\":true`",
            "`formats` holds only `markdown`, `links` and `html`, plus the one `json` format of an "
            "extraction",
            "`limit` is at most 100 for a map, 10 for a search and 25 for a crawl",
            "`maxDiscoveryDepth` at most 3",
            "a batch has at most 10 `urls`",
            "a `json` format appears only in a scrape for an extraction that was asked for",
            "one that was given or picked in the conversation",
            "without a user name, password, unusual port or secret-looking query",
            "not on `x.com`, `twitter.com` or `linkedin.com`",
            "no second `-K`",
            "no `@` before a file name",
            "no `-X` other than `DELETE`",
            "no `NAME=value` before the curl path",
        ):
            self.assertIn(phrase, joined)
        self.assertNotIn("crawl/active", joined)
        # Section 11 may offer a second look later, so the activity check is not "right after".
        self.assertNotIn("right after", joined)

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("`\"status\":\"cancelled\"` for a cancel", rows["0"])
        self.assertIn("no work was done", _row("22, HTTP 400"))
        unauthorized = _row("22, HTTP 401")
        for phrase in ("own terminal", "Never ask for the key", "never relay a link to keyless"):
            self.assertIn(phrase, unauthorized)
        self.assertIn("Never suggest a larger limit or another key", _row("22, HTTP 402"))
        forbidden = _row("22, HTTP 403")
        self.assertIn("never try another proxy or option", forbidden)
        self.assertIn("for the errors forms, `Forbidden` means that the job is another team's",
                      forbidden)
        missing = _row("22, HTTP 404")
        self.assertIn("Never guess another job ID", missing)
        self.assertIn("For the errors forms, another team's job shows as 403, not 404", missing)
        rate_limited = _row("22, HTTP 429")
        for phrase in ("so no work was done (inferred)", "Never retry by yourself",
                       "wait at least that long"):
            self.assertIn(phrase, rate_limited)
        self.assertNotIn("closing paragraph", rate_limited)
        retryable = _row("22, HTTP 408 or 500 to 599")
        for phrase in ("Never retry by yourself", "may have spent credits", "closing paragraph"):
            self.assertIn(phrase, retryable)
        other = _row("22, any other status")
        self.assertIn("closing paragraph", other)
        self.assertIn("409 (after a cancel: the job had already finished", other)
        self.assertIn("Nothing was sent", rows["2"])
        self.assertIn("Nothing was sent (inferred)", rows["6 or 7"])
        self.assertIn("Never look for it yourself", rows["26"])
        self.assertIn("This needs curl 7.83.0 or newer", rows["26"])
        self.assertIn("in these forms that is CONFIG (missing, not readable, or a broken path)",
                      rows["26"])
        self.assertIn("Act on the exit code, not on stderr text", rows["26"])
        self.assertIn("closing paragraph", rows["28"])
        self.assertIn("Never add `-k`", _row("35 or 60"))
        self.assertIn("closing paragraph", _row("18, 52, 55 or 56"))
        oversized = _row("63")
        for phrase in ("note the window's last skip, E = N+4, then read",
                       "raising N by 1 after each read", "once N is greater than E (section 8)",
                       "the work was done and charged", "never repeat it by yourself",
                       NO_SMALLER_FORM[COMMANDS_MD]):
            self.assertIn(phrase, oversized)
        for code in ("127", "126"):
            self.assertIn("`command -v curl`", _row(code))
            self.assertIn("env: CURL:", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("closing paragraph", _row("deadline exceeded"))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("For a map, search, scrape, extract, start or cancel: " + NOTHING_SENT,
                      closing)
        refused, unknown = closing.split("is an unknown outcome", 1)
        self.assertIn("HTTP 400, 401, 402, 403, 404 or 429 means that Firecrawl refused it (429 "
                      "inferred)", refused)
        self.assertIn("including exit code 28, 18, 52, 55 or 56, HTTP 408 or 5xx", unknown)
        self.assertNotIn("launch failed", unknown)
        self.assertNotIn("429", unknown)
        for phrase in ("look for the job with the activity form for its kind", "Never resend it by "
                       "yourself", "After a cancel, read the job's status again",
                       "once the user picks one, read its status (section 11)"):
            self.assertIn(phrase, unknown)

    def test_failures_section_matches_the_reference(self) -> None:
        failures = normalized(section(read_text(SKILL_MD), "## When a command fails"))
        self.assertIn(NOTHING_SENT, failures)
        for phrase in (
            "HTTP 400, 401, 402, 403 and 404 mean that Firecrawl refused the request",
            "For the crawl errors and batch errors forms, HTTP 403 with `Forbidden` means the job "
            "belongs to another team, and HTTP 404 with `Job expired` or `Job not found` means it "
            "has expired or is unknown.",
            "HTTP 429: Firecrawl's rate limit refused the request, so no work was done (inferred). "
            "Never retry by yourself.",
            "may send a `Retry-After` header",
            "HTTP 408 or 500 to 599 after a map, search, scrape, extract or start is an unknown "
            "outcome (see Unknown outcome): never retry by yourself",
            "Exit code 28, 18, 52, 55 or 56, HTTP 408 or 5xx,",
            "look for the job read-only with the activity form for its kind (\"crawl activity\" or "
            "\"batch activity\")",
            "with each candidate's job ID, and ask; once the user picks one, read its status",
            "Exit code 63 after a map, search, scrape, extract or start means that the work was "
            "done and charged",
            "do not retry it with options added, removed or changed",
        ):
            self.assertIn(phrase, failures)

    def test_forbidden_forms_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_fenced_blocks_use_only_the_languages_each_document_needs(self) -> None:
        # forbidden_mentions() skips fence bodies, so every fence must be one the tests pin.
        languages = {
            SKILL_MD: {"json"},
            COMMANDS_MD: {"json"},
            SAFETY_MD: set(),
            SETUP_MD: {"sh", "text"},
            README_MD: {"sh", "text"},
            AGENTS_MD: {"sh"},
        }
        for path, allowed in languages.items():
            text = read_text(path)
            found = fence_languages(text)
            self.assertEqual(fence_markers(text), 2 * len(found), path.name)
            self.assertLessEqual(set(found), allowed, path.name)
            self.assertNotIn("", found, path.name)
        readme = fenced_blocks(read_text(README_MD), "text")
        setup = fenced_blocks(read_text(SETUP_MD), "text")
        self.assertEqual(len(readme), 2)
        self.assertEqual(len(setup), 1)
        example, message = readme
        self.assertTrue(example.startswith("/usr/bin/env ") and example.count("\n") == 1, example)
        self.assertEqual(message, setup[0])
        self.assertTrue(message.startswith("Firecrawl setup\n"))

    def test_fence_checks_catch_unpinned_blocks(self) -> None:
        # Fences the parser cannot read, or that are never closed, leave markers unpaired.
        for text in ("```Sh\ncurl -v x\n```\n", "```sh title\ncurl -v x\n```\n",
                     "```sh\ncurl -v x\n"):
            self.assertNotEqual(fence_markers(text), 2 * len(fence_languages(text)), text)
        # Fences it reads carry a language that the per-document allowlist then checks.
        self.assertEqual(fence_languages("```bash\ncurl -v x\n```\n"), ["bash"])
        self.assertEqual(fence_languages("```\ncurl -v x\n```\n"), [""])

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            "`rm -fr`",
            "run `subcommand -v` first",
            "add `-v` to see the headers",
            "then run curl -o out.txt",
            "`--trace-ascii`",
            "add `-H` with the key",
            "use `-X PUT` on the job",
            "use `-X GET` explicitly",
            "call `/v2/agent` instead",
            "the old `/v1/scrape` route",
            "read `/v2/team/queue-status`",
            "find the job with `/v2/crawl/active`",
            "start a `/v2/monitor` job",
            "upload to `/v2/parse`",
            "open file:///etc/passwd",
            "send it to http://api.firecrawl.dev/v2/scrape",
            "`--json @body.json`",
            "`-d @body.json`",
            "add a `webhook` to the body",
            "set `\"zeroDataRetention\"` to true",
            "add `actions` to click the button",
            "`--location-trusted`",
            "`--retry 3`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-q` `--proto` `=https` `--proto-redir` `--max-redirs` `-sS` `--fail-with-body`",
            "`--max-time` `--max-filesize` `-K` `--json` `-X DELETE` `-X` and `DELETE`",
            "run `command -v curl` and `curl --version`, then `read -rs FC_KEY`",
            "the folder shows `drwx------` and the file `-rw-------`",
            "`https://api.firecrawl.dev/v2/team/credit-usage` and `/v2/team/activity`",
            "`https://api.firecrawl.dev/v2/crawl/JOB_ID?skip=N&limit=5`",
            "`\"maxAge\":0`, `\"storeInCache\":false`, `\"proxy\":\"basic\"`, `markdown`, `links`",
            "a public `http://` or `https://` address, 2026-10-01, non-ASCII, read-only",
            "```sh\ncurl -v -H x https://example.com/v1/\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)


class RequestTests(unittest.TestCase):
    def test_every_documented_request_is_allowed(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD):
            for request in requests_in(path):
                self.assertEqual(request["executable"], "/usr/bin/env", path.name)
                self.assertLessEqual(set(request), {"executable", "arguments", "cwd"})
                self.assertIn(request.get("cwd", "WORK_DIR"), {"WORK_DIR"})
                classify(request["arguments"])

    def test_command_reference_covers_each_form_in_order(self) -> None:
        text = read_text(COMMANDS_MD)
        headings = re.findall(r"^## [0-9]+\. (.+)$", text, re.MULTILINE)
        self.assertEqual(
            headings,
            ["Check credits", "Map a website", "Search the web", "Scrape a page",
             "Extract data with AI", "Start a crawl", "Start a batch", "Read job results",
             "Read job errors", "Cancel a job", "Find a job after an unknown outcome"],
        )
        requests = [request["arguments"] for request in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            ["check credits", "map", "map", "search", "search", "scrape", "scrape", "extract",
             "extract", "start crawl", "start crawl", "start batch", "start batch",
             "crawl status", "batch status", "crawl status", "crawl errors", "batch errors",
             "cancel crawl", "cancel batch", "crawl activity", "batch activity"],
        )
        # The first request of each body form is the documented default body.
        defaults = {"map": 1, "search": 3, "scrape": 5, "extract": 7, "start crawl": 9,
                    "start batch": 11}
        by_form = {form: name for name, form in BODY_FORMS.items()}
        for form, index in defaults.items():
            self.assertEqual(requests[index][len(PREFIX)], "--json")
            self.assertEqual(requests[index][len(PREFIX) + 1], compact(BODIES[by_form[form]]), form)
        # Each form without a body is documented once with its placeholders.
        for form in FORMS:
            if form not in BODY_FORMS.values():
                matching = [arguments for arguments in requests
                            if tuple(arguments[len(PREFIX):]) == TAILS[form]]
                self.assertEqual(len(matching), 1, form)
        self.assertTrue(requests[15][-1].endswith("?skip=10&limit=1"))
        self.assertEqual(json.loads(requests[2][len(PREFIX) + 1])["search"], "pricing")

    def test_no_request_uses_a_shell(self) -> None:
        self.assertEqual(requests_in(SKILL_MD), [])
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        (block,) = [
            block
            for block in fenced_blocks(read_text(README_MD), "text")
            if block.startswith("/usr/bin/env ")
        ]
        executable, curl, *arguments = shlex.split(block)
        self.assertEqual(executable, "/usr/bin/env")
        self.assertEqual(curl, "/usr/bin/curl")
        self.assertEqual(classify((curl, *arguments)), "scrape")


if __name__ == "__main__":
    unittest.main()
