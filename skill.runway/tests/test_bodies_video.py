"""The video bodies, from text and from an image: the models per endpoint, their ratios and
durations, Veo's audio, the frames, the seed, and the exact keys in order."""

from __future__ import annotations

import json
import unittest

from tests.policy import check_body, classify
from tests.support import (
    BODY_LINES,
    FRAMES,
    GEN4_VIDEO_RATIOS,
    GEN45_TEXT_RATIOS,
    MAX_SEED,
    MODELS,
    PLACEHOLDER_BODIES,
    RATIOS,
    SECONDS,
    VEO,
    VEO_RATIOS,
    compact,
    request,
    video_body,
)

_FIRST = "https://images.example.com/first.png"
_LAST = "https://images.example.com/last.png"
_ONE = [(_FIRST, "first")]
_TWO = [(_FIRST, "first"), (_LAST, "last")]


def _text(raw: str) -> str:
    return check_body("TEXT_VIDEO", raw)


def _image(raw: str) -> str:
    return check_body("IMAGE_VIDEO", raw)


def _body(form: str, model: str, **changes: object) -> str:
    """A valid body for the form and model, with the given changes."""
    fields: dict[str, object] = {"model": model, "seconds": SECONDS[model][0],
                                 "ratio": RATIOS.get((form, model), ("1280:720",))[0]}
    if model in VEO:
        fields["audio"] = False
    if form == "IMAGE_VIDEO":
        fields["frames"] = _ONE
    fields.update(changes)
    return video_body(**fields)


class AcceptedVideoTests(unittest.TestCase):
    def test_documented_lines_are_accepted(self) -> None:
        self.assertEqual(len(BODY_LINES["TEXT_VIDEO"]), 3)
        self.assertEqual(len(BODY_LINES["IMAGE_VIDEO"]), 6)
        for form, check in (("TEXT_VIDEO", _text), ("IMAGE_VIDEO", _image)):
            for raw in (*PLACEHOLDER_BODIES[form], form + "_BODY"):
                self.assertEqual(check(raw), form, raw)
                self.assertEqual(classify(request(form, body=raw)), form)

    def test_every_documented_value_is_accepted(self) -> None:
        self.assertEqual(MODELS["TEXT_VIDEO"], ("gen4.5", "veo3.1", "veo3.1_fast"))
        self.assertEqual(MODELS["IMAGE_VIDEO"], ("gen4.5", "gen4_turbo", "veo3.1", "veo3.1_fast"))
        self.assertEqual(GEN45_TEXT_RATIOS, ("1280:720", "720:1280"))
        self.assertEqual(VEO_RATIOS, ("1280:720", "720:1280", "1080:1920", "1920:1080"))
        self.assertEqual(SECONDS["gen4.5"], tuple(range(2, 11)))
        self.assertEqual(SECONDS["gen4_turbo"], tuple(range(2, 11)))
        self.assertEqual(SECONDS["veo3.1"], (4, 6, 8))
        for form, check in (("TEXT_VIDEO", _text), ("IMAGE_VIDEO", _image)):
            for model in MODELS[form]:
                for ratio in RATIOS[(form, model)]:
                    self.assertEqual(check(_body(form, model, ratio=ratio)), form, (model, ratio))
                for seconds in SECONDS[model]:
                    self.assertEqual(check(_body(form, model, seconds=seconds)), form)
                for seed in (0, MAX_SEED):
                    self.assertEqual(check(_body(form, model, seed=seed)), form)
                if model in VEO:
                    for audio in (True, False):
                        self.assertEqual(check(_body(form, model, audio=audio)), form)
        for model in VEO:
            self.assertEqual(_image(_body("IMAGE_VIDEO", model, frames=_TWO)), "IMAGE_VIDEO")
            # The same image may open and close a video.
            self.assertEqual(_image(_body("IMAGE_VIDEO", model, frames=[(_FIRST, "first"),
                                                                         (_FIRST, "last")])),
                             "IMAGE_VIDEO")
        # The key order is model, promptText, promptImage, ratio, duration, audio, then seed.
        body = json.loads(_body("IMAGE_VIDEO", "veo3.1", frames=_TWO, seed=1))
        self.assertEqual(list(body), ["model", "promptText", "promptImage", "ratio", "duration",
                                      "audio", "seed"])
        self.assertEqual(list(body["promptImage"][1]), ["uri", "position"])


