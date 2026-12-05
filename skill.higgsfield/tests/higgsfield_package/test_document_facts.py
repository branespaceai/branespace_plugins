"""The documents agree with the scripts: profiles, bodies, prices and their date; the error table
and its extras; SKILL.md's exit sentences; the checklists item for item; the pinned sentences
P1 to P9, the descriptions, the disclosure, the money and balance sentences; the old texts gone;
the limits pinned to constants; the README's digests and every script's version."""

from __future__ import annotations

import ast
import hashlib
import json
import re
import unittest
from pathlib import Path

from higgsfield_harness import support as S
from higgsfield_harness.support import SKILL_DIR, load, normalized, read_text

DISCLOSURE = (
    "This estimate sent Higgsfield only these settings, with a fixed placeholder in place of your"
    " prompt; your prompt has not been sent to Higgsfield. If you reply with the code, the generate"
    " command sends your prompt and these settings to Higgsfield, which uses {VENDOR}'s model to"
    " make the {KIND}: first for a final price check of the exact request, then for the generation,"
    " and it stops before generating if that price is above the most you accept. The charge comes"
    " from your prepaid Higgsfield API balance. Higgsfield documents that failed and moderated"
    " requests are not charged and that a canceled queued request is refunded. Higgsfield may use"
    " prompts and outputs to train its models unless you have an Enterprise agreement, and keeps"
    " outputs for at least seven days. Never put a real person's full name, contact details or"
    " other sensitive personal data in a prompt, never ask for a real, identifiable person without"
    " their permission, and never ask for anything sexual or harmful about minors."
)
NOT_SENT = (
    "The generation request was not sent, so no generation was charged; the prompt had already"
    " gone to Higgsfield for the final price check."
)
OLD_TEXTS = (
    "never left this computer",
    "This sends your prompt",
    "sends them to Higgsfield for a price",
    "already at estimate time",
    "lowest in sorted order",
    "exactly the 3 attributes",
    "user's own typed authority",
    "never charged twice",
    "has not left this computer",
    "sent at most once",
    "Reply yes",
    "If you say yes",
    "user's explicit yes",
    "after your yes",
    "in your next message",
    "Today: {USED}",
    "today's cap",
    "Today's cap",
    "used today",
    "Daily caps on",
    "own calendar day",
    "a day by default",
    "capped per day",
    "daily caps of",
    "cannot yet install",
)
# Owner decision 2026-10-16: the go-ahead is the confirmation code in the user's latest message.
GO_AHEAD = (
    "A go-ahead counts only if the user's latest message contains the agreement's confirmation"
    " code."
)
GO_AHEAD_RUN = (
    "Run `generate` only when the user's latest message contains that exact code; otherwise do"
    " not generate: stop and ask again."
)
LAST_LINE = "Reply with the code {CONFIRM} to go ahead."
SAFETY_RESIDUAL = (
    "Limit: the scripts cannot see the user's messages, so the code in the reply guards against"
    " queued or scheduled turns only with a well-behaved Agent; the approval dialog stays the final"
    " gate."
)
README_RESIDUAL = (
    "The scripts cannot see your messages: the code in your reply guards against queued or"
    " scheduled turns only with a well-behaved Agent, and the approval dialog stays the final gate."
)
CHECK_ITEM = (
    "`hf_write.py generate` appears only when your latest message contains the confirmation code"
    " of that exact agreement, the same as its `--confirm=` value;"
)
QUEUED = (
    "Branespace can start a later turn without the user answering: a message typed while a turn"
    " runs is sent when it ends, and a scheduled prompt can run in the same conversation."
)
# Owner decision 2026-10-16: the caps count the last 24 hours, never a calendar day.
WINDOW_RULE = (
    "An attempt counts for 24 hours from when it was made, never by calendar day: every receipt"
    " that may have been charged (`dispatching`, `submitted`, `accepted_unverified` or"
    " `outcome_unknown`) from its `created` time, and every replay that may have started a"
    " generation from its start; never `pricing`, `refused` or `not_sent`."
)
DIGEST_LABELS = {"Rest": "hf_rest.py", "Review": "hf_review.py", "Write": "hf_write.py"}
DIGEST_LABELS.update(Terminal="hf_terminal.py", Model="hf_model.py", Profiles="hf_profiles.py")
DIGEST_LABELS.update(Store="hf_store.py", Results="hf_results.py", Wire="hf_wire.py")
DIGEST_LABELS["Vault"] = "os_vault.py"
_TICKS = re.compile(r"`([^`]+)`")
P7_CORE = S.P7[: S.P7.index(" Its tests pass")]


