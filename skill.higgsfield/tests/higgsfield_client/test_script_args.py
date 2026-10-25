"""The command surface of design 4.2 and 4.3: every FORMS form of the four entry scripts and its
exact contents; every documented tail of the SKILL.md draft (12.1) and of commands.md (12.2)
parses; the terms come first and --prompt= last, --repeat-of= right before --profile=; the
revision 1 orders are refused; each value rule with its rule name; the per-profile shape rule
(profile_options) of estimate and generate; repeated options, --name value splits,
abbreviations, positionals, unknown words and an empty argv; and in-process runs where the
result line matters (max_above_ceiling is exit 2 and not bad_arguments).
"""

import decimal
import json
import unittest

from higgsfield_harness import fakes_net as net, support as S

RECEIPT, OTHER_RECEIPT = "0123456789abcdef", "fedcba9876543210"
STAMP, CODE, AMOUNT = "g-" + "0123456789abcdef" * 2, "ABCDEFGH23", "0.50"
TERMS = ("max-usd", "spend", "send-prompt-to", "expect", "confirm")
SEND_IMAGE = "my model provider on later turns"
IMAGE_ASPECTS = ("1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3")
VIDEO_ASPECTS = ("16:9", "9:16", "1:1")
FIVE_TEN = ("5", "10")
# Design 4.4: each profile's options in their order, with their closed value sets.
DESIGN = {"recraft": {"aspect": IMAGE_ASPECTS, "format": ("jpg", "webp", "png")}}
DESIGN.update(ideogram={"aspect": IMAGE_ASPECTS}, grok={"aspect": IMAGE_ASPECTS})
DESIGN["seedance"] = {"aspect": VIDEO_ASPECTS, "duration": FIVE_TEN}
DESIGN["seedance"].update(resolution=("720p", "480p"), audio=("off", "on"))
DESIGN["kling"] = {"aspect": VIDEO_ASPECTS, "duration": FIVE_TEN, "resolution": ("720p", "1080p")}
DESIGN["minimax"] = {"aspect": VIDEO_ASPECTS, "duration": FIVE_TEN, "watermark": ("off", "on")}
# The SKILL.md draft's allowed commands (design 12.1), as written there.
SKILL_TAILS = json.loads(
    """{
"estimate a recraft image": ["estimate", "--profile=recraft", "--aspect=RATIO",
  "--format=FORMAT", "--prompt=TEXT"],
"estimate an ideogram or grok image": ["estimate", "--profile=PROFILE", "--aspect=RATIO",
  "--prompt=TEXT"],
"estimate a seedance video": ["estimate", "--profile=seedance", "--aspect=RATIO",
  "--duration=SECONDS", "--resolution=RES", "--audio=AUDIO", "--prompt=TEXT"],
"estimate a kling video": ["estimate", "--profile=kling", "--aspect=RATIO", "--duration=SECONDS",
  "--resolution=RES", "--prompt=TEXT"],
"estimate a minimax video": ["estimate", "--profile=minimax", "--aspect=RATIO",
  "--duration=SECONDS", "--watermark=MARK", "--prompt=TEXT"],
"generate an agreed recraft image": ["generate", "--max-usd=AMOUNT",
  "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and Recraft",
  "--expect=STAMP", "--confirm=CODE", "--profile=recraft", "--aspect=RATIO", "--format=FORMAT",
  "--prompt=TEXT"],
"generate an agreed ideogram or grok image": ["generate", "--max-usd=AMOUNT",
  "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=PARTIES",
  "--expect=STAMP", "--confirm=CODE", "--profile=PROFILE", "--aspect=RATIO", "--prompt=TEXT"],
"generate an agreed seedance video": ["generate", "--max-usd=AMOUNT",
  "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and ByteDance",
  "--expect=STAMP", "--confirm=CODE", "--profile=seedance", "--aspect=RATIO",
  "--duration=SECONDS", "--resolution=RES", "--audio=AUDIO", "--prompt=TEXT"],
"generate an agreed kling video": ["generate", "--max-usd=AMOUNT",
  "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and Kling",
  "--expect=STAMP", "--confirm=CODE", "--profile=kling", "--aspect=RATIO", "--duration=SECONDS",
  "--resolution=RES", "--prompt=TEXT"],
"generate an agreed minimax video": ["generate", "--max-usd=AMOUNT",
  "--spend=up to AMOUNT USD of my Higgsfield balance", "--send-prompt-to=Higgsfield and MiniMax",
  "--expect=STAMP", "--confirm=CODE", "--profile=minimax", "--aspect=RATIO",
  "--duration=SECONDS", "--watermark=MARK", "--prompt=TEXT"],
"cancel a queued generation": ["cancel", "--receipt=RECEIPT"],
"check setup": ["check"],
"list receipts": ["receipts"],
"read status once": ["status", "--receipt=RECEIPT"],
"read status and wait": ["status", "--receipt=RECEIPT", "--wait=SECONDS"],
"save the outputs": ["save", "--receipt=RECEIPT"],
"attach a saved image": ["attach", "--send-image-to=my model provider on later turns",
  "--receipt=RECEIPT", "--image=N"]
}"""
)
# commands.md's estimate requests and its generate example (design 12.2), one per line.
REQUESTS = """
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py",
 "estimate", "--profile=recraft", "--aspect=RATIO", "--format=FORMAT", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py",
 "estimate", "--profile=ideogram", "--aspect=RATIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py",
 "estimate", "--profile=grok", "--aspect=RATIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py",
 "estimate", "--profile=seedance", "--aspect=RATIO", "--duration=SECONDS", "--resolution=RES",
 "--audio=AUDIO", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py",
 "estimate", "--profile=kling", "--aspect=RATIO", "--duration=SECONDS", "--resolution=RES",
 "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py",
 "estimate", "--profile=minimax", "--aspect=RATIO", "--duration=SECONDS", "--watermark=MARK",
 "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_review.py",
 "estimate", "--max-usd=AMOUNT", "--repeat-of=RECEIPT", "--profile=kling", "--aspect=RATIO",
 "--duration=SECONDS", "--resolution=RES", "--prompt=TEXT"], "cwd": "WORK_DIR"}
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/hf_write.py",
 "generate", "--max-usd=AMOUNT", "--spend=up to AMOUNT USD of my Higgsfield balance",
 "--send-prompt-to=Higgsfield and ByteDance", "--expect=STAMP", "--confirm=CODE", "--profile=seedance",
 "--aspect=RATIO", "--duration=SECONDS", "--resolution=RES", "--audio=AUDIO", "--prompt=TEXT"],
 "cwd": "WORK_DIR"}
"""
# The terminal words (4.1, 5.6, 7.8, 7.9), run only by the user.
TERMINAL_TAILS = (["signin"], ["signout"], ["caps"], ["caps", "--images=I", "--videos=V"])
TERMINAL_TAILS += (["resolve", "--receipt=RECEIPT"],)
SCRIPT_OF = {"estimate": "review", "generate": "write", "cancel": "write"}
SCRIPT_OF.update({word: "terminal" for word in ("signin", "signout", "caps", "resolve")})
CYRILLIC_A = chr(0x430)
ASTRAL = chr(0x1F98A)  # four UTF-8 bytes, no look-alike alphabet


