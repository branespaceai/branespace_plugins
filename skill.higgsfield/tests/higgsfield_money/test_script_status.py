"""hf_rest.py status (design 8.1): the submitted precondition before any request, the bounded
wait (2, 3, 4.5, 6.75 and 10 s plus jitter, at most 12 reads, N at most 60, the deadline rule),
the reply mapping, the projection of a status object, forward-only updates and status_conflict,
Higgsfield's error text scrubbed then cut, untrusted and next.
"""

import json
from unittest import mock

from higgsfield_harness import fakes_net as net, support as S

RID, OTHER = S.REQUEST_ID, S.OTHER_REQUEST
DATA_KEYS = ["receipt", "request_id", "profile", "kind", "status", "outputs", "error"]
DATA_KEYS += ["error_cut", "error_redacted", "fence", "reads", "waited_seconds", "checked"]
DATA_KEYS = sorted(DATA_KEYS + ["cancellation", "next"])
GET_HEADERS = {"Accept": "application/json", "Accept-Encoding": "identity"}
GET_HEADERS.update({"User-Agent": "branespace-skill-higgsfield/0.1.0"})
GET_HEADERS["Authorization"] = "Key " + S.FAKE_KEY_ID + ":" + S.FAKE_SECRET
IMAGE = "https://cdn.example.com/out/1.png"
PROMPTS = ("A red fox in the snow at dawn", "A quiet harbor at dusk", "A lighthouse in a storm")
PROMPTS += ("A field of sunflowers", "An old map on a desk", "A paper boat on a pond")
PROMPTS += ("A snowy mountain cabin", "A bowl of ripe pears")
VIDEO = "https://cdn.example.com/out/clip.mp4"


def receipt_of(result):
    """The receipt of a generate: from its data, its error, or else its claimed line."""
    found = (result[1].get("data") or result[1].get("error") or {}).get("receipt")
    claims = [json.loads(line) for line in result[3].splitlines() if '"event":"claimed"' in line]
    return found or claims[0]["receipt"]


def queued(count, status="queued"):
    return [net.status_reply(RID, status) for _ in range(count)]


class StatusCase(S.ScriptTestCase):
    def status(self, rid, *steps, wait=None, **hooks):
        argv = ["status", "--receipt=" + rid] + ([] if wait is None else ["--wait=" + str(wait)])
        return self.run_script("rest", argv, *steps, **hooks)

    def submitted(self, profile="recraft", status="queued"):
        """A submitted receipt of a request of its own, so that no duplicate is refused."""
        data, tail = self.estimated(profile, PROMPTS[len(self.records())])
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID, status))
        return self.assertOk(result)["receipt"]

    def outcome(self, *steps, profile="recraft"):
        """An estimate and a generate ending as the steps make it: (receipt ID, result)."""
        data, tail = self.estimated(profile)
        result = self.run_generate(tail, *steps)
        return receipt_of(result), result

    def unchanged(self, rid, before, result, code, exit_code, requests=1):
        self.assertError(result, code, exit_code)
        self.assertEqual(len(result[2].requests), requests, "one read, never retried")
        self.assertEqual(self.receipt(rid), before, "the receipt is unchanged")
        return result[1]["error"]

    def read(self, rid, step, **hooks):
        result = self.status(rid, step, **hooks)
        return self.assertOk(result), result