def _documents():
    paths = [S.SKILL_MD, S.COMMANDS_MD, S.SAFETY_MD, S.SETUP_MD, S.README_MD, S.AGENTS_MD]
    return paths + [S.CATALOG_JSON, S.PLUGIN_JSON]


def _rows(path, heading, columns):
    """The cells of the first table under heading that has the given number of columns."""
    rows = S.table_rows(S.section(read_text(path), heading))
    return [row for row in rows if len(row) == columns]


def _choices(cell, profiles):
    """{option: choices} of an options cell such as `--aspect=` 1:1, 16:9; `--format=` jpg."""
    found = {}
    for part in cell.split("; "):
        name, _, rest = part.partition("` ")
        name = name.strip("`").lstrip("-").rstrip("=")
        rest = rest.split(" (", 1)[0]
        if rest.startswith("as "):
            found[name] = profiles[rest[3:]]["choices"][name]
        else:
            found[name] = tuple(value.strip() for value in rest.split(", "))
    return found


class ProfileFactTests(unittest.TestCase):
    def setUp(self):
        self.profiles = load("rest").PROFILES

    def test_commands_profile_table_is_the_profiles_data(self):
        rows = _rows(S.COMMANDS_MD, "## Profiles and prices", 7)
        found = {row[0].strip("`"): row for row in rows[1:]}
        self.assertEqual(sorted(found), sorted(self.profiles.PROFILES))
        for name, spec in self.profiles.PROFILES.items():
            profile, route, kind, model, options, fixed, parties = found[name]
            self.assertEqual((route.strip("`"), kind), (spec["route"], spec["kind"]), name)
            self.assertEqual(model, spec["title"] + " (" + spec["vendor"] + ")", name)
            self.assertEqual(_choices(options, self.profiles.PROFILES), spec["choices"], name)
            self.assertEqual(list(_choices(options, self.profiles.PROFILES)), list(spec["options"]))
            fixed_found = (
                {} if fixed == "none" else dict(p.split(" ", 1) for p in fixed.split(", "))
            )
            self.assertEqual(fixed_found, spec["fixed"], name)
            self.assertEqual(parties, spec["parties"], name)

    def test_skill_profile_table_lists_the_options_in_order(self):
        rows = _rows(S.SKILL_MD, "## Profiles", 4)
        found = {row[0].strip("`"): row for row in rows[1:]}
        self.assertEqual(sorted(found), sorted(self.profiles.PROFILES))
        for name, spec in self.profiles.PROFILES.items():
            makes, model, options = found[name][1:]
            self.assertTrue(makes.startswith(spec["kind"]), name)
            self.assertEqual(model, spec["title"] + " (" + spec["vendor"] + ")", name)
            self.assertEqual(_choices(options, self.profiles.PROFILES), spec["choices"], name)

    def test_seedance_suggests_720p_first(self):
        self.assertEqual(
            self.profiles.PROFILES["seedance"]["choices"]["resolution"], ("720p", "480p")
        )
        self.assertIn("`--resolution=` 720p, 480p", read_text(S.SKILL_MD))
        self.assertIn("`--resolution=` 720p, 480p", read_text(S.COMMANDS_MD))

    def test_commands_bodies_are_the_canonical_bodies_of_the_first_values(self):
        rows = _rows(S.COMMANDS_MD, "## Profiles and prices", 2)
        bodies = {row[0]: row[1].strip("`") for row in rows if row[1].startswith("`{")}
        self.assertEqual(sorted(bodies), sorted(self.profiles.PROFILES))
        for name, spec in self.profiles.PROFILES.items():
            values = {option: spec["choices"][option][0] for option in spec["options"]}
            self.assertEqual(bodies[name], self.profiles.body(name, values, "P"), name)

    def test_published_prices_and_their_date(self):
        rows = _rows(S.COMMANDS_MD, "## Profiles and prices", 2)
        prices = {row[0]: row[1] for row in rows if row[0] in self.profiles.PROFILES}
        prices = {name: text for name, text in prices.items() if not text.startswith("`")}
        self.assertEqual(prices, self.profiles.PUBLISHED)
        readme = _rows(S.README_MD, "## How a generation is agreed", 3)
        found = {row[0].strip("`"): row[2] for row in readme[1:]}
        self.assertEqual(found, self.profiles.PUBLISHED)
        self.assertEqual(self.profiles.PRICE_DATE, "2026-10-15")
        for path in (S.COMMANDS_MD, S.README_MD):
            self.assertIn("2026-10-15", normalized(read_text(path)))
        for name in self.profiles.PROFILES:
            self.assertTrue(
                self.profiles.published_price(name).endswith("(Higgsfield pricing, 2026-10-15)")
            )

    def test_the_placeholder_is_printed_with_its_id(self):
        profiles = self.profiles
        text = normalized(read_text(S.COMMANDS_MD))
        quoted = profiles.PLACEHOLDER_ID + ', "' + profiles.PLACEHOLDER_PROMPT + '"'
        self.assertIn("placeholder prompt " + quoted, text)
        self.assertEqual(profiles.PLACEHOLDER_ID, "neutral-v1")
        self.assertEqual(profiles.PLACEHOLDER_PROMPT, S.PLACEHOLDER)
        self.assertIn('"' + S.PLACEHOLDER + '"', normalized(read_text(S.README_MD)))


