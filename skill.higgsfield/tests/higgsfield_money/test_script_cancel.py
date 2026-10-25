"""hf_write.py cancel (design 8.2): the turn rule and the preconditions before any request, the
fresh status read, the durable dispatching cancellation before the POST, each row of the 8.2
table, a killed cancel settled as unknown by the next lock, never sent twice, and the empty POST.
"""

import json
import ssl

from higgsfield_harness import fakes_net as net, support as S

RID = S.REQUEST_ID
POST_HEADERS = {"Accept": "application/json", "Accept-Encoding": "identity", "Content-Length": "0"}
POST_HEADERS.update({"User-Agent": "branespace-skill-higgsfield/0.1.0"})
POST_HEADERS["Authorization"] = "Key " + S.FAKE_KEY_ID + ":" + S.FAKE_SECRET
PROMPTS = ("A red fox in the snow at dawn", "A quiet harbor at dusk", "A lighthouse in a storm")
PROMPTS += ("A field of sunflowers", "An old map on a desk", "A paper boat on a pond")


def receipt_of(result):
    """The receipt of a generate: from its data, its error, or else its claimed line."""
    found = (result[1].get("data") or result[1].get("error") or {}).get("receipt")
    claims = [json.loads(line) for line in result[3].splitlines() if '"event":"claimed"' in line]
    return found or claims[0]["receipt"]


def utc_at(seconds):
    return S.load("rest").STORE.utc_text(seconds)


class CancelCase(S.ScriptTestCase):
    def submitted(self, status="queued"):
        """A submitted receipt of a request of its own."""
        data, tail = self.estimated("recraft", PROMPTS[len(self.records())])
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID, status))
        return self.assertOk(result)["receipt"]

    def cancel(self, rid, *steps, turn=2, wall=S.WALL + 120, **hooks):
        hooks = dict(self.turns[turn].hooks("hf_write.py"), wall=lambda: wall, **hooks)
        return self.run_script("write", ["cancel", "--receipt=" + rid], *steps, **hooks)

    def sent(self, rid, *steps, **hooks):
        """A cancel after a fresh read that says queued: (result, the C request or None)."""
        result = self.cancel(rid, net.status_reply(RID, "queued"), *steps, **hooks)
        posts = [r for r in result[2].requests if r.get("method") == "POST"]
        return result, (posts[0] if posts else None)

    def set_cancellation(self, rid, state, at=S.WALL + 90, status=None):
        record = self.receipt(rid)
        record["cancellation"] = {"state": state, "at": utc_at(at), "http_status": status}
        self.write_record("receipts", record, "receipt")
        return record

    def reset(self, rid):
        """The cancellation of a fixture receipt set back to none, to reuse the receipt."""
        record = self.receipt(rid)
        record["cancellation"] = {"state": "none", "at": None, "http_status": None}
        self.write_record("receipts", record, "receipt")

    def refused_locally(self, result, code, exit_code):
        self.assertError(result, code, exit_code)
        self.assertEqual(result[2].requests, [], "no request")


class PreconditionTests(CancelCase):
    def test_cancel_runs_only_from_a_turn_folder(self):
        rid = self.submitted()
        result = self.run_script("write", ["cancel", "--receipt=" + rid], cwd=str(self.temp))
        self.refused_locally(result, "bad_cwd", 2)
        moved = self.cancel(rid, pwd=str(self.turns[0].work))
        self.refused_locally(moved, "bad_cwd", 2)

    def test_an_unknown_receipt(self):
        self.submitted()
        self.refused_locally(self.cancel("0123456789abcdef"), "unknown_receipt", 3)

    def assertNoRequestId(self, cases):
        for steps, code in cases:
            with self.subTest(code=code):
                data, tail = self.estimated("recraft", PROMPTS[len(self.records())])
                generated = self.run_generate(tail, *steps)
                self.assertError(generated, code)
                rid = receipt_of(generated)
                before = self.receipt(rid)
                self.refused_locally(self.cancel(rid, net.status_reply(RID)), "no_request_id", 2)
                self.assertEqual(self.receipt(rid), before)

    def test_receipts_that_were_never_submitted_have_no_request_id(self):
        cases = [((net.estimate_reply("0.09"),), "not_sent")]
        cases += [((net.estimate_reply("0.035"), net.error_reply(400)), "submit_refused")]
        cases += [((net.estimate_reply("0.035"), net.error_reply(503)), "outcome_unknown")]
        self.assertNoRequestId(cases)

    def test_an_accepted_unverified_receipt_with_a_uuid_has_no_confirmed_request_id(self):
        steps = (net.estimate_reply("0.035"), net.submit_reply(RID, "weird"))
        self.assertNoRequestId([(steps, "accepted_unverified")])

    def test_a_cancel_already_sent_is_cancel_done(self):
        for state in ("accepted", "too_late", "refused", "unknown"):
            with self.subTest(state=state):
                rid = self.submitted()
                before = self.set_cancellation(
                    rid, state, status=202 if state == "accepted" else None
                )
                result = self.cancel(rid, net.status_reply(RID), net.json_reply({}, 202))
                self.refused_locally(result, "cancel_done", 2)
                self.assertEqual(self.receipt(rid), before)

    def test_a_reflected_key_marker_refuses_before_any_request(self):
        rid = self.submitted()
        state = self.store.open_state(str(self.root), True)
        try:
            self.store.lock_state(state, utc_at(S.WALL))
            key_fp = self.model.key_fp(self.store.state_key(state), S.FAKE_KEY_ID)
            self.store.write_marker(state, utc_at(S.WALL), "pair", key_fp)
        finally:
            state.close()
        self.refused_locally(self.cancel(rid, net.status_reply(RID)), "credential_reflected", 4)


