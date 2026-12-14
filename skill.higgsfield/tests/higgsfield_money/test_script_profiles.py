"""hf_profiles.py (design 4.4): the six fixed profiles, the exact real body of all 83 option
combinations and their priced bodies, which differ only in the prompt, the key sets, the fixed
values, the suggested first choices, the placeholder prompt and its bounds, the parties, the
settings texts, the published prices and MAX_BODY.

The expected data is the design's, copied here, so that a changed profile cannot pass by being
compared with itself. Pure calls only: nothing is run, nothing is written.
"""

import itertools
import json
import unicodedata
import unittest
from unittest import mock

from higgsfield_harness import support as S

IMAGE_ASPECTS = ("1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3")
VIDEO_ASPECTS = ("16:9", "9:16", "1:1")
SWITCH = {"off": False, "on": True}
FUJI = "".join(map(chr, (0x5BCC, 0x58EB, 0x5C71)))  # three CJK ideographs
PLACEHOLDER = "A plain white ceramic cup on a wooden table in soft daylight."
ORDER = ("recraft", "ideogram", "grok", "seedance", "kling", "minimax")
# Per profile: kind, title, vendor, route, parties, [(option, field, choices)], fixed (4.4).
DESIGN = {
    "recraft": (
        "image",
        "Recraft V4.1",
        "Recraft",
        "recraft/v4.1/text-to-image",
        "Higgsfield and Recraft",
        [
            ("aspect", "aspect_ratio", IMAGE_ASPECTS),
            ("format", "output_format", ("jpg", "webp", "png")),
        ],
        {"resolution": "1k"},
    ),
    "ideogram": (
        "image",
        "Ideogram 4.0",
        "Ideogram",
        "ideogram/v4.0",
        "Higgsfield and Ideogram",
        [("aspect", "aspect_ratio", IMAGE_ASPECTS)],
        {"rendering_speed": "DEFAULT"},
    ),
    "grok": (
        "image",
        "Grok Imagine 2.0",
        "xAI",
        "xai/grok-imagine-image-2.0",
        "Higgsfield and xAI",
        [("aspect", "aspect_ratio", IMAGE_ASPECTS)],
        {"quality": "medium", "resolution": "1k"},
    ),
    "seedance": (
        "video",
        "Seedance 2.0",
        "ByteDance",
        "bytedance/seedance-2.0/text-to-video",
        "Higgsfield and ByteDance",
        [
            ("aspect", "aspect_ratio", VIDEO_ASPECTS),
            ("duration", "duration", ("5", "10")),
            ("resolution", "resolution", ("720p", "480p")),
            ("audio", "generate_audio", ("off", "on")),
        ],
        {},
    ),
    "kling": (
        "video",
        "Kling 3.0 Turbo",
        "Kling",
        "kling-video/v3.0-turbo/text-to-video",
        "Higgsfield and Kling",
        [
            ("aspect", "aspect_ratio", VIDEO_ASPECTS),
            ("duration", "duration", ("5", "10")),
            ("resolution", "resolution", ("720p", "1080p")),
        ],
        {},
    ),
    "minimax": (
        "video",
        "MiniMax H3",
        "MiniMax",
        "minimax/h3/text-to-video",
        "Higgsfield and MiniMax",
        [
            ("aspect", "aspect_ratio", VIDEO_ASPECTS),
            ("duration", "duration", ("5", "10")),
            ("watermark", "aigc_watermark", ("off", "on")),
        ],
        {"resolution": "2K"},
    ),
}
# The design's example bodies (4.4 body table), built from the first choices with prompt P.
EXAMPLES = {
    "recraft": '{"aspect_ratio":"1:1","output_format":"jpg","prompt":"P","resolution":"1k"}',
    "ideogram": '{"aspect_ratio":"1:1","prompt":"P","rendering_speed":"DEFAULT"}',
    "grok": '{"aspect_ratio":"1:1","prompt":"P","quality":"medium","resolution":"1k"}',
    "seedance": '{"aspect_ratio":"16:9","duration":5,"generate_audio":false,"prompt":"P","resolution":"720p"}',
    "kling": '{"aspect_ratio":"16:9","duration":5,"prompt":"P","resolution":"720p"}',
    "minimax": '{"aigc_watermark":false,"aspect_ratio":"16:9","duration":5,"prompt":"P","resolution":"2K"}',
}
KEYS = {
    "recraft": ["aspect_ratio", "output_format", "prompt", "resolution"],
    "ideogram": ["aspect_ratio", "prompt", "rendering_speed"],
    "grok": ["aspect_ratio", "prompt", "quality", "resolution"],
    "seedance": ["aspect_ratio", "duration", "generate_audio", "prompt", "resolution"],
    "kling": ["aspect_ratio", "duration", "prompt", "resolution"],
    "minimax": ["aigc_watermark", "aspect_ratio", "duration", "prompt", "resolution"],
}
# The prompt limits of the six routes (4.4): fewest and most characters, None when unbounded.
ROUTE_BOUNDS = {"recraft": (1, 10000), "ideogram": (2, 2048), "grok": (1, None)}
ROUTE_BOUNDS.update(seedance=(1, None), kling=(1, 3072), minimax=(1, 7000))
PUBLISHED = {
    "recraft": "0.035 USD per image at 1k",
    "ideogram": "0.03 USD per image",
    "grok": "from 0.04 USD per image",
    "seedance": "from 0.0985 USD per second at 480p; the 720p rate is not published",
    "kling": "0.056 USD per second at 720p, 0.07 USD per second at 1080p",
    "minimax": "0.065 USD per second",
}
SUGGESTED = {"recraft": {"aspect": "1:1", "format": "jpg"}, "ideogram": {"aspect": "1:1"}}
SUGGESTED.update(
    grok={"aspect": "1:1"}, kling={"aspect": "16:9", "duration": "5", "resolution": "720p"}
)
SUGGESTED["seedance"] = {"aspect": "16:9", "duration": "5", "resolution": "720p", "audio": "off"}
SUGGESTED["minimax"] = {"aspect": "16:9", "duration": "5", "watermark": "off"}


