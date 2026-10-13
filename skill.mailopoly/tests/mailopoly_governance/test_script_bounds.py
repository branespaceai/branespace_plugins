"""Time bounds and deadline checks of the bounded parts of the mailopoly skill (design 9.5, 12.3,
7.12 and 8.3), measured with time.perf_counter on the running interpreter; the binding run is
/usr/bin/python3 3.9.

Each bound is 5 s, at least five times the slowest P2 measurement (probes_rev2), so that a quadratic
change fails and a busy machine does not. The inputs are P2's adversarial ones. Each timed call
also checks its result, so that a shortcut cannot pass for speed; the validator runs under a guard
check that stops a lost step limit at the bound instead of hanging. The deadline checks inside
validation and the scrub are driven by injected check callables and an injected clock. Only this
file measures time. Python 3.9 or later, standard library only.
"""

from __future__ import annotations

import time
import types
import unittest

from mailopoly_harness import fakes_data as D, fakes_net as N
from mailopoly_harness.support import ScriptTestCase, load

READ = load("read")
SCHEMAS, MODEL, ADMIT = READ.SCHEMAS, READ.MODEL, READ.ADMIT
BOUND, MIB = 5.0, 1 << 20
SECRETS = (
    ("access_token", D.FAKE_ACCESS),
    ("refresh_token", D.FAKE_REFRESH),
    ("session_id", D.FAKE_SESSION),
)


class Overtime(Exception):
    """A guard check past the bound."""


def fanout(leaf, levels=4, width=32):
    """The critic's $defs fan-out: four levels of anyOf over 32 references to the level below."""
    defs, below = {"Leaf": leaf}, "Leaf"
    for level in range(levels):
        name = f"Level{level}"
        defs[name] = {"anyOf": [{"$ref": "#/$defs/" + below} for _ in range(width)]}
        below = name
    schema = {"type": "object", "properties": {"x": {"$ref": "#/$defs/" + below}}}
    schema["$defs"] = defs
    return schema


def counter(raise_on=None):
    """A check callable counting its calls; it raises on call number raise_on."""
    calls = []

    def check():
        calls.append(1)
        if len(calls) == raise_on:
            raise Overtime(len(calls))

    return calls, check


def words(runs):
    """A text of exactly this many runs, without leading or trailing whitespace."""
    return "a " * (runs - 1) + "a"


class ValidatorBoundTest(unittest.TestCase):
    """9.5: the charged validator stops the critic's fan-out at the step limit (P2: 0.21 s with
    uniqueItems over 64 items, 0.04 s with an enum of 512 members)."""

    def charged(self, leaf, value):
        admitted = SCHEMAS.admit(fanout(leaf))
        started = time.perf_counter()

        def guard():
            if time.perf_counter() - started > BOUND:
                raise Overtime("the step limit did not stop the fan-out")

        try:
            SCHEMAS.validate(admitted, {"x": value}, guard)
        except SCHEMAS.Invalid as invalid:
            found = invalid.keyword, invalid.at
        else:
            found = "valid"
        return found, time.perf_counter() - started

    def test_unique_items_over_64_items(self):
        items = [[i] * 4 for i in range(63)] + [[62] * 4]
        found, elapsed = self.charged({"uniqueItems": True, "maxItems": 0}, items)
        self.assertEqual(found, ("complexity", ""))
        self.assertLess(elapsed, BOUND)

    def test_unique_items_over_64_strings(self):
        found, elapsed = self.charged({"uniqueItems": True, "maxItems": 0}, ["x" * 60] * 64)
        self.assertEqual(found, ("complexity", ""))
        self.assertLess(elapsed, BOUND)

    def test_enum_of_512_members(self):
        found, elapsed = self.charged({"enum": list(range(512))}, 100000)
        self.assertEqual(found, ("complexity", ""))
        self.assertLess(elapsed, BOUND)


