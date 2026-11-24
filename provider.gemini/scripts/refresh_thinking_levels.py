"""Refresh exact GenerateContent thinking levels from Google's published Markdown table."""

import hashlib
import json
import re
from argparse import ArgumentParser
from pathlib import Path

SOURCE = "https://ai.google.dev/gemini-api/docs/generate-content/thinking"
OUTPUT = Path(__file__).resolve().parents[1] / "gemini_provider" / "thinking_levels.json"


def parse_table(source):
    tables = re.findall(r"{% table %}(.*?){% /table %}", source, re.S)
    models = {}
    for table in tables:
        rows = [
            re.findall(r"^\s*\*\s+(.+?)\s*$", row, re.M)
            for row in re.split(r"^\s*---\s*$", table, flags=re.M)
        ]
        if rows[0] != ["Model", "Default thinking", "Levels supported"]:
            continue
        for model, _, cell in rows[1:]:
            levels = [level.strip() for level in cell.split(",")]
            if (
                not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,254}", model)
                or model in models
                or not all(re.fullmatch(r"[a-z][a-z0-9_]{0,31}", level) for level in levels)
            ):
                raise ValueError("Unrecognized model capability table")
            models[model] = levels
    if not models:
        raise ValueError("Missing GenerateContent thinking levels")
    return models


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("markdown", type=Path, help="Markdown downloaded from " + SOURCE)
    args = parser.parse_args()
    content = args.markdown.read_bytes()
    evidence = {
        "source": SOURCE,
        "sha256": hashlib.sha256(content).hexdigest(),
        "models": parse_table(content.decode("utf-8")),
    }
    OUTPUT.write_text(json.dumps(evidence, sort_keys=True, indent=2) + "\n", encoding="utf-8")