def combinations(profile):
    """Every option combination of a profile, as the values dict body() takes, in order."""
    options = DESIGN[profile][5]
    for chosen in itertools.product(*[choices for _, _, choices in options]):
        yield {name: value for (name, _, _), value in zip(options, chosen)}


def expected_body(profile, values, prompt):
    """The canonical body the design defines, built here without hf_profiles.py."""
    found = {}
    for name, field, _ in DESIGN[profile][5]:
        value = values[name]
        if name == "duration":
            value = int(value)
        elif name in ("audio", "watermark"):
            value = SWITCH[value]
        found[field] = value
    found.update(DESIGN[profile][6])
    found["prompt"] = prompt
    return json.dumps(found, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


class ProfileCase(unittest.TestCase):
    def setUp(self):
        super().setUp()
        rest = S.load("rest")
        self.profiles, self.model = rest.PROFILES, rest.MODEL


class ProfileDataTests(ProfileCase):
    def test_the_six_profiles_in_their_order_with_exactly_their_keys(self):
        self.assertEqual(tuple(self.profiles.PROFILES), ORDER)
        names = ["choices", "fields", "fixed", "kind", "options", "parties", "route", "title"]
        for name, spec in self.profiles.PROFILES.items():
            self.assertEqual(sorted(spec), sorted(names + ["vendor"]), name)

    def test_kinds_titles_vendors_and_routes(self):
        for name in ORDER:
            spec, design = self.profiles.PROFILES[name], DESIGN[name]
            found = (spec["kind"], spec["title"], spec["vendor"], spec["route"])
            self.assertEqual(found, design[:4], name)

    def test_parties_texts_name_higgsfield_and_the_vendor(self):
        for name in ORDER:
            self.assertEqual(self.profiles.PROFILES[name]["parties"], DESIGN[name][4], name)
        self.assertEqual(self.profiles.PROFILES["kling"]["parties"], "Higgsfield and Kling")
        self.assertEqual(self.profiles.PROFILES["grok"]["parties"], "Higgsfield and xAI")

    def test_options_and_choices_are_exactly_the_designed_ones_in_order(self):
        for name in ORDER:
            spec = self.profiles.PROFILES[name]
            options = DESIGN[name][5]
            self.assertEqual(spec["options"], tuple(option for option, _, _ in options), name)
            self.assertEqual(spec["choices"], {option: c for option, _, c in options}, name)
            for option, _, choices in options:
                self.assertIsInstance(spec["choices"][option], tuple, (name, option))
                self.assertEqual(spec["choices"][option], choices, (name, option))

    def test_the_aspect_tuples_are_the_designed_ones(self):
        self.assertEqual(self.profiles.IMAGE_ASPECTS, IMAGE_ASPECTS)
        self.assertEqual(self.profiles.VIDEO_ASPECTS, VIDEO_ASPECTS)
        for name in ORDER:
            spec = self.profiles.PROFILES[name]
            wanted = IMAGE_ASPECTS if spec["kind"] == "image" else VIDEO_ASPECTS
            self.assertEqual(spec["choices"]["aspect"], wanted, name)
        self.assertNotIn("21:9", self.profiles.PROFILES["recraft"]["choices"]["aspect"])
        self.assertNotIn("4:3", self.profiles.PROFILES["seedance"]["choices"]["aspect"])

    def test_durations_and_resolutions_are_closed_sets(self):
        for name in ("seedance", "kling", "minimax"):
            self.assertEqual(self.profiles.PROFILES[name]["choices"]["duration"], ("5", "10"))
        self.assertEqual(
            self.profiles.PROFILES["seedance"]["choices"]["resolution"], ("720p", "480p")
        )
        self.assertEqual(
            self.profiles.PROFILES["kling"]["choices"]["resolution"], ("720p", "1080p")
        )
        self.assertNotIn("resolution", self.profiles.PROFILES["minimax"]["choices"])

    def test_seedance_suggests_720p_first(self):
        resolution = self.profiles.PROFILES["seedance"]["choices"]["resolution"]
        self.assertEqual(resolution[0], "720p", "the first choice is the suggested one (A13)")
        self.assertEqual(resolution, ("720p", "480p"))

    def test_the_first_choice_of_every_option_is_the_suggested_one(self):
        for name in ORDER:
            spec = self.profiles.PROFILES[name]
            first = {option: spec["choices"][option][0] for option in spec["options"]}
            self.assertEqual(first, SUGGESTED[name], name)

    def test_the_first_choices_build_the_design_example_bodies(self):
        for name in ORDER:
            spec = self.profiles.PROFILES[name]
            first = {option: spec["choices"][option][0] for option in spec["options"]}
            self.assertEqual(self.profiles.body(name, first, "P"), EXAMPLES[name], name)

    def test_fields_and_fixed_values(self):
        for name in ORDER:
            spec = self.profiles.PROFILES[name]
            fields = {option: field for option, field, _ in DESIGN[name][5]}
            self.assertEqual(spec["fields"], fields, name)
            self.assertEqual(spec["fixed"], DESIGN[name][6], name)

    def test_key_sets_per_profile(self):
        for name in ORDER:
            self.assertEqual(self.profiles.keys(name), KEYS[name], name)
            self.assertEqual(sorted(json.loads(EXAMPLES[name])), KEYS[name], name)

    def test_module_constants(self):
        self.assertEqual(self.profiles.VERSION, "0.2.0")
        self.assertEqual(self.profiles.SWITCH, SWITCH)
        self.assertEqual(self.profiles.MAX_BODY, 32768)
        self.assertEqual(self.profiles.PRICE_DATE, "2026-10-15")


class BodyTests(ProfileCase):
    def test_the_exact_real_body_of_all_83_combinations(self):
        prompt, count = "A red fox in the snow at dawn", 0
        for name in ORDER:
            for values in combinations(name):
                count += 1
                real, _ = self.profiles.pair(name, dict(values, prompt=prompt))
                self.assertEqual(real, expected_body(name, values, prompt), (name, values))
                self.assertEqual(self.profiles.body(name, values, prompt), real)
        self.assertEqual(count, 83)

    def test_the_priced_bodies_differ_only_in_the_prompt(self):
        prompt = "A red fox in the snow at dawn"
        for name in ORDER:
            for values in combinations(name):
                real, priced = self.profiles.pair(name, dict(values, prompt=prompt))
                self.assertEqual(priced, expected_body(name, values, PLACEHOLDER), (name, values))
                left, right = json.loads(real), json.loads(priced)
                self.assertEqual((left.pop("prompt"), right.pop("prompt")), (prompt, PLACEHOLDER))
                self.assertEqual(left, right, (name, values))

    def test_the_same_placeholder_for_every_profile_and_every_prompt(self):
        prompts = ("Zebra quokka marmalade", "Lighthouse " * 30 + "end", FUJI)
        for name in ORDER:
            for values in combinations(name):
                priced = {self.profiles.pair(name, dict(values, prompt=p))[1] for p in prompts}
                self.assertEqual(len(priced), 1, "nothing of the prompt reaches the priced body")
                self.assertEqual(json.loads(priced.pop())["prompt"], PLACEHOLDER, (name, values))

    def test_bodies_are_canonical_ascii_json(self):
        prompt = "Caf" + chr(0xE9) + " " + FUJI[:2] + " " + chr(0x1F98A)
        real, priced = self.profiles.pair("seedance", dict(SUGGESTED["seedance"], prompt=prompt))
        for text in (real, priced):
            self.assertTrue(text.isascii())
            self.assertNotIn(", ", text)
            self.assertNotIn(": ", text)
            value = json.loads(text)
            self.assertEqual(text, json.dumps(value, sort_keys=True, separators=(",", ":")))
        self.assertIn("Caf\\u00e9 \\u5bcc\\u58eb \\ud83e\\udd8a", real)
        self.assertEqual(json.loads(real)["prompt"], prompt)

    def test_duration_is_an_integer_and_the_switches_are_booleans(self):
        for name in ("seedance", "kling", "minimax"):
            for values in combinations(name):
                found = json.loads(self.profiles.body(name, values, "P"))
                self.assertIs(type(found["duration"]), int)
                self.assertEqual(found["duration"], int(values["duration"]))
        switches = [("seedance", "audio", "generate_audio")]
        switches.append(("minimax", "watermark", "aigc_watermark"))
        for name, option, field in switches:
            for word, flag in SWITCH.items():
                values = dict(SUGGESTED[name], **{option: word})
                self.assertIs(json.loads(self.profiles.body(name, values, "P"))[field], flag)

    def test_a_value_outside_the_choices_is_refused(self):
        bad = [("recraft", "aspect", "21:9"), ("recraft", "format", "jpeg")]
        bad += [("ideogram", "aspect", "16:10"), ("seedance", "aspect", "4:3")]
        bad += [("kling", "aspect", "4:3"), ("seedance", "resolution", "1080p")]
        bad += [("seedance", "duration", "15"), ("kling", "duration", "15")]
        bad += [("minimax", "duration", "6"), ("seedance", "audio", "true")]
        bad += [("minimax", "watermark", "yes"), ("kling", "resolution", "480p")]
        for name, option, value in bad:
            values = dict(SUGGESTED[name], **{option: value})
            with self.assertRaises(ValueError, msg=(name, option, value)):
                self.profiles.body(name, values, "P")
            with self.assertRaises(ValueError, msg=(name, option, value)):
                self.profiles.pair(name, dict(values, prompt="P"))

    def test_a_missing_option_or_a_prompt_that_is_not_text_is_refused(self):
        with self.assertRaises((KeyError, ValueError)):
            self.profiles.body("recraft", {"aspect": "1:1"}, "P")
        with self.assertRaises(ValueError):
            self.profiles.body("recraft", SUGGESTED["recraft"], None)

    def test_pair_checks_that_the_two_bodies_differ_only_in_the_prompt(self):
        original = self.profiles.body

        def skewed(profile, values, prompt):
            text = original(profile, values, prompt)
            return text.replace('"1:1"', '"16:9"') if prompt == PLACEHOLDER else text

        with mock.patch.object(self.profiles, "body", skewed), self.assertRaises(ValueError):
            self.profiles.pair("recraft", dict(SUGGESTED["recraft"], prompt="P"))

    def test_max_body_holds_the_longest_legal_prompt(self):
        prompt = "\U0001f98a" * 1750
        self.assertEqual(
            self.model.prompt_text(prompt), prompt, "1,750 astral characters are legal"
        )
        sizes = {}
        for name in ORDER:
            for values in combinations(name):
                real, _ = self.profiles.pair(name, dict(values, prompt=prompt))
                sizes[(name, tuple(sorted(values.items())))] = len(real)
        self.assertEqual(max(sizes.values()), 21092)
        largest = [key for key, size in sizes.items() if size == 21092]
        wanted = (
            "seedance",
            (("aspect", "16:9"), ("audio", "off"), ("duration", "10"), ("resolution", "720p")),
        )
        self.assertIn(wanted, largest)
        self.assertLessEqual(max(sizes.values()), self.profiles.MAX_BODY)
        with self.assertRaises(self.model.Broken):
            self.model.prompt_text(prompt + "\U0001f98a")

    def test_a_body_over_max_body_is_refused(self):
        values = SUGGESTED["recraft"]
        fits = "x" * (32768 - len(self.profiles.body("recraft", values, "")))
        self.assertEqual(len(self.profiles.body("recraft", values, fits)), 32768)
        with self.assertRaises(ValueError):
            self.profiles.body("recraft", values, fits + "x")


class PlaceholderTests(ProfileCase):
    def test_the_placeholder_id_and_prompt(self):
        self.assertEqual(self.profiles.PLACEHOLDER_ID, "neutral-v1")
        self.assertEqual(self.profiles.PLACEHOLDER_PROMPT, PLACEHOLDER)
        self.assertEqual(S.PLACEHOLDER, PLACEHOLDER)

    def test_the_placeholder_is_61_printable_ascii_characters_on_one_line(self):
        text = self.profiles.PLACEHOLDER_PROMPT
        self.assertEqual(len(text), 61)
        self.assertTrue(all(32 <= ord(c) <= 126 for c in text))
        self.assertEqual(unicodedata.normalize("NFC", text), text)
        self.assertEqual(text, text.strip())
        self.assertNotIn("\n", text)
        self.assertNotIn("`", text)
        self.assertNotIn('"', text)

    def test_the_placeholder_passes_the_prompt_rules(self):
        text = self.profiles.PLACEHOLDER_PROMPT
        self.assertEqual(self.model.prompt_text(text), text)
        self.assertEqual(self.model.fence(text), "```")
        self.assertEqual(self.model.text_checks(text), {"non_ascii": 0, "scripts": ["LATIN"]})
        self.assertEqual(self.model.option_value("prompt", text), text)

    def test_the_placeholder_meets_every_route_bound(self):
        text = self.profiles.PLACEHOLDER_PROMPT
        self.assertEqual(sorted(ROUTE_BOUNDS), sorted(ORDER))
        for name, (low, high) in ROUTE_BOUNDS.items():
            self.assertGreaterEqual(len(text), low, name)
            if high is not None:
                self.assertLessEqual(len(text), high, name)
            self.assertTrue(text.strip(), "a nonblank prompt with non-whitespace text")

    def test_the_placeholder_is_a_neutral_sentence(self):
        words = self.profiles.PLACEHOLDER_PROMPT[:-1].split(" ")
        self.assertEqual(words[0], "A")
        self.assertTrue(all(word.isalpha() and word.islower() for word in words[1:]), words)
        self.assertFalse(any(c.isdigit() for c in self.profiles.PLACEHOLDER_PROMPT))
        self.assertTrue(self.profiles.PLACEHOLDER_PROMPT.endswith("."))


class TextTests(ProfileCase):
    def test_settings_text_examples_of_the_design(self):
        recraft = self.profiles.settings_text("recraft", {"aspect": "1:1", "format": "jpg"})
        self.assertEqual(recraft, "aspect 1:1, format jpg, resolution 1k")
        values = {"aspect": "16:9", "duration": "5", "resolution": "720p", "audio": "off"}
        self.assertEqual(
            self.profiles.settings_text("seedance", values),
            "aspect 16:9, 5 seconds, 720p, audio off",
        )

    def test_settings_text_names_every_value_of_every_combination(self):
        for name in ORDER:
            for values in combinations(name):
                text = self.profiles.settings_text(name, values)
                parts = text.split(", ")
                self.assertEqual(parts[0], "aspect " + values["aspect"], text)
                self.assertEqual(len(parts), len(values) + len(DESIGN[name][6]), text)
                for option, value in values.items():
                    self.assertTrue(any(value in part for part in parts), (text, option))
                for value in DESIGN[name][6].values():
                    self.assertTrue(text.endswith(value) or (value + ",") in text, text)

    def test_published_price_texts_carry_their_date(self):
        for name in ORDER:
            text = self.profiles.published_price(name)
            self.assertEqual(text, PUBLISHED[name] + " (Higgsfield pricing, 2026-10-15)", name)
            self.assertTrue(text.isascii())
            self.assertNotIn("$", text, "amounts are written as a number and USD")


if __name__ == "__main__":
    unittest.main()