def entry(name):
    """The hf_rest instance of one entry script and the program its parser runs with."""
    module = S.load(name)
    rest = module if name == "rest" else module.REST
    return rest, (rest.REST_PROGRAM if name == "rest" else module.PROGRAM)


def parse(name, argv):
    rest, program = entry(name)
    return rest.parse(list(argv), program)


def requests():
    """The commands.md request objects of REQUESTS, one JSON object per blank-free block."""
    found, lines = [], [line for line in REQUESTS.split("\n") if line]
    block = []
    for line in lines:
        block.append(line)
        if line.endswith("}"):
            found.append(json.loads("".join(block)))
            block = []
    return found


def filled(tail, profile=None):
    """A documented tail with every placeholder replaced by a valid value."""
    tail = [
        argument.replace("=PROFILE", "=" + profile) if profile else argument for argument in tail
    ]
    named = [argument.split("=", 1)[1] for argument in tail if argument.startswith("--profile=")]
    profile = named[0] if named else None
    values = {"TEXT": S.PROMPT, "STAMP": STAMP, "CODE": CODE, "RECEIPT": RECEIPT, "N": "1"}
    values.update(AMOUNT=AMOUNT, I="5", V="1", FORMAT="jpg", AUDIO="off", MARK="off")
    out = [tail[0]]
    for argument in tail[1:]:
        name, value = argument[2:].split("=", 1)
        if name == "spend":
            value = value.replace("AMOUNT", AMOUNT)
        elif value == "PARTIES":
            value = S.PARTIES[profile]
        elif value == "SECONDS":
            value = "30" if name == "wait" else DESIGN[profile]["duration"][0]
        elif value in ("RATIO", "RES"):
            value = DESIGN[profile][name][0]
        else:
            value = values.get(value, value)
        out.append("--" + name + "=" + value)
    return out


def estimate_argv(profile="recraft", prompt=S.PROMPT, max_usd=None, repeat=None, **values):
    head = ["estimate"] + (["--max-usd=" + max_usd] if max_usd else [])
    head += ["--repeat-of=" + repeat] if repeat else []
    options = ["--" + name + "=" + values.get(name, c[0]) for name, c in DESIGN[profile].items()]
    return head + ["--profile=" + profile] + options + ["--prompt=" + prompt]


def generate_argv(profile="recraft", prompt=S.PROMPT, amount=AMOUNT, repeat=None, **values):
    head = ["generate", "--max-usd=" + amount]
    head += [f"--spend=up to {amount} USD of my Higgsfield balance"]
    head += ["--send-prompt-to=" + S.PARTIES[profile], "--expect=" + values.pop("expect", STAMP)]
    head += ["--confirm=" + values.pop("confirm", CODE)]
    head += ["--repeat-of=" + repeat] if repeat else []
    options = ["--" + name + "=" + values.get(name, c[0]) for name, c in DESIGN[profile].items()]
    return head + ["--profile=" + profile] + options + ["--prompt=" + prompt]


def names(argv):
    return tuple(argument[2:].split("=", 1)[0] for argument in argv[1:])


def expected_estimate_forms():
    """Design 4.2's formula for hf_review.py, from the design's own option lists."""
    forms = set()
    for options in DESIGN.values():
        for maxi in ((), ("max-usd",)):
            for repeat in ((), ("repeat-of",)):
                forms.add(maxi + repeat + ("profile",) + tuple(options) + ("prompt",))
    return tuple(sorted(forms))


def expected_generate_forms():
    forms = set()
    for options in DESIGN.values():
        for repeat in ((), ("repeat-of",)):
            forms.add(TERMS + repeat + ("profile",) + tuple(options) + ("prompt",))
    return tuple(sorted(forms))


class FormTests(unittest.TestCase):
    """Each script's single statement of its commands (4.2)."""

    def test_hf_rest_forms_are_exactly_the_design_table(self):
        rest = S.load("rest")
        forms = [("check", ((),)), ("receipts", ((),))]
        forms += [("status", (("receipt",), ("receipt", "wait"))), ("save", (("receipt",),))]
        forms += [("attach", (("send-image-to", "receipt", "image"),))]
        self.assertEqual(list(rest.FORMS.items()), forms)
        self.assertEqual(rest.TURN_WORDS, ("attach",))
        program = rest.REST_PROGRAM
        found = (program.name, program.forms, set(program.handlers), program.turn_words)
        self.assertEqual(found, ("hf_rest.py", rest.FORMS, set(rest.FORMS), ("attach",)))
        self.assertEqual((program.user_words, program.platforms), ((), ("posix",)))

    def test_hf_review_forms_follow_the_design_formula(self):
        review = S.load("review")
        self.assertEqual(review.FORMS, {"estimate": expected_estimate_forms()})
        self.assertEqual(len(review.FORMS["estimate"]), 20, "5 option lists, 4 heads")
        self.assertEqual((review.TURN_WORDS, review.WORDS), (("estimate",), ("estimate",)))
        program = review.PROGRAM
        found = (program.name, program.forms, set(program.handlers), program.turn_words)
        self.assertEqual(found, ("hf_review.py", review.FORMS, {"estimate"}, ("estimate",)))
        self.assertEqual((program.user_words, program.platforms), ((), ("posix",)))

    def test_hf_write_forms_follow_the_design_formula(self):
        write = S.load("write")
        expected = {"generate": expected_generate_forms(), "cancel": (("receipt",),)}
        self.assertEqual(write.FORMS, expected)
        self.assertEqual(list(write.FORMS), ["generate", "cancel"])
        self.assertEqual(len(write.FORMS["generate"]), 10, "5 option lists, with or without repeat")
        self.assertEqual(write.TURN_WORDS, ("generate", "cancel"))
        program = write.PROGRAM
        found = (program.name, program.forms, set(program.handlers), program.turn_words)
        self.assertEqual(found, ("hf_write.py", write.FORMS, {"generate", "cancel"}, write.WORDS))
        self.assertEqual((program.user_words, program.platforms), ((), ("posix",)))

    def test_hf_terminal_forms_are_exactly_the_design_table(self):
        terminal = S.load("terminal")
        forms = [("signin", ((),)), ("signout", ((),)), ("caps", ((), ("images", "videos")))]
        forms += [("resolve", (("receipt",),))]
        self.assertEqual(list(terminal.FORMS.items()), forms)
        self.assertEqual(terminal.USER_WORDS, ("signin", "signout", "caps", "resolve"))
        program = terminal.PROGRAM
        found = (program.name, program.forms, set(program.handlers), program.turn_words)
        self.assertEqual(found, ("hf_terminal.py", terminal.FORMS, set(terminal.FORMS), ()))
        self.assertEqual(program.user_words, terminal.USER_WORDS)
        self.assertEqual(program.platforms, ("posix", "nt"))

    def test_every_generate_form_puts_the_terms_first_and_the_prompt_last(self):
        for form in S.load("write").FORMS["generate"]:
            self.assertEqual(form[:5], TERMS, form)
            self.assertEqual((form[-1], form.count("prompt")), ("prompt", 1), form)
            head = 6 if "repeat-of" in form else 5
            self.assertEqual(form[head], "profile", "repeat-of sits right before --profile=")
            self.assertIn(form[head + 1 : -1], [tuple(o) for o in DESIGN.values()], form)
            self.assertEqual(len(set(form)), len(form), form)

    def test_every_estimate_form_puts_the_optional_amount_first_and_the_prompt_last(self):
        for form in S.load("review").FORMS["estimate"]:
            self.assertEqual((form[-1], form.count("prompt")), ("prompt", 1), form)
            self.assertNotIn(form[0], TERMS[1:], "only --max-usd of the terms")
            if "max-usd" in form:
                self.assertEqual(form.index("max-usd"), 0, form)
            if "repeat-of" in form:
                self.assertEqual(form.index("repeat-of") + 1, form.index("profile"), form)
            head = form.index("profile")
            self.assertEqual(head, ("max-usd" in form) + ("repeat-of" in form), form)
            self.assertIn(form[head + 1 : -1], [tuple(o) for o in DESIGN.values()], form)

    def test_the_command_words_of_the_four_scripts_are_disjoint(self):
        words = [set(S.load(name).FORMS) for name in ("rest", "review", "write", "terminal")]
        self.assertEqual(sum(len(found) for found in words), len(set().union(*words)))
        agent = words[0] | words[1] | words[2]
        self.assertFalse(agent & set(S.load("terminal").USER_WORDS), "terminal words stay out")


