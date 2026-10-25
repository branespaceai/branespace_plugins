"""The reflected-credential check of design 5.7: hf_model.views (raw, JSON escapes, percent
escapes, numeric HTML entities, each one pass over the original), reflected (secrets of 8 or
more characters) and windowed (any 16-character window of a longer secret, the whole of a
shorter one, and the JSON-escaped forms of secrets holding a quote or a backslash, the three
vectors of the security critique's probe); X-Correlation-ID checked by hf_wire.exchange before
it is stored or printed, and dropped on a hit; error bodies of every status searched; a hit
writes reflected.json with the key_fp of the key in use and every later network command refuses
until signin saves a different key; receipts kept and finalized on a hit at the price check or
after the dispatch; and the final output-lines check that replaces a result printing a window.
"""

import json
import stat
import types
import unittest

from higgsfield_harness import fakes_net as net, support as S

# The three secrets of SEC/window_escape_probe.py: a quote and a backslash, none, and many.
VECTORS = ('fake"secret\\0123456789', "fake-secret-0123456789", 'q"w\\e"r\\t"y\\u"i\\o"p\\a"s')
SECRETS = [("key_id", S.FAKE_KEY_ID), ("key_secret", S.FAKE_SECRET)]
SECRETS.append(("pair", S.FAKE_KEY_ID + ":" + S.FAKE_SECRET))
WINDOW = S.FAKE_SECRET[-20:]  # 20 characters, the tail included, never the whole secret
RECEIPT = "0123456789abcdef"


def line_for(error_text):
    """A result line as the scripts print it: ensure_ascii, compact separators."""
    return json.dumps(
        {"status": "error", "data": {"error": error_text}}, ensure_ascii=True, separators=(",", ":")
    )


def escaped(text, form):
    """Every character of text written in one escape form, such as %{:02X}."""
    return "".join(form.format(ord(character)) for character in text)


def submit_body(request_id=S.REQUEST_ID, **fields):
    value = {"status": "queued", "request_id": request_id}
    value["status_url"] = net.API + "/requests/" + request_id + "/status"
    value["cancel_url"] = net.API + "/requests/" + request_id + "/cancel"
    value.update(fields)
    return value


class ViewTests(unittest.TestCase):
    """5.7: the raw bytes and three independent decodings, never chained."""

    def setUp(self):
        self.model = S.load("rest").MODEL

    def test_a_plain_blob_has_one_view(self):
        self.assertEqual(self.model.views(b"plain text"), [b"plain text"])

    def test_each_escape_kind_has_its_own_view(self):
        self.assertEqual(self.model.views(b"a\\u0041b\\n"), [b"a\\u0041b\\n", b"aAb\n"])
        self.assertEqual(self.model.views(b"a%41b%2f"), [b"a%41b%2f", b"aAb/"])
        self.assertEqual(self.model.views(b"a&#65;b&#x42;"), [b"a&#65;b&#x42;", b"aAbB"])

    def test_each_view_is_one_pass_over_the_original(self):
        blob = b"\\u0041%42&#67;"
        self.assertEqual(
            self.model.views(blob), [blob, b"A%42&#67;", b"\\u0041B&#67;", b"\\u0041%42C"]
        )

    def test_escapes_are_never_decoded_twice(self):
        for blob in (
            b"%5Cu0041",
            b"&#37;41",
            b"\\u0025\\u0034\\u0031",
            b"&#92;u0041",
            b"%26%2365%3B",
        ):
            for view in self.model.views(blob):
                self.assertNotIn(b"A", view, (blob, view))

    def test_entities_outside_unicode_are_kept(self):
        for blob in (b"&#1114112;", b"&#xD800;", b"&#x110000;"):
            self.assertEqual(self.model.views(blob), [blob, blob], blob)


