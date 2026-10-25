"""The text-to-image bodies: the two models, their reference images and tags, the ratios, the
seed, and the exact keys in order."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_body, check_tag, classify
from tests.support import (
    BODY_LINES,
    IMAGE_RATIOS,
    MAX_SEED,
    PLACEHOLDER_BODIES,
    REFERENCES,
    compact,
    image_body,
    request,
)

_LAMP = "https://images.example.com/lamp.png"
_POSTER = "https://images.example.com/poster.jpg"
_DESK = "https://cdn.example.org/a/b/desk.webp?v=2&size=large"
_REFS = [(_LAMP, "lamp"), (_POSTER, "poster"), (_DESK, "desk")]


def _image(raw: str) -> str:
    return check_body("IMAGE", raw)


class AcceptedImageTests(unittest.TestCase):
    def test_documented_lines_are_accepted(self) -> None:
        self.assertEqual(len(BODY_LINES["IMAGE"]), 7)
        for raw in (*PLACEHOLDER_BODIES["IMAGE"], "IMAGE_BODY"):
            self.assertEqual(_image(raw), "IMAGE", raw)
            self.assertEqual(classify(request("IMAGE", body=raw)), "IMAGE")
        # gen4_image takes no reference image or 1 to 3; gen4_image_turbo 1 to 3.
        self.assertEqual(REFERENCES, {"gen4_image": (0, 3), "gen4_image_turbo": (1, 3)})
        good = [image_body("gen4_image")]
        for model in ("gen4_image", "gen4_image_turbo"):
            for count in (1, 2, 3):
                good.append(image_body(model, references=_REFS[:count]))
                good.append(image_body(model, references=_REFS[:count], seed=0))
        for raw in good:
            self.assertEqual(_image(raw), "IMAGE", raw)
            self.assertEqual(classify(request("IMAGE", body=raw)), "IMAGE")

    def test_every_documented_ratio_is_accepted(self) -> None:
        self.assertEqual(len(IMAGE_RATIOS), 16)
        for ratio in IMAGE_RATIOS:
            self.assertEqual(_image(image_body("gen4_image", ratio=ratio)), "IMAGE", ratio)
            self.assertEqual(
                _image(image_body("gen4_image_turbo", ratio=ratio, references=_REFS[:1])),
                "IMAGE", ratio)

    def test_seeds_and_tags_at_their_limits_are_accepted(self) -> None:
        for seed in (0, 1, 42, MAX_SEED):
            self.assertEqual(_image(image_body(seed=seed)), "IMAGE", seed)
        for tag in ("abc", "a" * 16, "a1_", "lamp_2", "x9y8z7", "tower_at_night"):
            check_tag(tag)
            self.assertEqual(_image(image_body(references=[(_LAMP, tag)])), "IMAGE", tag)
        # The key order is model, promptText, ratio, referenceImages, then seed.
        body = json.loads(image_body("gen4_image_turbo", references=_REFS[:2], seed=7))
        self.assertEqual(list(body), ["model", "promptText", "ratio", "referenceImages", "seed"])
        self.assertEqual(list(body["referenceImages"][0]), ["uri", "tag"])


class RejectedImageTests(unittest.TestCase):
    def test_keys_and_shapes_outside_the_lines_are_rejected(self) -> None:
        good = json.loads(image_body(references=_REFS[:1]))
        bad = [
            *(compact({**good, key: value}) for key, value in (
                ("contentModeration", {"publicFigureThreshold": "low"}),
                ("contentModeration", {"publicFigureThreshold": "auto"}),
                ("contentModeration", {}), ("outputFormat", "png"), ("numberOfImages", 2),
                ("negativePrompt", "blur"), ("promptImage", _LAMP), ("duration", 5),
                ("audio", False), ("Model", "gen4_image"), ("seed ", 1), ("prompt", "x"),
            )),
            # Keys out of order, missing, or repeated.
            compact({"promptText": "x", "model": "gen4_image", "ratio": "1280:720"}),
            compact({"model": "gen4_image", "ratio": "1280:720", "promptText": "x"}),
            compact({"model": "gen4_image", "promptText": "x", "referenceImages": [
                {"uri": _LAMP, "tag": "lamp"}], "ratio": "1280:720"}),
            compact({"seed": 1, "model": "gen4_image", "promptText": "x", "ratio": "1280:720"}),
            compact({"model": "gen4_image", "promptText": "x", "seed": 1, "ratio": "1280:720"}),
            compact({"model": "gen4_image", "promptText": "x"}),
            compact({"model": "gen4_image", "ratio": "1280:720"}),
            compact({"promptText": "x", "ratio": "1280:720"}),
            '{"model":"gen4_image","promptText":"x","ratio":"1280:720","ratio":"720:1280"}',
            # gen4_image_turbo needs a reference image, and an empty list never stands for none.
            image_body("gen4_image_turbo"),
            image_body("gen4_image_turbo", references=[]),
            image_body("gen4_image", references=[]),
            image_body("gen4_image", references=_REFS + [("https://images.example.com/4.png",
                                                           "four")]),
            image_body("gen4_image_turbo", references=_REFS + [("https://images.example.com/4.png",
                                                                 "four")]),
            image_body(referenceImages=None),
            image_body(referenceImages=_LAMP),
            image_body(referenceImages={"uri": _LAMP, "tag": "lamp"}),
            # References: exactly uri and tag, in order, no tag or link twice.
            image_body(referenceImages=[{"uri": _LAMP}]),
            image_body(referenceImages=[{"tag": "lamp", "uri": _LAMP}]),
            image_body(referenceImages=[{"uri": _LAMP, "tag": "lamp", "position": "first"}]),
            image_body(referenceImages=[_LAMP]),
            image_body(referenceImages=[{"uri": _LAMP, "tag": "lamp"},
                                        {"uri": _POSTER, "tag": "lamp"}]),
            image_body(referenceImages=[{"uri": _LAMP, "tag": "lamp"},
                                        {"uri": _LAMP, "tag": "poster"}]),
            # Placeholder lines only whole, and only for their own route.
            '{"model":"gen4_image","promptText":"A lamp","ratio":"RATIO"}',
            '{"model":"gen4_image_turbo","promptText":"A lamp","ratio":"1280:720",'
            '"referenceImages":[{"uri":"URL","tag":"TAG"}]}',
            '{"model":"gen4_image","promptText":"PROMPT","ratio":"RATIO","seed":42}',
            '{"model":"gen4_image_turbo","promptText":"PROMPT","ratio":"RATIO"}',
            '{"model":"gen4_image","promptText":"PROMPT","ratio":"RATIO"} ',
            *BODY_LINES["TEXT_VIDEO"], *BODY_LINES["IMAGE_VIDEO"], "TEXT_VIDEO_BODY",
            "IMAGE_VIDEO_BODY", "{}", "",
        ]
        for raw in bad:
            with self.assertRaises(AssertionError, msg=raw):
                _image(raw)

    def test_ratios_outside_the_list_are_rejected(self) -> None:
        for ratio in ("1920x1080", "16:9", "1280:721", "1104:832", "960:960", "1584:672",
                      "1080:1920 ", " 1280:720", "1280 : 720", "", None, 1280, ["1280:720"],
                      "1280:720\n", "\u0661\u0662\u0668\u0660:720"):
            for model, references in (("gen4_image", None), ("gen4_image_turbo", _REFS[:1])):
                with self.assertRaises(AssertionError, msg=(model, ratio)):
                    _image(image_body(model, ratio=ratio, references=references))

    def test_tags_outside_the_rule_are_rejected(self) -> None:
        for tag in ("ab", "a" * 17, "1lamp", "_lamp", "Lamp", "EiffelTower", "lamp-2", "lamp 2",
                    "lamp.png", "l\u00e4mp", "lamp\u200b", "", None, 5, ["lamp"], "@lamp",
                    "lamp\n"):
            with self.assertRaises(AssertionError, msg=tag):
                check_tag(tag)
            with self.assertRaises(AssertionError, msg=tag):
                _image(image_body(references=[(_LAMP, tag)]))

    def test_seeds_outside_the_range_are_rejected(self) -> None:
        for seed in (-1, MAX_SEED + 1, 2**63, True, False, 1.5, "42", [1], {}):
            with self.assertRaises(AssertionError, msg=seed):
                _image(image_body(seed=seed))
        # JSON spellings that are not one plain whole number.
        for raw in ('{"model":"gen4_image","promptText":"x","ratio":"1280:720","seed":4.2e1}',
                    '{"model":"gen4_image","promptText":"x","ratio":"1280:720","seed":042}',
                    '{"model":"gen4_image","promptText":"x","ratio":"1280:720","seed":-0}',
                    '{"model":"gen4_image","promptText":"x","ratio":"1280:720","seed":42.0}',
                    '{"model":"gen4_image","promptText":"x","ratio":"1280:720","seed":NaN}',
                    '{"model":"gen4_image","promptText":"x","ratio":"1280:720","seed":null}'):
            with self.assertRaises(AssertionError, msg=raw):
                _image(raw)

    def test_each_layer_refuses_on_its_own(self) -> None:
        layers = (
            (image_body()[:-1] + ',"ratio":"720:1280"}', "repeats a key"),
            (image_body().replace(',"ratio"', ', "ratio"'), "compact"),
            (image_body(model="gen4_aleph"), "takes only the models"),
            (image_body(contentModeration={"publicFigureThreshold": "low"}),
             "exactly the keys of one documented line"),
            (image_body("gen4_image_turbo"), "exactly the keys of one documented line"),
            (image_body(ratio="16:9"), "ratio for IMAGE is one of"),
            (image_body(references=_REFS * 2), "1 to 3 reference images"),
            (image_body(referenceImages=[{"tag": "lamp", "uri": _LAMP}]),
             "exactly the keys uri and tag"),
            (image_body(references=[(_LAMP, "Lamp")]), "lower-case"),
            (image_body(references=[(_LAMP, "lamp"), (_POSTER, "lamp")]), "repeat a tag"),
            (image_body(references=[(_LAMP, "lamp"), (_LAMP, "poster")]), "repeat a link"),
            (image_body(seed=MAX_SEED + 1), "a seed is a whole number"),
            ("TEXT_VIDEO_BODY", "does not belong"),
            ('{"model":"gen4_image"', "not JSON"),
            ("[]", "JSON object"),
        )
        for raw, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=raw):
                _image(raw)


if __name__ == "__main__":
    unittest.main()
