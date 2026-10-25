"""Text (design 10, 4.5): MODEL.prompt_text's rules of 10.1 with their rule names (3-2,000
characters, at most 7,000 UTF-8 bytes, LF only and at most 20, no CR or TAB, the refused
categories, spaces other than U+0020 and the default-ignorable ranges, nothing at either end,
NFC, one look-alike alphabet per word); the placeholder passes them and needs only three
backticks; Higgsfield's error text scrubbed before it is cut, the cut never splitting an
escape; fences one longer than the longest backtick run, opened with the info string text; and
every output line ASCII with escapes. Every non-ASCII test character is built with chr().
"""

import json
import re
import unicodedata

from higgsfield_harness import fakes_net as net, support as S

LINK, SECRET, VALUE = "[link removed]", "[secret removed]", "[removed]"
DASHES, BACKSLASH = "-" * 5, "\\"
EMOJI, E_ACUTE, RLO = chr(0x1F600), chr(0xE9), chr(0x202E)
IGNORABLE = ((0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160))
IGNORABLE += ((0x17B4, 0x17B5), (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E))
IGNORABLE += ((0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF))
IGNORABLE += ((0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3))
IGNORABLE += ((0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))


def u(*codes):
    return "".join(chr(code) for code in codes)


def printed(text):
    """The length of text inside a JSON string printed with ASCII escapes."""
    return len(json.dumps(text, ensure_ascii=True)) - 2


def shapes():
    """Secret shapes, each built in parts so that no scan of this file matches one."""
    jwt = "ey" + "J" + "A" * 12 + "." + "B" * 12 + "." + "C" * 12
    found = [jwt, "sk" + "-" + "Ab1" * 8, "gh" + "p_" + "Cd2" * 8, "AK" + "IA" + "Q1W2E3R4T5Y6U7I8"]
    found += ["github" + "_pat_" + "Ef3" * 8, "AI" + "za" + "Gh4" * 12, "xo" + "xb-" + "1234"]
    return found


class TextCase(S.ScriptTestCase):
    def rule(self, text):
        with self.assertRaises(self.model.Broken) as caught:
            self.model.prompt_text(text)
        return caught.exception.rule

    def assertBroken(self, texts, rule):
        for text in texts:
            with self.subTest(text=ascii(text)[:70]):
                self.assertEqual(self.rule(text), rule)

    def assertKept(self, texts):
        for text in texts:
            with self.subTest(text=ascii(text)[:70]):
                self.assertEqual(self.model.prompt_text(text), text)

    def status(self, error, status="failed", receipt=None):
        """A status read of a submitted receipt whose reply carries this error text."""
        receipt = receipt or self.submitted_receipt()
        step = net.status_reply(S.REQUEST_ID, status, error=error)
        return self.run_script("rest", ["status", "--receipt=" + receipt["receipt"]], step)


class LengthAndLineTests(TextCase):
    def test_three_to_2000_characters(self):
        self.assertKept(["abc", "a b", "a" * 2000, E_ACUTE * 3])
        self.assertBroken(["", "a", "ab", "a" * 2001, E_ACUTE * 2001], "length")

    def test_at_most_7000_utf8_bytes(self):
        self.assertKept([EMOJI * 1750, E_ACUTE * 2000, chr(0x5BCC) * 2000])
        self.assertBroken(
            [EMOJI * 1751, "a" + EMOJI * 1750, chr(0x5BCC) * 1999 + EMOJI * 2], "length"
        )

    def test_lf_only_and_at_most_20(self):
        self.assertKept(
            ["a" + chr(10) + "b", "line" + chr(10) * 20 + "end", ("x" + chr(10)) * 20 + "y"]
        )
        self.assertBroken(
            [("x" + chr(10)) * 21 + "y", "a" + chr(13) + "b", "a" + chr(13) + chr(10) + "b"],
            "lines",
        )
        self.assertBroken(["abc" + chr(13), chr(13) + "abc"], "lines")

    def test_tab_is_refused(self):
        for text in ("a" + chr(9) + "b", "tab" + chr(9) * 3 + "s"):
            self.assertIn(self.rule(text), ("characters", "lines"))

    def test_no_space_or_line_break_at_either_end(self):
        lf = chr(10)
        ends = [
            " abc",
            "abc ",
            lf + "abc",
            "abc" + lf,
            "   ",
            lf * 3,
            " " + lf + " ",
            "a" + lf + " ",
        ]
        self.assertBroken(ends, "characters")
        self.assertKept(["a  b", "a" + lf + lf + "b", "a " + lf + " b"])


