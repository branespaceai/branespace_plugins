"""Every documented command is one the scripts accept, in the documented order: the requests of
commands.md and the tails of SKILL.md parse with the scripts' own parsers, the terms come first
and the prompt last, the Agent documents never offer a terminal-only word, the terminal lines
are exact, and SKILL.md's Forbidden list names what the checklist denies."""

from __future__ import annotations

import json
import unittest

from higgsfield_harness import support as S
from higgsfield_harness.support import load, normalized, read_text

SCRIPTS = {"hf_rest.py": "rest", "hf_review.py": "review", "hf_write.py": "write"}
SCRIPTS["hf_terminal.py"] = "terminal"
SEALED = '/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD"'
SEALED += (
    " PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B"
)
SEALED += " /path/to/skill.higgsfield/skills/higgsfield/"
TERMS = ("max-usd", "spend", "send-prompt-to", "expect", "confirm")
SAMPLES = {"STAMP": "g-" + "0" * 32, "CODE": "ABCDEFGHJK", "AMOUNT": "0.04", "TEXT": "A red fox"}
SAMPLES.update(RECEIPT="0123456789abcdef", N="1", FORMAT="jpg", AUDIO="off", MARK="off")


def program(script):
    module = load(SCRIPTS[script])
    return (
        (module, module.REST_PROGRAM) if script == "hf_rest.py" else (module.REST, module.PROGRAM)
    )


def filled(tail, profile=None):
    """A documented tail with its placeholders replaced by values the parsers accept."""
    profiles = load("rest").PROFILES.PROFILES
    named = [a.split("=", 1)[1] for a in tail if a.startswith("--profile=")]
    profile = profile or (named[0] if named and named[0] in profiles else None)
    spec = profiles.get(profile)
    result = []
    for argument in tail:
        name, separator, value = argument.partition("=")
        option = name[2:]
        if not separator:
            result.append(argument)
            continue
        if value == "PROFILE":
            value = profile
        elif value == "RATIO":
            value = spec["choices"]["aspect"][0]
        elif value == "RES":
            value = spec["choices"]["resolution"][0]
        elif value == "SECONDS":
            value = "5" if option == "duration" else "30"
        elif value == "PARTIES":
            value = spec["parties"]
        elif option == "spend":
            value = value.replace("AMOUNT", SAMPLES["AMOUNT"])
        else:
            value = SAMPLES.get(value, value)
        result.append(name + "=" + value)
    return result


def documented_requests():
    return S.requests_in(S.COMMANDS_MD)


def skill_tails():
    """(script, tail) of SKILL.md's allowed commands, the script taken from the paragraph."""
    text = read_text(S.SKILL_MD)
    part = S.section(text, "## Allowed commands")
    found, script = [], None
    for line in part.splitlines():
        for name in ("hf_review.py", "hf_write.py", "hf_rest.py"):
            if "SCRIPT ending in `" + name + "`" in line:
                script = name
        if line.startswith('  "') and line.rstrip(",").endswith("]"):
            tail = json.loads(line.split(": ", 1)[1].rstrip(","))
            found.append((script, tail))
    return found


class DocumentedRequestTests(unittest.TestCase):
    def test_every_commands_md_request_has_the_fixed_prefix_and_parses(self):
        requests = documented_requests()
        self.assertEqual(len(requests), 20)
        for request in requests:
            self.assertEqual((request["executable"], request["cwd"]), (S.EXECUTABLE, S.WORK_DIR))
            arguments = request["arguments"]
            self.assertEqual(tuple(arguments[:4]), S.PREFIX)
            self.assertTrue(arguments[4].startswith("WORKSPACE/"), arguments)
            script = arguments[4][len("WORKSPACE/") :]
            self.assertIn(script, ("hf_rest.py", "hf_review.py", "hf_write.py"))
            rest, chosen = program(script)
            command, options, values = rest.parse(filled(arguments[5:]), chosen)
            self.assertEqual(command, arguments[5])

    def test_every_skill_md_tail_parses(self):
        tails = skill_tails()
        self.assertEqual(len(tails), 17)
        for script, tail in tails:
            rest, chosen = program(script)
            profiles = ("ideogram", "grok") if "--profile=PROFILE" in tail else (None,)
            for profile in profiles:
                self.assertEqual(rest.parse(filled(tail, profile), chosen)[0], tail[0], tail)

    def test_every_estimate_and_generate_form_is_documented_once_per_profile(self):
        found = {"estimate": set(), "generate": set()}
        for request in documented_requests():
            tail = request["arguments"][5:]
            if tail[0] in found:
                found[tail[0]].add([a for a in tail if a.startswith("--profile=")][0][10:])
        names = set(load("rest").PROFILES.PROFILES)
        self.assertEqual((found["estimate"], found["generate"]), (names, names))

    def test_the_prompt_is_last_and_the_terms_first(self):
        tails = [r["arguments"][5:] for r in documented_requests()] + [t for _, t in skill_tails()]
        for tail in tails:
            names = [argument.split("=", 1)[0][2:] for argument in tail[1:]]
            if tail[0] == "generate":
                self.assertEqual(tuple(names[:5]), TERMS, tail)
                self.assertEqual(names[-1], "prompt", tail)
            elif tail[0] == "estimate":
                self.assertEqual(names[-1], "prompt", tail)
                self.assertIn(names[0], ("max-usd", "repeat-of", "profile"), tail)
            elif tail[0] == "attach":
                self.assertEqual(names[0], "send-image-to", tail)

    def test_the_optional_options_have_their_fixed_places(self):
        for request in documented_requests():
            names = [a.split("=", 1)[0][2:] for a in request["arguments"][6:]]
            if "repeat-of" in names:
                self.assertEqual(names[names.index("repeat-of") + 1], "profile", names)
            if request["arguments"][5] == "estimate" and "max-usd" in names:
                self.assertEqual(names.index("max-usd"), 0)
        self.assertIn("right after `--confirm=`", read_text(S.SKILL_MD))

    def test_every_documented_option_exists_in_a_form(self):
        known = set()
        for name in SCRIPTS.values():
            module = load(name)
            for forms in module.FORMS.values():
                for form in forms:
                    known |= set(form)
        tails = [r["arguments"][5:] for r in documented_requests()] + [t for _, t in skill_tails()]
        for tail in tails:
            for argument in tail[1:]:
                self.assertIn(argument.split("=", 1)[0][2:], known, argument)

    def test_the_fixed_texts_are_written_exactly(self):
        for request in documented_requests():
            for argument in request["arguments"]:
                if argument.startswith("--spend="):
                    self.assertEqual(argument, "--spend=up to AMOUNT USD of my Higgsfield balance")
                if argument.startswith("--send-image-to="):
                    self.assertEqual(argument[16:], load("rest").SEND_IMAGE)
        parties = {spec["parties"] for spec in load("rest").PROFILES.PROFILES.values()}
        for request in documented_requests():
            for argument in request["arguments"]:
                if argument.startswith("--send-prompt-to="):
                    self.assertIn(argument[17:], parties)

    def test_the_command_shape_prefix_in_skill_md(self):
        blocks = [
            json.loads(b)
            for b in S.fenced_blocks(read_text(S.SKILL_MD), "json")
            if b.startswith("[")
        ]
        self.assertIn(list(S.PREFIX) + ["SCRIPT"], blocks)