class TailTests(unittest.TestCase):
    """Every documented tail parses, with the options in the documented order."""

    def check(self, name, argv):
        command, options, values = parse(name, argv)
        self.assertEqual((command, tuple(options)), (argv[0], names(argv)), argv)
        self.assertEqual(set(values), set(options), argv)
        return values

    def test_the_skill_md_estimate_tails_parse_for_every_profile(self):
        seen = set()
        for label, tail in SKILL_TAILS.items():
            if tail[0] != "estimate":
                continue
            for profile in ("ideogram", "grok") if "PROFILE" in " ".join(tail) else (None,):
                argv = filled(tail, profile)
                values = self.check("review", argv)
                seen.add(values["profile"])
                self.assertEqual(argv[-1], "--prompt=" + S.PROMPT, label)
        self.assertEqual(seen, set(DESIGN), "the five tails cover all six profiles")

    def test_estimate_tails_with_the_most_you_accept_and_a_repeat(self):
        for label, tail in SKILL_TAILS.items():
            if tail[0] != "estimate":
                continue
            argv = filled(tail, "grok")
            maxi = argv[:1] + ["--max-usd=" + AMOUNT] + argv[1:]
            repeat = argv[:1] + ["--repeat-of=" + RECEIPT] + argv[1:]
            both = maxi[:2] + ["--repeat-of=" + RECEIPT] + maxi[2:]
            for found in (maxi, repeat, both):
                self.check("review", found)
                self.assertEqual(found[-1][:9], "--prompt=", label)
            self.assertEqual(self.check("review", both)["max-usd"], decimal.Decimal(AMOUNT))
            self.assertEqual(self.check("review", both)["repeat-of"], RECEIPT)

    def test_the_skill_md_generate_tails_parse_with_and_without_a_repeat(self):
        seen = set()
        for label, tail in SKILL_TAILS.items():
            if tail[0] != "generate":
                continue
            for profile in ("ideogram", "grok") if "PROFILE" in " ".join(tail) else (None,):
                argv = filled(tail, profile)
                values = self.check("write", argv)
                seen.add(values["profile"])
                self.assertEqual(names(argv)[:5], TERMS, label)
                self.assertEqual(argv[-1], "--prompt=" + S.PROMPT, label)
                self.assertEqual(values["send-prompt-to"], S.PARTIES[values["profile"]], label)
                # SKILL.md: --repeat-of=RECEIPT comes right after --confirm=.
                repeated = argv[:6] + ["--repeat-of=" + RECEIPT] + argv[6:]
                self.assertEqual(self.check("write", repeated)["repeat-of"], RECEIPT, label)
        self.assertEqual(seen, set(DESIGN))

    def test_the_cancel_and_hf_rest_tails_parse(self):
        for label, tail in SKILL_TAILS.items():
            if tail[0] in ("estimate", "generate"):
                continue
            name = "write" if tail[0] == "cancel" else "rest"
            values = self.check(name, filled(tail))
            if "receipt" in values:
                self.assertEqual(values["receipt"], RECEIPT, label)
        values = self.check("rest", filled(SKILL_TAILS["attach a saved image"]))
        self.assertEqual((values["send-image-to"], values["image"]), (SEND_IMAGE, 1))
        self.assertEqual(
            self.check("rest", filled(SKILL_TAILS["read status and wait"]))["wait"], 30
        )

    def test_the_terminal_tails_parse(self):
        for tail in TERMINAL_TAILS:
            self.check("terminal", filled(tail))
            self.assertEqual(SCRIPT_OF[tail[0]], "terminal")
        self.assertEqual(
            self.check("terminal", filled(TERMINAL_TAILS[3])), {"images": 5, "videos": 1}
        )

    def test_the_commands_md_requests_parse_with_the_fixed_prefix(self):
        found = requests()
        self.assertEqual(len(found), 8)
        for request in found:
            self.assertEqual((request["executable"], request["cwd"]), (S.EXECUTABLE, S.WORK_DIR))
            arguments = request["arguments"]
            self.assertEqual(tuple(arguments[:4]), S.PREFIX)
            tail = arguments[5:]
            name = SCRIPT_OF[tail[0]]
            self.assertEqual(arguments[4], "WORKSPACE/" + S.ENTRY[name])
            self.check(name, filled(tail))
            self.assertEqual(tail[-1], "--prompt=TEXT", "the prompt is the last argument")