class ReflectedTests(unittest.TestCase):
    """reflected(blobs, secrets): the name of the first secret in any view of any blob."""

    def setUp(self):
        self.model = S.load("rest").MODEL

    def test_a_secret_is_found_raw_and_in_each_decoding(self):
        secret = S.FAKE_SECRET
        forms = ("\\u{:04x}", "%{:02X}", "%{:02x}", "&#{};", "&#x{:X};")
        encoded = [secret] + [escaped(secret, form) for form in forms]
        for text in encoded:
            blob = b'{"detail":"' + text.encode("ascii") + b'"}'
            self.assertEqual(self.model.reflected([blob], SECRETS), "key_secret", text[:24])

    def test_the_percent_view_alone_finds_a_percent_encoded_secret(self):
        text = escaped(S.FAKE_KEY_ID, "%{:02X}")
        blob = text.encode("ascii")
        self.assertNotIn(S.FAKE_KEY_ID.encode("ascii"), blob)
        self.assertEqual(self.model.reflected([blob], SECRETS), "key_id")

    def test_secrets_shorter_than_8_characters_are_not_searched(self):
        self.assertIsNone(self.model.reflected([b"xx abcdefg xx"], [("key_id", "abcdefg")]))
        self.assertEqual(
            self.model.reflected([b"xx abcdefgh xx"], [("key_id", "abcdefgh")]), "key_id"
        )
        self.assertIsNone(self.model.reflected([b"anything"], [("key_id", "")]))
        self.assertIsNone(self.model.reflected([b"anything"], []))

    def test_the_first_secret_found_names_the_hit(self):
        pair = (S.FAKE_KEY_ID + ":" + S.FAKE_SECRET).encode("ascii")
        self.assertEqual(self.model.reflected([pair], SECRETS), "key_id")
        self.assertEqual(
            self.model.reflected([b"x", S.FAKE_SECRET.encode("ascii")], SECRETS), "key_secret"
        )

    def test_text_none_and_bytes_blobs(self):
        self.assertEqual(self.model.reflected([None, "s " + S.FAKE_SECRET], SECRETS), "key_secret")
        self.assertEqual(
            self.model.reflected([bytearray(S.FAKE_KEY_ID.encode("ascii"))], SECRETS), "key_id"
        )
        self.assertIsNone(
            self.model.reflected([None, b"", "plain " + WINDOW], SECRETS), "a window is not whole"
        )


class WindowedTests(unittest.TestCase):
    """windowed(lines, secrets): any 16-character window of a secret of 16 or more characters."""

    def setUp(self):
        self.model = S.load("rest").MODEL

    def test_any_16_character_window_of_a_long_secret(self):
        secret = S.FAKE_SECRET
        for start in range(len(secret) - 15):
            line = line_for("upstream said: " + secret[start : start + 16])
            self.assertEqual(self.model.windowed([line], SECRETS), "key_secret", start)
        for start in range(len(secret) - 14):
            line = line_for("upstream said: " + secret[start : start + 15] + " and more")
            self.assertIsNone(self.model.windowed([line], SECRETS[1:2]), start)

    def test_a_secret_of_8_to_15_characters_is_searched_whole(self):
        for secret in ("12345678", "0123456789abcde"):
            secrets = [("key_id", secret)]
            self.assertEqual(self.model.windowed(["x" + secret + "y"], secrets), "key_id")
            self.assertIsNone(self.model.windowed(["x" + secret[:-1] + "y"], secrets))
        self.assertIsNone(self.model.windowed(["x1234567y"], [("key_id", "1234567")]))

    def test_the_escaped_forms_of_secrets_with_a_quote_or_a_backslash(self):
        """The three vectors: a cut of 18 characters at the end of an error text."""
        for secret in VECTORS:
            line = line_for("upstream said: " + secret[:18])
            self.assertEqual(
                self.model.windowed([line], [("key_secret", secret)]), "key_secret", secret
            )

    def test_the_raw_windows_alone_miss_the_escaped_vectors(self):
        """Why the escaped forms are searched: a window of the raw secret is not in the line."""
        for secret, missed in zip(VECTORS, (True, False, True)):
            line = line_for("upstream said: " + secret[:18])
            raw = any(secret[at : at + 16] in line for at in range(len(secret) - 15))
            self.assertEqual(raw, not missed, secret)

    def test_lines_of_every_kind_are_searched(self):
        lines = ['{"event":"script"}', '{"event":"claimed","receipt":"0123456789abcdef"}']
        self.assertIsNone(self.model.windowed(lines, SECRETS))
        lines.append(line_for(S.FAKE_KEY_ID[5:25]))
        self.assertEqual(self.model.windowed(lines, SECRETS), "key_id")


