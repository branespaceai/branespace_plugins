"""hf_review.py estimate (design 7.1): the steps in order, every local guard before any request,
the one request E with the priced body and never the prompt, the reply mapping, the estimate's
numbers, the ceiling, the suggested amount, --max-usd, the last price check, the review record
(6.7), the printed agreement data and the output budget.

Digests and codes are recomputed here from the design's formulas (6.5), not through hf_model.py.
"""

import base64
import contextlib
import decimal
import hashlib
import hmac
import json
import os
import signal
import ssl
import time

from higgsfield_harness import fakes_net as net, fakes_store as stores, support as S

ROUTE, PROMPT, PLACEHOLDER = "recraft/v4.1/text-to-image", S.PROMPT, S.PLACEHOLDER
REAL = '{"aspect_ratio":"1:1","output_format":"jpg","prompt":"' + PROMPT + '","resolution":"1k"}'
PRICED = REAL.replace(PROMPT, PLACEHOLDER)
ROUTES = {"recraft": ROUTE, "ideogram": "ideogram/v4.0", "grok": "xai/grok-imagine-image-2.0"}
ROUTES.update(seedance="bytedance/seedance-2.0/text-to-video", minimax="minimax/h3/text-to-video")
ROUTES["kling"] = "kling-video/v3.0-turbo/text-to-video"
# The priced bodies of the first choices (S.OPTIONS), as the design's 4.4 table writes them.
PRICED_BODIES = {
    "recraft": '{"aspect_ratio":"1:1","output_format":"jpg","prompt":"P","resolution":"1k"}',
    "ideogram": '{"aspect_ratio":"1:1","prompt":"P","rendering_speed":"DEFAULT"}',
    "grok": '{"aspect_ratio":"1:1","prompt":"P","quality":"medium","resolution":"1k"}',
    "seedance": '{"aspect_ratio":"16:9","duration":5,"generate_audio":false,"prompt":"P",'
    '"resolution":"720p"}',
    "kling": '{"aspect_ratio":"16:9","duration":5,"prompt":"P","resolution":"720p"}',
    "minimax": '{"aigc_watermark":false,"aspect_ratio":"16:9","duration":5,"prompt":"P",'
    '"resolution":"2K"}',
}
PRICED_BODIES = {k: v.replace('"P"', json.dumps(PLACEHOLDER)) for k, v in PRICED_BODIES.items()}
VENDORS = {"recraft": "Recraft", "ideogram": "Ideogram", "grok": "xAI", "seedance": "ByteDance"}
VENDORS.update(kling="Kling", minimax="MiniMax")
DATA_KEYS = ["action", "profile", "title", "vendor", "kind", "route", "settings", "prompt"]
DATA_KEYS += ["fence", "text_checks", "body_to_send", "placeholder", "priced_body", "estimate"]
DATA_KEYS += ["last_check", "published_price", "max_usd", "parties", "spend", "last_24_hours"]
DATA_KEYS += ["repeat_of", "review", "expect", "confirm", "expires_in_seconds", "generate_tail"]
DATA_KEYS = sorted(DATA_KEYS + ["disclosure"])
REVIEW_KEYS = ["schema", "review", "created", "expires", "turn", "profile", "route", "kind"]
REVIEW_KEYS += ["key_fp", "body_sha", "placeholder", "priced_sha", "estimate_usd"]
REVIEW_KEYS += ["estimate_credits", "max_usd", "expect", "confirm_sha256", "repeat_of"]
HEADERS = {"Accept": "application/json", "Accept-Encoding": "identity"}
HEADERS.update(
    {"Content-Type": "application/json", "User-Agent": "branespace-skill-higgsfield/0.1.0"}
)
HEADERS["Authorization"] = "Key " + S.FAKE_KEY_ID + ":" + S.FAKE_SECRET
# Design 7.1, with the owner's change of 2026-10-16: "If you reply with the code" (was "say yes").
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
OTHER_PROMPT = "A quiet harbor at dusk"
ASCII_PROMPT = "Zebra quokka marmalade xylophone jamboree"
CJK_PROMPT = "".join(map(chr, (0x5BCC, 0x58EB, 0x5C71, 0x306E, 0x671D, 0x713C, 0x3051, 0x3068)))
CJK_PROMPT += "".join(map(chr, (0x685C, 0x306E, 0x82B1, 0x3073, 0x3089)))
EMOJI_PROMPT = "".join(map(chr, (0x1F98A, 0x1F332, 0x2744, 0x1F319, 0x2B50, 0x1F30A, 0x1F3D4)))
EMOJI_PROMPT += "".join(map(chr, (0x1F305, 0x1F308, 0x1F98B, 0x1F33B, 0x1F341)))


def utc(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def mac(key, purpose, data):
    """6.5: HMAC-SHA256 under derive(purpose), computed here from the design's formula."""
    derived = hmac.new(key, b"branespace-higgsfield-" + purpose + b"-v1\0", hashlib.sha256)
    return hmac.new(derived.digest(), data, hashlib.sha256)


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def windows(text, size=8):
    """Every run of size characters of text (the whole text when it is shorter)."""
    return [text[at : at + size] for at in range(max(1, len(text) - size + 1))]


def forms(run):
    """The run as text, as UTF-8 and as JSON escapes in lower and upper case hex."""
    escaped = json.dumps(run)[1:-1]
    upper = escaped.replace("\\u", "\\U").upper().replace("\\U", "\\u")
    return [run, run.encode("utf-8"), escaped, upper]


@contextlib.contextmanager
def no_wait(seconds=5):
    """Fail fast instead of hanging when a lock call waits (a POSIX alarm; no-op elsewhere)."""

    def expired(signum, frame):
        raise AssertionError("a lock call waited instead of answering busy")

    previous = signal.signal(signal.SIGALRM, expired) if hasattr(signal, "alarm") else None
    if previous is not None:
        signal.alarm(seconds)
    try:
        yield
    finally:
        if previous is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)