class ParserTests(unittest.TestCase):
    """Zoom's strict parser (4.2): one --name=value each, in the documented order."""

    def refused(self, name, argv, option=None, rule=None):
        rest, program = entry(name)
        with self.assertRaises(rest.Failure) as caught:
            rest.parse(list(argv), program)
        extra = {} if option is None else {"option": option}
        extra.update({"rule": rule} if rule else {})
        self.assertEqual((caught.exception.code, caught.exception.extra), ("bad_arguments", extra))

    def test_empty_unknown_and_foreign_command_words_name_no_option(self):
        for argv in ([], ["help"], ["Status"], ["status "], ["--receipt=" + RECEIPT], [""]):
            self.refused("rest", argv)
        for argv in (["generate"], ["signin"], ["estimate"], ["cancel", "--receipt=" + RECEIPT]):
            self.refused("rest", argv)
        for argv in (["status"], ["check"], ["generate"], ["caps"]):
            self.refused("review", argv)
        for argv in (["estimate"], ["status", "--receipt=" + RECEIPT], ["resolve"]):
            self.refused("write", argv)
        for argv in (["check"], ["estimate"], ["sign-in"], ["SIGNIN"], []):
            self.refused("terminal", argv)

    def test_a_repeated_option_is_refused(self):
        receipt = "--receipt=" + RECEIPT
        self.refused("rest", ["status", receipt, receipt], "receipt")
        self.refused("rest", ["status", receipt, "--wait=5", "--wait=5"], "wait")
        self.refused("rest", ["save", receipt, "--receipt=" + OTHER_RECEIPT], "receipt")
        self.refused("write", ["cancel", receipt, receipt], "receipt")
        self.refused("terminal", ["caps", "--images=5", "--images=5"], "images")
        argv = estimate_argv()
        self.refused("review", argv + argv[-1:], "prompt")
        self.refused("review", argv[:1] + ["--max-usd=0.50"] * 2 + argv[1:], "max-usd")
        argv = generate_argv()
        self.refused("write", argv[:2] + argv[1:], "max-usd")
        self.refused("write", argv[:7] + argv[6:], "profile")

    def test_a_split_name_and_value_is_refused(self):
        self.refused("rest", ["status", "--receipt", RECEIPT], "receipt")
        self.refused("rest", ["status", "--receipt=" + RECEIPT, "--wait", "5"], "wait")
        self.refused("rest", ["attach", "--send-image-to", SEND_IMAGE], "send-image-to")
        self.refused("write", ["cancel", "--receipt", RECEIPT], "receipt")
        self.refused("terminal", ["caps", "--images", "5", "--videos", "1"], "images")
        self.refused("terminal", ["resolve", "--receipt"], "receipt")
        argv = estimate_argv()
        self.refused("review", argv[:-1] + ["--prompt", S.PROMPT], "prompt")
        self.refused("review", ["estimate", "--profile", "recraft"] + argv[2:], "profile")
        argv = generate_argv()
        self.refused("write", argv[:1] + ["--max-usd", AMOUNT] + argv[2:], "max-usd")

    def test_an_abbreviated_or_lengthened_name_is_refused(self):
        self.refused("rest", ["status", "--rec=" + RECEIPT], "rec")
        self.refused("rest", ["status", "--receipts=" + RECEIPT], "receipts")
        self.refused("rest", ["status", "--receipt=" + RECEIPT, "--w=5"], "w")
        argv = ["attach", "--send-image=" + SEND_IMAGE, "--receipt=" + RECEIPT]
        self.refused("rest", argv, "send-image")
        self.refused("terminal", ["caps", "--image=5", "--video=1"], "image")
        self.refused("terminal", ["resolve", "--r=" + RECEIPT], "r")
        argv = estimate_argv()
        self.refused("review", ["estimate", "--prof=recraft"] + argv[2:], "prof")
        self.refused("review", ["estimate", "--max=0.50"] + argv[1:], "max")
        argv = generate_argv()
        self.refused("write", ["generate", "--max=" + AMOUNT] + argv[2:], "max")
        self.refused("write", argv[:-1] + ["--prom=" + S.PROMPT], "prom")

    def test_positionals_and_malformed_words_are_refused_without_an_option(self):
        receipt = "--receipt=" + RECEIPT
        for word in (RECEIPT, "-receipt=" + RECEIPT, "--RECEIPT=" + RECEIPT, "--receipt:x"):
            self.refused("rest", ["status", word])
        for word in ("--=x", "---receipt=x", "--re_ceipt=x", "--1=x", "-", "--", "x=y"):
            self.refused("rest", ["status", receipt, word])
        self.refused("rest", ["status", receipt, "extra"])
        self.refused("rest", ["check", "now"])
        self.refused("review", estimate_argv() + [S.PROMPT])
        self.refused("terminal", ["signin", "yes"])
        self.refused("write", generate_argv()[:-1] + [S.PROMPT])

    def test_options_out_of_order_or_missing_or_extra_are_refused(self):
        receipt = "--receipt=" + RECEIPT
        self.refused("rest", ["status", "--wait=5", receipt], "wait")
        self.refused("rest", ["status"], "receipt")
        self.refused("rest", ["attach", "--send-image-to=" + SEND_IMAGE, receipt], "image")
        argv = ["attach", receipt, "--send-image-to=" + SEND_IMAGE, "--image=1"]
        self.refused("rest", argv, "receipt")
        self.refused("rest", ["check", receipt], "receipt")
        self.refused("rest", ["receipts", "--wait=5"], "wait")
        self.refused("terminal", ["caps", "--videos=1", "--images=5"], "videos")
        self.refused("terminal", ["caps", "--images=5"], "videos")
        self.refused("terminal", ["signin", "--receipt=" + RECEIPT], "receipt")
        argv = estimate_argv(max_usd=AMOUNT, repeat=RECEIPT)
        self.refused("review", argv[:1] + [argv[2], argv[1]] + argv[3:], "max-usd")
        argv = generate_argv()
        self.refused("write", argv[:1] + [argv[2], argv[1]] + argv[3:], "spend")
        self.refused("write", argv[:1] + argv[2:], "spend")

    def test_the_revision_1_orders_are_refused(self):
        options = ["--aspect=1:1", "--format=jpg"]
        old = ["estimate", "--profile=recraft", "--prompt=" + S.PROMPT] + options
        self.refused("review", old, "prompt")
        self.refused("review", old + ["--repeat-of=" + RECEIPT], "prompt")
        new = estimate_argv(repeat=RECEIPT)
        self.refused("review", new[:1] + new[2:] + new[1:2], "repeat-of")
        old = ["generate", "--expect=" + STAMP, "--confirm=" + CODE, "--profile=recraft"]
        old += ["--prompt=" + S.PROMPT] + options + ["--send-prompt-to=Higgsfield and Recraft"]
        old += ["--max-usd=" + AMOUNT, "--spend=up to 0.50 USD of my Higgsfield balance"]
        self.refused("write", old, "expect")
        self.refused("write", old + ["--repeat-of=" + RECEIPT], "expect")
        self.refused("rest", ["attach", "--receipt=" + RECEIPT, "--image=1"], "receipt")
        # The prompt before the options, in revision 2's head, is refused just the same.
        for name, argv in (("review", estimate_argv()), ("write", generate_argv())):
            head = argv.index("--profile=recraft") + 1
            self.refused(name, argv[:head] + argv[-1:] + argv[head:-1], "prompt")

    def test_the_prompt_may_hold_equals_signs_and_line_breaks(self):
        for prompt in ("a=b=c", "--prompt=x", "Line one\nLine two", "--profile=grok"):
            values = parse("review", estimate_argv(prompt=prompt))[2]
            self.assertEqual(values["prompt"], prompt)

    def test_option_names_are_lowercase_ascii_letters_and_dashes_only(self):
        receipt = "--receipt=" + RECEIPT
        for word in ("--r" + chr(0x435) + "ceipt=" + RECEIPT, "--receipt" + chr(0xFF1D) + RECEIPT):
            self.refused("rest", ["status", word])
        self.refused("rest", ["status", receipt, "--abcdefghijklmnopq=1"])
        self.refused("rest", ["status", receipt, "--waitwaitwaitwait=1"], "waitwaitwaitwait")
        self.refused("rest", ["status", receipt, "--Wait=5"])

    def test_options_come_back_in_argv_order_with_their_raw_text(self):
        argv = generate_argv("seedance", repeat=RECEIPT)
        command, options, _ = parse("write", argv)
        self.assertEqual((command, tuple(options)), ("generate", names(argv)))
        self.assertEqual([options[n] for n in options], [a.split("=", 1)[1] for a in argv[1:]])

    def test_repeat_of_has_one_place_in_generate(self):
        argv = generate_argv(repeat=RECEIPT)
        self.assertEqual(argv[6], "--repeat-of=" + RECEIPT, "right after --confirm=")
        moved = argv[:6] + argv[7:]
        for index in (1, 5, 7, 8, len(moved)):
            self.refused("write", moved[:index] + argv[6:7] + moved[index:], "repeat-of")

    def test_the_most_you_accept_has_one_place_in_estimate(self):
        argv = estimate_argv(max_usd=AMOUNT)
        moved = argv[:1] + argv[2:]
        for index in (2, 3, len(moved) - 1, len(moved)):
            found = moved[:index] + argv[1:2] + moved[index:]
            rest, program = entry("review")
            with self.assertRaises(rest.Failure) as caught:
                rest.parse(found, program)
            self.assertEqual(caught.exception.code, "bad_arguments", index)


