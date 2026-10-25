"""The six fixed profiles, the placeholder prompt and the body builder of the Branespace
higgsfield skill, 0.1.0.

hf_rest.py loads this module by its explicit path after its self-check; the other entry scripts
reach it through hf_rest.py. It is pure data and one builder: it opens no file or socket, reads
no clock and imports nothing of the skill. The first value of each choices tuple is the value the
Agent suggests when the user did not choose. A change of any profile, field, value or of the
placeholder is a new plugin version. Standard library only, Python 3.9 or later.
"""

import json

VERSION, MAX_BODY, PRICE_DATE = "0.1.0", 32768, "2026-10-15"
IMAGE_ASPECTS = ("1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3")
VIDEO_ASPECTS = ("16:9", "9:16", "1:1")
SWITCH = {"off": False, "on": True}
PROFILES = {
    "recraft": {
        "kind": "image", "title": "Recraft V4.1", "vendor": "Recraft",
        "route": "recraft/v4.1/text-to-image", "parties": "Higgsfield and Recraft",
        "options": ("aspect", "format"),
        "choices": {"aspect": IMAGE_ASPECTS, "format": ("jpg", "webp", "png")},
        "fields": {"aspect": "aspect_ratio", "format": "output_format"},
        "fixed": {"resolution": "1k"},
    },
    "ideogram": {
        "kind": "image", "title": "Ideogram 4.0", "vendor": "Ideogram",
        "route": "ideogram/v4.0", "parties": "Higgsfield and Ideogram",
        "options": ("aspect",),
        "choices": {"aspect": IMAGE_ASPECTS},
        "fields": {"aspect": "aspect_ratio"},
        "fixed": {"rendering_speed": "DEFAULT"},
    },
    "grok": {
        "kind": "image", "title": "Grok Imagine 2.0", "vendor": "xAI",
        "route": "xai/grok-imagine-image-2.0", "parties": "Higgsfield and xAI",
        "options": ("aspect",),
        "choices": {"aspect": IMAGE_ASPECTS},
        "fields": {"aspect": "aspect_ratio"},
        "fixed": {"quality": "medium", "resolution": "1k"},
    },
    "seedance": {
        "kind": "video", "title": "Seedance 2.0", "vendor": "ByteDance",
        "route": "bytedance/seedance-2.0/text-to-video", "parties": "Higgsfield and ByteDance",
        "options": ("aspect", "duration", "resolution", "audio"),
        "choices": {"aspect": VIDEO_ASPECTS, "duration": ("5", "10"),
                    "resolution": ("720p", "480p"), "audio": ("off", "on")},
        "fields": {"aspect": "aspect_ratio", "duration": "duration",
                   "resolution": "resolution", "audio": "generate_audio"},
        "fixed": {},
    },
    "kling": {
        "kind": "video", "title": "Kling 3.0 Turbo", "vendor": "Kling",
        "route": "kling-video/v3.0-turbo/text-to-video", "parties": "Higgsfield and Kling",
        "options": ("aspect", "duration", "resolution"),
        "choices": {"aspect": VIDEO_ASPECTS, "duration": ("5", "10"), "resolution": ("720p", "1080p")},
        "fields": {"aspect": "aspect_ratio", "duration": "duration", "resolution": "resolution"},
        "fixed": {},
    },
    "minimax": {
        "kind": "video", "title": "MiniMax H3", "vendor": "MiniMax",
        "route": "minimax/h3/text-to-video", "parties": "Higgsfield and MiniMax",
        "options": ("aspect", "duration", "watermark"),
        "choices": {"aspect": VIDEO_ASPECTS, "duration": ("5", "10"), "watermark": ("off", "on")},
        "fields": {"aspect": "aspect_ratio", "duration": "duration", "watermark": "aigc_watermark"},
        "fixed": {"resolution": "2K"},
    },
}  # fmt: skip
PLACEHOLDER_ID = "neutral-v1"
PLACEHOLDER_PROMPT = "A plain white ceramic cup on a wooden table in soft daylight."
# Published prices on Higgsfield's own pages on PRICE_DATE; the estimate is what counts.
PUBLISHED = {
    "recraft": "0.035 USD per image at 1k",
    "ideogram": "0.03 USD per image",
    "grok": "from 0.04 USD per image",
    "seedance": "from 0.0985 USD per second at 480p; the 720p rate is not published",
    "kling": "0.056 USD per second at 720p, 0.07 USD per second at 1080p",
    "minimax": "0.065 USD per second",
}
# How settings_text names each option and fixed field.
LABELS = {"aspect": "aspect {}", "format": "format {}", "duration": "{} seconds"}
LABELS.update(resolution="{}", audio="audio {}", watermark="watermark {}")
FIXED_LABELS = {"resolution": "resolution {}", "rendering_speed": "rendering speed {}"}
FIXED_LABELS["quality"] = "quality {}"


def published_price(profile):
    return PUBLISHED[profile] + " (Higgsfield pricing, " + PRICE_DATE + ")"


def keys(profile):
    """The exact key set of a profile's body."""
    spec = PROFILES[profile]
    return sorted(
        [spec["fields"][name] for name in spec["options"]] + list(spec["fixed"]) + ["prompt"]
    )


def body(profile, values, prompt):
    """The canonical JSON text of one request body: each option's field with its converted
    value, then the fixed fields, then the prompt. ValueError when anything departs from it."""
    spec = PROFILES[profile]
    found = {}
    for name in spec["options"]:
        value = values[name]
        if value not in spec["choices"][name]:
            raise ValueError("choice")
        if name == "duration":
            value = int(value)
        elif name in ("audio", "watermark"):
            value = SWITCH[value]
        found[spec["fields"][name]] = value
    found.update(spec["fixed"])
    found["prompt"] = prompt
    if sorted(found) != keys(profile) or not isinstance(prompt, str):
        raise ValueError("keys")
    text = json.dumps(
        found, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    if len(text) > MAX_BODY:
        raise ValueError("body too large")
    return text


def pair(profile, values):
    """CANONICAL_BODY with the real prompt and PRICED_BODY with the placeholder, from the same
    values, checked to differ only in the prompt (4.4)."""
    real = body(profile, values, values["prompt"])
    priced = body(profile, values, PLACEHOLDER_PROMPT)
    left, right = json.loads(real), json.loads(priced)
    good = left.pop("prompt") == values["prompt"] and right.pop("prompt") == PLACEHOLDER_PROMPT
    if not good or left != right:
        raise ValueError("bodies")
    return real, priced


def settings_text(profile, values):
    """The settings as the agreement names them, such as aspect 1:1, format jpg, resolution 1k."""
    spec = PROFILES[profile]
    parts = [LABELS[name].format(values[name]) for name in spec["options"]]
    parts += [FIXED_LABELS[name].format(value) for name, value in spec["fixed"].items()]
    return ", ".join(parts)


if __name__ == "__main__":
    raise SystemExit(2)