class EstimateCase(S.ScriptTestCase):
    """Helpers: the documented flows that leave a receipt, and records written as the scripts
    write them."""

    def refused(self, result, code, exit_code):
        """A local refusal: no request, no review."""
        self.assertError(result, code, exit_code)
        self.assertEqual(result[2].requests, [], "no request before a local guard")
        self.assertEqual(self.records("reviews"), [])
        return result[1]["error"]

    def generated(self, *steps, profile="recraft", prompt=PROMPT, usd="0.035"):
        """An estimate at WALL and a generate at WALL + 60 with the given replies."""
        data, tail = self.estimated(profile, prompt, usd)
        result = self.run_generate(tail, *steps)
        failure = result[1].get("error") or {}
        return (result[1].get("data") or {}).get("receipt") or failure.get("receipt"), result

    def submitted(self, profile="recraft", prompt=PROMPT):
        rid, result = self.generated(
            net.estimate_reply("0.035"),
            net.submit_reply(S.REQUEST_ID),
            profile=profile,
            prompt=prompt,
        )
        self.assertOk(result)
        return rid

    def blocking(self, profile="kling", prompt=OTHER_PROMPT):
        """An outcome_unknown receipt of another request, which blocks every generation."""
        steps = (net.estimate_reply("0.28"), net.error_reply(503))
        rid, result = self.generated(*steps, profile=profile, prompt=prompt, usd="0.28")
        self.assertError(result, "outcome_unknown", 5)
        return rid

    def priced_above(self, fresh="0.09", prompt=PROMPT):
        """A final price check above the agreed 0.04: a not_sent price_above_max receipt."""
        rid, result = self.generated(net.estimate_reply(fresh), prompt=prompt)
        self.assertError(result, "not_sent", 10)
        self.assertEqual(result[1]["error"]["reason"], "price_above_max")
        return rid

    def with_state(self, action):
        state = self.store.open_state(str(self.root), True)
        try:
            self.store.lock_state(state, utc(S.WALL))
            return action(state)
        finally:
            state.close()

    def write_caps(self, images, videos):
        self.with_state(lambda state: self.store.save_caps(state, images, videos, utc(S.WALL)))

    def write_marker(self):
        def action(state):
            key_fp = self.model.key_fp(self.store.state_key(state), S.FAKE_KEY_ID)
            self.store.write_marker(state, utc(S.WALL), "key_id", key_fp)

        self.with_state(action)

    def hold_lock(self):
        state = self.store.open_state(str(self.root), True)
        state.lock = self.store.lock(state.folder, "state.lock", "state_unsafe")
        self.addCleanup(state.close)
        return state

    def fake_review(self, index, created=S.WALL, profile="ideogram", body_sha=None):
        """An open review of another request, as hf_review.py writes one."""
        record = {
            "schema": "branespace.skill.higgsfield.review.v1",
            "review": format(index, "016x"),
        }
        record.update(created=utc(created), expires=utc(created + 900), turn=S.TURNS[0])
        record.update(profile=profile, route=ROUTES[profile], kind="image", key_fp="0" * 16)
        record.update(body_sha=body_sha or format(index, "064x"), placeholder="neutral-v1")
        record.update(priced_sha="1" * 64, estimate_usd="0.03", estimate_credits="0.48")
        record.update(max_usd="0.03", expect="g-" + "2" * 32, confirm_sha256="3" * 64)
        record["repeat_of"] = None
        self.write_record("reviews", record, "review")
        return record

    def dead_receipt(self, template, state, receipt_id):
        """A receipt left behind by a killed generate: pricing or dispatching."""
        record = dict(template, receipt=receipt_id, state=state, request_id=None)
        record.update(provider_status=None, provider_checked=None, http_status=None)
        record.update(
            fingerprint="4" * 64, stage="price_check" if state == "pricing" else "dispatch"
        )
        if state == "pricing":
            record.update(fresh_usd=None, fresh_credits=None)
        record["pending_body"] = REAL if state == "dispatching" else None
        self.write_record("receipts", record, "receipt")
        return record