class PreconditionTests(StatusCase):
    def test_without_a_state_folder_the_receipt_is_unknown_and_nothing_is_made(self):
        result = self.status("0123456789abcdef", allowed=[])
        self.assertError(result, "unknown_receipt", 3)
        self.assertEqual(result[2].requests, [])
        self.assertFalse(self.root.exists(), "status never creates the state folder")

    def test_an_unknown_receipt_id(self):
        self.submitted()
        result = self.status("fedcba9876543210")
        self.assertError(result, "unknown_receipt", 3)
        self.assertEqual(result[2].requests, [])

    def assertNoRequestId(self, rid):
        before = self.receipt(rid)
        result = self.status(rid, net.status_reply(RID, "queued"))
        self.assertError(result, "no_request_id", 2)
        self.assertEqual(result[2].requests, [], "refused before any request")
        self.assertEqual(self.receipt(rid), before)

    def test_a_not_sent_receipt_has_no_request_id(self):
        rid, result = self.outcome(net.estimate_reply("0.09"))
        self.assertError(result, "not_sent", 10)
        self.assertNoRequestId(rid)

    def test_a_refused_receipt_has_no_request_id(self):
        rid, result = self.outcome(net.estimate_reply("0.035"), net.error_reply(400))
        self.assertError(result, "submit_refused", 7)
        self.assertNoRequestId(rid)

    def test_an_outcome_unknown_receipt_has_no_request_id(self):
        rid, result = self.outcome(net.estimate_reply("0.035"), net.error_reply(503))
        self.assertError(result, "outcome_unknown", 5)
        self.assertNoRequestId(rid)

    def test_an_accepted_unverified_receipt_is_confirmed_only_by_resolve(self):
        rid, result = self.outcome(net.estimate_reply("0.035"), net.submit_reply(RID, "weird"))
        self.assertError(result, "accepted_unverified", 5)
        self.assertEqual(self.receipt(rid)["request_id"], RID, "a valid UUID is kept")
        self.assertNoRequestId(rid)

    def test_an_accepted_unverified_receipt_without_a_request_id(self):
        rid, result = self.outcome(net.estimate_reply("0.035"), net.json_reply(b"not json"))
        self.assertError(result, "accepted_unverified", 5)
        self.assertIsNone(self.receipt(rid)["request_id"])
        self.assertNoRequestId(rid)

    def test_a_pricing_receipt_left_behind_is_settled_and_has_no_request_id(self):
        template = self.submitted_receipt()
        record = dict(template, receipt="c" * 16, state="pricing", stage="price_check")
        record.update(fresh_usd=None, fresh_credits=None, request_id=None, http_status=None)
        record.update(provider_status=None, provider_checked=None, fingerprint="5" * 64)
        self.write_record("receipts", record, "receipt")
        result = self.status("c" * 16, net.status_reply(RID, "queued"))
        self.assertError(result, "no_request_id", 2)
        self.assertEqual(result[2].requests, [])
        self.assertEqual(self.receipt("c" * 16)["state"], "not_sent", "settled under the lock")

    def test_the_read_is_a_plain_get_of_the_status_route(self):
        rid = self.submitted()
        data, result = self.read(rid, net.status_reply(RID, "queued"))
        (entry,) = result[2].requests
        self.assertEqual(
            (entry["method"], entry["target"]), ("GET", "/requests/" + RID + "/status")
        )
        self.assertEqual((entry["body"], entry["headers"]), (None, GET_HEADERS))
        call = {"endpoint": "GET /requests/{id}/status", "status": 200, "prompt": None}
        self.assertEqual(result[1]["calls"], [call])
        self.assertNotIn(RID, json.dumps(result[1]["calls"]), "no request ID in calls")