class RejectedVideoTests(unittest.TestCase):
    def test_ratios_outside_each_list_are_rejected(self) -> None:
        for form, check in (("TEXT_VIDEO", _text), ("IMAGE_VIDEO", _image)):
            for model in MODELS[form]:
                allowed = RATIOS[(form, model)]
                for ratio in ("1920:1080", "1080:1920", "1104:832", "960:960", "1024:1024",
                              "1280:720 ", "16:9", "", None, 1280):
                    if ratio in allowed:
                        continue
                    with self.assertRaises(AssertionError, msg=(form, model, ratio)):
                        check(_body(form, model, ratio=ratio))
        # gen4.5 from text takes only the two 720p ratios; from an image six.
        self.assertEqual(RATIOS[("IMAGE_VIDEO", "gen4.5")], GEN4_VIDEO_RATIOS)
        with self.assertRaises(AssertionError):
            _text(_body("TEXT_VIDEO", "gen4.5", ratio="960:960"))

    def test_durations_outside_each_range_are_rejected(self) -> None:
        for form, check in (("TEXT_VIDEO", _text), ("IMAGE_VIDEO", _image)):
            for model in MODELS[form]:
                for seconds in (0, 1, 2, 3, 5, 7, 9, 10, 11, 12, -2, True, 5.0, 8.0, "5", None,
                                [5]):
                    if type(seconds) is int and seconds in SECONDS[model]:
                        continue
                    with self.assertRaises(AssertionError, msg=(form, model, seconds)):
                        check(_body(form, model, seconds=seconds))

    def test_audio_is_veo_only_and_always_sent(self) -> None:
        for form, check in (("TEXT_VIDEO", _text), ("IMAGE_VIDEO", _image)):
            for model in MODELS[form]:
                if model in VEO:
                    # Runway's default is true, which raises the price, so it is never left out.
                    body = json.loads(_body(form, model))
                    del body["audio"]
                    for raw in (compact(body), _body(form, model, audio="true"),
                                _body(form, model, audio=1), _body(form, model, audio=None)):
                        with self.assertRaises(AssertionError, msg=(form, model, raw)):
                            check(raw)
                else:
                    for audio in (True, False):
                        with self.assertRaises(AssertionError, msg=(form, model, audio)):
                            check(_body(form, model, audio=audio))

    def test_frames_outside_each_model_are_rejected(self) -> None:
        self.assertEqual(FRAMES["gen4.5"], (("first",),))
        self.assertEqual(FRAMES["veo3.1"], (("first",), ("first", "last")))
        for model in MODELS["IMAGE_VIDEO"]:
            bad = [
                [], [(_LAST, "last")], [(_FIRST, "last"), (_LAST, "first")],
                [(_FIRST, "first"), (_LAST, "first")], [(_FIRST, "first")] * 3,
                [(_FIRST, "First")], [(_FIRST, "middle")], [(_FIRST, "")],
            ]
            if model not in VEO:
                bad.append(_TWO)
            for frames in bad:
                with self.assertRaises(AssertionError, msg=(model, frames)):
                    _image(_body("IMAGE_VIDEO", model, frames=frames))
            for value in (_FIRST, {"uri": _FIRST, "position": "first"}, [_FIRST],
                          [{"uri": _FIRST}], [{"position": "first", "uri": _FIRST}],
                          [{"uri": _FIRST, "position": "first", "tag": "x"}], None):
                body = json.loads(_body("IMAGE_VIDEO", model))
                body["promptImage"] = value
                with self.assertRaises(AssertionError, msg=(model, value)):
                    _image(compact(body))
        # Text-to-video takes no frame, and image-to-video always one.
        for model in MODELS["TEXT_VIDEO"]:
            with self.assertRaises(AssertionError, msg=model):
                _text(_body("TEXT_VIDEO", model, frames=_ONE))
        for model in MODELS["IMAGE_VIDEO"]:
            body = json.loads(_body("IMAGE_VIDEO", model))
            del body["promptImage"]
            with self.assertRaises(AssertionError, msg=model):
                _image(compact(body))

    def test_keys_outside_the_lines_are_rejected(self) -> None:
        for form, check in (("TEXT_VIDEO", _text), ("IMAGE_VIDEO", _image)):
            for model in MODELS[form]:
                good = json.loads(_body(form, model))
                extras = (("contentModeration", {"publicFigureThreshold": "low"}),
                          ("outputFormat", "prores"), ("proresProfile", "4444"),
                          ("negativePrompt", "blur"), ("referenceImages", []), ("tag", "x"),
                          ("promptImages", []), ("Duration", 5))
                for key, value in extras:
                    with self.assertRaises(AssertionError, msg=(form, model, key)):
                        check(compact({**good, key: value}))
                keys = list(good)
                for index in range(1, len(keys)):
                    swapped = keys[:]
                    swapped[index - 1], swapped[index] = swapped[index], swapped[index - 1]
                    with self.assertRaises(AssertionError, msg=(form, model, swapped)):
                        check(compact({key: good[key] for key in swapped}))
                for key in keys:
                    with self.assertRaises(AssertionError, msg=(form, model, key)):
                        check(compact({k: v for k, v in good.items() if k != key}))
                with self.assertRaises(AssertionError, msg=(form, model, "seed first")):
                    check(compact({"seed": 1, **good}))

    def test_each_layer_refuses_on_its_own(self) -> None:
        layers = (
            ('{"model":"gen4.5"', _text, "not JSON"),
            (_body("TEXT_VIDEO", "gen4_turbo"), _text, "takes only the models"),
            (_body("TEXT_VIDEO", "gen4.5", outputFormat="mp4"), _text,
             "exactly the keys of one documented line"),
            (_body("TEXT_VIDEO", "gen4.5", ratio="960:960"), _text, "ratio for TEXT_VIDEO"),
            (_body("TEXT_VIDEO", "veo3.1", seconds=5), _text, "duration is a whole number"),
            (_body("TEXT_VIDEO", "veo3.1", audio="false"), _text, "audio is true or false"),
            (_body("IMAGE_VIDEO", "gen4_turbo", frames=_TWO), _image, "takes the frames"),
            (_body("IMAGE_VIDEO", "veo3.1", frames=[(_FIRST, "first")] * 2), _image,
             "takes the frames"),
            (_body("IMAGE_VIDEO", "gen4.5", seed=-1), _image, "a seed is a whole number"),
            ("IMAGE_BODY", _image, "does not belong"),
            (BODY_LINES["TEXT_VIDEO"][0], _image, "does not belong"),
        )
        for raw, check, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=raw):
                check(raw)


if __name__ == "__main__":
    unittest.main()