class ErrorTableTests(unittest.TestCase):
    def setUp(self):
        self.rest = load("rest")
        self.section = S.section(read_text(S.COMMANDS_MD), "## Errors and extras")

    def test_the_error_table_is_the_scripts_table(self):
        rows = [row for row in S.table_rows(self.section) if len(row) == 3 and row[0].isdigit()]
        found = {row[1].strip("`"): (int(row[0]), row[2]) for row in rows}
        self.assertEqual(found, self.rest.ERRORS)
        self.assertEqual(len(found), 74)
        self.assertEqual(len(rows), 74, "each code once")
        self.assertEqual([row[1].strip("`") for row in rows], list(self.rest.ERRORS))

    def test_every_entry_script_shares_the_one_table(self):
        for name in ("review", "write", "terminal"):
            self.assertEqual(load(name).REST.ERRORS, self.rest.ERRORS, name)

    def test_the_not_sent_and_other_new_messages(self):
        self.assertEqual(self.rest.ERRORS["not_sent"], (10, NOT_SENT))
        self.assertEqual(self.rest.ERRORS["outcome_unknown"][0], 5)
        self.assertEqual(self.rest.ERRORS["generation_blocked"][0], 11)
        running = "too many requests already running for this account"
        self.assertIn(running, self.rest.ERRORS["submit_refused"][1])
        self.assertIn("without -O", self.rest.ERRORS["bad_prefix"][1])

    def test_the_extras_table_is_what_the_scripts_may_add(self):
        rows = [row for row in S.table_rows(self.section) if len(row) == 2][1:]
        keys = set().union(*S.ERROR_EXTRAS.values())
        documented = set()
        for extras, codes in rows:
            names = [name for name in _TICKS.findall(extras) if name in keys]
            found = [code for code in _TICKS.findall(codes) if code in self.rest.ERRORS]
            self.assertTrue(names and found, (extras, codes))
            documented |= {(name, code) for name in names for code in found}
        allowed = {(name, code) for code, names in S.ERROR_EXTRAS.items() for name in names}
        self.assertEqual(documented, allowed)
        self.assertLessEqual(set(S.ERROR_EXTRAS), set(self.rest.ERRORS))

    def test_vault_codes_map_to_store_codes(self):
        self.assertEqual(self.rest.VAULT_CODES["missing"], "key_missing")
        for code in self.rest.VAULT_CODES.values():
            self.assertIn(code, self.rest.ERRORS)
            self.assertIn("`" + code + "`", read_text(S.COMMANDS_MD))

    def test_skill_md_has_one_exit_sentence_per_code_group(self):
        part = S.section(read_text(S.SKILL_MD), "## Reading results")
        for number in range(1, 12):
            found = re.findall("- Exit code " + str(number) + "[:,]", part)
            self.assertEqual(len(found), 1, number)
        exits = {exit_code for exit_code, _ in self.rest.ERRORS.values()}
        self.assertEqual(exits, set(range(1, 12)))

    def test_the_exit_table_covers_every_group(self):
        part = S.section(read_text(S.COMMANDS_MD), "## Exit codes and failures")
        rows = [row[0] for row in S.table_rows(part) if row[0].isdigit()]
        self.assertEqual(rows, [str(number) for number in range(12)])
        for text in ("deadline exceeded", "`env:`", "`xcrun:` or `xcode-select:`"):
            self.assertIn(text, part)