class TerminalWordTests(unittest.TestCase):
    def test_agent_documents_never_offer_a_terminal_word(self):
        allowed = S.section(read_text(S.SKILL_MD), "## Allowed commands")
        self.assertNotIn("hf_terminal.py", allowed)
        for request in documented_requests():
            self.assertNotIn("hf_terminal.py", " ".join(request["arguments"]))
            self.assertNotIn(request["arguments"][5], load("terminal").FORMS)
        forbidden = S.section(read_text(S.SKILL_MD), "## Forbidden")
        for word in ("`hf_terminal.py`", "`signin`", "`signout`", "`caps`", "`resolve`"):
            self.assertIn(word, forbidden)

    def test_the_terminal_lines_of_setup_md_are_exact(self):
        lines = [
            line
            for block in S.fenced_blocks(read_text(S.SETUP_MD), "sh")
            for line in block.splitlines()
        ]
        sealed = [line for line in lines if line.startswith("/usr/bin/env")]
        others = [line for line in lines if not line.startswith("/usr/bin/env")]
        self.assertEqual([line.split()[0] for line in others], ["open", "xdg-open"])
        seen = set()
        for line in sealed:
            self.assertTrue(line.startswith(SEALED), line)
            script, *tail = line[len(SEALED) :].split(" ")
            rest, chosen = program(script)
            self.assertEqual(rest.parse(filled(tail), chosen)[0], tail[0], line)
            seen.add((script, tail[0]))
        expected = {("hf_terminal.py", word) for word in ("signin", "signout", "caps", "resolve")}
        self.assertLessEqual(expected | {("hf_rest.py", "check"), ("hf_rest.py", "receipts")}, seen)

    def test_the_windows_line_and_the_readme_line(self):
        setup = read_text(S.SETUP_MD)
        windows = "py -3 -I -S -B C:\\path\\to\\skill.higgsfield\\skills\\higgsfield\\hf_terminal.py signin"
        self.assertIn(windows, S.fenced_blocks(setup, "text")[0])
        readme = [b for b in S.fenced_blocks(read_text(S.README_MD), "sh") if "signin" in b]
        self.assertEqual(readme[0].strip(), SEALED + "hf_terminal.py signin")

    def test_the_commands_md_terminal_section_names_every_word(self):
        part = S.section(read_text(S.COMMANDS_MD), "## Words that run only in the user's terminal")
        for word in load("terminal").FORMS:
            self.assertIn("`" + word + "`", part)
        self.assertIn("never wrap a command in `script`, `expect`", normalized(part))


class ForbiddenTests(unittest.TestCase):
    def test_the_forbidden_list_covers_the_checklist_denials(self):
        forbidden = S.section(read_text(S.SKILL_MD), "## Forbidden")
        for word in ("`-C`", "`-P`", "`-S`", "`-i`", "`-u`", "`-O`", "`-c`", "`-m`"):
            self.assertIn(word, forbidden)
        for word in ("`security`", "`secret-tool`", "`cmdkey`", "`curl`", "`script`", "`expect`"):
            self.assertIn(word, forbidden)
        self.assertIn("reading this skill's scripts", forbidden)

    def test_the_command_shape_says_no_env_option(self):
        shape = normalized(S.section(read_text(S.SKILL_MD), "## Command shape"))
        self.assertIn("never put an option of `env` before `/usr/bin/python3`", shape)
        self.assertIn("`-O`", shape)

    def test_skill_md_writes_amounts_only_with_usd(self):
        text = normalized(read_text(S.SKILL_MD))
        self.assertIn(S.MONEY, text)
        self.assertNotIn("$", text.replace(S.MONEY, ""))
        self.assertIn("never with a dollar sign", text)


if __name__ == "__main__":
    unittest.main()