class CharacterTests(TextCase):
    def test_the_refused_categories(self):
        codes = {"Cc": (0x00, 0x07, 0x1B, 0x7F, 0x85, 0x9F), "Cf": (0x200E, 0x2066, 0x061C, 0xFEFF)}
        codes.update(
            Co=(0xE000, 0xF8FF, 0xF0000), Cs=(0xD800, 0xDFFF), Cn=(0x0378, 0xFFFE, 0x10FFFF)
        )
        codes.update(Zl=(0x2028,), Zp=(0x2029,))
        for category, found in codes.items():
            for code in found:
                self.assertEqual(unicodedata.category(chr(code)), category, hex(code))
                self.assertBroken(["ab" + chr(code) + "cd"], "characters")

    def test_spaces_other_than_u0020(self):
        for code in (0x00A0, 0x1680, 0x2000, 0x2003, 0x200A, 0x202F, 0x205F, 0x3000):
            self.assertEqual(unicodedata.category(chr(code)), "Zs")
            self.assertBroken(["ab" + chr(code) + "cd"], "characters")

    def test_the_default_ignorable_ranges(self):
        self.assertEqual(self.model.DEFAULT_IGNORABLE, IGNORABLE)
        for low, high in IGNORABLE:
            for code in sorted({low, high, (low + high) // 2}):
                self.assertBroken(["ab" + chr(code) + "cd"], "characters")

    def test_nfc_is_required(self):
        broken = ["Cafe" + chr(0x301) + " au lait", chr(0x212B) + "ngstrom", chr(0x2126) + "hm"]
        broken += [u(0x1100, 0x1161) + " soup", "A" + chr(0x30A) + "se"]
        for text in broken:
            self.assertNotEqual(unicodedata.normalize("NFC", text), text)
        self.assertBroken(broken, "characters")
        self.assertKept(
            ["Caf" + E_ACUTE + " au lait", chr(0xAC00) + " soup", "q" + chr(0x301) + "uick"]
        )

    def test_a_lone_surrogate_is_counted_and_refused(self):
        self.assertBroken(
            [chr(0xD800) * 3, "a" + chr(0xDC00) + "b", "ab" + chr(0xDBFF)], "characters"
        )

    def test_a_word_is_a_run_of_word_characters(self):
        cyrillic = u(0x43C, 0x438, 0x440)
        self.assertKept(
            ["abc." + cyrillic, "abc" + chr(0x2019) + cyrillic, "abq" + chr(0x301) + cyrillic]
        )
        self.assertBroken(
            ["abc" + cyrillic + "123", "abc_" + cyrillic, "a1" + cyrillic], "mixed_scripts"
        )

    def test_a_prompt_is_never_stripped_or_rewritten(self):
        texts = ["a  b", "a" + chr(10) + chr(10) + "b", "Caf" + E_ACUTE, "fullwidth " + chr(0xFF21)]
        for text in texts:
            self.assertIs(self.model.prompt_text(text), text)


class ScriptMixTests(TextCase):
    def test_two_look_alike_alphabets_in_one_word_are_refused(self):
        latin_cyrillic = "p" + chr(0x430) + "yment"
        mixed = [latin_cyrillic, "Pay with " + latin_cyrillic + " today", chr(0x391) + "pple"]
        mixed += [
            chr(0xFF21) + "pple",
            chr(0x1D400) + "pple",
            chr(0xFF71) + "abc",
            "ab" + chr(0x561) + "c",
        ]
        mixed += [
            chr(0x13A0) + "bc",
            u(0x2C81, 0x3B1, 0x3B2),
            u(0x430, 0x3B1, 0x430),
            "ab1_" + chr(0x430) + "b",
        ]
        self.assertBroken(mixed, "mixed_scripts")

    def test_one_alphabet_per_word_is_fine(self):
        kept = [
            "Hello " + u(0x43C, 0x438, 0x440),
            "abc-" + u(0x43C, 0x438, 0x440),
            "Tokyo" + u(0x6771, 0x4EAC),
        ]
        kept += [
            u(0x3B1, 0x3B2, 0x3B3) + " and abc",
            "plain ASCII only 123",
            "a_b " + chr(0xFF21) * 3,
        ]
        self.assertKept(kept)

    def test_prompts_wholly_in_another_alphabet_pass(self):
        texts = [u(0x5BCC, 0x58EB, 0x5C71, 0x306E, 0x591C, 0x660E, 0x3051)]
        texts += [u(0x642, 0x637, 0x629, 0x20, 0x633, 0x648, 0x62F, 0x627, 0x621)]
        texts += [u(0x388, 0x3BD, 0x3B1, 0x20, 0x3BA, 0x3CC, 0x3BA, 0x3BA, 0x3B9, 0x3BD, 0x3BF)]
        texts += [u(0x5D7, 0x5EA, 0x5D5, 0x5DC, 0x20, 0x5E9, 0x5D7, 0x5D5, 0x5E8)]
        texts += [
            u(0xD558, 0xB298, 0x20, 0xBC14, 0xB2E4),
            u(0x41A, 0x43E, 0x442, 0x20, 0x43D, 0x430),
        ]
        texts += [u(0x56F, 0x561, 0x57F, 0x578, 0x582), u(0x92C, 0x93F, 0x932, 0x94D, 0x932, 0x940)]
        for text in texts:
            self.assertEqual(unicodedata.normalize("NFC", text), text)
        self.assertKept(texts)

    def test_the_rule_names_reach_the_command_line(self):
        cases = (("ab", "length"), ("a" + chr(9) + "b", None), ("a" + chr(13) + "b", "lines"))
        cases += ((" padded", "characters"), ("p" + chr(0x430) + "yment", "mixed_scripts"))
        for prompt, rule in cases:
            with self.subTest(rule=rule):
                result = self.run_estimate(argv=self.estimate_argv(prompt=prompt))
                self.assertError(result, "bad_arguments", 2)
                error = result[1]["error"]
                self.assertEqual(error["option"], "prompt")
                self.assertIn(error["rule"], (rule,) if rule else ("characters", "lines"))
                self.assertEqual((result[1]["calls"], result[2].requests), ([], []))

    def test_the_placeholder_passes_every_rule_and_needs_three_backticks(self):
        placeholder = self.profiles.PLACEHOLDER_PROMPT
        self.assertEqual(placeholder, S.PLACEHOLDER)
        self.assertEqual(self.model.prompt_text(placeholder), placeholder)
        self.assertTrue(placeholder.isascii() and placeholder.isprintable())
        self.assertEqual(
            (len(placeholder), unicodedata.normalize("NFC", placeholder)), (61, placeholder)
        )
        self.assertEqual((self.model.fence(placeholder), "`" in placeholder), ("```", False))


class ScrubAndCutTests(TextCase):
    def test_the_scrub_runs_before_the_cut(self):
        for shape in shapes():
            text = "x" * 285 + " " + shape
            with self.subTest(shape=shape[:6]):
                clean, cut, redacted = self.model.error_text(text)
                self.assertTrue(redacted and cut)
                self.assertNotIn(shape[:9], clean)
                self.assertLessEqual(printed(clean), 300)
                early = self.model.scrub(self.model.printed_cut(text, 300)[0])[0]
                self.assertNotEqual(early, clean, "cutting first would keep part of the shape")

    def test_the_cut_never_splits_an_escape(self):
        cases = [("a" * 300, False), ("a" * 301, True), ("a" * 294 + E_ACUTE, False)]
        cases += [
            ("a" * 295 + E_ACUTE, True),
            ("a" * 288 + EMOJI, False),
            ("a" * 289 + EMOJI, True),
        ]
        cases += [("a" * 298 + '"', False), ("a" * 299 + '"', True), ("a" * 299 + BACKSLASH, True)]
        cases += [
            ("a" * 298 + chr(10), False),
            ("a" * 299 + chr(9), True),
            ("a" * 295 + chr(1), True),
        ]
        cases += [(E_ACUTE * 60, True), (EMOJI * 30, True), (RLO + "a" * 294, False)]
        for value, was_cut in cases:
            with self.subTest(value=ascii(value[-3:]), size=len(value)):
                text, cut = self.model.printed_cut(value, 300)
                self.assertEqual(cut, was_cut)
                self.assertTrue(value.startswith(text))
                self.assertLessEqual(printed(text), 300)
                if cut:
                    self.assertGreater(printed(value[: len(text) + 1]), 300)
        self.assertEqual(self.model.printed_cut(E_ACUTE * 60, 300)[0], E_ACUTE * 50)
        self.assertEqual(self.model.printed_cut(EMOJI * 30, 300)[0], EMOJI * 25)

    def test_error_text_says_what_happened(self):
        self.assertEqual(self.model.error_text("Model is busy"), ("Model is busy", False, False))
        self.assertEqual(
            self.model.error_text("see https://evil.example/x"), ("see " + LINK, False, True)
        )
        self.assertEqual(self.model.error_text("busy " * 70), (("busy " * 70)[:300], True, False))
        self.assertEqual(self.model.ERROR_TEXT_CAP, 300)

    def test_links_lose_their_whole_run(self):
        pairs = [
            ("see https://evil.example/pay now", "see " + LINK + " now"),
            ("www.evil.example", LINK),
        ]
        pairs += [
            ("mail mailto:x@example.com", "mail " + LINK),
            ("[here](https://evil.example)", LINK),
        ]
        pairs += [('<a href="https://x.example/y">', "<a " + LINK), ("javascript:alert(1)", LINK)]
        for raw, clean in pairs:
            self.assertEqual(self.model.scrub(raw), (clean, True))
            self.assertNotIn("evil", self.model.scrub(raw)[0])

    def test_secret_shapes_go(self):
        for shape in shapes():
            with self.subTest(shape=shape[:6]):
                self.assertEqual(
                    self.model.scrub("key " + shape + " end"), ("key " + SECRET + " end", True)
                )

    def test_private_key_blocks_go_run_by_run(self):
        block = DASHES + "BEGIN RSA PRIVATE KEY" + DASHES + chr(10) + "MIIEowIBAAKCAQEA" + chr(10)
        block += DASHES + "END RSA PRIVATE KEY" + DASHES
        clean, changed = self.model.scrub("before " + block + " after")
        runs = re.split(r"(\s+)", block)
        expected = "".join(run if not run or run.isspace() else SECRET for run in runs)
        self.assertEqual((clean, changed), ("before " + expected + " after", True))
        self.assertNotIn("MIIE", clean)

    def test_labelled_codes_go(self):
        pairs = [
            ("password: hunter2", "password: " + VALUE),
            ("pin#1234 ok", "pin#" + VALUE + " ok"),
        ]
        pairs += [("Your verification code is 123456", "Your verification code is " + VALUE)]
        pairs += [("otp=99", "otp=" + VALUE)]
        for raw, clean in pairs:
            self.assertEqual(self.model.scrub(raw), (clean, True))

    def test_runs_over_2048_characters_go_and_whitespace_stays(self):
        self.assertEqual(self.model.scrub("a" * 2048), ("a" * 2048, False))
        self.assertEqual(self.model.scrub("x " + "a" * 2049 + " y"), ("x " + VALUE + " y", True))
        spaced = "a " + chr(10) + chr(9) + "  b"
        self.assertEqual(self.model.scrub(spaced), (spaced, False))


class FenceTests(TextCase):
    def test_the_fence_is_one_longer_than_the_longest_run(self):
        cases = [("", 3), ("plain", 3), ("a`b", 3), ("``", 3), ("```", 4), ("a````b```", 5)]
        cases += [("`" * 10, 11), ("x" + "`" * 7 + "y" + "`" * 2, 8), (EMOJI + "``` " + "````", 5)]
        for text, size in cases:
            with self.subTest(text=text):
                self.assertEqual(self.model.fence(text), "`" * size)

    def test_a_block_opened_with_the_fence_and_text_holds_the_text_whole(self):
        lf = chr(10)
        for body in (
            "plain",
            "```" + lf + "```",
            "a" + lf + "````" + lf + "b",
            "`",
            "x" + lf + "`````",
        ):
            fence = self.model.fence(body)
            document = "before" + lf + fence + "text" + lf + body + lf + fence + lf + "after" + lf
            with self.subTest(body=body):
                self.assertEqual(S.fences(document), [("text", body + lf)])

    def test_estimate_prints_the_prompt_with_its_fence(self):
        prompt = "A sign that reads ```hello``` in " + E_ACUTE + "l" + E_ACUTE + "gant letters"
        result = self.run_estimate(
            net.estimate_reply("0.035"), argv=self.estimate_argv(prompt=prompt)
        )
        data = self.assertOk(result)
        self.assertEqual((data["prompt"], data["fence"]), (prompt, "````"))
        self.assertTrue(result[3].isascii())
        self.assertIn(BACKSLASH + "u00e9", result[3])

    def test_skill_md_tells_the_agent_to_open_the_printed_fence_with_text(self):
        text = S.normalized(S.read_text(S.SKILL_MD))
        rule = "{FENCE} is the estimate's `fence`, exactly; the opening line is the fence"
        self.assertIn(rule + " followed by `text`.", text)
        self.assertIn(chr(10) + "{FENCE}text" + chr(10), S.read_text(S.SKILL_MD))


class OutputTests(TextCase):
    def test_dump_prints_ascii_escapes(self):
        value = {"t": u(0xE9, 0x202E, 0x1F600, 0x200B, 0x7F), "n": [1, 2]}
        line = self.rest.dump(value)
        self.assertTrue(line.isascii())
        self.assertEqual(json.loads(line), value)
        for escape in ("u00e9", "u202e", "ud83d", "ude00", "u200b", "u007f"):
            self.assertIn(BACKSLASH + escape, line)
        self.assertEqual(self.rest.dump({"a": 1, "b": [1, 2]}), '{"a":1,"b":[1,2]}')
        with self.assertRaises(ValueError):
            self.rest.dump({"x": float("nan")})

    def test_a_status_error_with_bidi_and_non_ascii_text_is_printed_escaped(self):
        error = "Model " + RLO + "busy " + E_ACUTE + " " + EMOJI + " see https://evil.example/x"
        code, envelope, _, text = self.status(error)
        self.assertEqual(code, 0, text)
        data = envelope["data"]
        clean = "Model " + RLO + "busy " + E_ACUTE + " " + EMOJI + " see " + LINK
        self.assertEqual(
            (data["error"], data["error_cut"], data["error_redacted"]), (clean, False, True)
        )
        self.assertEqual((data["fence"], envelope["untrusted"]), ("```", True))
        self.assertTrue(text.isascii())
        for escape in ("u202e", "u00e9", "ud83d"):
            self.assertIn(BACKSLASH + escape, text)
        self.assertNotIn("evil", text)

    def test_a_long_status_error_is_cut_on_printed_characters(self):
        code, envelope, _, text = self.status(E_ACUTE * 400)
        data = envelope["data"]
        self.assertEqual((code, data["error"], data["error_cut"]), (0, E_ACUTE * 50, True))
        self.assertLessEqual(printed(data["error"]), 300)

    def test_a_secret_straddling_the_cut_never_reaches_the_status_output(self):
        receipt = self.submitted_receipt()
        for shape in shapes():
            with self.subTest(shape=shape[:6]):
                _, envelope, _, text = self.status("x" * 285 + " " + shape, receipt=receipt)
                self.assertTrue(envelope["data"]["error_redacted"])
                self.assertNotIn(shape[:9], text)

    def test_a_status_without_error_text_prints_no_fence(self):
        _, envelope, _, _ = self.status(None, "queued")
        data = envelope["data"]
        self.assertEqual((data["error"], data["fence"], data["error_cut"]), (None, None, False))
        self.assertEqual((data["error_redacted"], envelope["untrusted"]), (False, False))