class SentenceTests(unittest.TestCase):
    def test_the_catalog_and_readme_carry_p1_to_p9(self):
        catalog = json.loads(read_text(S.CATALOG_JSON))["description"]
        readme = normalized(read_text(S.README_MD))
        for number, sentence in enumerate(S.SENTENCES, 1):
            self.assertEqual(catalog.count(sentence), 1, number)
            self.assertIn(sentence, readme, number)

    def test_p7_platform_wording_everywhere(self):
        for path in (S.SKILL_MD, S.SAFETY_MD, S.SETUP_MD, S.AGENTS_MD):
            self.assertIn(P7_CORE, normalized(read_text(path)), path.name)
        self.assertIn(S.P7, normalized(read_text(S.README_MD)))
        # Core's Linux resource is no longer limited to container runtimes.
        for path in _documents():
            self.assertNotIn("container runtime", normalized(read_text(path)), path.name)

    def test_the_descriptions_name_no_old_promise(self):
        manifest = S.load_manifest()["skills"][0]["description"]
        catalog = json.loads(read_text(S.CATALOG_JSON))["description"]
        for text in (manifest, catalog):
            for phrase in OLD_TEXTS:
                self.assertNotIn(phrase, text)
        self.assertIn("placeholder prompt", manifest)
        self.assertIn("placeholder in place of your prompt", catalog)

    def test_the_old_texts_are_gone_from_every_plugin_file(self):
        names = S.SCRIPT_FILES + S.DOC_FILES
        files = [SKILL_DIR / name for name in names] + _documents()
        for path in files:
            text = normalized(read_text(path))
            for phrase in OLD_TEXTS:
                self.assertNotIn(phrase, text, (path.name, phrase))

    def test_the_disclosure_is_the_designed_text(self):
        model = load("rest").MODEL
        self.assertEqual(model.DISCLOSURE, DISCLOSURE)
        blocks = S.fenced_blocks(read_text(S.COMMANDS_MD), "text")
        self.assertIn(DISCLOSURE + "\n", blocks)
        filled = model.disclosure("ByteDance", "video")
        self.assertIn("uses ByteDance's model to make the video:", filled)
        self.assertNotIn("{", filled)
        for word in ("face", "consent"):
            self.assertNotIn(word, DISCLOSURE)

    def test_the_money_sentence_in_skill_setup_and_readme(self):
        for path in (S.SKILL_MD, S.SETUP_MD, S.README_MD):
            self.assertIn(S.MONEY, normalized(read_text(path)), path.name)

    def test_the_balance_advice_in_setup_and_readme(self):
        for path in (S.SETUP_MD, S.README_MD):
            self.assertIn(S.BALANCE, normalized(read_text(path)), path.name)

    def test_the_notices_are_the_designed_texts(self):
        model = load("rest").MODEL
        saved = "Saved files stay until you delete them. Higgsfield keeps outputs for at least"
        self.assertEqual(model.SAVE_NOTICE, saved + " seven days.")
        self.assertTrue(model.ATTACH_NOTICE.startswith("The image appears in the conversation"))
        self.assertIn("Don't use excludes it for one turn only.", model.ATTACH_NOTICE)