class WaitTests(StatusCase):
    def test_the_wait_schedule_with_its_jitter(self):
        rid, asked = self.submitted(), []

        def jitter(low, high):
            asked.append((low, high))
            return 0.25

        result = self.status(rid, *queued(9), wait=60, jitter=jitter)
        data = self.assertOk(result)
        self.assertEqual(self.slept, [2.25, 3.25, 4.75, 7.0, 10.25, 10.25, 10.25, 10.25])
        self.assertEqual((data["reads"], data["waited_seconds"]), (9, 58.25))
        self.assertEqual(asked, [(0, 0.5)] * 9, "uniform jitter of at most 0.5 s per pause")
        self.assertEqual(len(result[2].requests), 9)

    def test_the_delays_without_jitter_grow_by_half_up_to_10_seconds(self):
        rid = self.submitted()
        data = self.assertOk(self.status(rid, *queued(9), wait=60, jitter=lambda low, high: 0.0))
        self.assertEqual(self.slept, [2.0, 3.0, 4.5, 6.75, 10.0, 10.0, 10.0, 10.0])
        self.assertEqual((data["reads"], data["waited_seconds"]), (9, 56.25))
        self.assertLessEqual(max(self.slept), 10.0, "the delay is capped at 10 s")

    def test_without_wait_there_is_one_read(self):
        rid = self.submitted()
        data = self.assertOk(self.status(rid, *queued(1)))
        self.assertEqual((data["reads"], data["waited_seconds"], self.slept), (1, 0, []))
        self.assertEqual(data["next"], "status")

    def test_the_wait_bound_stops_before_a_pause_would_pass_it(self):
        rid = self.submitted()
        data = self.assertOk(self.status(rid, *queued(2), wait=5))
        self.assertEqual((data["reads"], self.slept), (2, [2.25]))
        self.slept[:] = []
        data = self.assertOk(self.status(rid, *queued(1), wait=2))
        self.assertEqual((data["reads"], self.slept), (1, []))
        self.slept[:] = []
        data = self.assertOk(self.status(rid, *queued(2), wait=3))
        self.assertEqual((data["reads"], data["waited_seconds"]), (2, 2.25))

    def test_reads_stop_at_a_status_that_is_not_queued_or_in_progress(self):
        rid = self.submitted()
        steps = queued(1) + queued(1, "in_progress") + [net.status_reply(RID, "failed")]
        data = self.assertOk(self.status(rid, *steps, wait=60))
        self.assertEqual((data["reads"], data["status"], self.slept), (3, "failed", [2.25, 3.25]))

    def test_at_most_12_reads(self):
        rid = self.submitted()
        first, most = (
            mock.patch.object(self.rest, "FIRST_DELAY", 0.01),
            mock.patch.object(self.rest, "MAX_DELAY", 0.01),
        )
        with first, most:
            result = self.status(rid, *queued(12), wait=60, jitter=lambda low, high: 0.0)
        data = self.assertOk(result)
        self.assertEqual((data["reads"], len(result[2].requests), len(self.slept)), (12, 12, 11))
        self.assertEqual(self.rest.STATUS_READS_MAX, 12)

    def test_the_wait_is_at_most_60_seconds(self):
        rid = self.submitted()
        for text in ("61", "600", "060", "-1", "1.5"):
            with self.subTest(wait=text):
                result = self.run_script("rest", ["status", "--receipt=" + rid, "--wait=" + text])
                self.assertError(result, "bad_arguments", 2)
                self.assertEqual(result[1]["error"]["option"], "wait")
                self.assertEqual(result[2].requests, [])
        refused = self.run_script("rest", ["status", "--receipt=" + rid, "--wait=61"])
        self.assertEqual(refused[1]["error"]["rule"], "range")
        self.assertOk(self.status(rid, *queued(9), wait=60))

    def test_a_next_read_needs_the_pause_and_15_seconds_left(self):
        rid, deadline = self.submitted(), self.clock.now + 90

        def late(left):
            def step(entry):
                self.clock.now = deadline - left
                return net.status_reply(RID, "queued")

            return step

        data = self.assertOk(self.status(rid, late(17.25 - 0.01), *queued(1), wait=60))
        self.assertEqual((data["reads"], self.slept), (1, []), "2.25 s + 15 s no longer remain")
        self.clock.now, self.slept[:] = 1000.0, []
        deadline = self.clock.now + 90
        data = self.assertOk(self.status(rid, late(17.25), *queued(1), wait=60))
        self.assertEqual((data["reads"], self.slept), (2, [2.25]), "exactly enough is enough")

    def test_a_failed_read_ends_the_command_without_a_retry(self):
        rid = self.submitted()
        result = self.status(
            rid, net.status_reply(RID, "in_progress"), net.error_reply(500), wait=60
        )
        self.assertError(result, "higgsfield_unavailable", 8)
        self.assertEqual(len(result[2].requests), 2)
        self.assertEqual(
            self.receipt(rid)["provider_status"], "in_progress", "the first read is kept"
        )