class OrderTests(EstimateCase):
    def test_max_usd_above_the_ceiling_is_refused_before_anything(self):
        self.vault.value = None
        result = self.run_estimate(shape={"max_usd": "5.01"}, allowed=[])
        error = self.refused(result, "max_above_ceiling", 2)
        self.assertEqual((error["max_usd"], error["ceiling"]), ("5.01", "5.00"))
        self.assertEqual(self.vault.calls, [], "before the vault read")
        self.assertFalse(self.root.exists(), "before the state folder")
        error = self.refused(self.run_estimate(shape={"max_usd": "9.99"}), "max_above_ceiling", 2)
        self.assertEqual(error["max_usd"], "9.99")

    def test_the_turn_rule_comes_first(self):
        hooks = {"cwd": str(self.temp), "script": str(self.turns[0].skill / "hf_review.py")}
        result = self.run_estimate(shape={"max_usd": "5.01"}, allowed=[], **hooks)
        self.refused(result, "bad_cwd", 2)
        moved = self.run_estimate(pwd=str(self.turns[1].work), allowed=[])
        self.refused(moved, "bad_cwd", 2)
        self.assertEqual(self.vault.calls, [])

    def test_the_vault_is_read_before_the_state_folder_is_made(self):
        refused = self.review.REST.OS_VAULT.Refused  # each entry script loads its own os_vault
        cases = [("key_missing", None, None), ("store_locked", "locked", "keychain")]
        cases += [("store_unavailable", "unavailable", "no_login_keychain")]
        cases += [("store_failed", "failed", "failed"), ("store_ambiguous", "ambiguous", None)]
        for code, refusal, reason in cases:
            with self.subTest(code=code):
                read = None if refusal is None else refused(refusal, reason)
                vault = stores.FakeVault(refused, None if read is None else self.value, read=read)
                result = self.run_estimate(allowed=[], vault=vault)
                error = self.refused(result, code, 3)
                self.assertEqual(error.get("reason"), reason if code != "store_ambiguous" else None)
                self.assertEqual(vault.calls, ["read"])
                self.assertFalse(self.root.exists())
        vault = stores.FakeVault(refused, self.value, read="hf1.not-a-value")
        self.refused(self.run_estimate(allowed=[], vault=vault), "store_unreadable", 3)

    def test_busy_while_another_command_holds_the_lock(self):
        self.hold_lock()
        with no_wait():
            self.refused(self.run_estimate(net.estimate_reply()), "busy", 3)
        self.assertEqual(self.vault.calls, ["read"], "the vault was read before the lock")

    def test_a_reflected_key_marker_refuses_before_any_request(self):
        self.write_marker()
        error = self.refused(self.run_estimate(net.estimate_reply()), "credential_reflected", 4)
        self.assertEqual(error["credential"], "key_id")

    def test_settle_runs_before_the_guards(self):
        template = self.receipt(self.submitted(prompt=OTHER_PROMPT))
        dead = self.dead_receipt(template, "dispatching", "a" * 16)
        result = self.run_estimate(net.estimate_reply(), wall=S.WALL + 120)
        error = self.refused(result, "generation_blocked", 11)
        self.assertEqual(error["receipts"], [dead["receipt"]])
        settled = self.receipt(dead["receipt"])
        self.assertEqual((settled["state"], settled["stage"]), ("outcome_unknown", "settled"))
        self.assertEqual(settled["pending_body"], REAL)

    def test_a_pricing_receipt_left_behind_is_settled_and_never_blocks(self):
        template = self.receipt(self.submitted(prompt=OTHER_PROMPT))
        dead = self.dead_receipt(template, "pricing", "b" * 16)
        self.assertOk(self.run_estimate(net.estimate_reply(), wall=S.WALL + 120))
        settled = self.receipt(dead["receipt"])
        found = (settled["state"], settled["stage"], settled["reason"])
        self.assertEqual(found, ("not_sent", "settled", "stopped"))

    def test_generation_blocked_names_the_blocking_receipts(self):
        rid = self.blocking()
        result = self.run_estimate(net.estimate_reply(), wall=S.WALL + 120)
        error = self.refused(result, "generation_blocked", 11)
        self.assertEqual(error["receipts"], [rid])
        video = self.run_estimate(wall=S.WALL + 120, shape={"profile": "seedance"})
        self.refused(video, "generation_blocked", 11)

    def test_daily_cap_reached_before_any_request(self):
        self.write_caps(0, 2)
        error = self.refused(self.run_estimate(net.estimate_reply()), "daily_cap_reached", 7)
        found = (error["kind"], error["used"], error["cap"], error["frees_at"])
        self.assertEqual(found, ("image", 0, 0, None), "a cap of 0 never frees")

    def test_the_cap_counts_the_attempts_of_the_kind_in_the_last_24_hours(self):
        self.submitted(prompt=OTHER_PROMPT)
        self.write_caps(1, 2)
        error = self.refused(
            self.run_estimate(net.estimate_reply(), wall=S.WALL + 120), "daily_cap_reached", 7
        )
        found = (error["kind"], error["used"], error["cap"], error["frees_at"])
        self.assertEqual(found, ("image", 1, 1, utc(S.WALL + 60 + 86400)))
        video = self.run_estimate(net.estimate_reply("0.28"), shape={"profile": "kling"})
        window = {"since": utc(S.WALL - 86400), "kind": "video", "used": 0, "cap": 2}
        self.assertEqual(self.assertOk(video)["last_24_hours"], window)

    def test_an_identical_generation_of_the_last_hour_is_a_duplicate(self):
        rid = self.submitted()
        result = self.run_estimate(net.estimate_reply(), wall=S.WALL + 120)
        self.assertEqual(self.refused(result, "duplicate", 3)["receipts"], [rid])

    def test_repeat_of_the_newest_identical_generation(self):
        rid = self.submitted()
        result = self.run_estimate(net.estimate_reply(), wall=S.WALL + 120, shape={"repeat": rid})
        data = self.assertOk(result)
        self.assertEqual(data["repeat_of"], rid)
        tail = data["generate_tail"]
        self.assertEqual(tail[6], "--repeat-of=" + rid, "right after --confirm=")
        self.assertTrue(tail[5].startswith("--confirm="))
        self.assertEqual(self.records("reviews")[0]["repeat_of"], rid)

    def test_a_repeat_that_is_not_the_newest_identical_generation_is_refused(self):
        rid = self.submitted()
        other = self.run_estimate(wall=S.WALL + 120, shape={"repeat": "f" * 16})
        self.refused(other, "repeat_mismatch", 3)
        alone = self.run_estimate(wall=S.WALL + 120, shape={"repeat": rid, "prompt": OTHER_PROMPT})
        self.refused(alone, "repeat_mismatch", 3)

    def test_an_identical_generation_older_than_an_hour_is_no_duplicate(self):
        self.submitted()
        created = S.WALL + 60
        edge = self.run_estimate(wall=created + 3600)
        self.refused(edge, "duplicate", 3)
        self.assertOk(self.run_estimate(net.estimate_reply(), wall=created + 3601))

    def test_reviews_full_at_20_open_reviews(self):
        self.make_state()
        for index in range(20):
            self.fake_review(index + 1)
        result = self.run_estimate(net.estimate_reply(), wall=S.WALL + 60)
        self.assertError(result, "reviews_full", 3)
        self.assertEqual(result[2].requests, [])
        self.assertEqual(len(self.records("reviews")), 20)

    def test_expired_reviews_and_one_of_the_same_request_are_pruned_first(self):
        key = self.make_state()
        for index in range(19):
            self.fake_review(index + 1)
        stale = self.fake_review(99, created=S.WALL - 900)
        self.assertOk(self.run_estimate(net.estimate_reply(), wall=S.WALL + 60))
        names = [row["review"] for row in self.records("reviews")]
        self.assertEqual(len(names), 20)
        self.assertNotIn(stale["review"], names, "an expired review goes first")
        same = mac(key, b"body", REAL.encode()).hexdigest()
        self.fake_review(98, profile="recraft", body_sha=same)
        before = [row for row in self.records("reviews") if row["profile"] == "recraft"]
        self.assertEqual(len(before), 2)
        self.assertOk(self.run_estimate(net.estimate_reply(), wall=S.WALL + 120))
        after = [row["review"] for row in self.records("reviews") if row["profile"] == "recraft"]
        self.assertEqual(len(after), 1, "the same request keeps only its newest review")
        self.assertNotIn(format(98, "016x"), after)

    def test_the_local_guards_in_their_order(self):
        rid = self.blocking()
        self.write_caps(0, 0)
        self.write_marker()
        result = self.run_estimate(wall=S.WALL + 120)
        self.refused(result, "credential_reflected", 4)
        self.with_state(self.store.remove_marker)
        self.refused(self.run_estimate(wall=S.WALL + 120), "generation_blocked", 11)
        self.with_state(lambda state: self.write_verdict(state, rid))
        self.refused(self.run_estimate(wall=S.WALL + 120), "daily_cap_reached", 7)

    def write_verdict(self, state, rid):
        old = [row for row in self.store.receipts(state) if row["receipt"] == rid][0]
        new = dict(old, resolution={"verdict": "not_created", "at": utc(S.WALL)}, pending_body=None)
        self.store.save_receipt(state, new, old)

    def test_the_cap_comes_before_the_duplicate_and_the_duplicate_before_reviews_full(self):
        self.submitted()
        self.write_caps(1, 2)
        self.refused(self.run_estimate(wall=S.WALL + 120), "daily_cap_reached", 7)
        self.write_caps(10, 2)
        for index in range(20):
            self.fake_review(index + 1, created=S.WALL + 100)
        result = self.run_estimate(wall=S.WALL + 120)
        self.assertError(result, "duplicate", 3)
        self.assertEqual(result[2].requests, [])
        self.assertEqual(len(self.records("reviews")), 20)