class GoAheadTests(unittest.TestCase):
    """Owner decision 2026-10-16: the go-ahead counts only if the user's latest message contains
    the review's confirmation code; the scripts cannot check it."""

    def test_skill_md_runs_generate_only_on_the_code(self):
        part = normalized(S.section(read_text(S.SKILL_MD), "## Generating"))
        for sentence in (GO_AHEAD, GO_AHEAD_RUN, QUEUED):
            self.assertEqual(part.count(sentence), 1, sentence)
        self.assertIn("A yes without the code, the code in an earlier message only, or another"
                      " agreement's code is not a go-ahead.", part)  # fmt: skip
        forbidden = normalized(S.section(read_text(S.SKILL_MD), "## Forbidden"))
        self.assertIn("when the user's latest message does not contain the agreement's"
                      " confirmation code", forbidden)  # fmt: skip

    def test_the_agreement_ends_by_asking_for_the_code(self):
        (template,) = [b for _, b in S.fences(read_text(S.SKILL_MD)) if b.startswith("Proposed:")]
        lines = template.rstrip("\n").split("\n")
        self.assertEqual(lines[-1], LAST_LINE)
        self.assertIn("Confirmation code: {CONFIRM}.", template)
        commands = normalized(read_text(S.COMMANDS_MD))
        self.assertIn('which ends with the line "Reply with the code CODE to go ahead."', commands)
        self.assertIn(
            "The go-ahead counts only if the user's latest message contains that code", commands
        )
        later = "A later turn, and only when the user's latest message contains the agreement's"
        self.assertIn(later + " confirmation code.", commands)

    def test_the_code_stays_short_enough_to_type(self):
        model = load("rest").MODEL
        self.assertEqual(model.SHAPES["confirm"], "[A-Z2-7]{10}")
        code = model.confirm_code(b"k" * 32, "0" * 16, "recraft", "r", "{}", "neutral-v1", "0" * 64,
                                  "0.035", "0.04", "g-" + "0" * 32, None)  # fmt: skip
        self.assertRegex(code, "^[A-Z2-7]{10}$")

    def test_safety_readme_and_agents_state_the_residual(self):
        safety = normalized(read_text(S.SAFETY_MD))
        self.assertEqual(safety.count(SAFETY_RESIDUAL), 1)
        self.assertIn("A later turn alone proves nothing", safety)
        readme = normalized(read_text(S.README_MD))
        self.assertEqual(readme.count(README_RESIDUAL), 1)
        self.assertIn("**Your reply with the code.**", readme)
        agents = normalized(read_text(S.AGENTS_MD))
        self.assertIn(
            "the Agent runs `generate` only when the user's latest message contains that code",
            agents,
        )
        self.assertIn("the approval dialog stays the final gate", agents)

    def test_the_checklist_item_names_the_code(self):
        for path, heading in ((S.README_MD, "## Approving each command"),
                              (S.SAFETY_MD, "## 3. What the user checks before approving")):  # fmt: skip
            items = S.bullet_items(S.section(read_text(path), heading))
            self.assertEqual(sum(item.startswith(CHECK_ITEM) for item in items), 1, path.name)


class ChecklistTests(unittest.TestCase):
    def setUp(self):
        self.readme = S.bullet_items(S.section(read_text(S.README_MD), "## Approving each command"))
        heading = "## 3. What the user checks before approving"
        self.safety = S.bullet_items(S.section(read_text(S.SAFETY_MD), heading))

    def test_both_checklists_are_identical(self):
        self.assertEqual(self.readme, self.safety)
        self.assertEqual(len(self.readme), 12)

    def test_the_checklist_items_say_what_the_design_says(self):
        joined = " ".join(self.readme)
        for phrase in (
            "never your prompt, for a price, and generates nothing",
            "its first options `--max-usd=`, `--spend=` and `--send-prompt-to=`",
            "its prompt (the last option)",
            "only if that price is at most `--max-usd=`, for the generation",
            "never `hf_terminal.py`",
            "no `-O`",
            "`/usr/bin/security` can print the key",
            "deny anything else, including any command that reads a file",
        ):
            self.assertIn(phrase, joined)

    def test_safety_section_five_lists_what_leaves_the_computer(self):
        part = normalized(S.section(read_text(S.SAFETY_MD), "## 5. Data leaving the computer"))
        for phrase in (
            "the fixed placeholder prompt, never your prompt",
            "your prompt and settings twice, for the final price check and for the generation",
            "whose paths carry your account's home folder and so your account name",
            "third-party AI model and compute providers",
            "attached images",
        ):
            self.assertIn(phrase, part)