class MappingTests(StatusCase):
    def test_a_valid_status_object_updates_the_receipt(self):
        rid = self.submitted()
        data, result = self.read(
            rid, net.status_reply(RID, "in_progress"), wall=lambda: S.WALL + 300
        )
        receipt = self.receipt(rid)
        checked = "2026-10-15T12:05:00Z"
        self.assertEqual(
            (receipt["provider_status"], receipt["provider_checked"]), ("in_progress", checked)
        )
        self.assertEqual((data["status"], data["checked"]), ("in_progress", "2026-10-15T12:05:00Z"))
        self.assertEqual(sorted(data), DATA_KEYS)
        found = (data["receipt"], data["request_id"], data["profile"], data["kind"])
        self.assertEqual(found, (rid, RID, "recraft", "image"))
        self.assertEqual((data["cancellation"], data["outputs"]), ("none", None))
        self.assertFalse(result[1]["untrusted"])

    def test_200_without_a_valid_status_object_is_bad_response(self):
        rid = self.submitted()
        before = self.receipt(rid)
        bodies = [b"not json", b"[]", json.dumps({"request_id": RID}).encode()]
        bodies += [json.dumps({"request_id": OTHER, "status": "queued"}).encode()]
        bodies += [json.dumps({"request_id": RID, "status": "queued", "error": 5}).encode()]
        bodies += [
            b'{"request_id": "' + RID.encode() + b'", "status": "queued", "status": "failed"}'
        ]
        for body in bodies:
            with self.subTest(body=body):
                self.unchanged(
                    rid, before, self.status(rid, net.json_reply(body)), "bad_response", 1
                )

    def test_401_is_key_rejected(self):
        rid = self.submitted()
        error = self.unchanged(
            rid, self.receipt(rid), self.status(rid, net.error_reply(401)), "key_rejected", 4
        )
        self.assertEqual(error["http_status"], 401)

    def test_404_is_request_not_found(self):
        rid = self.submitted()
        result = self.status(rid, net.error_reply(404, correlation="corr-404"))
        error = self.unchanged(rid, self.receipt(rid), result, "request_not_found", 6)
        self.assertEqual((error["http_status"], error["correlation_id"]), (404, "corr-404"))
        self.assertTrue(result[1]["untrusted"])

    def test_redirects_429_and_5xx_are_higgsfield_unavailable(self):
        rid = self.submitted()
        before = self.receipt(rid)
        for status in (301, 302, 307, 429, 500, 502, 503, 504):
            with self.subTest(status=status):
                result = self.status(rid, net.error_reply(status))
                error = self.unchanged(rid, before, result, "higgsfield_unavailable", 8)
                self.assertEqual(error["http_status"], status)

    def test_any_other_status_is_bad_response(self):
        rid = self.submitted()
        before = self.receipt(rid)
        for status in (201, 204, 400, 403, 409, 418, 422):
            with self.subTest(status=status):
                self.unchanged(
                    rid, before, self.status(rid, net.error_reply(status)), "bad_response", 1
                )


