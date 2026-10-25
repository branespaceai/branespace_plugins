"""attach (design 9.2, 9.3; hf_results.py and MODEL.attachable, build notes 1 and 2): the turn
rule first; --send-image-to= exactly "my model provider on later turns"; images only; not_saved;
the saved file private and equal to its recorded size and SHA-256; MODEL.attachable (JPEG, PNG
or WebP, at most 786,432 bytes, known sides of at most 8,000 and 40,000,000 pixels); the outputs
folder opened without following a link, the user's, 0700, fewer than four plain single-link
entries, 2 MiB in all, the name absent; a 0600 copy with one link, never a link; the name
higgsfield-<receipt>-<N>.<ext>; the notice and the data keys.
"""

import hashlib
import mimetypes
import os
import re
import stat
import types
import unicodedata
from unittest import mock

from higgsfield_harness import fakes_media as media, fakes_net as net, support as S

SEND_IMAGE = "my model provider on later turns"
URLS = ["https://cdn.example.com/out/" + str(n) + ".img" for n in (1, 2, 3, 4)]
PROMPTS = ("A grey heron by a quiet pond", "A paper boat on a puddle", "Three red apples on snow")
PNG = media.png(64, 48)
LIMIT = 2097152
NOTICE = (
    "The image appears in the conversation after this turn, only if the turn completes. From the"
    " next turn on, Branespace sends it to the model provider as an image on every turn until"
    " eight newer attachments, or 16 MiB of them, displace it; Don't use excludes it for one turn"
    " only."
)
DATA_KEYS = ["attached", "bytes", "height", "notice", "sha256", "type", "width"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


class AttachCase(S.ScriptTestCase):
    def submitted(self, profile="recraft", prompt=S.PROMPT):
        _, tail = self.estimated(profile, prompt=prompt)
        steps = (net.estimate_reply("0.035"), net.submit_reply(S.REQUEST_ID))
        return self.receipt(self.assertOk(self.run_generate(tail, *steps))["receipt"])

    def saved(self, *bodies, profile="recraft", prompt=S.PROMPT):
        """A receipt whose outputs (images, or one video) are saved."""
        receipt = self.submitted(profile, prompt)
        bodies = bodies or (PNG,)
        if profile == "recraft":
            step = net.status_reply(S.REQUEST_ID, "completed", images=URLS[: len(bodies)])
        else:
            step = net.status_reply(S.REQUEST_ID, "completed", video=URLS[0])
        downloads = net.FakeDownloads(*[net.media_reply(b, None) for b in bodies], clock=self.clock)
        argv = ["save", "--receipt=" + receipt["receipt"]]
        self.assertOk(self.run_script("rest", argv, step, download=downloads))
        return receipt["receipt"]

    def attach(self, receipt_id, image=1, send=SEND_IMAGE, turn=2, **hooks):
        argv = ["attach", "--send-image-to=" + send, "--receipt=" + receipt_id]
        argv.append("--image=" + str(image))
        return self.run_script("rest", argv, **dict(self.turns[turn].hooks("hf_rest.py"), **hooks))

    def outputs(self, turn=2):
        return self.turns[turn].outputs

    def listing(self, turn=2):
        return sorted(os.listdir(str(self.outputs(turn))))

    def result_file(self, receipt_id, name="image-1.png"):
        return self.root / "results" / receipt_id / name

    def name(self, receipt_id, number=1, extension="png"):
        return "higgsfield-" + receipt_id + "-" + str(number) + "." + extension

    def put(self, path, data, mode=0o600):
        path.write_bytes(data)
        os.chmod(str(path), mode)

    def assertNothingCopied(self, turn=2):
        self.assertEqual(self.listing(turn), [])


class CopyTests(AttachCase):
    def test_one_saved_png_is_copied_into_the_outputs_folder(self):
        receipt_id = self.saved()
        result = self.attach(receipt_id)
        data = self.assertOk(result)
        self.assertEqual(sorted(data), DATA_KEYS)
        expected = {"attached": self.name(receipt_id), "bytes": len(PNG), "sha256": sha(PNG)}
        expected.update(type="image/png", width=64, height=48, notice=NOTICE)
        self.assertEqual(data, expected)
        self.assertEqual(
            (result[1]["untrusted"], result[1]["calls"], result[2].requests), (False, [], [])
        )
        copy = self.outputs() / self.name(receipt_id)
        self.assertEqual((self.listing(), copy.read_bytes()), ([self.name(receipt_id)], PNG))
        info = os.lstat(str(copy))
        self.assertEqual((stat.S_IFMT(info.st_mode), stat.S_IMODE(info.st_mode), info.st_nlink),
                         (stat.S_IFREG, 0o600, 1))  # fmt: skip

    def test_the_copy_is_never_a_link(self):
        receipt_id = self.saved()
        self.assertOk(self.attach(receipt_id))
        copy = os.lstat(str(self.outputs() / self.name(receipt_id)))
        source = os.lstat(str(self.result_file(receipt_id)))
        self.assertEqual((copy.st_nlink, source.st_nlink), (1, 1))
        self.assertNotEqual((copy.st_dev, copy.st_ino), (source.st_dev, source.st_ino))
        self.assertFalse(os.path.islink(str(self.outputs() / self.name(receipt_id))))

    def test_the_name_is_canonical(self):
        receipt_id = self.saved(PNG, media.jpeg(640, 480), media.webp(300, 200))
        for number, extension, kind in (
            (1, "png", "image/png"),
            (2, "jpg", "image/jpeg"),
            (3, "webp", "image/webp"),
        ):
            with self.subTest(number=number):
                data = self.assertOk(self.attach(receipt_id, number, turn=number - 1))
                name = data["attached"]
                self.assertEqual(name, self.name(receipt_id, number, extension))
                self.assertIsNotNone(
                    re.fullmatch("higgsfield-[0-9a-f]{16}-[1-4][.](jpg|png|webp)", name)
                )
                self.assertEqual((unicodedata.normalize("NFC", name), name.isascii()), (name, True))
                self.assertEqual((mimetypes.guess_type(name)[0], data["type"]), (kind, kind))
                self.assertEqual(self.listing(number - 1), [name])

    def test_the_image_number_selects_the_saved_file(self):
        second = media.jpeg(320, 200)
        receipt_id = self.saved(PNG, second)
        data = self.assertOk(self.attach(receipt_id, 2))
        found = (data["bytes"], data["sha256"], data["width"], data["height"])
        self.assertEqual(found, (len(second), sha(second), 320, 200))
        self.assertEqual((self.outputs() / self.name(receipt_id, 2, "jpg")).read_bytes(), second)

    def test_only_the_copy_changes(self):
        receipt_id = self.saved()
        turn = "base/agent-session-workspaces/" + S.TURNS[2] + "/outputs"
        self.assertOk(self.attach(receipt_id, allowed=[turn, turn + "/" + self.name(receipt_id)]))

    def test_attach_makes_no_request(self):
        receipt_id = self.saved()
        result = self.attach(receipt_id)
        self.assertOk(result)
        self.assertEqual((result[1]["calls"], result[2].requests), ([], []))


class RefusalTests(AttachCase):
    def test_the_acknowledgement_must_be_exact(self):
        receipt_id = self.saved()
        sends = ["my model provider", "My model provider on later turns", SEND_IMAGE + " "]
        sends += [SEND_IMAGE + ".", " " + SEND_IMAGE, "", SEND_IMAGE.replace("model ", "model  ")]
        sends += [
            SEND_IMAGE.upper(),
            SEND_IMAGE.replace(" ", "_"),
            "my model provider on this turn",
        ]
        for send in sends:
            with self.subTest(send=send):
                result = self.attach(receipt_id, send=send)
                self.assertError(result, "acknowledgement_mismatch", 2)
                self.assertEqual(result[1]["error"]["option"], "send-image-to")
                self.assertNothingCopied()

    def test_the_turn_rule_comes_first(self):
        receipt_id = self.saved()
        other = self.turns[1].hooks("hf_rest.py")["script"]
        for hooks in ({"cwd": str(self.temp)}, {"script": other}, {"pwd": str(self.temp)},
                      {"cwd": str(self.turns[2].root)}):  # fmt: skip
            with self.subTest(hooks=sorted(hooks)):
                self.assertError(self.attach(receipt_id, send="wrong", **hooks), "bad_cwd", 2)
                self.assertNothingCopied()

    def test_a_video_receipt_is_wrong_kind(self):
        receipt_id = self.saved(media.mp4(), profile="kling")
        self.assertError(self.attach(receipt_id), "wrong_kind", 2)
        unsaved = self.submitted("minimax")["receipt"]
        self.assertError(self.attach(unsaved), "wrong_kind", 2)
        self.assertNothingCopied()

    def test_an_image_that_is_not_saved_is_not_saved(self):
        unsaved = self.submitted()["receipt"]
        self.assertError(self.attach(unsaved), "not_saved", 3)
        receipt_id = self.saved(PNG, prompt=PROMPTS[0])
        for number in (2, 4):
            self.assertError(self.attach(receipt_id, number), "not_saved", 3)
        self.assertNothingCopied()

    def test_an_unknown_receipt_never_makes_the_state(self):
        self.assertError(self.attach("0123456789abcdef"), "unknown_receipt", 3)
        self.assertFalse(self.root.exists())
        self.saved()
        self.assertError(self.attach("fedcba9876543210"), "unknown_receipt", 3)

    def test_changed_bytes_of_the_same_size_are_result_missing(self):
        receipt_id = self.saved()
        changed = bytearray(PNG)
        changed[40] ^= 0xFF
        self.put(self.result_file(receipt_id), bytes(changed))
        self.assertError(self.attach(receipt_id), "result_missing", 3)
        self.assertNothingCopied()

    def test_a_changed_size_is_result_missing(self):
        receipt_id = self.saved()
        for data in (PNG + b"\0", PNG[:-1]):
            self.put(self.result_file(receipt_id), data)
            self.assertError(self.attach(receipt_id), "result_missing", 3)
        self.assertNothingCopied()

    def test_a_missing_file_or_folder_is_result_missing(self):
        receipt_id = self.saved()
        os.unlink(str(self.result_file(receipt_id)))
        self.assertError(self.attach(receipt_id), "result_missing", 3)
        os.rmdir(str(self.result_file(receipt_id).parent))
        self.assertError(self.attach(receipt_id), "result_missing", 3)
        self.assertNothingCopied()

    def test_a_saved_file_that_is_not_private_is_results_unsafe(self):
        receipt_id = self.saved()
        path = self.result_file(receipt_id)
        os.chmod(str(path), 0o644)
        self.assertError(self.attach(receipt_id), "results_unsafe", 3)
        os.chmod(str(path), 0o600)
        os.link(str(path), str(self.temp / "second-name"))
        self.assertError(self.attach(receipt_id), "results_unsafe", 3)
        self.assertNothingCopied()

    def test_a_recorded_digest_that_differs_is_result_missing(self):
        receipt_id = self.saved()
        row = self.receipt(receipt_id)
        row["results"][0]["sha256"] = sha(PNG + b"other")
        self.write_record("receipts", row, "receipt")
        self.assertError(self.attach(receipt_id), "result_missing", 3)
        self.assertNothingCopied()

    def test_a_linked_saved_file_or_folder_is_results_unsafe(self):
        receipt_id = self.saved()
        path = self.result_file(receipt_id)
        os.rename(str(path), str(self.temp / "kept.png"))
        os.symlink(str(self.temp / "kept.png"), str(path))
        self.assertError(self.attach(receipt_id), "results_unsafe", 3)
        os.unlink(str(path))
        os.rename(str(self.temp / "kept.png"), str(path))
        os.chmod(str(path.parent), 0o750)
        self.assertError(self.attach(receipt_id), "results_unsafe", 3)
        self.assertNothingCopied()

    def test_attach_takes_the_lock(self):
        receipt_id = self.saved()
        state = self.store.open_state(str(self.root), False)
        try:
            self.store.lock_state(state, "2026-10-15T12:05:00Z")
            self.assertError(self.attach(receipt_id), "busy", 3)
        finally:
            state.close()
        self.assertNothingCopied()
        self.assertOk(self.attach(receipt_id))


class AttachableTests(AttachCase):
    def test_at_most_786432_bytes(self):
        self.assertEqual(self.model.ATTACH_MAX_BYTES, 786432)
        receipt_id = self.saved(media.sized(PNG, 786432), media.sized(PNG, 786433))
        self.assertEqual(self.assertOk(self.attach(receipt_id, 1))["bytes"], 786432)
        result = self.attach(receipt_id, 2, turn=1)
        self.assertError(result, "not_attachable", 3)
        self.assertEqual(result[1]["error"]["reason"], "too_large")
        self.assertNothingCopied(1)

    def test_known_sides_of_at_most_8000_and_40_million_pixels(self):
        fits = media.png(8000, 5000)
        receipt_id = self.saved(
            media.png(8001, 10), media.png(10, 8001), media.png(7000, 7000), fits
        )
        for number in (1, 2, 3):
            with self.subTest(number=number):
                result = self.attach(receipt_id, number)
                self.assertError(result, "not_attachable", 3)
                self.assertEqual(result[1]["error"]["reason"], "dimensions")
        self.assertNothingCopied()
        data = self.assertOk(self.attach(receipt_id, 4))
        self.assertEqual((data["width"], data["height"]), (8000, 5000))

    def test_an_unknown_size_is_dimensions(self):
        receipt_id = self.saved(media.jpeg(sof=False))
        result = self.attach(receipt_id)
        self.assertError(result, "not_attachable", 3)
        self.assertEqual(result[1]["error"]["reason"], "dimensions")
        self.assertNothingCopied()

    def test_only_jpeg_png_and_webp_are_attached(self):
        receipt_id = self.saved()
        row = self.receipt(receipt_id)
        row["results"][0]["type"] = "image/gif"
        self.write_record("receipts", row, "receipt")
        result = self.attach(receipt_id)
        self.assertError(result, "not_attachable", 3)
        self.assertEqual(result[1]["error"]["reason"], "type")
        self.assertNothingCopied()

    def test_the_attachable_rule(self):
        def entry(kind="image/png", size=1000, width=100, height=100):
            return {"type": kind, "bytes": size, "width": width, "height": height}

        cases = [
            (entry(), (True, None)),
            (entry("image/jpeg"), (True, None)),
            (entry("image/webp"), (True, None)),
        ]
        cases += [
            (entry("video/mp4"), (False, "type")),
            (entry("video/quicktime"), (False, "type")),
        ]
        cases += [(entry("image/gif"), (False, "type")), (entry("image/png", 786432), (True, None))]
        cases += [
            (entry(size=786433), (False, "too_large")),
            (entry(width=8000, height=5000), (True, None)),
        ]
        cases += [(entry(width=8001, height=1), (False, "dimensions"))]
        cases += [(entry(width=1, height=8001), (False, "dimensions"))]
        cases += [
            (entry(width=6400, height=6251), (False, "dimensions")),
            (entry(width=None), (False, "dimensions")),
        ]
        cases += [
            (entry(height=None), (False, "dimensions")),
            (entry("video/mp4", 10**9, None), (False, "type")),
        ]
        cases += [(entry(size=786433, width=None), (False, "too_large"))]
        for found, expected in cases:
            with self.subTest(entry=found):
                self.assertEqual(self.model.attachable(found), expected)
        self.assertEqual(
            (self.model.ATTACH_MAX_SIDE, self.model.ATTACH_MAX_PIXELS), (8000, 40000000)
        )


class OutputsFolderTests(AttachCase):
    """Core's rules for <turn>/outputs, checked on the open folder."""

    def assertUnavailable(self, result, reason):
        self.assertError(result, "outputs_unavailable", 3)
        self.assertEqual(result[1]["error"]["reason"], reason)

    def test_the_folder_must_be_0700(self):
        receipt_id = self.saved()
        for bits in (0o750, 0o755, 0o710, 0o701, 0o500, 0o300):
            with self.subTest(bits=oct(bits)):
                os.chmod(str(self.outputs()), bits)
                self.assertUnavailable(self.attach(receipt_id), "unsafe")
                os.chmod(str(self.outputs()), 0o700)
                self.assertNothingCopied()

    def test_the_folder_must_not_be_a_link_or_missing(self):
        receipt_id = self.saved()
        moved = self.temp / "elsewhere"
        os.rename(str(self.outputs()), str(moved))
        os.symlink(str(moved), str(self.outputs()))
        self.assertUnavailable(self.attach(receipt_id), "unsafe")
        self.assertEqual(os.listdir(str(moved)), [])
        os.unlink(str(self.outputs()))
        self.assertUnavailable(self.attach(receipt_id), "unsafe")

    def test_the_folder_must_be_the_users(self):
        receipt_id = self.saved()
        outputs, real_open, real_fstat, opened = str(self.outputs()), os.open, os.fstat, []

        def opener(path, flags, *arguments, **keywords):
            descriptor = real_open(path, flags, *arguments, **keywords)
            if path == outputs:
                opened.append(descriptor)
            return descriptor

        def status(descriptor):
            info = real_fstat(descriptor)
            if descriptor not in opened:
                return info
            return types.SimpleNamespace(
                st_mode=info.st_mode, st_uid=info.st_uid + 1, st_size=info.st_size
            )

        with mock.patch.object(os, "open", opener), mock.patch.object(os, "fstat", status):
            result = self.attach(receipt_id)
        self.assertEqual(len(opened), 1)
        self.assertUnavailable(result, "unsafe")
        self.assertNothingCopied()

    def test_fewer_than_four_entries(self):
        receipt_id = self.saved()
        for name in ("a.png", "b.png", "c.png"):
            self.put(self.outputs(1) / name, b"x")
            self.put(self.outputs(2) / name, b"x")
        self.put(self.outputs(2) / "d.png", b"x")
        self.assertOk(self.attach(receipt_id, turn=1))
        self.assertEqual(len(self.listing(1)), 4)
        self.assertUnavailable(self.attach(receipt_id, turn=2), "count")
        self.assertEqual(len(self.listing(2)), 4)

    def test_every_entry_is_a_plain_file_with_one_link(self):
        receipt_id = self.saved()
        sub = self.outputs(0) / "folder"
        os.mkdir(str(sub))
        os.chmod(str(sub), 0o700)
        os.symlink(str(self.temp / "nowhere"), str(self.outputs(1) / "link.png"))
        self.put(self.outputs(2) / "twice.png", b"x")
        os.link(str(self.outputs(2) / "twice.png"), str(self.temp / "twice-elsewhere"))
        for turn in (0, 1, 2):
            with self.subTest(turn=turn):
                self.assertUnavailable(self.attach(receipt_id, turn=turn), "unsafe")
                self.assertNotIn(self.name(receipt_id), self.listing(turn))

    def test_the_total_stays_within_2_mib(self):
        receipt_id = self.saved()
        self.assertEqual(self.rest.RESULTS.OUTPUTS_MAX_BYTES, LIMIT)
        self.put(self.outputs(1) / "big.bin", bytes(LIMIT - len(PNG)))
        self.put(self.outputs(2) / "big.bin", bytes(LIMIT - len(PNG) + 1))
        self.assertOk(self.attach(receipt_id, turn=1))
        self.assertUnavailable(self.attach(receipt_id, turn=2), "size")
        self.assertEqual(self.listing(2), ["big.bin"])

    def test_the_name_must_be_absent(self):
        receipt_id = self.saved()
        self.assertOk(self.attach(receipt_id))
        self.assertError(self.attach(receipt_id), "output_exists", 3)
        self.put(self.outputs(1) / self.name(receipt_id), b"another file")
        self.assertError(self.attach(receipt_id, turn=1), "output_exists", 3)
        self.assertEqual((self.outputs(1) / self.name(receipt_id)).read_bytes(), b"another file")

    def test_a_failed_copy_leaves_nothing(self):
        receipt_id = self.saved()
        real = self.store._write_all

        def write_all(descriptor, data):
            if bytes(data) == PNG:
                raise OSError(28, "No space left on device")
            return real(descriptor, data)

        with mock.patch.object(self.store, "_write_all", write_all):
            self.assertUnavailable(self.attach(receipt_id), "unsafe")
        self.assertNothingCopied()