class WireTests(S.ScriptTestCase):
    """hf_wire.exchange: every reply body and the raw correlation ID are searched first."""

    def context(self, *steps):
        clock = net.FakeClock()
        routes = frozenset(spec["route"] for spec in self.profiles.PROFILES.values())
        ctx = types.SimpleNamespace(routes=routes, model=self.model, calls=[], clock=clock)
        ctx.secrets, ctx.deadline = self.model.secrets(S.FAKE_KEY_ID, S.FAKE_SECRET), clock.now + 90
        ctx.connection = net.FakeNetwork(*steps, clock=clock)
        return ctx

    def read(self, step):
        return self.wire.exchange(
            self.context(step), (S.FAKE_KEY_ID, S.FAKE_SECRET), "S", request_id=S.REQUEST_ID
        )

    def test_a_correlation_id_holding_the_key_is_dropped(self):
        for value, name in ((S.FAKE_KEY_ID, "key_id"), (S.FAKE_SECRET[3:23], "key_secret")):
            reply = self.read(net.json_reply({}, correlation=value))
            self.assertEqual((reply.correlation, reply.reflected), (None, name), value)
        reply = self.read(net.json_reply({}, correlation="corr-safe-1"))
        self.assertEqual((reply.correlation, reply.reflected), ("corr-safe-1", None))

    def test_error_bodies_of_every_status_are_searched(self):
        for status in (400, 401, 404, 422, 429, 500, 503, 302):
            reply = self.read(net.error_reply(status, detail="echo " + S.FAKE_SECRET))
            self.assertEqual((reply.status, reply.reflected), (status, "key_secret"), status)

    def test_a_failed_success_body_still_reports_the_hit(self):
        body = b" " * self.wire.MAX_RESPONSE + S.FAKE_SECRET.encode("ascii")
        ctx = self.context(
            net.FakeResponse(200, S.FAKE_SECRET.encode("ascii") + body, {}, chunk=65536)
        )
        with self.assertRaises(self.wire.Fault) as caught:
            self.wire.exchange(ctx, (S.FAKE_KEY_ID, S.FAKE_SECRET), "S", request_id=S.REQUEST_ID)
        self.assertEqual(
            (caught.exception.code, caught.exception.reflected), ("bad_response", "key_secret")
        )


class MarkerCase(S.ScriptTestCase):
    def marker(self):
        path = self.root / "reflected.json"
        return json.loads(path.read_text(encoding="ascii")) if path.exists() else None

    def reflected_estimate(self):
        """An estimate whose reply echoes the secret: the hit that writes the marker."""
        reply = net.error_reply(400, detail="bad key " + S.FAKE_SECRET)
        result = self.run_estimate(reply, shape={"prompt": "A lighthouse at night"})
        self.assertError(result, "credential_reflected", 4)
        return result

    def generate_tail(self):
        tail = ["generate", "--max-usd=0.04", "--spend=up to 0.04 USD of my Higgsfield balance"]
        tail += [
            "--send-prompt-to=Higgsfield and Recraft",
            "--expect=g-" + "0" * 32,
            "--confirm=ABCDEFGH23",
        ]
        return tail + ["--profile=recraft"] + list(S.OPTIONS["recraft"]) + ["--prompt=" + S.PROMPT]


class HitTests(MarkerCase):
    """A hit: credential_reflected, the marker with the key_fp of the key in use."""

    def test_an_error_body_holding_the_key_is_credential_reflected(self):
        for status, usual in (
            (400, "estimate_refused"),
            (500, "higgsfield_unavailable"),
            (403, "insufficient_credits"),
        ):
            result = self.run_estimate(net.error_reply(status, detail="echo " + S.FAKE_SECRET))
            self.assertError(result, "credential_reflected", 4)
            self.assertNotEqual(result[1]["error"]["code"], usual)
            (self.root / "reflected.json").unlink()

    def test_a_status_404_body_holding_the_key_is_credential_reflected(self):
        receipt = self.submitted_receipt()
        argv = ["status", "--receipt=" + receipt["receipt"]]
        result = self.run_script("rest", argv, net.error_reply(404, detail=S.FAKE_KEY_ID))
        self.assertError(result, "credential_reflected", 4)
        error = result[1]["error"]
        self.assertEqual((error["credential"], error["receipt"]), ("key_id", receipt["receipt"]))

    def test_a_success_body_holding_the_key_is_credential_reflected(self):
        reply = net.json_reply({"usd": "0.035", "credits": "0.56", "note": S.FAKE_SECRET})
        self.assertError(self.run_estimate(reply), "credential_reflected", 4)

    def test_a_percent_encoded_key_in_a_reply_is_found(self):
        text = escaped(S.FAKE_SECRET, "%{:02X}")
        result = self.run_estimate(net.error_reply(400, detail="echo " + text))
        self.assertError(result, "credential_reflected", 4)

    def test_the_hit_writes_the_marker_with_the_key_fp_of_the_key_in_use(self):
        self.reflected_estimate()
        found = self.marker()
        self.assertEqual(sorted(found), ["at", "credential", "key_fp", "schema"])
        self.assertEqual(found["schema"], "branespace.skill.higgsfield.reflected.v1")
        self.assertEqual(found["key_fp"], self.model.key_fp(self.state_key(), S.FAKE_KEY_ID))
        self.assertEqual((found["credential"], found["at"]), ("key_secret", "2026-10-15T12:00:00Z"))
        mode = stat.S_IMODE((self.root / "reflected.json").stat().st_mode)
        self.assertEqual(mode, 0o600)
        self.assertEqual(S.secret_fragments(json.dumps(found)), [], "the marker holds no key")

    def test_the_result_names_the_credential_and_nothing_of_it(self):
        _, envelope, _, text = self.reflected_estimate()
        self.assertEqual(sorted(envelope["error"]), ["code", "credential", "message"])
        self.assertNotIn("detail", text)
        self.assertEqual(S.secret_fragments(text), [])