class ProjectionTests(StatusCase):
    def test_the_pinned_urls_or_none(self):
        rid = self.submitted()
        base = net.API + "/requests/" + RID
        for urls in (
            {},
            {"status_url": None, "cancel_url": None},
            {"status_url": base + "/status"},
        ):
            with self.subTest(urls=urls):
                value = dict({"request_id": RID, "status": "queued"}, **urls)
                self.assertOk(self.status(rid, net.json_reply(value)))
        before = self.receipt(rid)
        elsewhere = "https://evil.example/requests/" + RID + "/status"
        for urls in ({"status_url": elsewhere}, {"cancel_url": base + "/status"}):
            with self.subTest(urls=urls):
                value = dict({"request_id": RID, "status": "queued"}, **urls)
                self.unchanged(
                    rid, before, self.status(rid, net.json_reply(value)), "bad_response", 1
                )

    def test_another_request_answering_is_bad_response(self):
        rid = self.submitted()
        result = self.status(rid, net.status_reply(OTHER, "completed", images=[IMAGE]))
        self.unchanged(rid, self.receipt(rid), result, "bad_response", 1)

    def test_an_unknown_status_is_never_mapped(self):
        rid = self.submitted()
        before = self.receipt(rid)
        for status in ("processing", "succeeded", "FAILED", "cancelled", "", None):
            with self.subTest(status=status):
                result = self.status(rid, net.json_reply({"request_id": RID, "status": status}))
                self.unchanged(rid, before, result, "bad_response", 1)

    def test_one_to_four_images_of_an_image_profile(self):
        for count in (1, 2, 4):
            with self.subTest(count=count):
                rid = self.submitted()
                images = [IMAGE + "?n=" + str(n) for n in range(count)]
                data, _ = self.read(rid, net.status_reply(RID, "completed", images=images))
                self.assertEqual(
                    (data["status"], data["outputs"], data["next"]), ("completed", count, "save")
                )
                self.assertEqual(self.receipt(rid)["outputs"], count)
                self.assertNotIn(
                    "cdn.example.com", json.dumps(self.receipt(rid)), "no URL is stored"
                )

    def test_no_image_is_no_output(self):
        for images in ([], None):
            with self.subTest(images=images):
                rid = self.submitted()
                value = {"request_id": RID, "status": "completed"}
                value.update({} if images is None else {"images": images})
                data, _ = self.read(rid, net.json_reply(value))
                self.assertEqual((data["outputs"], data["next"]), (0, None))

    def test_images_outside_their_shape_are_bad_response(self):
        rid = self.submitted()
        before = self.receipt(rid)
        shapes = [[{"url": IMAGE}] * 5, {"url": IMAGE}, [{"href": IMAGE}], [IMAGE], [{"url": 5}]]
        for images in shapes:
            with self.subTest(images=images):
                value = {"request_id": RID, "status": "completed", "images": images}
                self.unchanged(
                    rid, before, self.status(rid, net.json_reply(value)), "bad_response", 1
                )

    def test_one_video_of_a_video_profile(self):
        rid = self.submitted("kling")
        data, _ = self.read(rid, net.status_reply(RID, "completed", video=VIDEO, images=[IMAGE]))
        self.assertEqual((data["kind"], data["outputs"], data["next"]), ("video", 1, "save"))
        before = self.receipt(rid)
        for video in ([{"url": VIDEO}], {"href": VIDEO}, VIDEO):
            with self.subTest(video=video):
                value = {"request_id": RID, "status": "completed", "video": video}
                self.unchanged(
                    rid, before, self.status(rid, net.json_reply(value)), "bad_response", 1
                )

    def test_extra_keys_are_ignored(self):
        rid = self.submitted()
        extra = {"audio": {"url": "x"}, "audios": [], "content_type": "image/png", "x": {"y": [1]}}
        data, _ = self.read(rid, net.status_reply(RID, "completed", images=[IMAGE], **extra))
        self.assertEqual(data["outputs"], 1)

    def test_outputs_are_set_only_when_completed(self):
        rid = self.submitted()
        data, _ = self.read(rid, net.status_reply(RID, "in_progress", images=[IMAGE, IMAGE]))
        self.assertEqual((data["outputs"], self.receipt(rid)["outputs"]), (None, None))