class FreshReadTests(CancelCase):
    def test_a_request_no_longer_queued_is_not_queued(self):
        for status in ("in_progress", "completed", "failed", "canceled"):
            with self.subTest(status=status):
                rid = self.submitted()
                reply = net.status_reply(RID, status, images=["https://cdn.example.com/1.png"])
                result = self.cancel(rid, reply, net.json_reply({}, 202))
                self.assertError(result, "not_queued", 2)
                self.assertEqual(result[1]["error"]["status"], status)
                self.assertEqual(len(result[2].requests), 1, "only the fresh read")
                receipt = self.receipt(rid)
                self.assertEqual(receipt["provider_status"], status, "the fresh status is kept")
                self.assertEqual(receipt["cancellation"]["state"], "none")

    def test_a_failed_fresh_read_sends_no_cancel(self):
        for step, code in (
            (net.error_reply(404), "request_not_found"),
            (net.error_reply(500), "higgsfield_unavailable"),
        ):
            with self.subTest(code=code):
                rid = self.submitted()
                result = self.cancel(rid, step, net.json_reply({}, 202))
                self.assertError(result, code)
                self.assertEqual(len(result[2].requests), 1)
                self.assertEqual(self.receipt(rid)["cancellation"]["state"], "none")

    def test_the_cancellation_is_durable_before_the_post(self):
        rid, seen = self.submitted(), []

        def post(entry):
            seen.append(self.receipt(rid)["cancellation"])
            return net.json_reply({}, 202)

        result, entry = self.sent(rid, post, wall=S.WALL + 125)
        self.assertOk(result)
        self.assertEqual(
            seen, [{"state": "dispatching", "at": utc_at(S.WALL + 125), "http_status": None}]
        )

    def test_the_cancel_request_is_an_empty_post(self):
        rid = self.submitted()
        result, entry = self.sent(rid, net.json_reply({}, 202))
        self.assertEqual(
            (entry["method"], entry["target"]), ("POST", "/requests/" + RID + "/cancel")
        )
        self.assertIsNone(entry["body"])
        self.assertEqual(entry["headers"], POST_HEADERS)
        self.assertNotIn("Content-Type", entry["headers"])
        self.assertNotIn("Idempotency-Key", entry["headers"])
        endpoints = [call["endpoint"] for call in result[1]["calls"]]
        self.assertEqual(endpoints, ["GET /requests/{id}/status", "POST /requests/{id}/cancel"])
        self.assertTrue(all(call["prompt"] is None for call in result[1]["calls"]))


