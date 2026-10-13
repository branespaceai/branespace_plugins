"""render: call sequence, render hosts, PNG checks, turn layout and the outputs budget."""

from __future__ import annotations

import hashlib
import os
import stat
import struct
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from tests.fakes import (
    FAKE_TOKEN,
    KEY,
    RENDER_URL,
    VERSION,
    FakeResponse,
    ScriptTestCase,
    http_error,
    images_body,
    meta_body,
    png_bytes,
    png_chunk,
    respond,
)

ARGV = ["render", "--file=" + KEY, "--version=" + VERSION, "--node=2:1", "--scale=1"]


class RenderTests(ScriptTestCase):
    def render(self, png=None, images=None, second=None, argv=ARGV, **keywords):
        steps = [respond(meta_body()), respond(images_body() if images is None else images)]
        if png is not False:
            steps.append(FakeResponse(png_bytes() if png is None else png))
            steps.append(respond(meta_body()) if second is None else second)
        return self.execute(argv, *steps, **keywords)

    def name(self, scale="1"):
        return self.figma.artifact_name(KEY, "2:1", VERSION, scale)

    def test_success_writes_one_private_png_and_prints_provenance(self):
        png = png_bytes(width=3, height=2)
        code, envelope, opener, text = self.render(png)
        self.assertEqual(code, 0, text)
        self.assertIs(envelope["untrusted"], True)
        urls = [request["url"] for request in opener.requests]
        self.assertEqual(
            [urlsplit(url).path for url in urls],
            [f"/v1/files/{KEY}/meta", "/v1/images/" + KEY, urlsplit(RENDER_URL).path]
            + [f"/v1/files/{KEY}/meta"],
        )
        params = {k: v[0] for k, v in parse_qs(urlsplit(urls[1]).query).items()}
        self.assertEqual(
            params,
            {
                "ids": "2:1",
                "version": VERSION,
                "format": "png",
                "scale": "1",
                "svg_outline_text": "true",
            },
        )
        self.assertEqual(
            [call["endpoint"] for call in envelope["calls"]],
            ["meta", "images", "render_host", "meta"],
        )
        name = self.name()
        self.assertEqual(self.outputs_listing(), [name])
        written = self.outputs / name
        self.assertEqual(written.read_bytes(), png)
        self.assertEqual(stat.S_IMODE(os.stat(str(written)).st_mode), 0o600)
        render = envelope["data"]["render"]
        self.assertEqual(
            render,
            {
                "file": KEY,
                "node": "2:1",
                "version": VERSION,
                "scale": 1,
                "width": 3,
                "height": 2,
                "bytes": len(png),
                "artifact": name,
                "sha256": hashlib.sha256(png).hexdigest(),
            },
        )
        self.assertNotIn("placeholder-render-id", text)
        self.assertNotIn("amazonaws", text)

    def test_artifact_name_carries_no_file_key(self):
        name = self.figma.artifact_name(KEY, "I12:34;5:6", VERSION, "2")
        self.assertRegex(name, r"\Afigma-I12-34_5-6-[0-9a-f]{12}-2x\.png\Z")
        self.assertNotIn(KEY, name)
        self.assertNotIn(KEY.lower(), name.lower())
        self.assertLessEqual(len(self.figma.artifact_name(KEY, "1:" + "2" * 290, VERSION, "1")), 80)
        self.assertNotEqual(self.name(), self.figma.artifact_name(KEY, "2:1", "1", "1"))

    def test_the_render_host_gets_no_credential(self):
        _, _, opener, _ = self.render()
        cdn = opener.requests[2]
        self.assertEqual(cdn["url"], RENDER_URL)
        self.assertEqual(
            cdn["headers"],
            {"Accept": "application/octet-stream", "User-agent": "BranespaceFigmaSkill/0.1.0"},
        )
        self.assertNotIn(FAKE_TOKEN, str(cdn))

    def test_failed_renders_fetch_nothing_and_save_nothing(self):
        for images in (
            {"err": "Render timeout", "images": {"2:1": RENDER_URL}},
            {"err": None, "images": {"2:1": None}},
            {"err": None, "images": {}},
            {"err": None},
            {"err": None, "images": [RENDER_URL]},
        ):
            result = self.render(png=False, images=images)
            self.assertError(result, "render_failed", 6)
            self.assertEqual(len(result[2].requests), 2)
        self.assertEqual(self.outputs_listing(), [])

    def test_render_hosts_must_match_exactly(self):
        for url, host in (
            ("https://s3-alpha.figma.com.evil.example/a.png", "s3-alpha.figma.com.evil.example"),
            ("https://evil.s3-alpha.figma.com/a.png", "evil.s3-alpha.figma.com"),
            (
                "https://figma-alpha-api.s3.amazonaws.com.evil/a",
                "figma-alpha-api.s3.amazonaws.com.evil",
            ),
            ("https://example.com/a.png", "example.com"),
            ("http://s3-alpha.figma.com/a.png", "s3-alpha.figma.com"),
            ("https://s3-alpha.figma.com:8443/a.png", "s3-alpha.figma.com"),
            ("https://user@s3-alpha.figma.com/a.png", "s3-alpha.figma.com"),
            ("https://s3-alpha.figma.com/a.png#x", "s3-alpha.figma.com"),
            ("https://s3-alpha.figma.com/x/../a.png", "s3-alpha.figma.com"),
            ("https://s3-alpha.figma.com/a b.png", None),
            ("https://s3-alpha.figma.com:443x/a", "s3-alpha.figma.com"),
            ("file:///etc/hosts", None),
        ):
            result = self.render(png=False, images=images_body(url=url))
            self.assertError(result, "render_host_refused", 6)
            self.assertEqual(result[1]["error"]["host"], host, url)
            self.assertEqual(len(result[2].requests), 2, "the URL is never fetched")
            self.assertNotIn("a.png", result[3])
        for host in sorted(self.figma.RENDER_HOSTS):
            url = f"https://{host}:443/images/abc"
            self.assertEqual(self.figma.render_url(url), url)

    def test_render_host_errors_are_render_failures(self):
        steps = [respond(meta_body()), respond(images_body()), http_error(403)]
        result = self.execute(ARGV, *steps)
        self.assertError(result, "render_failed", 6)
        self.assertEqual(self.outputs_listing(), [])

    def test_a_server_error_from_the_image_endpoint_is_a_render_failure(self):
        """commands.md: exit 6, not the exit 8 of a server error elsewhere."""
        for status in (500, 503):
            result = self.execute(ARGV, respond(meta_body()), http_error(status))
            self.assertError(result, "render_failed", 6)
            self.assertEqual(result[1]["error"]["http_status"], status)
            self.assertEqual(len(result[2].requests), 2)
        self.assertEqual(self.outputs_listing(), [])

    def test_png_structure_is_checked(self):
        good = png_bytes()
        bad_crc = bytearray(good)
        bad_crc[-1] ^= 1  # the IEND chunk's CRC field; its type stays IEND
        bad_data = bytearray(good)
        bad_data[41] ^= 1  # a byte inside the IDAT data; the chunk types stay valid
        header = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
        idat_first = good[:8] + png_chunk(b"IDAT", b"x") + good[8:]
        for content in (
            b"",
            b"GIF89a" + good[6:],
            bytes(bad_crc),
            bytes(bad_data),
            good + b"\x00",
            good[:-12] + png_chunk(b"IEND", b"x"),
            good[:-12],
            good[:-3],
            idat_first,
            good[:8] + png_chunk(b"IHDR", header + b"\x00") + good[33:],
            png_bytes(width=0),
            png_bytes(width=4001, height=4000, idat=b"x"),
            b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
        ):
            result = self.render(png=content)
            self.assertError(result, "render_invalid", 6)
            self.assertEqual(len(result[2].requests), 3, "no access re-check for refused bytes")
        self.assertEqual(self.outputs_listing(), [])
        self.assertEqual(self.render(png=png_bytes(width=4000, height=4000, idat=b"x"))[0], 0)

    def test_png_over_786432_bytes_is_refused(self):
        big = png_bytes(idat=b"\x00" * 786432)
        self.assertError(self.render(png=big), "render_too_large", 6)
        steps = [respond(meta_body()), respond(images_body())]
        steps.append(FakeResponse(png_bytes(), headers={"Content-Length": "786433"}))
        self.assertError(self.execute(ARGV, *steps), "render_too_large", 6)
        self.assertEqual(self.outputs_listing(), [])
        exact = png_bytes(idat=b"\x00" * (786432 - len(png_bytes(idat=b""))))
        self.assertEqual(len(exact), 786432)
        self.assertEqual(self.render(png=exact)[0], 0)

    def test_a_failed_access_recheck_discards_the_bytes(self):
        result = self.render(second=http_error(403))
        self.assertError(result, "figma_forbidden", 4)
        self.assertEqual(self.outputs_listing(), [])
        self.assertEqual(len(result[2].requests), 4)