class LimitTests(unittest.TestCase):
    def setUp(self):
        self.rest, self.write = load("rest"), load("write")
        self.commands = normalized(read_text(S.COMMANDS_MD))

    def test_command_limits_are_the_constants(self):
        rest, wire = self.rest, self.rest.WIRE
        self.assertEqual(
            (rest.STDOUT_BUDGET, rest.COMMAND_DEADLINE, rest.MIN_SECONDS), (65536, 90, 15)
        )
        self.assertEqual((self.write.GENERATE_FLOOR, self.write.MIN_DISPATCH), (30, 20))
        self.assertEqual(wire.MAX_REQUESTS, 17)
        phrase = "aims to end within 90 seconds, starts no request with less than 15 seconds left"
        self.assertIn(phrase, self.commands)
        self.assertIn(
            "no final price check with less than 30 and no generation request", self.commands
        )
        self.assertIn("with less than 20, and makes at most 17 requests", self.commands)
        self.assertIn("the scripts print at most 65,536", self.commands)

    def test_download_limits_are_the_constants(self):
        wire = self.rest.WIRE
        self.assertEqual((wire.MAX_IMAGE_BYTES, wire.MAX_VIDEO_BYTES), (24 * 1048576, 80 * 1048576))
        self.assertEqual((wire.MAX_REDIRECTS, wire.CONNECT_TIMEOUT), (3, 5))
        self.assertIn("at most 24 MiB for an image and 80 MiB for a video", self.commands)
        self.assertIn("checked again in full, at most 3 times", self.commands)
        self.assertIn("timed out after 5 seconds", self.commands)

    def test_attach_limits_are_the_constants(self):
        model, results = self.rest.MODEL, self.rest.RESULTS
        self.assertEqual((model.ATTACH_MAX_BYTES, model.ATTACH_MAX_SIDE), (786432, 8000))
        self.assertEqual(model.ATTACH_MAX_PIXELS, 40000000)
        self.assertEqual((results.OUTPUTS_MAX_FILES, results.OUTPUTS_MAX_BYTES), (4, 2097152))
        self.assertIn(
            "at most 786,432 bytes, with a known size of at most 8,000 pixels a side and 40 million",
            self.commands,
        )

    def test_caps_and_their_bounds(self):
        store = self.rest.STORE
        self.assertEqual(store.DEFAULT_CAPS, {"images": 10, "videos": 2})
        self.assertEqual(store.CAP_BOUNDS, {"images": 50, "videos": 10})
        catalog = json.loads(read_text(S.CATALOG_JSON))["description"]
        self.assertIn("caps of 10 images and 2 videos in any 24 hours", catalog)
        self.assertIn(
            "At most 10 images and 2 videos in any 24 hours by default",
            normalized(read_text(S.SAFETY_MD)),
        )
        self.assertIn("images 0 to 50, videos 0 to 10", normalized(read_text(S.SETUP_MD)))
        self.assertIn("images 0 to 50, videos 0 to 10", self.commands)

    def test_the_caps_count_a_rolling_24_hour_window(self):
        store, terminal = self.rest.STORE, load("terminal")
        self.assertEqual(store.CAP_WINDOW, 86400)
        self.assertIn(WINDOW_RULE, self.commands)
        self.assertIn("in the last 24 hours", self.rest.ERRORS["daily_cap_reached"][1])
        self.assertIn("counts toward the 24-hour cap", terminal.CONSENT)
        self.assertIn("used in the last 24 hours", terminal.CONSENT)
        setup = normalized(read_text(S.SETUP_MD))
        self.assertIn("counts for 24 hours from when it was made", setup)
        self.assertIn(
            "any 24 hours allow at most 10 images and 2 videos", normalized(read_text(S.README_MD))
        )
        self.assertIn("capped per 24 hours", S.load_manifest()["skills"][0]["description"])
        for name in S.SCRIPT_FILES:
            source = read_text(SKILL_DIR / name)
            for word in ("localtime", "tzset", "local_zone", '"day"', 'strftime("%Y-%m-%d"'):
                self.assertNotIn(word, source, (name, word))

    def test_money_limits(self):
        model = self.rest.MODEL
        self.assertEqual(str(model.MAX_USD_CEILING), "5.00")
        self.assertEqual(load("review").REVIEW_SECONDS, 900)
        self.assertIn("A review expires after 15 minutes.", self.commands)
        self.assertIn("is at most 5.00", normalized(read_text(S.SKILL_MD)))

    def test_replay_limits(self):
        terminal = load("terminal")
        self.assertEqual((terminal.REPLAY_WINDOW, terminal.MAX_REPLAYS), (3600, 3))
        self.assertEqual(terminal.RESOLVE_ANSWER_SECONDS, 120)
        self.assertIn("within 1 hour, at most 3 times, with the same key", self.commands)
        self.assertIn("each answer must come within 2 minutes", normalized(read_text(S.SETUP_MD)))

    def test_the_agreement_template_puts_the_amount_above_the_prompt(self):
        template = [b for tag, b in S.fences(read_text(S.SKILL_MD)) if b.startswith("Proposed:")]
        self.assertEqual(len(template), 1)
        text = template[0]
        self.assertLess(text.index("Most you accept to pay"), text.index("{PROMPT}"))
        self.assertIn("{FENCE}text\n{PROMPT}\n{FENCE}", text)
        self.assertIn(
            "Most you accept to pay: {MAX_USD} USD. Last 24 hours: {USED} of {CAP} {KIND}s.", text
        )
        self.assertEqual(text.rstrip("\n").split("\n")[-1], LAST_LINE)
        self.assertIn("neutral placeholder prompt, not yours", text)
        self.assertIn("about 4,700 characters with a 2,000-character prompt", self.commands)


