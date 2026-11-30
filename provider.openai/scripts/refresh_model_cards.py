"""Regenerate the provider's model evidence from OpenAI's published model index.

Run from any directory. --from-directory replays a captured index and its cards offline.
A complete successful read replaces the artifact atomically. No API credential is used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ORIGIN = "https://developers.openai.com/api/docs/models/"
OUTPUT = Path(__file__).resolve().parents[1] / "openai_provider" / "model_cards.json"
SLUG = r"[a-z0-9][a-z0-9._-]{0,126}"
LIMIT = 192 * 1024


def section(card: str, title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}[ \t]*\n(.*?)(?=^## |\Z)", card, re.M | re.S)
    return match[1] if match else ""


EFFORT = r"none|minimal|low|medium|high|xhigh|max"


def guide_efforts(guide: str, title: str) -> set[str]:
    """Read only affirmative, named-model rows of OpenAI's deployment guide."""
    found = set()
    paragraph = " ".join(section(guide, "Set up `reasoning.effort`").split())
    for sentence in re.split(r"(?<=\.)\s+(?=[A-Z])", paragraph):
        match = re.fullmatch(
            rf"(.+?) (?:also )?support ((?:`(?:{EFFORT})`(?:,? (?:and )?)?)+)\.",
            sentence.strip(),
        )
        if match and title in re.split(r", (?:and )?| and ", match[1]):
            found.update(re.findall(rf"`({EFFORT})`", match[2]))
    return found


def card_facts(slug: str, content: bytes, guide: str = "") -> dict | None:
    card = content.decode("utf-8")
    model = re.findall(rf"^Model ID: `({SLUG})`[ \t]*$", card, re.M)
    if model != [slug]:
        return None
    endpoints = section(card, "Endpoints").splitlines()
    responses = [line for line in endpoints if "`v1/responses`" in line]
    if len(responses) != 1:
        return None
    status = responses[0].split("|")[-2].strip()
    if status not in {"Supported", "Not supported"}:
        return None
    if re.search(r"^Status: (?:Deprecated|Shut down|Removed)", card, re.M | re.I):
        return None
    intro = card.split("\n## ", 1)[0]
    title = card.splitlines()[0].removeprefix("# ").strip()
    details = section(card, "Model details")
    features = set(re.findall(r"^- ([a-z_]+)$", section(card, "Supported features"), re.M))
    tools = set(re.findall(r"^- ([a-z_]+)$", section(card, "Supported tools"), re.M))

    def modalities(direction: str) -> list[str]:
        found = re.search(rf"^- {direction} modalities: ([a-z, ]+)$", details, re.M)
        return sorted(value.strip() for value in found[1].split(",")) if found else []

    aliases = re.findall(
        rf"^The `({SLUG})` alias routes requests to {re.escape(title)}\.$", intro, re.M
    )
    default = re.findall(rf"^- Default snapshot: `({SLUG})`$", details, re.M)
    snapshots = set(
        re.findall(
            rf"^- `({SLUG})`$", section(card, "Snapshots") + section(card, "Model IDs"), re.M
        )
    )
    # Only a named current default can resolve a moving alias. Historical snapshots
    # and lookalike names must never become valid response identities for that alias.
    target = default[0] if len(default) == 1 and default[0] in snapshots else None
    identity = {
        "source_sha256": hashlib.sha256(content).hexdigest(),
        "aliases": sorted(set(aliases)),
        "default_snapshot": target,
        "responses": status == "Supported",
    }
    if not identity["responses"]:
        return identity
    efforts = guide_efforts(guide, title)
    # Parse the affirmative list only. A mention elsewhere in the card, such
    # as a migration note or a comparison to another model, is not evidence.
    flat = " ".join(intro.split())
    offered = re.search(r"\breasoning[._]effort`? supports:? (.+?)(?:\.|$)", flat, re.I)
    if offered:
        efforts.update(re.findall(r"\b(" + EFFORT + r")\b", offered[1]))
    for rejected in re.finditer(
        r"(?:rejects requests that set reasoning effort to|does not support) (`[^.]*?`)(?:\.|$)",
        flat,
        re.I,
    ):
        efforts.difference_update(re.findall(r"`(" + EFFORT + r")`", rejected[1]))
    return {
        **identity,
        "inputs": modalities("Input"),
        "outputs": modalities("Output"),
        "features": sorted(features.intersection({"function_calling", "structured_outputs"})),
        "reasoning_efforts": sorted(efforts),
        "tools": sorted(tools.intersection({"image_generation", "web_search"})),
    }


def generate(read, guide: str = ""):
    index = read("all").decode("utf-8")
    names = sorted(set(re.findall(rf"^- \[[^\]]+\]\(/api/docs/models/({SLUG})\.md\)", index, re.M)))
    if not 1 <= len(names) <= 512:
        raise ValueError("Model index was missing or exceeded its bound")

    def load(name):
        return name, card_facts(name, read(name), guide)

    with ThreadPoolExecutor(max_workers=5) as pool:
        cards = {name: facts for name, facts in pool.map(load, names) if facts is not None}
    if not any(card["responses"] for card in cards.values()):
        raise ValueError("No usable Responses model evidence in this index")
    return cards


def published(slug: str) -> bytes:
    url = ORIGIN + slug + ".md"
    with urlopen(url, timeout=20) as response:
        if response.geturl() != url:
            raise ValueError("Unexpected model card destination")
        value = response.read(LIMIT + 1)
    if len(value) > LIMIT:
        raise ValueError("Model card exceeds the size limit")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-directory", type=Path)
    args = parser.parse_args()
    read = (
        published
        if args.from_directory is None
        else lambda slug: (args.from_directory / (slug + ".md")).read_bytes()
    )
    guide_url = "https://developers.openai.com/api/docs/guides/deployment-checklist.md"
    if args.from_directory is None:
        with urlopen(guide_url, timeout=20) as source:
            if source.geturl() != guide_url:
                raise ValueError("Unexpected deployment guide destination")
            guide = source.read(LIMIT + 1)
    else:
        guide = (args.from_directory / "deployment-checklist.md").read_bytes()
    if len(guide) > LIMIT:
        raise ValueError("Deployment guide exceeds the size limit")
    cards = generate(read, guide.decode("utf-8"))
    with TemporaryDirectory(dir=OUTPUT.parent) as temporary:
        staged = Path(temporary) / OUTPUT.name
        staged.write_text(json.dumps(cards, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        staged.replace(OUTPUT)


if __name__ == "__main__":
    main()