class TurnFolderTests(ScriptTestCase):
    def refused_before_network(self, code, exit_code, **keywords):
        result = self.execute(ARGV, **keywords)
        self.assertError(result, code, exit_code)
        self.assertEqual(result[2].requests, [])
        return result

    def test_cwd_must_be_the_turn_work_folder_next_to_the_script(self):
        self.refused_before_network("not_turn_folder", 2, cwd=self.turn)
        self.refused_before_network("not_turn_folder", 2, cwd=self.temp)
        other = self.temp / "other" / "work"
        other.mkdir(parents=True)
        self.refused_before_network("not_turn_folder", 2, cwd=other)
        self.refused_before_network("not_turn_folder", 2, script=self.temp / "figma_rest.py")
        os.rmdir(str(self.outputs))
        self.refused_before_network("not_turn_folder", 2)

    def test_outputs_folder_must_be_private_and_real(self):
        os.chmod(str(self.outputs), 0o755)
        self.refused_before_network("outputs_unavailable", 10)
        os.chmod(str(self.outputs), 0o700)
        with mock.patch.object(self.figma.os, "getuid", return_value=os.getuid() + 1):
            self.refused_before_network("outputs_unavailable", 10)
        os.rename(str(self.outputs), str(self.turn / "real-outputs"))
        os.symlink("real-outputs", str(self.outputs))
        self.refused_before_network("outputs_unavailable", 10)

    def test_four_entries_already_present(self):
        for index in range(4):
            (self.outputs / (f"image-{index}.png")).write_bytes(b"x")
        self.refused_before_network("outputs_unavailable", 10)

    def test_entries_must_be_regular_files(self):
        (self.outputs / "folder").mkdir()
        self.refused_before_network("outputs_unavailable", 10)

    def test_a_link_to_a_regular_file_is_not_a_regular_file(self):
        """commands.md promises "all regular files": a symlink counts as itself, not its target."""
        (self.temp / "elsewhere.png").write_bytes(b"x")
        os.symlink(str(self.temp / "elsewhere.png"), str(self.outputs / "linked.png"))
        self.refused_before_network("outputs_unavailable", 10)

    def test_an_existing_name_saves_the_tier_one_call(self):
        name = self.figma.artifact_name(KEY, "2:1", VERSION, "1")
        (self.outputs / name).write_bytes(b"earlier")
        self.refused_before_network("output_exists", 10)
        self.assertEqual((self.outputs / name).read_bytes(), b"earlier")

    def test_the_aggregate_budget_counts_the_new_file(self):
        (self.outputs / "a.bin").write_bytes(b"x" * (2 * 1024 * 1024 - 100))
        png = png_bytes(idat=b"\x00" * 200)
        steps = [respond(meta_body()), respond(images_body()), FakeResponse(png)]
        steps.append(respond(meta_body()))
        result = self.execute(ARGV, *steps)
        self.assertError(result, "outputs_unavailable", 10)
        self.assertEqual(self.outputs_listing(), ["a.bin"])

    def test_a_name_created_during_the_render_is_never_overwritten(self):
        name = self.figma.artifact_name(KEY, "2:1", VERSION, "1")
        real_listdir = os.listdir

        def racing_listdir(target):
            names = real_listdir(target)
            if not (self.outputs / name).exists():
                (self.outputs / name).write_bytes(b"someone else")
                os.chmod(str(self.outputs / name), 0o600)
            return [entry for entry in names if entry != name]

        steps = [respond(meta_body()), respond(images_body()), FakeResponse(png_bytes())]
        steps.append(respond(meta_body()))
        with mock.patch.object(self.figma.os, "listdir", racing_listdir):
            result = self.execute(ARGV, *steps)
        self.assertError(result, "output_exists", 10)
        self.assertEqual((self.outputs / name).read_bytes(), b"someone else")

    def test_nothing_is_left_when_writing_fails(self):
        steps = [respond(meta_body()), respond(images_body()), FakeResponse(png_bytes())]
        steps.append(respond(meta_body()))
        with mock.patch.object(self.figma.os, "fsync", side_effect=OSError("disk")):
            result = self.execute(ARGV, *steps)
        self.assertError(result, "outputs_unavailable", 10)
        self.assertEqual(self.outputs_listing(), [])

    def test_svg_and_other_formats_cannot_be_requested(self):
        for extra in ("--format=svg", "--format=png", "--type=svg"):
            result = self.execute(ARGV + [extra])
            self.assertError(result, "bad_arguments", 2)
        result = self.execute(ARGV[:-1] + ["--scale=3"])
        self.assertError(result, "bad_arguments", 2)


if __name__ == "__main__":
    unittest.main()