class MarkerEffectTests(MarkerCase):
    """Every later network command refuses until signin saves a different key."""

    def test_every_network_command_refuses_while_the_marker_is_there(self):
        receipt = self.submitted_receipt()["receipt"]
        self.reflected_estimate()
        runs = [("review", self.estimate_argv(), self.turns[0].hooks("hf_review.py"))]
        runs += [("write", self.generate_tail(), self.turns[1].hooks("hf_write.py"))]
        runs += [("rest", ["status", "--receipt=" + receipt], {})]
        runs += [("rest", ["save", "--receipt=" + receipt], {})]
        runs += [("write", ["cancel", "--receipt=" + receipt], self.turns[1].hooks("hf_write.py"))]
        for name, argv, hooks in runs:
            code, envelope, network, _ = self.run_script(name, argv, **hooks)
            self.assertEqual(
                (code, envelope["error"]["code"]), (4, "credential_reflected"), argv[0]
            )
            self.assertEqual((network.requests, envelope["calls"]), ([], []), argv[0])
            self.assertEqual(envelope["error"]["credential"], "key_secret")

    def test_status_refuses_by_the_marker_alone(self):
        receipt = self.submitted_receipt()["receipt"]
        state = self.store.open_state(str(self.root), False)
        try:
            self.store.lock_state(state, "2026-10-15T12:00:00Z")
            key_fp = self.model.key_fp(self.store.state_key(state), S.FAKE_KEY_ID)
            self.store.write_marker(state, "2026-10-15T12:00:00Z", "pair", key_fp)
        finally:
            state.close()
        result = self.run_script(
            "rest", ["status", "--receipt=" + receipt], net.status_reply(S.REQUEST_ID)
        )
        self.assertError(result, "credential_reflected", 4)
        self.assertEqual((result[1]["error"]["credential"], result[2].requests), ("pair", []))

    def test_signin_with_a_different_key_removes_the_marker(self):
        self.reflected_estimate()
        self.hidden[:] = [S.OTHER_KEY_ID, S.OTHER_SECRET]
        self.answers[:] = ["yes"]
        self.assertOk(self.run_script("terminal", ["signin"], net.error_reply(404)))
        self.assertIsNone(self.marker())
        self.assertEqual(self.vault.value, self.model.encode(S.OTHER_KEY_ID, S.OTHER_SECRET))
        data = self.assertOk(self.run_estimate(net.estimate_reply("0.035")))
        self.assertEqual(data["max_usd"], "0.04", "estimates work again with the new key")

    def test_signin_with_the_same_key_keeps_the_marker(self):
        self.reflected_estimate()
        before = self.marker()
        self.hidden[:] = [S.FAKE_KEY_ID, S.FAKE_SECRET]
        result = self.run_script("terminal", ["signin"], net.error_reply(404))
        self.assertError(result, "key_not_rotated", 2)
        self.assertEqual(self.marker(), before)
        self.assertError(self.run_estimate(), "credential_reflected", 4)