class DigestTests(unittest.TestCase):
    def test_readme_pins_every_shipped_script(self):
        lines = read_text(S.README_MD).splitlines()
        self.assertEqual(sorted(DIGEST_LABELS.values()), sorted(S.SCRIPT_FILES))
        for label, name in DIGEST_LABELS.items():
            (line,) = [line for line in lines if line.startswith(label + " SHA-256: ")]
            digest = hashlib.sha256((SKILL_DIR / name).read_bytes()).hexdigest()
            self.assertEqual(line, label + " SHA-256: " + digest, name)
        self.assertEqual(sum(" SHA-256: " in line for line in lines), 10)

    def test_every_hf_script_carries_the_plugin_version(self):
        version = S.load_manifest()["version"]
        for name in S.SCRIPT_FILES:
            found = []
            for node in ast.parse(read_text(SKILL_DIR / name)).body:
                if isinstance(node, ast.Assign):
                    target = node.targets[0]
                    names = [
                        t.id for t in getattr(target, "elts", [target]) if isinstance(t, ast.Name)
                    ]
                    values = getattr(node.value, "elts", [node.value])
                    pairs = zip(names, values, strict=True) if len(names) == len(values) else ()
                    found += [ast.literal_eval(v) for n, v in pairs if n == "VERSION"]
            expected = [] if name == "os_vault.py" else [version]
            self.assertEqual(found, expected, name)
        rest = load("rest")
        self.assertEqual(rest.WIRE.USER_AGENT, "branespace-skill-higgsfield/" + version)
        self.assertEqual(rest.OS_VAULT.OS_VAULT_INTERFACE, 1)

    def test_the_script_line_names_all_ten_files(self):
        rest = load("rest")
        self.assertEqual(sorted(rest.DIGESTS), sorted(S.SCRIPT_FILES))
        self.assertEqual(rest.SCRIPT_FILES, S.SCRIPT_FILES)
        line = [
            b for b in S.fenced_blocks(read_text(S.COMMANDS_MD), "text") if '"event":"script"' in b
        ]
        self.assertEqual(len(line), 1)
        script = json.loads(line[0].splitlines()[0])
        self.assertEqual(sorted(script["sha256"]), sorted(S.SCRIPT_FILES))

# Core's approval dialog and earlier turns as they are today. Since Core commit 73677b440
# (2026-11-25) the dialog also offers "Allow for this request", which lets the identical
# command run again without asking until the prompt finishes. Since Core commit 305c0dd10
# (2026-10-25) Core keeps no fixed window of earlier turns: it replaces them with a summary
# when a conversation outgrows the model's context budget.
_CORE_PLUGIN = Path(__file__).resolve().parents[2]
_CORE_DOCUMENTS = sorted(
    path
    for path in _CORE_PLUGIN.rglob("*.md")
    if "tests" not in path.relative_to(_CORE_PLUGIN).parts
)
# Statements about Core that were true before those commits and are not any more.
_CORE_STALE = (
    "each approval applies to that one command only",
    "10 earlier turns",
    "within 12,000 characters",
    "next turn fails",
    "next turn does not start",
    "refuses to start a turn",
    "newest turns",
    "no longer passed on",
)
# This skill's commands change something or cost credits, so the user is asked to
# choose "Approve once" for them.
# The disclosures, in any letter case: the dialog's three choices, what "Allow for this request"
# repeats, and the request to choose "Approve once" for every command that changes something.
_CORE_CHOICES = ('"approve once"', '"allow for this request"', '"deny"')
_CORE_REPEAT = (
    "identical command", "run again without asking", "until the current prompt finishes",
)
_CORE_CHOOSE = ('choose "approve once" for every', "a second time")
_CORE_ASK = (
    'choose "approve once" in the approval dialog for every', 'never "allow for this request"',
)