class RequestTests(EstimateCase):
    def test_E_is_one_post_to_the_estimate_route_without_an_idempotency_key(self):
        code, envelope, network, out = self.run_estimate(net.estimate_reply())
        self.assertEqual(code, 0, out)
        (entry,) = network.requests
        self.assertEqual((entry["host"], entry["method"]), ("api.higgsfield.ai", "POST"))
        self.assertEqual(entry["target"], "/estimate/" + ROUTE)
        self.assertEqual(entry["headers"], HEADERS)
        self.assertNotIn("Idempotency-Key", entry["headers"])
        self.assertLessEqual(entry["timeout"], 15)
        call = {"endpoint": "POST /estimate/" + ROUTE, "status": 200, "prompt": "placeholder"}
        self.assertEqual(envelope["calls"], [call])

    def test_E_sends_the_priced_body_byte_for_byte_for_every_profile(self):
        for profile, body in PRICED_BODIES.items():
            with self.subTest(profile=profile):
                result = self.run_estimate(net.estimate_reply("0.10"), shape={"profile": profile})
                data = self.assertOk(result)
                entry = result[2].requests[-1]
                self.assertEqual(entry["target"], "/estimate/" + ROUTES[profile])
                self.assertEqual(entry["body"], body.encode("ascii"))
                self.assertEqual(json.loads(entry["body"])["prompt"], PLACEHOLDER)
                self.assertEqual(data["priced_body"], json.loads(body))
                self.assertNotIn(PROMPT.encode(), entry["body"])

    def test_the_priced_body_never_depends_on_the_prompt(self):
        bodies = []
        for prompt in (PROMPT, "Lighthouse " * 40 + "end", "Ab!"):
            result = self.run_estimate(net.estimate_reply(), shape={"prompt": prompt})
            self.assertOk(result)
            bodies.append(result[2].requests[-1]["body"])
        self.assertEqual(bodies, [PRICED.encode("ascii")] * 3, "not even its length")

    def assertNoRunOfThePrompt(self, prompt):
        result = self.run_estimate(net.estimate_reply(), shape={"prompt": prompt})
        self.assertOk(result)
        (entry,) = result[2].requests
        texts = [entry["target"]] + list(entry["headers"].values())
        blobs = [text.encode("utf-8") for text in texts] + [entry["body"]]
        for run in windows(prompt):
            for form in forms(run):
                found = (
                    blobs if isinstance(form, bytes) else texts + [entry["body"].decode("latin-1")]
                )
                for blob in found:
                    self.assertNotIn(form, blob, (run, form))
        return result

    def test_E_never_carries_an_ascii_prompt(self):
        self.assertNoRunOfThePrompt(ASCII_PROMPT)

    def test_E_never_carries_a_cjk_prompt(self):
        self.assertNoRunOfThePrompt(CJK_PROMPT)

    def test_E_never_carries_an_emoji_prompt(self):
        self.assertNoRunOfThePrompt(EMOJI_PROMPT)

    def test_nothing_of_the_prompt_is_stored(self):
        for prompt in (ASCII_PROMPT, CJK_PROMPT, EMOJI_PROMPT):
            self.assertNoRunOfThePrompt(prompt)
        for folder, _, files in os.walk(str(self.root)):
            for name in files:
                with open(os.path.join(folder, name), "rb") as handle:
                    data = handle.read()
                for prompt in (ASCII_PROMPT, CJK_PROMPT, EMOJI_PROMPT):
                    for run in windows(prompt):
                        for form in forms(run):
                            found = form if isinstance(form, bytes) else form.encode("utf-8")
                            self.assertNotIn(found, data, (name, run))


