"""save (design 8.3, 9.1, 6.1-6.3; hf_results.py, build note 1): the submitted precondition
before any request; the flow of image and video profiles with one to four outputs; part, record,
then final name by os.link, never os.replace, so an unrecorded file is never overwritten; a
second save without any request; a missing file downloaded again, its entry replaced only while
the file is missing; a changed file refused; private folders and files; printed paths with ~;
no file or part left after a failed download; untrusted whenever download hosts are printed;
not_completed and no_outputs; JPEG sizes from the first frame; attachable and reason.
"""

import hashlib
import os
import shutil
import stat
from unittest import mock

from higgsfield_harness import fakes_media as media, fakes_net as net, support as S

HOST, OTHER_HOST = "cdn.example.com", "media.example.net"
URLS = ["https://cdn.example.com/out/" + str(n) + ".png" for n in (1, 2, 3, 4)]
OTHER_URL = "https://media.example.net/b/2.png"
PROMPTS = ("A grey heron by a quiet pond", "A paper boat on a puddle", "Three red apples on snow")
PNG = media.png(64, 48)
MIB = 1024 * 1024
STATUS_CALL = {"endpoint": "GET /requests/{id}/status", "status": 200, "prompt": None}
NOTICE = "Saved files stay until you delete them. Higgsfield keeps outputs for at least seven days."
DATA_KEYS = ["download", "downloaded", "files", "folder", "notice", "receipt", "request_id"]
FILE_KEYS = ["attachable", "bytes", "file", "height", "reason", "sha256", "type", "width"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def mode(path):
    return stat.S_IMODE(os.lstat(str(path)).st_mode)


def download(host, status=200):
    return {"endpoint": "GET download", "host": host, "status": status, "prompt": None}


class Watched(net.FakeResponse):
    """A reply that records, at every read, the receipt's results folder and recorded entries;
    before is called once, at the first read."""

    def __init__(self, case, receipt_id, body, before=None):
        head = {"Content-Type": "image/png", "Content-Length": str(len(body))}
        super().__init__(200, body, head, chunk=16)
        self.case, self.receipt_id, self.before, self.seen = case, receipt_id, before, []

    def read1(self, size=-1):
        if self.before is not None and not self.seen:
            self.before()
        names = sorted(os.listdir(str(self.case.root / "results" / self.receipt_id)))
        self.seen.append((names, len(self.case.receipt(self.receipt_id)["results"])))
        return net.FakeResponse.read1(self, size)

    read = read1


class SaveCase(S.ScriptTestCase):
    def submitted(self, profile="recraft", prompt=S.PROMPT):
        """A receipt that Higgsfield accepted: estimate in turn 0, generate in turn 1."""
        _, tail = self.estimated(profile, prompt=prompt)
        steps = (net.estimate_reply("0.035"), net.submit_reply(S.REQUEST_ID))
        return self.receipt(self.assertOk(self.run_generate(tail, *steps))["receipt"])

    def generated(self, reply, prompt):
        """The receipt a generate leaves behind whatever its outcome."""
        before = {row["receipt"] for row in self.records()}
        _, tail = self.estimated("recraft", prompt=prompt)
        self.run_generate(tail, net.estimate_reply("0.035"), reply)
        return [row for row in self.records() if row["receipt"] not in before][0]

    def save(self, receipt, *replies, images=None, video=None, status="completed", step=None,
             failures=None, answers=None):  # fmt: skip
        """One save; step False means no status read may happen."""
        if step is None:
            step = net.status_reply(S.REQUEST_ID, status, images=images, video=video)
        self.downloads = net.FakeDownloads(*replies, failures=failures, clock=self.clock)
        self.resolver = net.FakeResolver(answers)
        argv, steps = ["save", "--receipt=" + receipt["receipt"]], [] if step is False else [step]
        return self.run_script(
            "rest", argv, *steps, download=self.downloads, resolver=self.resolver
        )

    def saved(self, profile="recraft", body=PNG, prompt=S.PROMPT, content_type="image/png"):
        receipt = self.submitted(profile, prompt)
        result = self.save(receipt, net.media_reply(body, content_type), images=URLS[:1])
        self.assertOk(result)
        return receipt, result

    def folder(self, receipt):
        return self.root / "results" / receipt["receipt"]

    def names(self, receipt):
        return sorted(os.listdir(str(self.folder(receipt))))

    def private_folder(self, path):
        os.mkdir(str(path))
        os.chmod(str(path), 0o700)
        return path

    def put(self, path, data, mode=0o600):
        path.write_bytes(data)
        os.chmod(str(path), mode)


class PreconditionTests(SaveCase):
    def test_refused_not_sent_and_uncertain_receipts_are_no_request_id(self):
        replies = (net.error_reply(400), net.Phase("connect", ConnectionRefusedError(61, "no")))
        replies += (net.error_reply(500),)
        for reply, prompt in zip(replies, PROMPTS):
            receipt = self.generated(reply, prompt)
            with self.subTest(state=receipt["state"]):
                self.assertNotEqual(receipt["state"], "submitted")
                self.assertError(self.save(receipt, step=False), "no_request_id", 2)
                self.assertFalse((self.root / "results").exists())
        states = sorted(row["state"] for row in self.records())
        self.assertEqual(states, ["not_sent", "outcome_unknown", "refused"])

    def test_an_accepted_unverified_receipt_with_a_request_id_is_no_request_id(self):
        receipt = self.generated(net.submit_reply(S.REQUEST_ID, "weird"), PROMPTS[0])
        self.assertEqual(
            (receipt["state"], receipt["request_id"]), ("accepted_unverified", S.REQUEST_ID)
        )
        result = self.save(receipt, step=False)
        self.assertError(result, "no_request_id", 2)
        self.assertEqual((result[1]["calls"], result[2].requests), ([], []))

    def test_an_unknown_receipt(self):
        self.submitted()
        self.assertError(
            self.save({"receipt": "0123456789abcdef"}, step=False), "unknown_receipt", 3
        )


class FlowTests(SaveCase):
    def test_one_png_is_saved_recorded_and_printed(self):
        receipt, result = self.saved()
        data, envelope = result[1]["data"], result[1]
        self.assertEqual(sorted(data), DATA_KEYS)
        entry = {"file": "image-1.png", "bytes": len(PNG), "sha256": sha(PNG), "type": "image/png"}
        entry.update(width=64, height=48)
        self.assertEqual(data["files"], [dict(entry, attachable=True, reason=None)])
        self.assertEqual(sorted(data["files"][0]), FILE_KEYS)
        self.assertEqual((data["receipt"], data["request_id"]), (receipt["receipt"], S.REQUEST_ID))
        self.assertEqual(
            (data["downloaded"], data["download"]), (1, {"hosts": [HOST], "redirects": 0})
        )
        self.assertEqual((data["notice"], envelope["untrusted"]), (NOTICE, True))
        self.assertEqual(envelope["calls"], [STATUS_CALL, download(HOST)])
        row = self.receipt(receipt["receipt"])
        self.assertEqual(
            (row["provider_status"], row["outputs"], row["results"]), ("completed", 1, [entry])
        )
        self.assertEqual(self.names(receipt), ["image-1.png"])
        path = self.folder(receipt) / "image-1.png"
        self.assertEqual(
            (path.read_bytes(), mode(path), os.lstat(str(path)).st_nlink), (PNG, 0o600, 1)
        )

    def test_four_images_on_two_hosts(self):
        receipt = self.submitted()
        bodies = [PNG, media.jpeg(640, 480), media.webp(300, 200), media.png(32, 32)]
        urls = [URLS[0], OTHER_URL, URLS[2], "https://media.example.net/b/4.png"]
        replies = [
            net.media_reply(b, t) for b, t in zip(bodies, ("image/png", "image/jpeg", None, None))
        ]
        data = self.assertOk(self.save(receipt, *replies, images=urls))
        files = [
            (f["file"], f["bytes"], f["sha256"], f["width"], f["height"]) for f in data["files"]
        ]
        expected = [("image-1.png", 68, sha(bodies[0]), 64, 48)]
        expected += [("image-2.jpg", len(bodies[1]), sha(bodies[1]), 640, 480)]
        expected += [("image-3.webp", len(bodies[2]), sha(bodies[2]), 300, 200)]
        expected += [("image-4.png", len(bodies[3]), sha(bodies[3]), 32, 32)]
        self.assertEqual(files, expected)
        self.assertEqual(
            (data["downloaded"], data["download"]),
            (4, {"hosts": [HOST, OTHER_HOST], "redirects": 0}),
        )
        self.assertEqual(
            self.names(receipt), ["image-1.png", "image-2.jpg", "image-3.webp", "image-4.png"]
        )
        for name, body in zip(self.names(receipt), bodies):
            self.assertEqual((self.folder(receipt) / name).read_bytes(), body)
        self.assertEqual(self.receipt(receipt["receipt"])["outputs"], 4)

    def test_video_profiles_save_one_mp4_or_mov(self):
        cases = (("kling", media.mp4(), "video/mp4", "video.mp4"),)
        cases += (("minimax", media.mov(), "video/quicktime", "video.mov"),)
        for profile, body, content_type, name in cases:
            with self.subTest(profile=profile):
                receipt = self.submitted(profile)
                url = "https://cdn.example.com/out/" + name
                data = self.assertOk(
                    self.save(receipt, net.media_reply(body, content_type), video=url)
                )
                expected = {
                    "file": name,
                    "bytes": len(body),
                    "sha256": sha(body),
                    "type": content_type,
                }
                expected.update(width=None, height=None, attachable=False, reason="type")
                self.assertEqual(data["files"], [expected])
                self.assertEqual(self.names(receipt), [name])

    def test_the_bytes_are_kept_exactly_as_received(self):
        marked = PNG[:-12] + b"\x00\x00\x00\x08tEXtC2PA" + b"\x00\x00\x00\x00" + PNG[-12:]
        receipt, result = self.saved(body=marked)
        self.assertEqual((self.folder(receipt) / "image-1.png").read_bytes(), marked)
        self.assertEqual(result[1]["data"]["files"][0]["sha256"], sha(marked))

    def test_one_redirect_is_reported(self):
        receipt = self.submitted()
        data = self.assertOk(
            self.save(receipt, net.redirect_reply(OTHER_URL), net.media_reply(PNG), images=URLS[:1])
        )
        self.assertEqual(
            (data["downloaded"], data["download"]),
            (1, {"hosts": [HOST, OTHER_HOST], "redirects": 1}),
        )


class OrderTests(SaveCase):
    """Part, then record, then the final name by os.link."""

    def test_the_entry_is_recorded_before_the_final_name_exists(self):
        receipt = self.submitted()
        reply = Watched(self, receipt["receipt"], PNG)
        original, observed = self.rest.RESULTS.link_part, []

        def link_part(folder, number, final):
            names = sorted(os.listdir(str(self.folder(receipt))))
            observed.append((names, self.receipt(receipt["receipt"])["results"], number, final))
            return original(folder, number, final)

        with mock.patch.object(self.rest.RESULTS, "link_part", link_part):
            self.assertOk(self.save(receipt, reply, images=URLS[:1]))
        self.assertTrue(reply.seen)
        self.assertEqual(set(map(repr, reply.seen)), {repr(([".output-1.part"], 0))})
        entry = {"file": "image-1.png", "bytes": 68, "sha256": sha(PNG), "type": "image/png"}
        self.assertEqual(
            observed, [([".output-1.part"], [dict(entry, width=64, height=48)], 1, "image-1.png")]
        )
        self.assertEqual(self.names(receipt), ["image-1.png"])

    def test_the_final_name_comes_from_os_link_never_os_replace(self):
        receipt = self.submitted()
        links, replaced, real_link, real_replace = [], [], os.link, os.replace

        def link(*arguments, **keywords):
            links.append(arguments[:2])
            return real_link(*arguments, **keywords)

        def replace(*arguments, **keywords):
            replaced.append(arguments[:2])
            return real_replace(*arguments, **keywords)

        with mock.patch.object(os, "link", link), mock.patch.object(os, "replace", replace):
            self.assertOk(self.save(receipt, net.media_reply(PNG), images=URLS[:1]))
        self.assertEqual(links, [(".output-1.part", "image-1.png")])
        self.assertFalse(
            [pair for pair in replaced if "output" in str(pair[0]) or "image-" in str(pair[1])]
        )

    def test_an_unrecorded_file_under_the_final_name_is_never_overwritten(self):
        receipt = self.submitted()
        self.private_folder(self.root / "results")
        self.private_folder(self.folder(receipt))
        self.put(self.folder(receipt) / "image-1.png", b"the user's own file")
        self.assertError(
            self.save(receipt, net.media_reply(PNG), images=URLS[:1]), "results_unsafe", 3
        )
        self.assertEqual(
            (self.folder(receipt) / "image-1.png").read_bytes(), b"the user's own file"
        )
        self.assertError(
            self.save(receipt, net.media_reply(PNG), images=URLS[:1]), "results_unsafe", 3
        )
        self.assertEqual(
            (self.folder(receipt) / "image-1.png").read_bytes(), b"the user's own file"
        )
        self.assertEqual(self.names(receipt), ["image-1.png"])


class RepeatTests(SaveCase):
    def test_a_second_save_makes_no_request(self):
        receipt, first = self.saved()
        result = self.save(receipt, step=False)
        data = self.assertOk(result)
        self.assertEqual((data["downloaded"], data["download"]), (0, {"hosts": [], "redirects": 0}))
        self.assertEqual((data["files"], result[1]["calls"]), (first[1]["data"]["files"], []))
        self.assertEqual((result[1]["untrusted"], self.downloads.connections), (False, []))

    def test_a_missing_file_is_downloaded_again_and_its_entry_replaced(self):
        receipt, _ = self.saved()
        os.unlink(str(self.folder(receipt) / "image-1.png"))
        again = media.png(65, 49)
        data = self.assertOk(self.save(receipt, net.media_reply(again), images=URLS[:1]))
        self.assertEqual((data["downloaded"], data["files"][0]["sha256"]), (1, sha(again)))
        entry = {
            "file": "image-1.png",
            "bytes": len(again),
            "sha256": sha(again),
            "type": "image/png",
        }
        self.assertEqual(
            self.receipt(receipt["receipt"])["results"], [dict(entry, width=65, height=49)]
        )
        self.assertEqual((self.folder(receipt) / "image-1.png").read_bytes(), again)

    def test_only_the_missing_file_is_downloaded_again(self):
        receipt = self.submitted()
        second = media.png(20, 10)
        self.assertOk(
            self.save(receipt, net.media_reply(PNG), net.media_reply(second), images=URLS[:2])
        )
        os.unlink(str(self.folder(receipt) / "image-2.png"))
        data = self.assertOk(self.save(receipt, net.media_reply(second), images=URLS[:2]))
        self.assertEqual([c["target"] for c in self.downloads.connections], ["/out/2.png"])
        self.assertEqual(
            (data["downloaded"], [f["file"] for f in data["files"]]),
            (1, ["image-1.png", "image-2.png"]),
        )

    def test_a_changed_file_is_results_unsafe_before_any_request(self):
        for changed, prompt in zip((b"\x89PNG" + b"x" * 64, b"short"), PROMPTS):
            receipt, _ = self.saved(prompt=prompt)
            self.put(self.folder(receipt) / "image-1.png", changed)
            result = self.save(receipt, step=False)
            self.assertError(result, "results_unsafe", 3)
            self.assertEqual((result[1]["calls"], self.downloads.connections), ([], []))
            self.assertEqual((self.folder(receipt) / "image-1.png").read_bytes(), changed)

    def test_an_entry_is_replaced_only_while_its_file_is_missing(self):
        receipt, _ = self.saved()
        state, now = self.store.open_state(str(self.root), False), "2026-10-15T12:05:00Z"
        folder = None
        try:
            self.store.lock_state(state, now)
            folder = self.rest.RESULTS.results_folder(state, receipt["receipt"], False)
            current = self.receipt(receipt["receipt"])
            entry = dict(current["results"][0], sha256="0" * 64, bytes=9)
            with self.assertRaises(self.store.Refused) as caught:
                self.store.record_result(state, current, entry, folder, now)
            self.assertEqual(caught.exception.code, "results_unsafe")
            self.assertEqual(self.receipt(receipt["receipt"]), current)
            os.unlink(str(self.folder(receipt) / "image-1.png"))
            self.assertEqual(
                self.store.record_result(state, current, entry, folder, now)["results"], [entry]
            )
            self.assertEqual(self.receipt(receipt["receipt"])["results"], [entry])
        finally:
            self.store.close(folder)
            state.close()

    def test_a_file_restored_during_the_download_keeps_its_entry(self):
        receipt, _ = self.saved()
        path = self.folder(receipt) / "image-1.png"
        os.unlink(str(path))
        old = self.receipt(receipt["receipt"])["results"]
        reply = Watched(
            self, receipt["receipt"], media.png(70, 70), before=lambda: self.put(path, PNG)
        )
        self.assertError(self.save(receipt, reply, images=URLS[:1]), "results_unsafe", 3)
        self.assertEqual(
            (self.receipt(receipt["receipt"])["results"], path.read_bytes()), (old, PNG)
        )


class PrivacyTests(SaveCase):
    def test_new_folders_are_0700_and_files_0600(self):
        old = os.umask(0)
        self.addCleanup(os.umask, old)
        receipt, _ = self.saved()
        self.assertEqual((mode(self.root / "results"), mode(self.folder(receipt))), (0o700, 0o700))
        self.assertEqual(mode(self.folder(receipt) / "image-1.png"), 0o600)

    def test_a_folder_that_is_not_private_is_results_unsafe(self):
        receipt, _ = self.saved()
        for path in (self.root / "results", self.folder(receipt)):
            for bits in (0o750, 0o740, 0o701, 0o755):
                with self.subTest(path=path.name, bits=oct(bits)):
                    os.chmod(str(path), bits)
                    self.assertError(self.save(receipt, step=False), "results_unsafe", 3)
                    os.chmod(str(path), 0o700)
        self.assertOk(self.save(receipt, step=False))

    def test_a_group_readable_results_folder_made_before_any_save_is_refused(self):
        receipt = self.submitted()
        os.mkdir(str(self.root / "results"))
        os.chmod(str(self.root / "results"), 0o750)
        self.assertError(
            self.save(receipt, net.media_reply(PNG), images=URLS[:1]), "results_unsafe", 3
        )
        self.assertEqual(os.listdir(str(self.root / "results")), [])

    def test_a_symlinked_folder_is_results_unsafe(self):
        receipt, _ = self.saved()
        for path in (self.folder(receipt), self.root / "results"):
            with self.subTest(path=path.name):
                moved = self.temp / ("moved-" + path.name)
                os.rename(str(path), str(moved))
                os.symlink(str(moved), str(path))
                self.assertError(self.save(receipt, step=False), "results_unsafe", 3)
                os.unlink(str(path))
                os.rename(str(moved), str(path))
        self.assertOk(self.save(receipt, step=False))

    def test_a_saved_file_that_is_not_private_is_results_unsafe(self):
        receipt, _ = self.saved()
        path = self.folder(receipt) / "image-1.png"
        for bits in (0o640, 0o604, 0o700, 0o4600):
            with self.subTest(bits=oct(bits)):
                os.chmod(str(path), bits)
                self.assertError(self.save(receipt, step=False), "results_unsafe", 3)
        os.chmod(str(path), 0o600)
        os.link(str(path), str(self.temp / "second-name"))
        self.assertError(self.save(receipt, step=False), "results_unsafe", 3)
        os.unlink(str(self.temp / "second-name"))
        shutil.copyfile(str(path), str(self.temp / "copy.png"))
        os.unlink(str(path))
        os.symlink(str(self.temp / "copy.png"), str(path))
        self.assertError(self.save(receipt, step=False), "results_unsafe", 3)

    def test_printed_paths_use_the_tilde(self):
        receipt, result = self.saved()
        shown = "~" + str(self.root)[len(str(self.home)) :] + "/results/" + receipt["receipt"]
        self.assertEqual(result[1]["data"]["folder"], shown)
        self.assertNotIn(str(self.home), result[3])
        self.assertNotIn(str(self.temp), result[3])


class FailureTests(SaveCase):
    def test_no_file_or_part_is_left_after_a_failed_download(self):
        slow = net.FakeResponse(
            200, media.sized(PNG, 400), {"Content-Type": "image/png"}, chunk=40, pace=30
        )
        cases = [("download_failed", net.media_reply(PNG, status=404))]
        cases += [
            (
                "unexpected_content",
                net.media_reply(media.DECOYS["html"], "application/octet-stream"),
            )
        ]
        cases += [("deadline_exceeded", slow)]
        cases += [
            (
                "download_too_large",
                net.media_reply(PNG, headers={"Content-Length": str(24 * MIB + 1)}),
            )
        ]
        cases += [("unexpected_content", net.media_reply(PNG, "image/webp"))]
        for (code, reply), prompt in zip(
            cases, (S.PROMPT,) + PROMPTS + ("A blue kite in the wind",)
        ):
            with self.subTest(code=code):
                receipt = self.submitted(prompt=prompt)
                self.assertError(self.save(receipt, reply, images=URLS[:1]), code, None)
                self.assertEqual(self.names(receipt), [])
                self.assertEqual(self.receipt(receipt["receipt"])["results"], [])
        data = self.assertOk(self.save(receipt, net.media_reply(PNG), images=URLS[:1]))
        self.assertEqual(data["downloaded"], 1)

    def test_a_failure_on_a_later_image_keeps_the_earlier_ones(self):
        receipt = self.submitted()
        result = self.save(
            receipt, net.media_reply(PNG), net.media_reply(PNG, status=500), images=URLS[:2]
        )
        self.assertError(result, "download_failed", 9)
        self.assertEqual(self.names(receipt), ["image-1.png"])
        self.assertEqual(
            [e["file"] for e in self.receipt(receipt["receipt"])["results"]], ["image-1.png"]
        )
        data = self.assertOk(self.save(receipt, net.media_reply(PNG), images=URLS[:2]))
        self.assertEqual((data["downloaded"], len(data["files"])), (1, 2))

    def test_a_stale_part_is_removed_by_the_next_lock(self):
        receipt, _ = self.saved()
        os.unlink(str(self.folder(receipt) / "image-1.png"))
        self.put(self.folder(receipt) / ".output-1.part", b"left by a killed save")
        self.assertOk(self.save(receipt, net.media_reply(PNG), images=URLS[:1]))
        self.assertEqual(self.names(receipt), ["image-1.png"])

    def test_not_completed_carries_the_status(self):
        receipt = self.submitted()
        for status in ("queued", "in_progress", "failed"):
            with self.subTest(status=status):
                result = self.save(receipt, net.media_reply(PNG), status=status)
                self.assertError(result, "not_completed", 2)
                self.assertEqual(result[1]["error"].get("status"), status)
                self.assertEqual(self.receipt(receipt["receipt"])["provider_status"], status)
                self.assertEqual(self.downloads.connections, [])
        self.assertFalse(self.folder(receipt).exists())

    def test_no_outputs_of_the_profiles_kind(self):
        cases = (
            ("recraft", {"images": []}),
            ("recraft", {}),
            ("recraft", {"video": {"url": URLS[0]}}),
        )
        cases += (("kling", {}), ("kling", {"images": [{"url": URLS[0]}]}))
        for (profile, fields), prompt in zip(
            cases, (S.PROMPT,) + PROMPTS + ("A blue kite in the wind",)
        ):
            with self.subTest(profile=profile, fields=sorted(fields)):
                receipt = self.submitted(profile, prompt)
                step = net.status_reply(S.REQUEST_ID, "completed", **fields)
                result = self.save(receipt, net.media_reply(PNG), step=step)
                self.assertError(result, "no_outputs", 9)
                self.assertEqual(
                    (self.receipt(receipt["receipt"])["outputs"], self.downloads.connections),
                    (0, []),
                )


class TrustAndSizeTests(SaveCase):
    def test_untrusted_follows_the_printed_hosts(self):
        receipt, first = self.saved()
        self.assertEqual(
            (first[1]["untrusted"], first[1]["data"]["download"]["hosts"]), (True, [HOST])
        )
        second = self.save(receipt, step=False)
        self.assertEqual(
            (second[1]["untrusted"], second[1]["data"]["download"]["hosts"]), (False, [])
        )
        failed = self.save(self.submitted(prompt=PROMPTS[0]), net.media_reply(PNG), status="queued")
        self.assertEqual(failed[1]["untrusted"], False)

    def test_an_error_that_prints_a_download_host_is_untrusted(self):
        too_large = net.media_reply(PNG, headers={"Content-Length": str(24 * MIB + 1)})
        slow = net.FakeResponse(
            200, media.sized(PNG, 400), {"Content-Type": "image/png"}, chunk=40, pace=30
        )
        for (code, reply), prompt in zip(
            (("download_too_large", too_large), ("deadline_exceeded", slow)), PROMPTS
        ):
            with self.subTest(code=code):
                result = self.save(self.submitted(prompt=prompt), reply, images=URLS[:1])
                self.assertError(result, code, None)
                self.assertIn(download(HOST), result[1]["calls"])
                self.assertIs(result[1]["untrusted"], True, "the calls print a download host (4.5)")

    def test_jpeg_sizes_come_from_the_first_frame(self):
        body = media.jpeg(1200, 800, marker=0xC2, padding=100000)
        receipt, result = self.saved(body=body, content_type="image/jpeg")
        found = result[1]["data"]["files"][0]
        self.assertEqual(
            (found["file"], found["width"], found["height"]), ("image-1.jpg", 1200, 800)
        )
        self.assertEqual(self.receipt(receipt["receipt"])["results"][0]["width"], 1200)

    def test_a_jpeg_without_a_frame_in_its_first_mib_has_unknown_size(self):
        body = media.jpeg(1200, 800, padding=MIB + 100)
        _, result = self.saved(body=body, content_type=None)
        found = result[1]["data"]["files"][0]
        self.assertEqual((found["width"], found["height"]), (None, None))
        self.assertEqual((found["attachable"], found["reason"]), (False, "too_large"))

    def test_the_attachable_and_reason_fields(self):
        cases = [(media.png(8000, 5000), True, None), (media.png(8001, 10), False, "dimensions")]
        cases += [
            (media.png(7000, 7000), False, "dimensions"),
            (media.sized(PNG, 786433), False, "too_large"),
        ]
        cases += [
            (media.sized(PNG, 786432), True, None),
            (media.jpeg(sof=False), False, "dimensions"),
        ]
        receipt = self.submitted()
        replies = [net.media_reply(body, None) for body, _, _ in cases[:4]]
        data = self.assertOk(self.save(receipt, *replies, images=URLS))
        self.assertEqual(
            [(f["attachable"], f["reason"]) for f in data["files"]], [c[1:] for c in cases[:4]]
        )
        receipt = self.submitted(prompt=PROMPTS[0])
        replies = [net.media_reply(body, None) for body, _, _ in cases[4:]]
        data = self.assertOk(self.save(receipt, *replies, images=URLS[:2]))
        self.assertEqual(
            [(f["attachable"], f["reason"]) for f in data["files"]], [c[1:] for c in cases[4:]]
        )