class ValueTests(unittest.TestCase):
    """Each placeholder's rule (4.3) and its rule name."""

    refused = ParserTests.refused

    def test_receipt_ids_are_16_lowercase_hex_digits(self):
        self.assertEqual(parse("rest", ["status", "--receipt=" + RECEIPT])[2]["receipt"], RECEIPT)
        bad = (RECEIPT[:15], RECEIPT + "0", RECEIPT.upper(), RECEIPT[:15] + "g", "")
        bad += (" " + RECEIPT[1:], RECEIPT + "\n", "0x" + RECEIPT[2:], chr(0x661) * 16)
        bad += (RECEIPT[:9] + chr(0xFF19) + RECEIPT[10:],)
        for value in bad:
            for name, argv in (("rest", ["status"]), ("rest", ["save"]), ("write", ["cancel"])):
                self.refused(name, argv + ["--receipt=" + value], "receipt", "shape")
            self.refused("terminal", ["resolve", "--receipt=" + value], "receipt", "shape")
            argv = ["attach", "--send-image-to=" + SEND_IMAGE, "--receipt=" + value, "--image=1"]
            self.refused("rest", argv, "receipt", "shape")

    def test_repeat_of_has_the_receipt_shape_in_estimate_and_generate(self):
        self.assertEqual(parse("review", estimate_argv(repeat=RECEIPT))[2]["repeat-of"], RECEIPT)
        self.assertEqual(parse("write", generate_argv(repeat=RECEIPT))[2]["repeat-of"], RECEIPT)
        for value in (RECEIPT[:15], RECEIPT.upper(), RECEIPT + "a", RECEIPT[:15] + "z", " " * 16):
            self.refused("review", estimate_argv(repeat=value), "repeat-of", "shape")
            self.refused("write", generate_argv(repeat=value), "repeat-of", "shape")

    def test_wait_is_0_or_1_to_60_without_a_leading_zero(self):
        receipt = "--receipt=" + RECEIPT
        for text in ("0", "1", "9", "30", "59", "60"):
            self.assertEqual(
                parse("rest", ["status", receipt, "--wait=" + text])[2]["wait"], int(text)
            )
        for text in ("61", "99", "100", "600", "999"):
            self.refused("rest", ["status", receipt, "--wait=" + text], "wait", "range")
        for text in ("00", "07", "-1", "+5", "1.5", "", " 5", "5 ", "6O", "1000", chr(0x663)):
            self.refused("rest", ["status", receipt, "--wait=" + text], "wait", "shape")

    def test_the_image_number_is_one_digit_1_to_4(self):
        head = ["attach", "--send-image-to=" + SEND_IMAGE, "--receipt=" + RECEIPT]
        for number in (1, 2, 3, 4):
            self.assertEqual(parse("rest", head + ["--image=" + str(number)])[2]["image"], number)
        for text in ("0", "5", "9", "01", "10", "", "1.0", "-1", " 1", chr(0x661)):
            self.refused("rest", head + ["--image=" + text], "image", "shape")

    def test_the_profile_is_one_of_the_six(self):
        for profile in DESIGN:
            self.assertEqual(parse("review", estimate_argv(profile))[2]["profile"], profile)
            self.assertEqual(parse("write", generate_argv(profile))[2]["profile"], profile)
        for text in ("Recraft", "recraft ", "soul", "", "seedance-2", "kling,grok"):
            argv = estimate_argv()
            self.refused("review", argv[:1] + ["--profile=" + text] + argv[2:], "profile", "choice")
            argv = generate_argv()
            self.refused("write", argv[:6] + ["--profile=" + text] + argv[7:], "profile", "choice")

    def test_every_listed_choice_of_every_profile_parses(self):
        for profile, options in DESIGN.items():
            for option, choices in options.items():
                for choice in choices:
                    values = parse("review", estimate_argv(profile, **{option: choice}))[2]
                    self.assertEqual(values[option], choice, (profile, option))
                    values = parse("write", generate_argv(profile, **{option: choice}))[2]
                    self.assertEqual(values[option], choice, (profile, option))

    def test_values_outside_a_profiles_choices_are_refused(self):
        cases = [("recraft", "aspect", v) for v in ("21:9", "1:2", "16/9", "1:1 ", "auto", "")]
        cases += [("ideogram", "aspect", "5:4"), ("grok", "aspect", "auto")]
        cases += [
            (p, "aspect", v) for p in ("seedance", "kling", "minimax") for v in ("4:3", "3:2")
        ]
        cases += [("recraft", "format", v) for v in ("jpeg", "gif", "PNG", "svg")]
        cases += [
            (p, "duration", v) for p in ("seedance", "kling", "minimax") for v in ("15", "05")
        ]
        cases += [("seedance", "resolution", v) for v in ("1080p", "720P", "4k")]
        cases += [("kling", "resolution", v) for v in ("480p", "2K")]
        cases += [("seedance", "audio", v) for v in ("true", "yes", "On", "1")]
        cases += [("minimax", "watermark", v) for v in ("true", "OFF", "0")]
        for profile, option, value in cases:
            argv = estimate_argv(profile, **{option: value})
            self.refused("review", argv, option, "choice")
            self.refused("write", generate_argv(profile, **{option: value}), option, "choice")

    def test_the_stamp_is_g_and_32_lowercase_hex_digits(self):
        for value in ("g-" + "0" * 32, "g-" + "f" * 32, STAMP):
            self.assertEqual(parse("write", generate_argv(expect=value))[2]["expect"], value)
        bad = ("g-" + "0" * 31, "g-" + "0" * 33, "g-" + "A" * 32, "G-" + "0" * 32, "")
        bad += ("h-" + "0" * 32, "g" + "0" * 34, "g-" + "0" * 31 + "g", "d-" + "0" * 32)
        for value in bad:
            self.refused("write", generate_argv(expect=value), "expect", "shape")

    def test_the_code_is_10_characters_of_a_to_z_and_2_to_7(self):
        for value in (CODE, "ZZZZZZZZZZ", "2345672345", "AAAAAAAAAA"):
            self.assertEqual(parse("write", generate_argv(confirm=value))[2]["confirm"], value)
        bad = ("ABCDEFGH2", "ABCDEFGH234", "abcdefgh23", "ABCDEFGH20", "ABCDEFGH21")
        bad += ("ABCDEFGH28", "ABCDEFGH29", "ABCDEFGH2=", "", "ABCDEFGH2" + chr(0xC4))
        for value in bad:
            self.refused("write", generate_argv(confirm=value), "confirm", "shape")

    def test_the_amount_has_one_digit_a_point_and_two_digits(self):
        for text in ("0.01", "0.50", "1.00", "4.99", "5.00", "5.01", "9.99"):
            found = parse("review", estimate_argv(max_usd=text))[2]["max-usd"]
            self.assertEqual(found, decimal.Decimal(text))
            self.assertIsInstance(found, decimal.Decimal)
            found = parse("write", generate_argv(amount=text))[2]["max-usd"]
            self.assertEqual(found, decimal.Decimal(text))
        bad = ("1.5", "1.500", "0.505", "01.00", "10.00", ".50", "1.", "1", "-1.00", "+1.00")
        bad += ("1,00", " 1.00", "1.00 ", chr(0xFF11) + ".00", "1e0", "0x1", "NaN", "1.0O")
        for text in bad + ("",):
            argv = estimate_argv()
            self.refused("review", argv[:1] + ["--max-usd=" + text] + argv[1:], "max-usd", "shape")
            self.refused("write", generate_argv(amount=text), "max-usd", "shape")

    def test_an_amount_of_zero_is_out_of_range(self):
        self.refused("review", estimate_argv(max_usd="0.00"), "max-usd", "range")
        self.refused("write", generate_argv(amount="0.00"), "max-usd", "range")
        self.assertEqual(
            parse("review", estimate_argv(max_usd="0.01"))[2]["max-usd"], S.load("rest").MODEL.CENT
        )

    def test_the_caps_are_0_to_50_images_and_0_to_10_videos(self):
        for images, videos in (("0", "0"), ("50", "10"), ("10", "2"), ("1", "9")):
            values = parse("terminal", ["caps", "--images=" + images, "--videos=" + videos])[2]
            self.assertEqual(values, {"images": int(images), "videos": int(videos)})
        for images, videos, option, rule in (
            ("51", "1", "images", "range"),
            ("1", "11", "videos", "range"),
        ):
            self.refused(
                "terminal", ["caps", "--images=" + images, "--videos=" + videos], option, rule
            )
        for text in ("05", "-1", "", "1.0", "+1", "1e1", chr(0x661)):
            self.refused("terminal", ["caps", "--images=" + text, "--videos=1"], "images", "shape")
            self.refused("terminal", ["caps", "--images=1", "--videos=" + text], "videos", "shape")

    def test_the_typed_terms_parse_as_given_and_the_command_compares_them(self):
        for text in ("anything", "", "up to 9.99 USD of my Higgsfield balance", "Higgsfield"):
            argv = generate_argv()
            argv[2], argv[3] = "--spend=" + text, "--send-prompt-to=" + text
            values = parse("write", argv)[2]
            self.assertEqual((values["spend"], values["send-prompt-to"]), (text, text))
            argv = ["attach", "--send-image-to=" + text, "--receipt=" + RECEIPT, "--image=1"]
            self.assertEqual(parse("rest", argv)[2]["send-image-to"], text)

    def test_the_prompt_rules_with_their_rule_names(self):
        for prompt in ("abc", "x" * 2000, S.PROMPT, S.PLACEHOLDER, ASTRAL * 1750, "a\nb" * 10):
            self.assertEqual(parse("review", estimate_argv(prompt=prompt))[2]["prompt"], prompt)
        cases = [
            ("ab", "length"),
            ("x" * 2001, "length"),
            (ASTRAL * 1751, "length"),
            ("", "length"),
        ]
        cases += [("a\rb c", "lines"), ("a\n" * 21 + "b", "lines"), ("a\tb c", "characters")]
        cases += [(" abc", "characters"), ("abc ", "characters"), ("abc\n", "characters")]
        cases += [("a" + chr(0) + "bc", "characters"), ("a" + chr(0x200B) + "bc", "characters")]
        cases += [("Cafe" + chr(0x301), "characters"), ("a" + chr(0xA0) + "bc", "characters")]
        cases += [("P" + CYRILLIC_A + "yment due", "mixed_scripts")]
        for prompt, rule in cases:
            self.refused("review", estimate_argv(prompt=prompt), "prompt", rule)
            self.refused("write", generate_argv(prompt=prompt), "prompt", rule)
        word = "".join(map(chr, (0x43F, 0x440, 0x438, 0x432, 0x435, 0x442)))
        self.assertEqual(parse("review", estimate_argv(prompt=word))[2]["prompt"], word)