class ReceiptTests(MarkerCase):
    """5.7: the receipt is finalized by the normal classification, and the result names it."""

    def test_a_hit_at_the_final_price_check_keeps_a_not_sent_receipt(self):
        data, tail = self.estimated()
        result = self.run_generate(
            tail, net.estimate_reply("0.035", headers={"X-Correlation-ID": S.FAKE_KEY_ID})
        )
        self.assertError(result, "credential_reflected", 4)
        error, receipt = result[1]["error"], self.receipt()
        self.assertEqual(
            (error["receipt"], error["receipt_state"]), (receipt["receipt"], "not_sent")
        )
        self.assertEqual((receipt["state"], receipt["reason"]), ("not_sent", "price_check_failed"))
        self.assertIsNone(receipt["correlation_id"])
        self.assertEqual(self.marker()["credential"], "key_id")
        self.assertEqual(len(result[2].requests), 1, "the generation was never sent")

    def test_a_hit_after_the_dispatch_keeps_the_submitted_receipt(self):
        data, tail = self.estimated()
        reply = net.json_reply(submit_body(note=S.FAKE_SECRET))
        result = self.run_generate(tail, net.estimate_reply("0.035"), reply, claimed=True)
        self.assertError(result, "credential_reflected", 4)
        error, receipt = result[1]["error"], self.receipt()
        self.assertEqual(
            (error["receipt"], error["receipt_state"]), (receipt["receipt"], "submitted")
        )
        self.assertEqual((receipt["state"], receipt["request_id"]), ("submitted", S.REQUEST_ID))
        self.assertIn('{"event":"claimed","receipt":"' + receipt["receipt"] + '"}', result[3])

    def test_a_correlation_id_with_the_key_is_never_stored_in_the_receipt(self):
        data, tail = self.estimated()
        reply = net.json_reply(submit_body(), correlation=S.FAKE_KEY_ID)
        result = self.run_generate(tail, net.estimate_reply("0.035"), reply, claimed=True)
        self.assertError(result, "credential_reflected", 4)
        receipt = self.receipt()
        self.assertEqual((receipt["state"], receipt["correlation_id"]), ("submitted", None))
        text = "".join(
            path.read_text(encoding="ascii") for path in (self.root / "receipts").glob("*.json")
        )
        self.assertEqual(S.secret_fragments(text), [], "no piece of the key in any receipt")

    def test_a_hit_on_an_unclear_dispatch_keeps_its_outcome(self):
        data, tail = self.estimated()
        reply = net.error_reply(500, detail=S.FAKE_SECRET)
        result = self.run_generate(tail, net.estimate_reply("0.035"), reply, claimed=True)
        self.assertError(result, "credential_reflected", 4)
        self.assertEqual(result[1]["error"]["receipt_state"], "outcome_unknown")
        self.assertEqual(self.receipt()["state"], "outcome_unknown")


class OutputTests(MarkerCase):
    """5.7: the final output lines go through reflected and windowed before they are printed."""

    def failed_status(self, error, secret=None, profile="recraft"):
        if secret is not None:
            self.vault.value = self.model.encode(S.FAKE_KEY_ID, secret)
        receipt = self.submitted_receipt(profile)["receipt"]
        self.assertIsNone(self.marker(), "no marker yet: the hit comes from the output check")
        reply = net.status_reply(S.REQUEST_ID, status="failed", error=error)
        return self.run_script("rest", ["status", "--receipt=" + receipt], reply), receipt

    def test_a_window_of_the_key_in_a_printed_error_text_is_credential_reflected(self):
        result, receipt = self.failed_status("upstream said " + WINDOW)
        self.assertError(result, "credential_reflected", 4)
        error = result[1]["error"]
        self.assertEqual((error["credential"], error["receipt"]), ("key_secret", receipt))
        self.assertNotIn(WINDOW, result[3])
        self.assertEqual(self.marker()["credential"], "key_secret")

    def test_an_error_text_without_the_key_is_printed(self):
        result, _ = self.failed_status("upstream said the request failed")
        data = self.assertOk(result)
        self.assertEqual(
            (data["status"], data["error"]), ("failed", "upstream said the request failed")
        )
        self.assertIsNone(self.marker())

    def test_the_escaped_forms_are_searched_in_the_printed_lines(self):
        for secret, profile in zip(VECTORS, ("recraft", "ideogram", "grok")):
            result, _ = self.failed_status("upstream said: " + secret[:18], secret, profile)
            self.assertError(result, "credential_reflected", 4)
            self.assertNotIn(json.dumps(secret[:18])[1:-1], result[3], secret)
            self.assertEqual(self.marker()["credential"], "key_secret")
            (self.root / "reflected.json").unlink()


if __name__ == "__main__":
    unittest.main()