class ReplyTests(EstimateCase):
    def assertPriceFailure(self, step, code, exit_code, status=None):
        result = self.run_estimate(step)
        self.assertError(result, code, exit_code)
        self.assertEqual(len(result[2].requests), 1, "one request, never retried")
        self.assertEqual(self.records("reviews"), [], "no review is recorded")
        error = result[1]["error"]
        if status is not None:
            self.assertEqual(error["http_status"], status)
        return error

    def test_a_valid_estimate_continues(self):
        data = self.assertOk(self.run_estimate(net.estimate_reply("0.035", "0.560")))
        self.assertEqual(data["estimate"], {"usd": "0.035", "credits": "0.560"})
        extra = net.json_reply({"usd": "0.035", "credits": "0.560", "currency": "USD", "x": [1]})
        self.assertEqual(self.assertOk(self.run_estimate(extra))["estimate"]["usd"], "0.035")

    def test_numbers_are_recorded_as_their_decimal_text(self):
        cases = [(0.035, 0.56, "0.035", "0.56"), (1, 16, "1", "16"), (0, 0, "0", "0")]
        cases += [(1e-07, 2.5e-06, "0.0000001", "0.0000025"), (-0.0, 0.5, "0.0", "0.5")]
        for usd, credits, text, credit_text in cases:
            with self.subTest(usd=usd):
                data = self.assertOk(
                    self.run_estimate(net.json_reply({"usd": usd, "credits": credits}))
                )
                self.assertEqual(data["estimate"], {"usd": text, "credits": credit_text})
                self.assertEqual(self.records("reviews")[0]["estimate_usd"], text)

    def test_200_without_a_valid_estimate_is_bad_response(self):
        bodies = [b"not json", b"[]", b'{"usd": "0.035"}', b'{"credits": "1"}', b'"0.035"']
        bodies += [
            b'{"usd": null, "credits": "1"}',
            b'{"usd": "0.035", "usd": "0.01", "credits": "1"}',
        ]
        bodies += [b'{"usd": {"value": 1}, "credits": "1"}', b'{"usd": [0.035], "credits": "1"}']
        for body in bodies:
            with self.subTest(body=body):
                self.assertPriceFailure(net.json_reply(body), "bad_response", 1)

    def test_400_and_422_are_estimate_refused_with_status_and_correlation(self):
        for status in (400, 422):
            with self.subTest(status=status):
                step = net.error_reply(status, correlation="corr-" + str(status))
                error = self.assertPriceFailure(step, "estimate_refused", 1, status)
                self.assertEqual(error["correlation_id"], "corr-" + str(status))
                self.assertTrue(
                    self.run_estimate(net.error_reply(status, correlation="c1"))[1]["untrusted"]
                )
        error = self.assertPriceFailure(net.error_reply(400), "estimate_refused", 1, 400)
        self.assertIsNone(error["correlation_id"])

    def test_401_is_key_rejected(self):
        self.assertPriceFailure(net.error_reply(401), "key_rejected", 4, 401)

    def test_403_is_insufficient_credits(self):
        self.assertPriceFailure(net.error_reply(403), "insufficient_credits", 4, 403)

    def test_404_423_and_503_are_model_unavailable(self):
        for status in (404, 423, 503):
            with self.subTest(status=status):
                self.assertPriceFailure(net.error_reply(status), "model_unavailable", 4, status)

    def test_redirects_429_and_other_5xx_are_higgsfield_unavailable(self):
        for status in (301, 302, 307, 308, 429, 500, 502, 504, 599):
            with self.subTest(status=status):
                self.assertPriceFailure(
                    net.error_reply(status), "higgsfield_unavailable", 8, status
                )

    def test_any_other_status_is_bad_response(self):
        for status in (201, 202, 204, 402, 405, 409, 418, 451):
            with self.subTest(status=status):
                self.assertPriceFailure(net.error_reply(status), "bad_response", 1)

    def test_transport_failures_keep_their_codes(self):
        cases = [(net.Phase("connect", ConnectionRefusedError()), "network_error")]
        cases += [(net.Phase("connect", ssl.SSLError("certificate")), "tls_failed")]
        cases += [(net.Phase("request", BrokenPipeError()), "network_error")]
        cases += [(net.Phase("read", ConnectionResetError()), "network_error")]
        for step, code in cases:
            with self.subTest(code=code, phase=step.phase):
                self.assertPriceFailure(step, code, 8)

    def test_a_reply_holding_the_key_is_credential_reflected(self):
        step = net.json_reply({"usd": "0.035", "credits": "0.560", "echo": S.FAKE_SECRET})
        error = self.assertPriceFailure(step, "credential_reflected", 4)
        self.assertEqual(error["credential"], "key_secret")
        self.assertTrue((self.root / "reflected.json").exists())

    def test_a_correlation_id_of_a_valid_estimate_is_not_printed(self):
        result = self.run_estimate(net.estimate_reply(correlation="corr-ok-1"))
        self.assertOk(result)
        self.assertFalse(result[1]["untrusted"], "only the two numbers come from Higgsfield")
        self.assertNotIn("corr-ok-1", result[3])


