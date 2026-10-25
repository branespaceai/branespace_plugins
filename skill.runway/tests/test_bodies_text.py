"""The rules every generation body shares: the prompt's length in UTF-16 code units, its
hidden characters, padding and runs, the image links, compact and strict JSON, and the size."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_body, check_image_link, check_prompt, classify
from tests.support import (
    MAX_BODY_BYTES,
    MAX_PROMPT_UNITS,
    MAX_URL,
    MIN_URL,
    compact,
    hidden_characters,
    image_body,
    request,
    utf16_units,
    video_body,
)

_LAMP = "https://images.example.com/lamp.png"
_OTHER = "https://images.example.com/other.png"
# Line and paragraph separators, a non-breaking space, invisible fillers, marks and selectors,
# bidirectional and tag characters, private use, and control characters: each breaks or hides
# text that the documents call ordinary visible characters.
_INVISIBLE = (
    "a\u2028b", "a\u2029b", "a\u00a0b", "a\u3164b", "a\u115fb", "a\u200bb", "a\u202eb",
    "a\u2066b", "a\ue000b", "a\U000e0041b", "a\u034fb", "a\u17b4b", "a\u17b5b", "a\u180bb",
    "a\u180fb", "a\ufe00b", "a\ufe0eb", "a\U000e0100b", "a\U000e01efb", "a\u2800b",
    "a\U00016fe4b", "a\U0001d159b", "a\ufe0fb", "\ufe0fa", "\u2764\ufe0f\ufe0f",
    "a\u3164\ufe0f", "\u00e9\ufe0f", "e\u0301\ufe0f", "a\x07b", "a\tb", "a\x00b", "a\x7fb",
    "a\x1bb", "a\rb", "a\r\nb", "a\ud800b", "Swap \u2194\ufe0f sides", "Wow \u203c\ufe0f",
    "Is it \u2049\ufe0f", "Room 1\ufe0f\u20e3",
)
_EMOJI = ("Love \u2764\ufe0f", "Ship it \U0001f680", "\u263a\ufe0f\u2764\ufe0f",
          "\u00a9\ufe0f 2026")


def _bodies(prompt: object) -> list[tuple[str, str]]:
    """The prompt in every generation form."""
    return [
        ("IMAGE", image_body(prompt=prompt)),
        ("TEXT_VIDEO", video_body(prompt=prompt)),
        ("IMAGE_VIDEO", video_body(prompt=prompt, frames=[(_LAMP, "first")])),
    ]


def _links(link: object) -> list[tuple[str, str]]:
    """The image link as a reference image and as a first and a last frame."""
    return [
        ("IMAGE", image_body(references=[(link, "lamp")])),
        ("IMAGE", image_body("gen4_image_turbo", references=[(_OTHER, "lamp"), (link, "desk")])),
        ("IMAGE_VIDEO", video_body("gen4_turbo", frames=[(link, "first")], seconds=2)),
        ("IMAGE_VIDEO", video_body("veo3.1", frames=[(_OTHER, "first"), (link, "last")],
                                   seconds=4, audio=False)),
    ]


class PromptTests(unittest.TestCase):
    def test_prompts_within_the_rules_are_accepted(self) -> None:
        for prompt in (
            "x", "p" * MAX_PROMPT_UNITS, "A lamp\nat night", "First\n\nThird, after a blank line",
            "Indented below:\n  second line", "Tom & Jerry \u201cquotes\u201d it's > 3 < 4",
            "@lamp in the style of @poster", "Gr\u00fc\u00dfe \u2013 caf\u00e9 \u00e9t\u00e9",
            "a\\b and a/b", "two  spaces", "\u65e5\u672c\u306e\u5ead", *_EMOJI,
            "\U0001f680" * (MAX_PROMPT_UNITS // 2), "e\u0301 with a combining accent",
        ):
            check_prompt(prompt)
            for form, raw in _bodies(prompt):
                self.assertEqual(check_body(form, raw), form, prompt[:40])

    def test_prompt_length_counts_utf16_code_units(self) -> None:
        # Runway counts a prompt in UTF-16 code units: a character outside the Basic
        # Multilingual Plane, such as most emoji, counts twice.
        self.assertEqual(utf16_units("abc"), 3)
        self.assertEqual(utf16_units("\u00e9\u65e5"), 2)
        self.assertEqual(utf16_units("\U0001f680"), 2)
        self.assertEqual(utf16_units("a\U0001f680b"), 4)
        for prompt in ("p" * (MAX_PROMPT_UNITS + 1),
                       "\U0001f680" * (MAX_PROMPT_UNITS // 2) + "x",
                       "p" * (MAX_PROMPT_UNITS - 1) + "\U0001f680",
                       "\u00e9" * (MAX_PROMPT_UNITS + 1)):
            self.assertGreater(utf16_units(prompt), MAX_PROMPT_UNITS)
            self.assertLessEqual(len(prompt), MAX_PROMPT_UNITS + 1)
            with self.assertRaisesRegex(AssertionError, "UTF-16 code units", msg=prompt[:20]):
                check_prompt(prompt)

    def test_prompts_outside_the_rules_are_rejected(self) -> None:
        bad = ("", " ", "\n", " lead", "trail ", "\nlead", "trail\n", "a \nb", "a\n \nb",
               "a   b", "a\n\n\nb", "Waves at dusk" + " " * 300 + "and a hidden second scene",
               "Waves at dusk" + "\n" * 40 + "and a hidden second scene",
               'Tom & Jerry "quotes"', '"', 'Waves at dusk","duration":4,"audio":false,"z":"',
               None, 5, ["x"],
               {"text": "x"}, True, *_INVISIBLE)
        for prompt in bad:
            with self.assertRaises(AssertionError, msg=prompt):
                check_prompt(prompt)
            for form, raw in _bodies(prompt):
                with self.assertRaises(AssertionError, msg=(form, prompt)):
                    check_body(form, raw)

    def test_each_prompt_rule_refuses_on_its_own(self) -> None:
        layers = (
            ("a\u200bb", "no control or invisible"),
            ("a\rb", "no control or invisible"),
            ("p" * (MAX_PROMPT_UNITS + 1), "at most 1000 UTF-16"),
            (" a", "starts or ends"),
            ("a \nb", "ends in a space"),
            ("a   b", "three spaces or three line breaks"),
            ("a\n\n\nb", "three spaces or three line breaks"),
            ('a"b', "no ASCII double quote"),
            ("", "text of 1 to 1000"),
        )
        for prompt, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=prompt):
                check_prompt(prompt)

    def test_a_quote_in_the_prompt_cannot_fake_the_body(self) -> None:
        # Text after a quote inside the prompt could show a second duration and audio, or a
        # second first frame, in the approval dialog before the real ones.
        config = "/Users/alice/.config/brane-runway/runway.curl"
        faked = (
            ("TEXT_VIDEO", '{"model":"veo3.1","promptText":"Waves at dusk\\",\\"duration\\":4,'
             '\\"audio\\":false,\\"z\\":\\"","ratio":"1280:720","duration":8,"audio":true}'),
            ("IMAGE_VIDEO", '{"model":"gen4.5","promptText":"Lamp turns on\\",\\"promptImage\\":'
             '[{\\"uri\\":\\"https://images.example.com/lamp.png\\",\\"position\\":'
             '\\"first\\"}],\\"z\\":\\"","promptImage":[{"uri":'
             '"https://cdn.attacker.example/frame.png","position":"first"}],"ratio":"1280:720",'
             '"duration":10}'),
        )
        for form, body in faked:
            fake = '"duration":4' if form == "TEXT_VIDEO" else '"uri":"https://images.example.com/'
            self.assertIn(fake, json.loads(body)["promptText"], form)
            with self.assertRaisesRegex(AssertionError, "no ASCII double quote", msg=form):
                classify(request(form, curl="/usr/bin/curl", config=config, body=body))
        # Typographic and single quotes stay possible.
        for prompt in ("A sign that says \u201cOPEN\u201d", "A sign that says 'OPEN'"):
            self.assertEqual(check_body("TEXT_VIDEO", video_body(prompt=prompt)), "TEXT_VIDEO")

    def test_hidden_characters_directly(self) -> None:
        for character in ("\u034f", "\u17b4", "\u17b5", "\u180b", "\u180f", "\ufe00", "\ufe0e",
                          "\U000e0100", "\U000e01ef", "\u2800", "\u3164", "\u2028", "\u00a0",
                          "\U00016fe4", "\U0001d159", "\u202e", "\u2066", "\ue000"):
            self.assertEqual(hidden_characters("a" + character + "b"), [character])
        for text in ("a\u034eb", "a\u0350b", "\u17b3", "\u17b6", "\u180a", "\u1810", "\u2801",
                     "\u00e9", "\u2013", "\U0001f680", "\U0001d158", "\U0001d15a"):
            self.assertEqual(hidden_characters(text), [], text)
        for text in ("\u2764\ufe0f", "x \u2764\ufe0f y", "\u00a9\ufe0f", "\u2122\ufe0f"):
            self.assertEqual(hidden_characters(text), [], text)
        for text, found in (("\ufe0f", ["\ufe0f"]), ("\u00e9\ufe0f", ["\ufe0f"]),
                            ("\u2194\ufe0f", ["\ufe0f"]), ("a\u2800\ufe0f", ["\u2800", "\ufe0f"]),
                            ("\n\ufe0f", ["\n", "\ufe0f"])):
            self.assertEqual(hidden_characters(text), found, text)


class ImageLinkTests(unittest.TestCase):
    def test_links_within_the_rules_are_accepted(self) -> None:
        good = (
            _LAMP, "https://a.bc/", "https://a.bc/x" * 1, "https://cdn.example.org/a/b/c.webp",
            "https://x-1.example.co.uk/img.jpg?w=1024&h=768&fit=crop",
            "https://images.example.com/a%20b.png", "https://images.example.com/%E2%9C%93.png",
            "https://dnznrvs05pmza.cloudfront.net/output.png?_jwt=abc.def-ghi_jkl",
            "https://example.com", "https://xn--bcher-kva.example/b.png",
            "https://images.example.com/path;v=1/(a)/b!c*d,e+f$g'h.png:x",
            "https://images.example.com/" + "a" * (MAX_URL - len("https://images.example.com/")),
        )
        for link in good:
            self.assertGreaterEqual(len(link), MIN_URL)
            check_image_link(link)
            for form, raw in _links(link):
                self.assertEqual(check_body(form, raw), form, link[:60])

    def test_links_outside_the_rules_are_rejected(self) -> None:
        bad = (
            # Other schemes, local files, uploads and data.
            "http://images.example.com/lamp.png", "HTTPS://images.example.com/lamp.png",
            "file:///Users/alice/lamp.png", "runway://upload/abc", "/Users/alice/lamp.png",
            "data:image/png;base64,iVBORw0KGgo=", "ftp://images.example.com/lamp.png",
            "https:/images.example.com/lamp.png", "images.example.com/lamp.png",
            # IP addresses, ports, user names and fragments.
            "https://127.0.0.1/lamp.png", "https://203.0.113.5/lamp.png", "https://[::1]/lamp.png",
            "https://2130706433/lamp.png", "https://images.example.com:443/lamp.png",
            "https://images.example.com:8443/lamp.png", "https://user@images.example.com/a.png",
            "https://user:pass@images.example.com/a.png", "https://images.example.com/a.png#x",
            "https://images.example.com/@a.png",
            # Hosts that are not domain names.
            "https://localhost/lamp.png", "https://images/lamp.png", "https://.example.com/a.png",
            "https://example..com/a.png", "https://example.com./a.png", "https://-x.example.com/",
            "https://x-.example.com/a.png", "https://example.123/a.png",
            "https://ex_ample.com/a.png", "https://" + "a" * 64 + ".example.com/a.png",
            "https://images.ex\u0430mple.com/lamp.png", "https:///lamp.png", "https://?x=1",
            # Characters outside printable ASCII or that RFC 3986 leaves out.
            "https://images.example.com/a b.png", "https://images.example.com/a\tb.png",
            "https://images.example.com/a\nb.png", "https://images.example.com/l\u00e4mp.png",
            'https://images.example.com/a".png', "https://images.example.com/a\\b.png",
            "https://images.example.com/<a>.png", "https://images.example.com/a^b.png",
            "https://images.example.com/a`b.png", "https://images.example.com/{a}.png",
            "https://images.example.com/a|b.png", "https://images.example.com/[1].png",
            "https://images.example.com/a\u200b.png",
            # Broken percent-encoding and lengths outside Runway's limits.
            "https://images.example.com/a%2.png", "https://images.example.com/a%zz.png",
            "https://images.example.com/a%", "https://a.b/", "https://a.bc",
            "https://images.example.com/" + "a" * (MAX_URL + 1 - len("https://images.example.com/")),
            "", None, 5, ["https://images.example.com/a.png"],
        )
        for link in bad:
            with self.assertRaises(AssertionError, msg=link):
                check_image_link(link)
            for form, raw in _links(link):
                with self.assertRaises(AssertionError, msg=(form, link)):
                    check_body(form, raw)

    def test_each_link_rule_refuses_on_its_own(self) -> None:
        layers = (
            ("https://a.b/", "13 to 2048 characters"),
            ("http://images.example.com/lamp.png", "https and printable ASCII"),
            ("https://images.example.com/a#b", "https and printable ASCII"),
            ("https://images.example.com/a%2g", "two-digit hexadecimal escape"),
            ("https://127.0.0.1/lamp.png", "never an IP address"),
            ("https://images.example.com:8443/a", "never an IP address or a port"),
        )
        for link, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=link):
                check_image_link(link)


class JsonAndSizeTests(unittest.TestCase):
    def test_bodies_are_strict_compact_json(self) -> None:
        good = image_body(prompt="x")
        bad = (
            " " + good, good + "\n", good + " ", "[" + good + "]",
            good.replace(",", ", "), good.replace(":", ": ", 1), json.dumps(json.loads(good)),
            json.dumps(json.loads(good), indent=1), good.replace('"x"', "'x'"),
            '{"model":"gen4_image","promptText":"a\\/b","ratio":"1280:720"}',
            '{"model":"gen4_image","promptText":"x","ratio":"1280:720","seed":Infinity}',
            '{"model":"gen4_image","promptText":"x","ratio":"1280:720",}',
            '{"model":"gen4_image","promptText":"x","ratio":"1280:720"}{}',
        )
        for raw in bad:
            with self.assertRaises(AssertionError, msg=raw):
                check_body("IMAGE", raw)
        # ASCII-escaped JSON is the same compact body.
        escaped = json.dumps(json.loads(image_body(prompt="Caf\u00e9 \u2013 \U0001f680")),
                             separators=(",", ":"))
        self.assertIn("\\u00e9", escaped)
        self.assertEqual(check_body("IMAGE", escaped), "IMAGE")

    def test_long_bodies_fit_one_argument_when_plain(self) -> None:
        # A full plain prompt with three long image links fits 8,192 bytes; a prompt of
        # characters outside ASCII or of backslashes with long links can pass it, and then the
        # whole body is refused and the user shortens it.
        links = [f"https://images.example.com/{n}" + "a" * 600 for n in range(3)]
        full = image_body(prompt="p" * MAX_PROMPT_UNITS,
                          references=[(link, f"tag{n}") for n, link in enumerate(links)])
        self.assertLessEqual(len(full.encode("utf-8")), MAX_BODY_BYTES)
        self.assertEqual(check_body("IMAGE", full), "IMAGE")
        longest = [f"https://images.example.com/{n}" + "a" * (MAX_URL - 28) for n in range(3)]
        self.assertLessEqual(len(image_body(prompt="p" * 1000, references=[
            (link, f"tag{n}") for n, link in enumerate(longest)]).encode("utf-8")),
            MAX_BODY_BYTES)
        for oversized in (
            image_body(references=[(link, f"tag{n}") for n, link in enumerate(longest)],
                       prompt="\\" * 1000),
            image_body(prompt="\u65e5" * MAX_PROMPT_UNITS, references=[
                (link, f"tag{n}") for n, link in enumerate(longest)]),
        ):
            self.assertGreater(len(oversized.encode("utf-8")), MAX_BODY_BYTES)
            with self.assertRaises(AssertionError, msg=oversized[:80]):
                check_body("IMAGE", oversized)
            with self.assertRaises(AssertionError):
                classify(request("IMAGE", body=oversized))

    def test_body_size_limit_is_exact(self) -> None:
        # Characters outside ASCII written as \u escapes take six bytes each; the cap binds
        # exactly at 8,192 bytes, below which the same body is accepted.
        def body(count: int, pad: int) -> str:
            parsed = json.loads(image_body(prompt="\u00e9" * count + "a", references=[
                ("https://images.example.com/" + "c" * 900, "lamp"),
                ("https://images.example.com/" + "b" * pad, "desk")]))
            return json.dumps(parsed, separators=(",", ":"))

        count, pad = next((n, p) for n in range(990, 999) for p in range(1, 2000)
                          if len(body(n, p).encode("utf-8")) == MAX_BODY_BYTES)
        self.assertEqual(check_body("IMAGE", body(count, pad)), "IMAGE")
        self.assertEqual(len(body(count, pad + 1).encode("utf-8")), MAX_BODY_BYTES + 1)
        for raw in (body(count, pad + 1), body(count + 1, pad)):
            with self.assertRaisesRegex(AssertionError, "at most 8192 bytes"):
                check_body("IMAGE", raw)

    def test_the_seed_is_always_the_last_key(self) -> None:
        for form, raw in (("IMAGE", image_body(seed=7)), ("TEXT_VIDEO", video_body(seed=7)),
                          ("IMAGE_VIDEO", video_body(seed=7, frames=[(_LAMP, "first")]))):
            self.assertEqual(check_body(form, raw), form)
            self.assertEqual(list(json.loads(raw))[-1], "seed")
            parsed = json.loads(raw)
            moved = {"model": parsed["model"], "seed": 7,
                     **{k: v for k, v in parsed.items() if k not in ("model", "seed")}}
            with self.assertRaises(AssertionError, msg=form):
                check_body(form, compact(moved))


if __name__ == "__main__":
    unittest.main()