class ConversionTests(unittest.TestCase):
    """What parse() returns: counts as integers, the amount as a Decimal, the rest as text."""

    def test_counts_and_the_amount_are_converted(self):
        values = parse("rest", ["status", "--receipt=" + RECEIPT, "--wait=0"])[2]
        self.assertEqual(values, {"receipt": RECEIPT, "wait": 0})
        self.assertIs(type(values["wait"]), int)
        argv = ["attach", "--send-image-to=" + SEND_IMAGE, "--receipt=" + RECEIPT, "--image=4"]
        self.assertIs(type(parse("rest", argv)[2]["image"]), int)
        values = parse("terminal", ["caps", "--images=0", "--videos=10"])[2]
        self.assertEqual([type(v) for v in values.values()], [int, int])
        self.assertIs(type(parse("write", generate_argv())[2]["max-usd"]), decimal.Decimal)

    def test_profile_options_stay_text_until_the_body_is_built(self):
        values = parse("review", estimate_argv("minimax", duration="10", watermark="on"))[2]
        self.assertEqual((values["duration"], values["watermark"]), ("10", "on"))
        values = parse("write", generate_argv("seedance", audio="on"))[2]
        self.assertEqual(
            (values["audio"], values["expect"], values["confirm"]), ("on", STAMP, CODE)
        )

    def test_status_without_a_wait_has_no_wait_value(self):
        self.assertEqual(parse("rest", ["status", "--receipt=" + RECEIPT])[2], {"receipt": RECEIPT})
        self.assertEqual(parse("rest", ["check"]), ("check", {}, {}))
        self.assertEqual(parse("terminal", ["caps"]), ("caps", {}, {}))

    def test_an_option_without_a_rule_of_its_own_is_refused_as_shape(self):
        model = S.load("rest").MODEL
        for name in ("unknown", "aspect", "format", "duration"):
            with self.assertRaises(model.Broken) as caught:
                model.option_value(name, "x")
            self.assertEqual(caught.exception.rule, "shape", name)

    def test_every_option_of_every_form_has_a_rule(self):
        model, known = S.load("rest").MODEL, set()
        for options in DESIGN.values():
            known |= set(options)
        known |= set(model.SHAPES) | set(model.BOUNDS) | set(model.FREE)
        known |= {"max-usd", "prompt", "profile"}
        for name in ("rest", "review", "write", "terminal"):
            for forms in S.load(name).FORMS.values():
                for form in forms:
                    self.assertLessEqual(set(form), known, (name, form))

    def test_the_shape_functions_name_the_one_accepted_sequence(self):
        review, write = S.load("review"), S.load("write")
        profiles = review.PROFILES.PROFILES
        for name, options in DESIGN.items():
            body = ("profile",) + tuple(options) + ("prompt",)
            for head in ((), ("max-usd",), ("repeat-of",), ("max-usd", "repeat-of")):
                self.assertEqual(review.shape("estimate", head + body, profiles[name]), head + body)
            for repeat in ((), ("repeat-of",)):
                given = TERMS + repeat + body
                self.assertEqual(write.shape("generate", given, profiles[name]), given)