class MoneyTests(EstimateCase):
    def test_negative_estimates_are_refused(self):
        for usd, credits in ((-0.01, 1), (-1, 1), (0.035, -1)):
            with self.subTest(usd=usd, credits=credits):
                step = net.json_reply({"usd": usd, "credits": credits})
                self.assertError(self.run_estimate(step), "bad_response", 1)
        self.assertEqual(self.records("reviews"), [])

    def test_boolean_estimates_are_refused(self):
        for usd, credits in ((True, "1"), (False, "1"), ("0.035", True)):
            with self.subTest(usd=usd, credits=credits):
                step = net.json_reply({"usd": usd, "credits": credits})
                self.assertError(self.run_estimate(step), "bad_response", 1)
        with self.assertRaises(ValueError):
            self.model.estimate_number(True, self.model.USD_LIMIT)

    def test_nan_infinity_and_text_outside_the_pattern_are_refused(self):
        bodies = [b'{"usd": NaN, "credits": "1"}', b'{"usd": Infinity, "credits": "1"}']
        bodies += [b'{"usd": 1e400, "credits": "1"}', b'{"usd": "NaN", "credits": "1"}']
        texts = ["0.1234567", "1234567", "-0.01", "+1", " 1", "1.", ".5", "1e3", "0x10", "1,5", ""]
        bodies += [json.dumps({"usd": text, "credits": "1"}).encode() for text in texts]
        bodies += [json.dumps({"usd": "0.035", "credits": "1.1234567"}).encode()]
        for body in bodies:
            with self.subTest(body=body):
                self.assertError(self.run_estimate(net.json_reply(body)), "bad_response", 1)
        self.assertEqual(self.records("reviews"), [])

    def test_estimates_over_their_limits_are_refused(self):
        for usd, credits in (("1000.01", "1"), (1000.5, "1"), ("0.035", "1000000.5")):
            with self.subTest(usd=usd, credits=credits):
                step = net.json_reply({"usd": usd, "credits": credits})
                self.assertError(self.run_estimate(step), "bad_response", 1)
        result = self.run_estimate(net.json_reply({"usd": "1000", "credits": 1000000}))
        self.assertError(result, "estimate_above_ceiling", 7)
        self.assertError(self.run_estimate(net.estimate_reply("1", "1000000")), "bad_response", 1)

    def test_estimate_number_rules(self):
        number, limit = self.model.estimate_number, self.model.USD_LIMIT
        self.assertEqual(number("0.035", limit)[1], "0.035")
        self.assertEqual(number("123456.123456", self.model.CREDITS_LIMIT)[1], "123456.123456")
        self.assertEqual(number(2.5, limit)[1], "2.5")
        for bad in ("-1", -1, -0.5, True, False, None, float("nan"), float("inf"), "1e3", [1]):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                number(bad, limit)

    def test_an_estimate_above_the_ceiling_records_nothing(self):
        result = self.run_estimate(net.estimate_reply("5.01"))
        self.assertError(result, "estimate_above_ceiling", 7)
        self.assertEqual(
            (result[1]["error"]["usd"], result[1]["error"]["ceiling"]), ("5.01", "5.00")
        )
        self.assertEqual(self.records("reviews"), [])
        data = self.assertOk(self.run_estimate(net.estimate_reply("5.00")))
        self.assertEqual(data["max_usd"], "5.00")

    def test_the_ceiling_comes_before_max_below_estimate(self):
        result = self.run_estimate(net.estimate_reply("6.00"), shape={"max_usd": "1.00"})
        self.assertError(result, "estimate_above_ceiling", 7)
        self.assertEqual(result[1]["error"]["usd"], "6.00")

    def test_the_suggested_amount_is_the_price_rounded_up_to_cents(self):
        cases = [("0.035", "0.04"), ("0.03", "0.03"), ("0.030001", "0.04"), ("0", "0.01")]
        cases += [("0.001", "0.01"), ("0.01", "0.01"), ("1.2", "1.20"), ("4.995", "5.00")]
        cases += [("5", "5.00"), ("0.999999", "1.00"), ("2.000001", "2.01")]
        for usd, suggested in cases:
            with self.subTest(usd=usd):
                data = self.assertOk(self.run_estimate(net.estimate_reply(usd)))
                self.assertEqual(data["max_usd"], suggested)
                self.assertEqual(
                    data["spend"], "up to " + suggested + " USD of my Higgsfield balance"
                )
                self.assertEqual(data["generate_tail"][1], "--max-usd=" + suggested)
                self.assertEqual(self.records("reviews")[0]["max_usd"], suggested)

    def test_suggested_rounds_up_with_a_floor_of_one_cent(self):
        for price, text in (("0.031", "0.04"), ("0.039", "0.04"), ("0", "0.01"), ("3", "3.00")):
            self.assertEqual(self.model.suggested(decimal.Decimal(price)), text)

    def test_max_usd_above_the_ceiling_is_refused_before_any_request(self):
        for amount in ("5.01", "6.00", "9.99"):
            with self.subTest(amount=amount):
                result = self.run_estimate(net.estimate_reply(), shape={"max_usd": amount})
                error = self.refused(result, "max_above_ceiling", 2)
                self.assertEqual((error["max_usd"], error["ceiling"]), (amount, "5.00"))
        self.assertEqual(self.vault.calls, [])

    def test_max_usd_below_the_suggested_amount_is_refused_after_E(self):
        result = self.run_estimate(net.estimate_reply("0.035"), shape={"max_usd": "0.03"})
        self.assertError(result, "max_below_estimate", 2)
        error = result[1]["error"]
        self.assertEqual((error["max_usd"], error["usd"]), ("0.03", "0.035"))
        self.assertEqual(len(result[2].requests), 1)
        self.assertEqual(self.records("reviews"), [], "nothing is recorded")

    def test_max_usd_at_or_above_the_suggested_amount_is_the_agreed_amount(self):
        for amount in ("0.04", "1.00", "5.00"):
            with self.subTest(amount=amount):
                result = self.run_estimate(net.estimate_reply("0.035"), shape={"max_usd": amount})
                data = self.assertOk(result)
                self.assertEqual(data["max_usd"], amount)
                self.assertEqual(data["spend"], "up to " + amount + " USD of my Higgsfield balance")
                tail = data["generate_tail"]
                self.assertEqual(tail[1:3], ["--max-usd=" + amount, "--spend=" + data["spend"]])
                self.assertEqual(self.records("reviews")[0]["max_usd"], amount)
                self.assertEqual(data["estimate"]["usd"], "0.035")