class ForwardTests(StatusCase):
    def walk(self, rid, *statuses):
        for status in statuses:
            self.assertOk(self.status(rid, net.status_reply(RID, status, images=[IMAGE])))

    def test_statuses_move_forward(self):
        rid = self.submitted()
        self.walk(rid, "queued", "in_progress", "in_progress", "completed", "completed")
        self.assertEqual(self.receipt(rid)["provider_status"], "completed")
        other = self.submitted()
        self.walk(other, "canceled")
        self.assertEqual(self.receipt(other)["provider_status"], "canceled")

    def assertConflict(self, rid, status):
        before = self.receipt(rid)
        result = self.status(rid, net.status_reply(RID, status, images=[IMAGE]))
        self.unchanged(rid, before, result, "status_conflict", 1)

    def test_in_progress_never_goes_back_to_queued(self):
        rid = self.submitted()
        self.walk(rid, "in_progress")
        self.assertConflict(rid, "queued")
        self.assertConflict(rid, "canceled")

    def test_a_terminal_status_moves_only_to_itself(self):
        moves = (("completed", "failed"), ("failed", "nsfw"), ("nsfw", "completed"))
        for first, later in moves + (("canceled", "completed"),):
            with self.subTest(first=first, later=later):
                rid = self.submitted()
                self.walk(rid, first)
                self.assertConflict(rid, later)
                self.assertConflict(rid, "queued")

    def test_provider_forward_rules(self):
        forward = self.store.provider_forward
        allowed = [
            (None, "queued"),
            (None, "completed"),
            ("queued", "queued"),
            ("queued", "in_progress"),
        ]
        allowed += [("queued", "canceled"), ("in_progress", "nsfw"), ("completed", "completed")]
        refused = [("in_progress", "queued"), ("in_progress", "canceled"), ("completed", "failed")]
        refused += [("failed", "completed"), ("canceled", "queued"), ("queued", "unknown")]
        for old, new in allowed:
            self.assertTrue(forward(old, new), (old, new))
        for old, new in refused:
            self.assertFalse(forward(old, new), (old, new))


class ErrorTextTests(StatusCase):
    def failed(self, error):
        rid = self.submitted()
        data, result = self.read(rid, net.status_reply(RID, "failed", error=error))
        return data, result

    def test_the_error_text_is_scrubbed_and_fenced_and_marks_the_result_untrusted(self):
        data, result = self.failed("Refused by moderation. See https://evil.example/appeal now")
        self.assertEqual(data["error"], "Refused by moderation. See [link removed] now")
        self.assertEqual(
            (data["error_redacted"], data["error_cut"], data["fence"]), (True, False, "```")
        )
        self.assertTrue(result[1]["untrusted"])
        self.assertNotIn("evil.example", result[3])
        self.assertEqual(data["next"], None)

    def test_a_long_error_is_cut_to_300_printed_characters(self):
        data, _ = self.failed("word " * 100)
        self.assertTrue(data["error_cut"])
        self.assertFalse(data["error_redacted"])
        self.assertEqual(len(json.dumps(data["error"])) - 2, 300)
        data, _ = self.failed("x" * 300)
        self.assertEqual((data["error"], data["error_cut"]), ("x" * 300, False))

    def test_the_scrub_runs_before_the_cut(self):
        data, result = self.failed("x" * 290 + " sk-" + "a" * 30)
        self.assertEqual((data["error_redacted"], data["error_cut"]), (True, True))
        self.assertNotIn("sk-", data["error"])
        self.assertNotIn("aaaaaaaa", result[3])

    def test_the_fence_is_longer_than_any_backtick_run(self):
        data, _ = self.failed("bad prompt: ```` here")
        self.assertEqual(data["fence"], "`````")

    def test_no_error_is_trusted(self):
        rid = self.submitted()
        data, result = self.read(rid, net.status_reply(RID, "failed"))
        found = (data["error"], data["error_cut"], data["error_redacted"], data["fence"])
        self.assertEqual(found, (None, False, False, None))
        self.assertFalse(result[1]["untrusted"])

    def test_an_error_that_is_not_text_is_bad_response(self):
        rid = self.submitted()
        before = self.receipt(rid)
        value = {"request_id": RID, "status": "failed", "error": {"detail": "x"}}
        self.unchanged(rid, before, self.status(rid, net.json_reply(value)), "bad_response", 1)


class NextTests(StatusCase):
    def test_next_follows_the_status(self):
        cases = [("queued", "status"), ("in_progress", "status"), ("failed", None)]
        cases += [("nsfw", None), ("canceled", None), ("completed", "save")]
        for status, following in cases:
            with self.subTest(status=status):
                rid = self.submitted()
                data, _ = self.read(rid, net.status_reply(RID, status, images=[IMAGE]))
                self.assertEqual(data["next"], following)