class ReplyTests(CancelCase):
    def test_202_is_accepted(self):
        rid = self.submitted()
        result, entry = self.sent(rid, net.json_reply({}, 202, correlation="corr-202"))
        data = self.assertOk(result)
        cancellation = {"state": "accepted", "at": utc_at(S.WALL + 120), "http_status": 202}
        expected = {
            "receipt": rid,
            "request_id": RID,
            "cancellation": cancellation,
            "next": "status",
        }
        expected.update(http_status=202, correlation_id="corr-202")
        self.assertEqual(data, expected)
        self.assertTrue(result[1]["untrusted"], "a correlation ID is printed")
        self.assertEqual(self.receipt(rid)["cancellation"], cancellation)
        self.assertEqual(self.receipt(rid)["provider_status"], "queued", "accepted, not canceled")
        plain, _ = self.sent(self.submitted(), net.json_reply({}, 202))
        self.assertFalse(plain[1]["untrusted"])

    def assertRow(self, step, code, exit_code, state, status, rid=None):
        rid = rid or self.submitted()
        result, entry = self.sent(rid, step)
        self.assertError(result, code, exit_code)
        self.assertEqual(len(result[2].requests), 2, "one read and one cancel, never retried")
        found = self.receipt(rid)["cancellation"]
        self.assertEqual((found["state"], found["http_status"]), (state, status))
        return rid, result[1]["error"]

    def test_400_is_too_late(self):
        rid, error = self.assertRow(net.error_reply(400), "cancel_too_late", 2, "too_late", 400)
        self.assertEqual(error["http_status"], 400)

    def test_401_is_refused_as_key_rejected(self):
        rid, error = self.assertRow(net.error_reply(401), "key_rejected", 4, "refused", 401)
        self.assertEqual(error["http_status"], 401)

    def test_404_is_refused_as_request_not_found(self):
        rid, error = self.assertRow(net.error_reply(404), "request_not_found", 6, "refused", 404)
        self.assertEqual(error["http_status"], 404)

    def test_a_connect_failure_is_not_sent_and_a_new_cancel_is_allowed(self):
        cases = [
            (ConnectionRefusedError(), "network_error"),
            (ssl.SSLError("certificate"), "tls_failed"),
        ]
        for failure, code in cases:
            with self.subTest(code=code):
                rid, _ = self.assertRow(net.Phase("connect", failure), code, 8, "not_sent", None)
                again, entry = self.sent(rid, net.json_reply({}, 202))
                self.assertOk(again)
                self.assertEqual(self.receipt(rid)["cancellation"]["state"], "accepted")

    def test_any_other_reply_is_unknown(self):
        rid = self.submitted()
        for status in (200, 201, 204, 302, 403, 409, 422, 429, 500, 503):
            with self.subTest(status=status):
                self.reset(rid)
                step = net.error_reply(status)
                self.assertRow(step, "cancel_unknown", 8, "unknown", status, rid=rid)

    def test_a_failure_after_connect_is_unknown(self):
        rid = self.submitted()
        for phase in ("request", "getresponse", "read"):
            with self.subTest(phase=phase):
                self.reset(rid)
                step = net.Phase(phase, ConnectionResetError())
                status = 200 if phase == "read" else None  # the double's status line came first
                self.assertRow(step, "cancel_unknown", 8, "unknown", status, rid=rid)

    def test_a_reply_holding_the_key_is_credential_reflected(self):
        rid = self.submitted()
        result, entry = self.sent(rid, net.json_reply({"echo": S.FAKE_KEY_ID}, 202))
        self.assertError(result, "credential_reflected", 4)
        self.assertEqual(
            (result[1]["error"]["receipt"], result[1]["error"]["credential"]), (rid, "key_id")
        )
        self.assertEqual(
            self.receipt(rid)["cancellation"]["state"], "accepted", "the outcome is kept"
        )
        self.assertTrue((self.root / "reflected.json").exists())


class OnceTests(CancelCase):
    def test_never_sent_twice(self):
        for step in (net.json_reply({}, 202), net.error_reply(500), net.error_reply(400)):
            with self.subTest(status=step.status):
                rid = self.submitted()
                first, _ = self.sent(rid, step)
                second = self.cancel(rid, net.status_reply(RID), net.json_reply({}, 202))
                self.refused_locally(second, "cancel_done", 2)

    def test_a_killed_cancel_is_settled_as_unknown_by_the_next_lock(self):
        rid = self.submitted()
        self.set_cancellation(rid, "dispatching", at=S.WALL + 100)
        status = self.run_script("rest", ["status", "--receipt=" + rid], net.status_reply(RID))
        self.assertEqual(self.assertOk(status)["cancellation"], "unknown")
        found = self.receipt(rid)["cancellation"]
        self.assertEqual(
            found, {"state": "unknown", "at": utc_at(S.WALL + 100), "http_status": None}
        )
        self.refused_locally(self.cancel(rid, net.status_reply(RID)), "cancel_done", 2)

    def test_the_cancel_itself_settles_a_killed_cancel_first(self):
        rid = self.submitted()
        self.set_cancellation(rid, "dispatching", at=S.WALL + 100)
        result = self.cancel(rid, net.status_reply(RID), net.json_reply({}, 202))
        self.refused_locally(result, "cancel_done", 2)
        self.assertEqual(self.receipt(rid)["cancellation"]["state"], "unknown")