class PromptTests(unittest.TestCase):
    """The prompt rules (10.1), lightly: test_script_text.py pins them in depth."""

    refused = ParserTests.refused

    def test_the_length_counts_characters_and_utf_8_bytes(self):
        wide = chr(0x6C34)  # three UTF-8 bytes
        for prompt in (wide * 2000, ASTRAL * 1750, "x" * 1998 + ASTRAL, "abc"):
            self.assertEqual(parse("review", estimate_argv(prompt=prompt))[2]["prompt"], prompt)
        for prompt in (wide * 2001, ASTRAL * 1751, ASTRAL * 1749 + "abcde", "x" * 2001, "xy"):
            self.refused("review", estimate_argv(prompt=prompt), "prompt", "length")

    def test_at_most_20_line_breaks_and_never_a_carriage_return(self):
        good = "a\n" * 20 + "b"
        self.assertEqual(parse("write", generate_argv(prompt=good))[2]["prompt"], good)
        for prompt in ("a\n" * 21 + "b", "a\r\nb c", "abc\rd", "a\n\n" * 11 + "b"):
            self.refused("write", generate_argv(prompt=prompt), "prompt", "lines")

    def test_hidden_and_refused_characters(self):
        for code in (0x7F, 0x85, 0x200E, 0x202E, 0x2066, 0xFEFF, 0xAD, 0xE000, 0x2028, 0x3000):
            prompt = "a" + chr(code) + "bc"
            self.refused("review", estimate_argv(prompt=prompt), "prompt", "characters")

    def test_look_alike_alphabets_inside_one_word(self):
        for word in (
            "alpha" + chr(0x3B2),
            chr(0xFF21) + "bc",
            chr(0x570) + "ello",
            "x" + chr(0x440),
        ):
            self.refused("review", estimate_argv(prompt="say " + word), "prompt", "mixed_scripts")
        for prompt in (
            "Caf" + chr(0xE9) + " au lait",
            chr(0x3B1) + chr(0x3B2) + chr(0x3B3) + " abc",
        ):
            self.assertEqual(parse("review", estimate_argv(prompt=prompt))[2]["prompt"], prompt)

    def test_the_placeholder_and_the_example_prompt_pass(self):
        for prompt in (S.PLACEHOLDER, S.PROMPT, "A lighthouse at night", "Kling: 16:9, 5 s"):
            for name, maker in (("review", estimate_argv), ("write", generate_argv)):
                self.assertEqual(parse(name, maker(prompt=prompt))[2]["prompt"], prompt)


class ProfileOptionsTests(unittest.TestCase):
    """A shape valid for another profile but not for the named one (4.2, A17)."""

    refused = ParserTests.refused

    def swapped(self, maker, named, shaped, **keywords):
        """The argv of profile shaped, with --profile= naming another profile."""
        argv = maker(shaped, **keywords)
        index = argv.index("--profile=" + shaped)
        return argv[:index] + ["--profile=" + named] + argv[index + 1 :]

    def test_estimate_refuses_another_profiles_options(self):
        cases = [("ideogram", "recraft", "format"), ("recraft", "ideogram", "prompt")]
        cases += [("kling", "seedance", "audio"), ("seedance", "kling", "prompt")]
        cases += [("minimax", "kling", "resolution"), ("kling", "minimax", "watermark")]
        cases += [("recraft", "seedance", "duration"), ("grok", "minimax", "duration")]
        cases += [("seedance", "grok", "prompt"), ("minimax", "recraft", "format")]
        for named, shaped, option in cases:
            for keywords in ({}, {"max_usd": AMOUNT}, {"repeat": RECEIPT}):
                argv = self.swapped(estimate_argv, named, shaped, **keywords)
                self.refused("review", argv, option, "profile_options")

    def test_generate_refuses_another_profiles_options(self):
        cases = [("grok", "recraft", "format"), ("recraft", "grok", "prompt")]
        cases += [("kling", "seedance", "audio"), ("minimax", "seedance", "resolution")]
        cases += [("seedance", "minimax", "watermark"), ("ideogram", "kling", "duration")]
        for named, shaped, option in cases:
            for keywords in ({}, {"repeat": RECEIPT}):
                argv = self.swapped(generate_argv, named, shaped, **keywords)
                argv[3] = "--send-prompt-to=" + S.PARTIES[named]
                self.refused("write", argv, option, "profile_options")

    def test_the_shape_rule_comes_before_the_value_rules(self):
        argv = self.swapped(estimate_argv, "ideogram", "recraft", format="gif")
        self.refused("review", argv, "format", "profile_options")
        argv = self.swapped(estimate_argv, "grok", "recraft", prompt="ab")
        self.refused("review", argv, "format", "profile_options")
        argv = self.swapped(generate_argv, "kling", "seedance", audio="loud")
        self.refused("write", argv, "audio", "profile_options")

    def test_ideogram_and_grok_share_one_shape(self):
        for named, shaped in (("ideogram", "grok"), ("grok", "ideogram")):
            values = parse("review", self.swapped(estimate_argv, named, shaped))[2]
            self.assertEqual(values["profile"], named)

    def test_each_profile_accepts_only_its_own_shape(self):
        for named in DESIGN:
            for shaped in DESIGN:
                argv = self.swapped(estimate_argv, named, shaped)
                if tuple(DESIGN[named]) == tuple(DESIGN[shaped]):
                    self.assertEqual(parse("review", argv)[2]["profile"], named)
                    continue
                rest, program = entry("review")
                with self.assertRaises(rest.Failure) as caught:
                    rest.parse(argv, program)
                self.assertEqual(caught.exception.extra["rule"], "profile_options", (named, shaped))


