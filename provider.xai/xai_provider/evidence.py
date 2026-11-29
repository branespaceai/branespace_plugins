"""Bundled per-model facts from xAI's documentation pages, read as inert package data."""

from functools import cache
from importlib.resources import files
from types import MappingProxyType

from xai_provider.api import XaiProviderError, parse_json, valid_model_id

_LANGUAGE_FIELDS = frozenset(("aliases", "inputs", "function_calling", "reasoning", "source"))
_IMAGE_FIELDS = frozenset(("aliases", "source"))


def _names(cards, fields):
    if type(cards) is not dict or not cards:
        raise XaiProviderError()
    names = {}
    for model, card in cards.items():
        if (
            not valid_model_id(model)
            or type(card) is not dict
            or set(card) != fields
            or type(card["aliases"]) is not list
            or not all(valid_model_id(alias) for alias in card["aliases"])
            or type(card["source"]) is not str
            or not card["source"].startswith("https://docs.x.ai/")
        ):
            raise XaiProviderError()
        for name in (model, *card["aliases"]):
            if name in names:
                raise XaiProviderError()
            names[name] = model
    return names


@cache
def model_cards():
    raw = parse_json(files(__package__).joinpath("model_cards.json").read_bytes())
    if type(raw) is not dict or raw.get("schema_version") != 1:
        raise XaiProviderError()
    language, image = raw.get("language_models"), raw.get("image_generation_models")
    language_names = _names(language, _LANGUAGE_FIELDS)
    image_names = _names(image, _IMAGE_FIELDS)
    if set(language_names) & set(image_names):
        raise XaiProviderError()
    for card in language.values():
        if (
            type(card["inputs"]) is not list
            or "text" not in card["inputs"]
            or not set(card["inputs"]) <= {"text", "image"}
            or type(card["function_calling"]) is not bool
            or type(card["reasoning"]) is not bool
        ):
            raise XaiProviderError()
    return MappingProxyType(
        {
            "language": MappingProxyType(language),
            "image": MappingProxyType(image),
            "language_names": MappingProxyType(language_names),
            "image_names": MappingProxyType(image_names),
        }
    )


def language_card(model):
    """The documented card for an exact canonical id; aliases are not tool targets."""
    return model_cards()["language"].get(model)


def documented_language_model(name):
    return name in model_cards()["language_names"]


def documented_image_model(name):
    return name in model_cards()["image_names"]


def tool_model_ids(*, contextual):
    return tuple(
        sorted(
            model
            for model, card in model_cards()["language"].items()
            if card["function_calling"] and (not contextual or "image" in card["inputs"])
        )
    )


def image_model_ids():
    return tuple(sorted(model_cards()["image"]))