class LastCheckTests(EstimateCase):
    def test_a_recent_price_above_max_raises_the_suggested_amount(self):
        rid = self.priced_above("0.09")
        data = self.assertOk(self.run_estimate(net.estimate_reply("0.035"), wall=S.WALL + 120))
        self.assertEqual(
            data["last_check"], {"receipt": rid, "usd": "0.09", "created": utc(S.WALL + 60)}
        )
        self.assertEqual(data["estimate"], {"usd": "0.035", "credits": "0.560"})
        self.assertEqual(data["max_usd"], "0.09")
        self.assertEqual(data["generate_tail"][1], "--max-usd=0.09")
        (review,) = self.records("reviews")
        self.assertEqual((review["max_usd"], review["estimate_usd"]), ("0.09", "0.035"))

    def test_the_last_check_also_bounds_a_given_max_usd(self):
        self.priced_above("0.09")
        result = self.run_estimate(
            net.estimate_reply("0.035"), wall=S.WALL + 120, shape={"max_usd": "0.05"}
        )
        self.assertError(result, "max_below_estimate", 2)
        self.assertEqual(
            (result[1]["error"]["max_usd"], result[1]["error"]["usd"]), ("0.05", "0.09")
        )
        self.assertEqual(self.records("reviews"), [])

    def test_a_last_check_older_than_an_hour_is_ignored(self):
        rid = self.priced_above("0.09")
        created = S.WALL + 60
        edge = self.assertOk(self.run_estimate(net.estimate_reply(), wall=created + 3600))
        self.assertEqual((edge["last_check"]["receipt"], edge["max_usd"]), (rid, "0.09"))
        late = self.assertOk(self.run_estimate(net.estimate_reply(), wall=created + 3601))
        self.assertEqual((late["last_check"], late["max_usd"]), (None, "0.04"))

    def test_a_last_check_of_another_request_is_ignored(self):
        self.priced_above("0.09", prompt=OTHER_PROMPT)
        data = self.assertOk(self.run_estimate(net.estimate_reply(), wall=S.WALL + 120))
        self.assertEqual((data["last_check"], data["max_usd"]), (None, "0.04"))

    def test_a_last_check_above_the_ceiling_is_estimate_above_ceiling(self):
        self.priced_above("5.50")
        result = self.run_estimate(net.estimate_reply("0.035"), wall=S.WALL + 120)
        self.assertError(result, "estimate_above_ceiling", 7)
        self.assertEqual(result[1]["error"]["usd"], "5.50")
        self.assertEqual(self.records("reviews"), [])

    def test_a_higher_new_estimate_wins_over_the_last_check(self):
        rid = self.priced_above("0.09")
        data = self.assertOk(self.run_estimate(net.estimate_reply("0.20"), wall=S.WALL + 120))
        self.assertEqual((data["max_usd"], data["last_check"]["receipt"]), ("0.20", rid))


class RecordTests(EstimateCase):
    def test_the_review_record_holds_exactly_its_keys(self):
        data = self.assertOk(self.run_estimate(net.estimate_reply("0.035", "0.560")))
        key, (record,) = self.state_key(), self.records("reviews")
        self.assertEqual(sorted(record), sorted(REVIEW_KEYS))
        body_sha = mac(key, b"body", REAL.encode()).hexdigest()
        priced_sha = mac(key, b"body", PRICED.encode()).hexdigest()
        expected = {"schema": "branespace.skill.higgsfield.review.v1", "review": data["review"]}
        expected.update(created=utc(S.WALL), expires=utc(S.WALL + 900), turn=S.TURNS[0])
        expected.update(profile="recraft", route=ROUTE, kind="image")
        expected["key_fp"] = mac(key, b"keyfp", S.FAKE_KEY_ID.encode()).hexdigest()[:16]
        expected.update(body_sha=body_sha, placeholder="neutral-v1", priced_sha=priced_sha)
        expected.update(estimate_usd="0.035", estimate_credits="0.560", max_usd="0.04")
        expected.update(expect=data["expect"], repeat_of=None)
        expected["confirm_sha256"] = hashlib.sha256(data["confirm"].encode()).hexdigest()
        self.assertEqual(record, expected)
        self.assertNotEqual(body_sha, hashlib.sha256(REAL.encode()).hexdigest(), "keyed")
        self.assertRegex(data["review"], "^[0-9a-f]{16}$")
        path = self.root / "reviews" / (data["review"] + ".json")
        self.assertEqual(os.stat(str(path)).st_mode & 0o777, 0o600)

    def test_the_review_holds_no_prompt_and_no_body(self):
        self.assertOk(self.run_estimate(net.estimate_reply()))
        (path,) = (self.root / "reviews").glob("*.json")
        text = path.read_text()
        for word in (PROMPT, "red fox", PLACEHOLDER, "ceramic", "aspect_ratio", "output_format"):
            self.assertNotIn(word, text)
        self.assertNotIn('"1:1"', text, "no setting value")

    def test_the_stamp_and_the_code_follow_the_design_formulas(self):
        data = self.assertOk(self.run_estimate(net.estimate_reply("0.035", "0.560")))
        key, review = self.state_key(), data["review"]
        body_sha = mac(key, b"body", REAL.encode()).hexdigest()
        priced_sha = mac(key, b"body", PRICED.encode()).hexdigest()
        stamp = mac(key, b"stamp", canonical([review, "recraft", ROUTE, body_sha]))
        self.assertEqual(data["expect"], "g-" + stamp.hexdigest()[:32])
        value = ["higgsfield-confirm-v2", review, "recraft", ROUTE, REAL, "neutral-v1", priced_sha]
        value += ["0.035", "0.04", data["expect"], None]
        code = base64.b32encode(mac(key, b"confirm", canonical(value)).digest()).decode()[:10]
        self.assertEqual(data["confirm"], code)
        self.assertRegex(data["confirm"], "^[A-Z2-7]{10}$")