class RunTests(S.ScriptTestCase):
    """Whole in-process runs: a refused argument prints two lines, sends and writes nothing."""

    def test_bad_arguments_stop_before_any_file_store_or_network_access(self):
        cases = [
            ("rest", []),
            ("rest", ["help"]),
            ("rest", ["status", "--receipt=" + RECEIPT[:15]]),
        ]
        cases += [
            ("rest", ["status", "--receipt", RECEIPT]),
            ("rest", ["save", "--rec=" + RECEIPT]),
        ]
        cases += [("review", estimate_argv(aspect="21:9")), ("review", estimate_argv(prompt="ab"))]
        cases += [("write", generate_argv(amount="1.5")), ("write", ["cancel", RECEIPT])]
        cases += [
            ("terminal", ["caps", "--images=51", "--videos=1"]),
            ("terminal", ["signin", "x"]),
        ]
        for name, argv in cases:
            hooks = self.turns[0].hooks(S.ENTRY[name])
            code, envelope, network, _ = self.run_script(name, argv, allowed=[], **hooks)
            found = (code, envelope["error"]["code"], envelope["calls"], network.requests)
            self.assertEqual(found, (2, "bad_arguments", [], []), argv)
            self.assertEqual((self.vault.calls, self.said), ([], []), argv)
            self.assertEqual(envelope["command"], argv[0] if argv and argv[0] != "help" else None)

    def test_a_bad_value_is_reported_before_the_turn_rule(self):
        result = self.run_script("review", estimate_argv(format="gif"), allowed=[])
        self.assertError(result, "bad_arguments", 2)
        found = (result[1]["error"]["option"], result[1]["error"]["rule"])
        self.assertEqual(found, ("format", "choice"), "not bad_cwd: parsing comes first")

    def test_an_amount_above_the_ceiling_is_max_above_ceiling_before_anything_is_sent(self):
        for amount in ("5.01", "5.50", "9.99"):
            code, envelope, network, _ = self.run_estimate(shape={"max_usd": amount}, allowed=[])
            error = envelope["error"]
            self.assertEqual((code, error["code"]), (2, "max_above_ceiling"), amount)
            self.assertEqual((error["max_usd"], error["ceiling"]), (amount, "5.00"))
            self.assertEqual((network.requests, envelope["calls"], self.vault.calls), ([], [], []))

    def test_generate_refuses_an_amount_above_the_ceiling_locally(self):
        for amount in ("5.01", "9.99"):
            argv = generate_argv(amount=amount)
            code, envelope, network, _ = self.run_generate(argv, allowed=[])
            error = envelope["error"]
            self.assertEqual(
                (code, error["code"], error["max_usd"]), (2, "max_above_ceiling", amount)
            )
            self.assertEqual((network.requests, self.vault.calls), ([], []))

    def test_an_amount_at_the_ceiling_goes_to_the_estimate(self):
        result = self.run_estimate(net.estimate_reply("4.99"), shape={"max_usd": "5.00"})
        data = self.assertOk(result)
        self.assertEqual((data["max_usd"], data["generate_tail"][1]), ("5.00", "--max-usd=5.00"))

    def test_estimate_without_and_with_the_most_you_accept(self):
        data = self.assertOk(self.run_estimate(net.estimate_reply("0.035")))
        self.assertEqual(data["max_usd"], "0.04", "without --max-usd the estimate rounded up")
        result = self.run_estimate(net.estimate_reply("0.035"), shape={"max_usd": AMOUNT})
        data = self.assertOk(result)
        self.assertEqual(
            (data["max_usd"], data["generate_tail"][1]), (AMOUNT, "--max-usd=" + AMOUNT)
        )

    def test_estimate_accepts_a_repeat_of_in_its_place(self):
        result = self.run_estimate(shape={"repeat": RECEIPT, "max_usd": AMOUNT})
        self.assertError(result, "repeat_mismatch", 3)
        self.assertEqual(result[2].requests, [], "no identical generation: nothing priced")

    def test_the_generate_tail_of_an_estimate_parses_with_the_prompt_last(self):
        for profile in DESIGN:
            data, tail = self.estimated(profile, usd="0.04")
            self.assertEqual(data["generate_tail"][-1], "--prompt=(the prompt above)")
            command, options, _ = parse("write", tail)
            self.assertEqual((command, tuple(options)[:5]), ("generate", TERMS), profile)
            self.assertEqual(tail[-1], "--prompt=" + S.PROMPT)

    def test_attach_takes_the_acknowledgement_first(self):
        hooks = self.turns[0].hooks("hf_rest.py")
        argv = ["attach", "--send-image-to=my model provider", "--receipt=" + RECEIPT, "--image=1"]
        result = self.run_script("rest", argv, allowed=[], **hooks)
        self.assertError(result, "acknowledgement_mismatch", 2)
        self.assertEqual(result[1]["error"]["option"], "send-image-to")
        argv[1] = "--send-image-to=" + SEND_IMAGE
        self.assertError(self.run_script("rest", argv, allowed=[], **hooks), "unknown_receipt", 3)

    def test_ten_dollars_or_more_is_a_bad_amount_not_the_ceiling(self):
        for amount, rule in (("10.00", "shape"), ("50.00", "shape"), ("0.00", "range")):
            code, envelope, network, _ = self.run_estimate(shape={"max_usd": amount}, allowed=[])
            self.assertEqual((code, envelope["error"]["code"]), (2, "bad_arguments"), amount)
            self.assertEqual(envelope["error"]["rule"], rule)
            self.assertEqual((network.requests, self.vault.calls), ([], []))

    def test_a_bad_wait_or_receipt_never_reads_the_store(self):
        for argv in (["status", "--receipt=" + RECEIPT, "--wait=61"], ["save", "--receipt=x"]):
            code, envelope, network, _ = self.run_script("rest", argv, allowed=[])
            self.assertEqual((code, envelope["command"]), (2, argv[0]))
            self.assertEqual((network.requests, self.vault.calls), ([], []))

    def test_the_error_line_names_only_the_option_and_its_rule(self):
        result = self.run_script("terminal", ["caps", "--images=05", "--videos=1"], allowed=[])
        error = result[1]["error"]
        self.assertEqual(sorted(error), ["code", "message", "option", "rule"])
        self.assertEqual((error["option"], error["rule"]), ("images", "shape"))
        self.assertNotIn("05", json.dumps(error), "the value is never echoed")
        self.assertEqual(result[1]["untrusted"], False)

    def test_the_messages_are_the_design_texts(self):
        """4.6, word for word: the two codes an argument can end in."""
        texts = {"bad_arguments": "Not a documented form or value; give each option once as"}
        texts["bad_arguments"] += " --name=value, in the documented order."
        texts["max_above_ceiling"] = "--max-usd is above this skill's ceiling of 5.00 USD per"
        texts["max_above_ceiling"] += " generation."
        for code, text in texts.items():
            self.assertEqual(self.rest.ERRORS[code], (2, text), code)

    def test_generate_takes_an_amount_at_the_ceiling_to_the_review_lookup(self):
        code, envelope, network, _ = self.run_generate(generate_argv(amount="5.00"))
        self.assertEqual((code, envelope["error"]["code"]), (3, "review_missing"))
        self.assertEqual((network.requests, self.vault.calls), ([], ["read"]))


if __name__ == "__main__":
    unittest.main()