SCRUB_CASES = (
    ("eyJ repeated, one run", lambda: "eyJ" * (4 * MIB // 3), True, "[removed]"),
    ("eyJ runs of 1,800", lambda: ("eyJ" * 600 + " ") * (4 * MIB // 1801), False, "eyJeyJ"),
    (
        "JWT-like parts, runs of 2,000",
        lambda: (("eyJ" + "a" * 8 + ".") * 166 + " ") * (4 * MIB // 1993),
        True,
        "[secret removed] [secret removed]",
    ),
    (":/ runs of 2,000", lambda: (":/" * 1000 + " ") * (4 * MIB // 2001), False, ":/:/"),
    ("one 4 MiB run", lambda: "a" * (4 * MIB), True, "[removed]"),
    ("short words", lambda: "ab " * (4 * MIB // 3), False, "ab ab "),
    ("password: x", lambda: "password: x " * (4 * MIB // 12), True, "password: [removed] pass"),
    (
        "verification code is x",
        lambda: "verification code is x " * (4 * MIB // 23),
        True,
        "verification code is [removed] verification",
    ),
    ("xox runs", lambda: ("xox" * 600 + " ") * (4 * MIB // 1801), False, "xoxxox"),
    ("AKIA runs", lambda: ("AKIA" * 450 + " ") * (4 * MIB // 1801), True, "[secret removed] ["),
    (
        "BEGIN repeated",
        lambda: ("-" * 5 + "BEGIN RSA PRIVATE KEY" + "-" * 5 + " ") * (4 * MIB // 32),
        True,
        "[secret removed] [secret removed] [secret removed] [secret removed]",
    ),
    ("www. repeated", lambda: "www. " * (4 * MIB // 5), True, "[link removed] [link removed]"),
)


class ScrubBoundTest(unittest.TestCase):
    """12.3: the scrub over P2's twelve adversarial 4 MiB inputs (P2: at most 0.89 s)."""

    def test_twelve_adversarial_inputs(self):
        self.assertEqual(len(SCRUB_CASES), 12)
        for label, build, changed, start in SCRUB_CASES:
            text = build()
            self.assertGreaterEqual(len(text), 4 * MIB - 4096, label)
            started = time.perf_counter()
            scrubbed, found = MODEL.scrub(text)
            elapsed = time.perf_counter() - started
            with self.subTest(label):
                self.assertLess(elapsed, BOUND)
                self.assertEqual(found, changed)
                self.assertTrue(scrubbed.startswith(start), scrubbed[:80])
                self.assertEqual(scrubbed == text, not changed)
            del text, scrubbed


def json_escaped(secret):
    return "".join(f"\\u{ord(c):04x}" for c in secret).encode("ascii")


def percent_escaped(secret):
    return "".join(f"%{ord(c):02X}" for c in secret).encode("ascii")


def entities(secret):
    return "".join(f"&#{ord(c)};" for c in secret).encode("ascii")


class ReflectionBoundTest(unittest.TestCase):
    """7.12: the reflection check over 4 MiB in its four views (P2: at most 0.29 s)."""

    def scan(self, blob):
        started = time.perf_counter()
        name = MODEL.reflected([blob], SECRETS)
        return name, time.perf_counter() - started

    def test_p2_inputs(self):
        prefix = D.FAKE_ACCESS[:-1].encode("ascii")
        for label, blob in (
            ("plain text", b"lorem ipsum " * (4 * MIB // 12)),
            ("JSON escapes", b"\\u0041" * (4 * MIB // 6)),
            ("percent escapes", b"%41" * (4 * MIB // 3)),
            ("HTML entities", b"&#65;" * (4 * MIB // 5)),
            ("access-token prefix repeated", prefix * (4 * MIB // len(prefix))),
            ("all four views at once", b"\\u0041%41&#65; " * (4 * MIB // 16)),
        ):
            name, elapsed = self.scan(blob)
            with self.subTest(label):
                self.assertIsNone(name)
                self.assertLess(elapsed, BOUND)

    def test_an_echo_after_4_mib_is_found_in_each_view(self):
        filler = b"\\u0041%41&#65; " * (4 * MIB // 16)
        self.assertEqual(len(MODEL.views(filler)), 4)
        for credential, secret in SECRETS:
            for wrap in (str.encode, json_escaped, percent_escaped, entities):
                name, elapsed = self.scan(filler + wrap(secret))
                with self.subTest(credential=credential, wrapper=wrap.__name__):
                    self.assertEqual(name, credential)
                    self.assertLess(elapsed, BOUND)


class TokenBoundTest(unittest.TestCase):
    """8.3: the tokenizer over 64 KiB (P2: 0.008 s) and the action grammar over a 64 KiB
    description of P2/refusal_rules_21.py's adversarial clauses (P2: 0.103 s)."""

    def test_tokenizer(self):
        for label, text, count in (
            ("upper run", "A" * 65536, 1),
            ("lower run", "a" * 65536, 1),
            ("aA alternating", "aA" * 32768, 32769),
            ("AAb blocks", "AAb" * 21845, 43690),
            ("digits and letters", "a1" * 32768, 65536),
            ("separators", "-_" * 32768, 0),
            ("words", "word " * 13107, 13107),
        ):
            started = time.perf_counter()
            found = ADMIT.tokens(text)
            elapsed = time.perf_counter() - started
            with self.subTest(label):
                self.assertEqual(len(found), count)
                self.assertLess(elapsed, BOUND)

    def test_action_grammar(self):
        read = ADMIT.descriptor(D.tool("get_feed", "x"), 0)
        draft = ADMIT.descriptor(D.save_draft("x"), 0)
        for label, text, expected in (
            ("never/or", "never deletes or " * 3855, ([], [])),
            ("archives", "archives the email " * 3449, (["R2:archives", "R3:archives"],) * 2),
            ("labels", "labels and folders " * 3449, (["R2:labels", "R7:labels"], ["R2:labels"])),
            ("dots", ". " * 32768, ([], [])),
            ("words", "word " * 13107, ([], [])),
            ("passive", "is deleted " * 5957, (["R3:deleted"],) * 2),
            ("breaks", ", " * 32768, ([], [])),
            ("negators", "nothing " * 8192, ([], [])),
            ("relative", "that are archived " * 3640, ([], [])),
        ):
            self.assertGreaterEqual(len(text), 65520, label)
            for (category, descriptor), reasons in zip(
                (("read", read), ("draft", draft)), expected
            ):
                started = time.perf_counter()
                found = ADMIT.admission(descriptor._replace(description=text), category, True)
                elapsed = time.perf_counter() - started
                with self.subTest(label=label, category=category):
                    self.assertEqual(found, ("refused" if reasons else "ok", reasons))
                    self.assertLess(elapsed, BOUND)

    def test_clauses_over_unicode_stops_and_breaks(self):
        stops = "".join(map(chr, (0x61B, 0x61F, 0x6D4, 0x589, 0x964, 0x965, 0x1362, 0x1803)))
        stops += "".join(map(chr, (0x203D, 0x2E2E, 0x3002, 0xFF0E, 0xFE52, 0xFF1B, 0xFE54)))
        stops += "".join(map(chr, (0xFF1A, 0xFF01, 0xFF1F, 0x2026)))
        breaks = ",()[]{}" + "".join(map(chr, (0x60C, 0x2013, 0x2014, 0x2015, 0x3001)))
        for label, unit, clauses, words in (
            ("stops", "".join("a" + c for c in stops), 32768, 32768),
            ("breaks", "".join("a" + c for c in breaks), 1, 65535),
            ("dashes", "a - b -- ", 1, 29127),
            ("only stops", stops, 0, 0),
            ("only breaks", breaks, 0, 0),
        ):
            text = (unit * (65536 // len(unit) + 1))[:65536]
            started = time.perf_counter()
            found = ADMIT.clauses(text)
            elapsed = time.perf_counter() - started
            with self.subTest(label):
                self.assertEqual((len(found), sum(map(len, found))), (clauses, words))
                self.assertLess(elapsed, BOUND)


class WindowBoundTest(unittest.TestCase):
    """7.12: MODEL.windowed over a 64 KiB output line against secrets of 16,384, 600 and 64
    characters; any 16-character window of a secret in a line is a reflection."""

    def test_windows(self):
        for size in (16384, 600, 64):
            secret = (D.FAKE_REFRESH * (size // len(D.FAKE_REFRESH) + 1))[:size]
            near = "|".join(secret[at : at + 15] for at in range(0, size - 15, 7))
            line = "|".join([near] * (65536 // len(near) + 1))[:65536]
            for text, expected in ((line, None), (line[:-16] + secret[-16:], "refresh_token")):
                started = time.perf_counter()
                found = MODEL.windowed([text], [("refresh_token", secret)])
                elapsed = time.perf_counter() - started
                with self.subTest(size=size, expected=expected):
                    self.assertEqual((len(text), found), (65536, expected))
                    self.assertLess(elapsed, BOUND)


class DeadlineCheckTest(unittest.TestCase):
    """9.5 and 12.3: validation checks the deadline every 1,024 steps, the scrub every 4,096
    runs; with the script's own deadline check and an injected clock, both stop."""

    def items(self, count, check):
        schema = {"type": "object", "properties": {"a": {"type": "array", "items": {}}}}
        schema["properties"]["a"]["items"] = {"type": "integer"}
        # 3 steps, then 2 per element: the element visited and its node checked.
        SCHEMAS.validate(SCHEMAS.admit(schema), {"a": [1] * count}, check)

    def test_validation_checks_every_1024_steps(self):
        for count, expected in ((510, 0), (511, 1), (1022, 1), (1023, 2), (5119, 10)):
            calls, check = counter()
            self.items(count, check)
            self.assertEqual(len(calls), expected, count)
        self.items(1022, counter(raise_on=2)[1])
        with self.assertRaises(Overtime):
            self.items(1023, counter(raise_on=2)[1])

    def test_scrub_checks_every_4096_runs(self):
        for runs, expected in ((4096, 0), (4097, 1), (8192, 1), (8193, 2), (40961, 10)):
            calls, check = counter()
            MODEL.scrub(words(runs), check)
            self.assertEqual(len(calls), expected, runs)
        MODEL.scrub(words(8192), counter(raise_on=2)[1])
        with self.assertRaises(Overtime):
            MODEL.scrub(words(8193), counter(raise_on=2)[1])

    def test_the_script_deadline_check_with_an_injected_clock(self):
        clock = N.FakeClock(start=0.0, step=1.0)
        check = READ.deadline_check(types.SimpleNamespace(clock=clock, deadline=5.0))
        with self.assertRaises(READ.Failure) as stopped:
            self.items(5000, check)
        self.assertEqual((stopped.exception.code, clock.now), ("deadline_exceeded", 7.0))
        clock = N.FakeClock(start=0.0, step=1.0)
        check = READ.deadline_check(types.SimpleNamespace(clock=clock, deadline=2.0))
        with self.assertRaises(READ.Failure) as stopped:
            MODEL.scrub(words(5 * 4096 + 1), check)
        self.assertEqual((stopped.exception.code, clock.now), ("deadline_exceeded", 4.0))


class ArmedClock:
    """A fake clock that passes the command's deadline a fixed number of calls after the
    tools/list request reached getresponse, so that it runs out inside validation."""

    def __init__(self, after):
        self.now, self.after, self.armed, self.calls = 1000.0, after, None, 0

    def __call__(self):
        self.calls += 1
        late = self.armed is not None and self.calls - self.armed > self.after
        return self.now + (1000.0 if late else 0.0)

    def arm(self, entry):
        if self.armed is None and b'"tools/list"' in (entry.get("body") or b""):
            self.armed = self.calls


class ReadDeadlineTest(ScriptTestCase):
    """A read whose deadline passes inside the schema check stops there: deadline_exceeded,
    no tools/call, nothing written but the token lock."""

    def test_deadline_inside_validation(self):
        tool = D.tool("search_emails", "Search emails.", {"query": {"type": "string"}})
        tool["inputSchema"] = dict(fanout({"type": "string"}), title="search_emailsArguments")
        tool["inputSchema"]["properties"] = {"query": tool["inputSchema"]["properties"]["x"]}
        self.activate("search_emails", keys=("query",), tools=[tool])
        clock = ArmedClock(100)
        steps = N.session_steps([tool]) + [N.deleted()]
        network = N.FakeNetwork(*steps, hooks={"getresponse": clock.arm}, clock=clock)
        argv = ["read", "--tool=search_emails", '--args={"query":1}']
        result = self.run_read(argv, network=network, clock=clock)
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(
            network.methods(), ["initialize", "notifications/initialized", "tools/list"]
        )
        self.assertGreater(clock.calls - clock.armed, 100)


if __name__ == "__main__":
    unittest.main()