class OutputTests(EstimateCase):
    def test_the_data_keys_and_values(self):
        code, envelope, network, out = self.run_estimate(net.estimate_reply("0.035", "0.560"))
        self.assertEqual(code, 0, out)
        data = envelope["data"]
        self.assertEqual(sorted(data), DATA_KEYS)
        head = {"action": "generate", "profile": "recraft", "title": "Recraft V4.1"}
        head.update(vendor="Recraft", kind="image", route=ROUTE)
        self.assertEqual({k: data[k] for k in head}, head)
        self.assertEqual(data["settings"], "aspect 1:1, format jpg, resolution 1k")
        self.assertEqual((data["prompt"], data["fence"]), (PROMPT, "```"))
        self.assertEqual(data["text_checks"], {"non_ascii": 0, "scripts": ["LATIN"]})
        self.assertEqual(data["body_to_send"], dict(json.loads(REAL), prompt="(the prompt above)"))
        self.assertEqual(
            (data["placeholder"], data["priced_body"]), ("neutral-v1", json.loads(PRICED))
        )
        self.assertEqual(data["priced_body"], json.loads(network.requests[0]["body"]), "as sent")
        self.assertEqual(
            (data["estimate"], data["last_check"]), ({"usd": "0.035", "credits": "0.560"}, None)
        )
        price = "0.035 USD per image at 1k (Higgsfield pricing, 2026-10-15)"
        self.assertEqual((data["published_price"], data["max_usd"]), (price, "0.04"))
        self.assertEqual(data["parties"], "Higgsfield and Recraft")
        self.assertEqual(data["spend"], "up to 0.04 USD of my Higgsfield balance")
        window = {"since": utc(S.WALL - 86400), "kind": "image", "used": 0, "cap": 10}
        self.assertEqual(data["last_24_hours"], window)
        self.assertEqual((data["repeat_of"], data["expires_in_seconds"]), (None, 900))
        self.assertEqual(
            data["disclosure"], DISCLOSURE.replace("{VENDOR}", "Recraft").replace("{KIND}", "image")
        )
        self.assertFalse(envelope["untrusted"])

    def test_the_generate_tail_puts_the_terms_first_and_the_prompt_marker_last(self):
        data = self.assertOk(self.run_estimate(net.estimate_reply()))
        tail = ["generate", "--max-usd=0.04", "--spend=up to 0.04 USD of my Higgsfield balance"]
        tail += ["--send-prompt-to=Higgsfield and Recraft", "--expect=" + data["expect"]]
        tail += ["--confirm=" + data["confirm"], "--profile=recraft", "--aspect=1:1"]
        tail += ["--format=jpg", "--prompt=(the prompt above)"]
        self.assertEqual(data["generate_tail"], tail)
        video = self.assertOk(
            self.run_estimate(net.estimate_reply("0.50"), shape={"profile": "seedance"})
        )
        self.assertEqual(video["generate_tail"][3], "--send-prompt-to=Higgsfield and ByteDance")
        options = ["--profile=seedance"] + list(S.OPTIONS["seedance"])
        self.assertEqual(video["generate_tail"][6:], options + ["--prompt=(the prompt above)"])

    def test_the_prompt_is_printed_once(self):
        for prompt in (PROMPT, CJK_PROMPT, EMOJI_PROMPT):
            with self.subTest(prompt=prompt):
                result = self.run_estimate(net.estimate_reply(), shape={"prompt": prompt})
                data = self.assertOk(result)
                self.assertEqual(data["prompt"], prompt)
                self.assertEqual(result[3].count(json.dumps(prompt)[1:-1]), 1, "the prompt once")
                self.assertEqual(data["body_to_send"]["prompt"], "(the prompt above)")
                self.assertEqual(data["generate_tail"][-1], "--prompt=(the prompt above)")

    def test_the_disclosure_names_the_vendor_and_the_kind(self):
        for profile, vendor in VENDORS.items():
            with self.subTest(profile=profile):
                data = self.assertOk(
                    self.run_estimate(net.estimate_reply("0.10"), shape={"profile": profile})
                )
                kind = "image" if profile in ("recraft", "ideogram", "grok") else "video"
                self.assertEqual(
                    data["disclosure"],
                    DISCLOSURE.replace("{VENDOR}", vendor).replace("{KIND}", kind),
                )
                self.assertEqual(data["parties"], "Higgsfield and " + vendor)
                self.assertEqual((data["kind"], data["vendor"]), (kind, vendor))

    def test_fence_and_text_checks(self):
        prompt = "A sign that reads ```code``` and `x`"
        data = self.assertOk(self.run_estimate(net.estimate_reply(), shape={"prompt": prompt}))
        self.assertEqual(data["fence"], "````")
        data = self.assertOk(self.run_estimate(net.estimate_reply(), shape={"prompt": CJK_PROMPT}))
        self.assertEqual(data["text_checks"], {"non_ascii": 13, "scripts": ["CJK", "HIRAGANA"]})
        self.assertEqual(data["fence"], "```")

    def test_the_worst_case_output_fits_the_budget(self):
        for prompt, fence in (("`" * 2000, "`" * 2001), (chr(0x1F98A) * 1750, "```")):
            with self.subTest(size=len(prompt)):
                result = self.run_estimate(net.estimate_reply(), shape={"prompt": prompt})
                data = self.assertOk(result)
                self.assertEqual((data["prompt"], data["fence"]), (prompt, fence))
                self.assertLess(len(result[3].encode("ascii")), 65536)
                self.assertGreater(len(result[3]), len(json.dumps(prompt)), "printed once, whole")

    def test_last_24_hours_shows_the_count_and_cap_of_the_kind(self):
        self.submitted(prompt=OTHER_PROMPT)
        data = self.assertOk(self.run_estimate(net.estimate_reply(), wall=S.WALL + 120))
        window = {"since": utc(S.WALL + 120 - 86400), "kind": "image", "used": 1, "cap": 10}
        self.assertEqual(data["last_24_hours"], window)