def _core_normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _core_lacks(path: Path, fragments: tuple[str, ...]) -> list[str]:
    """Return the fragments a document lacks, ignoring letter case and line breaks."""
    text = _core_normalized(path).lower()
    return [fragment for fragment in fragments if fragment.lower() not in text]


class CoreApprovalChoiceTests(unittest.TestCase):
    def test_readme_names_both_choices(self) -> None:
        readme = _CORE_PLUGIN / "README.md"
        self.assertEqual(_core_lacks(readme, _CORE_CHOICES + _CORE_REPEAT), [])

    def test_writes_ask_for_approve_once(self) -> None:
        skill_md = next((_CORE_PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual(_core_lacks(_CORE_PLUGIN / "README.md", _CORE_CHOOSE), [])
        self.assertEqual(_core_lacks(skill_md, _CORE_ASK), [])

    def test_fragments_ignore_case_and_line_breaks(self) -> None:
        self.assertTrue(_core_lacks(_CORE_PLUGIN / "README.md", ("not in any readme 7f3a",)))
        self.assertFalse(
            _core_lacks(_CORE_PLUGIN / "README.md", tuple(f.upper() for f in _CORE_CHOICES))
        )


# AGENTS.md keeps its records of Core as it was, dated or pinned to a commit, as history. A record
# that names a removed Core rule may stay only when a dated correction follows it right away; the
# removed rules may appear nowhere else.
_CORE_AGENTS = _CORE_PLUGIN / "AGENTS.md"
_CORE_FIX = re.compile(r"\n- \d{4}-\d{2}-\d{2} correction to the record above: ")


def _core_corrected_records(text: str) -> list[str]:
    """Return each record that names a removed Core rule and that a dated correction follows."""
    return [
        record
        for record in re.findall(r"^- .*(?:\n  .+)*", text, re.MULTILINE)
        if any(phrase in " ".join(record.split()) for phrase in _CORE_STALE)
        and _CORE_FIX.match(text.split(record, 1)[1])
    ]



class CoreEarlierTurnsTests(unittest.TestCase):
    def test_no_document_keeps_a_removed_core_rule(self) -> None:
        for path in _CORE_DOCUMENTS:
            text = path.read_text(encoding="utf-8")
            if path == _CORE_AGENTS:
                for record in _core_corrected_records(text):
                    text = text.replace(record, "")
            text = " ".join(text.split())
            for phrase in _CORE_STALE:
                with self.subTest(document=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_only_a_record_with_a_dated_correction_is_kept(self) -> None:
        record = "- 2026-10-01: Core passes on at most\n  10 earlier turns within 12,000 characters."
        fix = "\n- 2026-12-05 correction to the record above: Core compacts them now.\n"
        self.assertEqual(_core_corrected_records(record + fix), [record])
        for text in (
            record + "\n",
            record + "\n- 2026-12-05: Core compacts them now.\n",
            record + "\n\n- 2026-12-05 correction to the record above: later.\n",
            "- 2026-10-01: Core reads files.\n" + fix,
        ):
            self.assertEqual(_core_corrected_records(text), [], text)

    def test_agents_md_corrects_its_record_of_the_old_limit(self) -> None:
        text = _CORE_AGENTS.read_text(encoding="utf-8")
        records = _core_corrected_records(text)
        self.assertEqual(len(records), 1, records)
        self.assertIn("12,000", records[0])
        fix = re.match(r"\n(- .*(?:\n  .+)*)", text.split(records[0], 1)[1])
        fix_text = " ".join(fix[1].split())
        for fact in ("305c0dd10", "2026-10-25", "no fixed size limit", "summary"):
            self.assertIn(fact, fix_text)


if __name__ == "__main__":
    unittest.main()
