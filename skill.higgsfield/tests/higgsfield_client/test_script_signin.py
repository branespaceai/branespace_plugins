"""The user's own terminal words of design 5.6 and 7.8: signin's exact dialog (the Linux at-rest
line only for the Secret Service), hidden input that refuses an echoing fallback, spaces and
tabs stripped, key_format before any request, the verification read with the candidate key (404
accepted, 401 key_rejected, a reflected key credential_reflected without a marker, any other
status signin_unverified, transport failures kept), the typed yes and the replace prompt, the
store() outcomes as store_failed with their reason, key_not_rotated before any request and the
marker removed only after a different key is saved; signout; caps shown and set; and the
self-check facts that hf_terminal.py runs on Windows, where PWD is not required.
"""

import getpass
import json
import os
import ssl
import stat
import sys
import types
import unittest
import warnings
from unittest import mock

from higgsfield_harness import fakes_net as net, fakes_store as stores, support as S

INTRO = "Higgsfield API key sign-in for the Branespace Higgsfield skill."
CONSOLE = "Create a key in the Higgsfield API console (https://open.higgsfield.ai, API keys)."
LINUX = (
    "On Linux the key is encrypted on disk only when the collection has a password; see setup.md."
)
CHECKING = "Checking the key with one status read of a request that does not exist (no charge)..."
ACCEPTED = "Higgsfield accepted the key."
VERIFIED = "404 for a request that does not exist"
NAMES = {"keychain": "the login Keychain", "secret_service": "the Secret Service"}
NAMES["credential_manager"] = "Windows Credential Manager"
USER_WORDS = ("signin", "signout", "caps", "resolve")
SINCE = "2026-10-14T12:00:00Z"  # S.WALL minus 24 hours
GOOD = types.SimpleNamespace(isolated=1, no_site=1, optimize=0)


def dialog(kind="keychain", present=False, verified=True):
    """The exact lines of 5.6 for a store kind, through the save prompt."""
    name = NAMES[kind]
    lines = [INTRO, "The key is saved in " + name + " on this computer, never in a file.", CONSOLE]
    lines += [LINUX] if kind == "secret_service" else []
    lines += ["Key ID (input hidden):", "Key secret (input hidden):", CHECKING]
    if verified:
        lines.append(ACCEPTED)
        if present:
            lines.append(
                "A Higgsfield key is already saved in " + name + ". Type yes to replace it:"
            )
        else:
            lines.append("Save it in " + name + "? Type yes:")
    return lines


class TerminalCase(S.ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.empty = stores.FakeVault(self.vaults.Refused)

    def said_lines(self):
        return [line.rstrip() for line in self.said]

    def signin(
        self, *steps, key=(S.FAKE_KEY_ID, S.FAKE_SECRET), answers=("yes",), vault=None, **hooks
    ):
        """signin from a plain folder: the typed key in the secret hook, the answers in ask."""
        self.hidden[:] = list(key)
        self.answers[:] = list(answers)
        steps = steps or (net.error_reply(404),)
        return self.run_script("terminal", ["signin"], *steps, vault=vault or self.empty, **hooks)

    def stored(self, vault):
        return [call[1] for call in vault.calls if isinstance(call, tuple) and call[0] == "store"]

    def mark(self, key_id=S.FAKE_KEY_ID, credential="key_secret"):
        """reflected.json as a hit with key_id in use writes it."""
        key = self.make_state()
        state = self.store.open_state(str(self.root), False)
        try:
            self.store.lock_state(state, "2026-10-15T11:00:00Z")
            key_fp = self.model.key_fp(key, key_id)
            self.store.write_marker(state, "2026-10-15T11:00:00Z", credential, key_fp)
        finally:
            state.close()
        return self.root / "reflected.json"


class DialogTests(TerminalCase):
    """5.6: the exact lines, hidden input, and the key read only through the secret hook."""

    def test_the_dialog_of_a_new_key_in_the_login_keychain(self):
        result = self.signin()
        self.assertEqual(
            self.assertOk(result),
            {"saved": True, "store": "keychain", "replaced": False, "verified": VERIFIED},
        )
        self.assertEqual(self.said_lines(), dialog())
        self.assertEqual(
            self.empty.calls, ["probe", ("store", self.model.encode(S.FAKE_KEY_ID, S.FAKE_SECRET))]
        )
        self.assertEqual(result[0], 0)

    def test_the_linux_line_comes_only_for_the_secret_service(self):
        vault = stores.FakeVault(self.vaults.Refused, kind="secret_service")
        data = self.assertOk(self.signin(vault=vault))
        self.assertEqual(
            (data["store"], self.said_lines()), ("secret_service", dialog("secret_service"))
        )
        self.assertEqual(self.said_lines().index(LINUX), 3, "before the first prompt")

    def test_windows_names_its_credential_manager_without_the_linux_line(self):
        vault = stores.FakeVault(self.vaults.Refused, kind="credential_manager")
        data = self.assertOk(self.signin(vault=vault))
        self.assertEqual(
            (data["store"], self.said_lines()), ("credential_manager", dialog("credential_manager"))
        )
        self.assertNotIn(LINUX, self.said_lines())

    def test_both_values_are_read_hidden_and_only_once(self):
        self.signin()
        self.assertEqual(self.hidden, [], "the key ID and the secret came through the secret hook")
        prompts = [line for line in self.said_lines() if line.endswith(":")]
        self.assertEqual(prompts[:2], ["Key ID (input hidden):", "Key secret (input hidden):"])
        self.assertEqual(self.answers, [], "one typed answer: the yes")

    def test_an_echoing_fallback_or_no_input_is_input_invalid(self):
        for failure in (getpass.GetPassWarning("echo"), EOFError(), OSError("no tty")):
            for key in ((failure, S.FAKE_SECRET), (S.FAKE_KEY_ID, failure)):
                self.said[:] = []
                code, envelope, network, _ = self.signin(key=key, allowed=[])
                self.assertEqual((code, envelope["error"]["code"]), (2, "input_invalid"), failure)
                self.assertEqual((network.requests, self.stored(self.empty)), ([], []))
                self.assertNotIn(CHECKING, self.said_lines())

    def test_the_real_secret_reader_refuses_a_fallback_that_would_echo(self):
        seen = []

        def echoing(prompt, stream=None):
            seen.append(stream)
            warnings.warn(
                "Can not control echo on the terminal.", getpass.GetPassWarning, stacklevel=2
            )
            return S.FAKE_SECRET

        with mock.patch.object(getpass, "getpass", echoing):
            with self.assertRaises(getpass.GetPassWarning):
                self.terminal.terminal_secret("Key ID (input hidden): ")
            result = self.run_script(
                "terminal", ["signin"], secret=self.terminal.terminal_secret, vault=self.empty
            )
        self.assertError(result, "input_invalid", 2)
        self.assertIs(seen[0], sys.stderr, "the prompt goes to stderr")
        self.assertEqual(result[2].requests, [])

    def test_spaces_and_tabs_around_the_values_are_stripped(self):
        key = (" \t" + S.FAKE_KEY_ID + "\t ", "  " + S.FAKE_SECRET + " \t")
        result = self.signin(key=key)
        self.assertOk(result)
        self.assertEqual(self.stored(self.empty), [self.model.encode(S.FAKE_KEY_ID, S.FAKE_SECRET)])
        self.assertEqual(
            result[2].requests[0]["headers"]["Authorization"],
            "Key " + S.FAKE_KEY_ID + ":" + S.FAKE_SECRET,
        )

    def test_a_space_inside_a_value_is_key_format(self):
        result = self.signin(key=("fake key id 12345", S.FAKE_SECRET), allowed=[])
        self.assertError(result, "key_format", 2)
        self.assertEqual(result[1]["error"]["rule"], "key_id")


class KeyFormatTests(TerminalCase):
    """5.6 step 3: key_format with its rule before any request or store call; never echoed."""

    def test_a_bad_key_id_is_refused_before_any_request(self):
        for key_id in ("short", "i" * 257, "fake:key:id-1234", S.TAILS[0] + chr(0xE9)):
            self.said[:] = []
            code, envelope, network, text = self.signin(key=(key_id, S.FAKE_SECRET), allowed=[])
            self.assertEqual(
                (code, envelope["error"]["code"], envelope["error"]["rule"]),
                (2, "key_format", "key_id"),
            )
            self.assertEqual((network.requests, self.empty.calls), ([], []))
            self.assertNotIn(key_id, text)
            self.assertEqual(self.said_lines(), dialog(verified=False)[:-1])

    def test_a_bad_secret_is_refused_before_any_request(self):
        for secret in (
            "short-secret",
            "s" * 1025,
            S.TAILS[1] + ":" + S.TAILS[1],
            S.TAILS[1] + "\x7f",
        ):
            code, envelope, network, text = self.signin(key=(S.FAKE_KEY_ID, secret), allowed=[])
            self.assertEqual((code, envelope["error"]["rule"]), (2, "key_secret"))
            self.assertEqual((network.requests, self.empty.calls), ([], []))
            self.assertNotIn(secret, text)

    def test_the_error_carries_only_the_rule(self):
        result = self.signin(key=("short", "short"), allowed=[])
        self.assertEqual(sorted(result[1]["error"]), ["code", "message", "rule"])
        self.assertEqual(result[1]["calls"], [])


class VerificationTests(TerminalCase):
    """5.6 step 5: GET /requests/<uuid4>/status with the candidate key; only 404 is accepted."""

    def test_the_verification_read_uses_the_candidate_key(self):
        result = self.signin(
            key=(S.OTHER_KEY_ID, S.OTHER_SECRET),
            vault=stores.FakeVault(self.vaults.Refused, self.value),
        )
        self.assertOk(result)
        request = result[2].requests[0]
        self.assertEqual(
            (request["host"], request["method"], request["body"]),
            ("api.higgsfield.ai", "GET", None),
        )
        self.assertRegex(
            request["target"],
            r"\A/requests/[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}/status\Z",
        )
        self.assertEqual(
            request["headers"]["Authorization"], "Key " + S.OTHER_KEY_ID + ":" + S.OTHER_SECRET
        )
        self.assertEqual(
            result[1]["calls"],
            [{"endpoint": "GET /requests/{id}/status", "status": 404, "prompt": None}],
        )

    def test_every_sign_in_reads_a_fresh_random_request(self):
        targets = []
        for _ in range(3):
            targets.append(
                self.signin(vault=stores.FakeVault(self.vaults.Refused))[2].requests[0]["target"]
            )
        self.assertEqual(len(set(targets)), 3)
        self.assertNotIn(S.IDEMPOTENCY, " ".join(targets), "not the uuid hook of generate")

    def test_401_is_key_rejected_and_nothing_is_saved(self):
        code, envelope, _, _ = self.signin(net.error_reply(401, correlation="corr-401"), allowed=[])
        error = envelope["error"]
        self.assertEqual((code, error["code"], error["http_status"]), (4, "key_rejected", 401))
        self.assertEqual(error["correlation_id"], "corr-401")
        self.assertEqual(self.empty.calls, [], "no probe and no store")
        self.assertEqual(self.said_lines()[-1], CHECKING)

    def test_200_is_signin_unverified_and_nothing_is_saved(self):
        for reply in (net.json_reply({}), net.status_reply(S.REQUEST_ID)):
            code, envelope, _, _ = self.signin(reply, allowed=[])
            self.assertEqual(
                (code, envelope["error"]["code"], envelope["error"]["http_status"]),
                (8, "signin_unverified", 200),
            )
            self.assertEqual(self.stored(self.empty), [])

    def test_any_other_status_is_signin_unverified(self):
        for status in (201, 302, 400, 403, 422, 429, 500, 503):
            code, envelope, _, _ = self.signin(net.error_reply(status), allowed=[])
            error = envelope["error"]
            self.assertEqual(
                (code, error["code"], error["http_status"]), (8, "signin_unverified", status)
            )
            self.assertEqual(sorted(error), ["code", "http_status", "message"])
        self.assertEqual(self.empty.calls, [])

    def test_transport_failures_keep_their_own_codes(self):
        cases = [(net.Phase("connect", OSError("unreachable")), "network_error")]
        cases += [(net.Phase("connect", ssl.SSLError(1, "certificate")), "tls_failed")]
        cases += [(net.Phase("getresponse", ConnectionResetError()), "network_error")]
        for step, code in cases:
            result = self.signin(step, allowed=[])
            self.assertError(result, code, 8)
        clock = net.FakeClock(step=80)
        result = self.signin(net.error_reply(404), clock=clock, allowed=[])
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(self.empty.calls, [])

    def test_a_reply_that_holds_the_candidate_key_saves_nothing_and_writes_no_marker(self):
        self.make_state()
        replies = [
            net.error_reply(404, detail="key " + S.FAKE_SECRET),
            net.error_reply(404, correlation=S.FAKE_KEY_ID),
        ]
        replies += [net.error_reply(401, detail=S.FAKE_KEY_ID + ":" + S.FAKE_SECRET)]
        for reply, credential in zip(replies, ("key_secret", "key_id", "key_id")):
            code, envelope, _, _ = self.signin(reply)
            self.assertEqual((code, envelope["error"]["code"]), (4, "credential_reflected"))
            self.assertEqual(envelope["error"]["credential"], credential)
            self.assertEqual(self.stored(self.empty), [])
            self.assertFalse((self.root / "reflected.json").exists(), "the candidate is not in use")


class SaveTests(TerminalCase):
    """5.6 steps 6 and 7: probe, the typed yes or the replace prompt, then store()."""

    def test_only_a_typed_yes_saves(self):
        for typed in ("no", "YES", "Yes", "", " yes", "yes ", "y", "yes please"):
            self.said[:] = []
            code, envelope, _, _ = self.signin(answers=(typed,), allowed=[])
            self.assertEqual((code, envelope["error"]["code"]), (2, "input_invalid"), typed)
            self.assertEqual(
                self.empty.calls[-1:], ["probe"], "asked after the probe, nothing stored"
            )
            self.assertEqual(self.said_lines()[-1], "Save it in the login Keychain? Type yes:")

    def test_no_answer_or_a_closed_terminal_is_input_invalid(self):
        def closed():
            raise EOFError()

        for typed in (lambda: None, closed):
            result = self.signin(answers=(typed,), allowed=[])
            self.assertError(result, "input_invalid", 2)
        self.assertEqual(self.stored(self.empty), [])

    def test_a_saved_key_is_replaced_only_after_the_typed_yes(self):
        vault = stores.FakeVault(self.vaults.Refused, self.value)
        for typed in ("no", "", "replace"):
            result = self.signin(
                key=(S.OTHER_KEY_ID, S.OTHER_SECRET), answers=(typed,), vault=vault, allowed=[]
            )
            self.assertError(result, "input_invalid", 2)
            self.assertEqual((self.stored(vault), vault.value), ([], self.value), typed)
        self.said[:] = []
        result = self.signin(key=(S.OTHER_KEY_ID, S.OTHER_SECRET), vault=vault)
        self.assertEqual(self.assertOk(result)["replaced"], True)
        self.assertEqual(self.said_lines(), dialog(present=True))
        self.assertEqual(vault.value, self.model.encode(S.OTHER_KEY_ID, S.OTHER_SECRET))

    def test_an_item_this_skill_did_not_write_is_offered_for_replacement(self):
        vault = stores.FakeVault(self.vaults.Refused, probe=("unreadable", None))
        self.assertEqual(self.assertOk(self.signin(vault=vault))["replaced"], True)
        self.assertEqual(self.said_lines()[-1], dialog(present=True)[-1])

    def test_a_probe_that_cannot_tell_refuses_before_the_prompt(self):
        cases = (
            (("locked", "keychain"), "store_locked", "keychain"),
            (("ambiguous", None), "store_ambiguous", None),
        )
        cases += ((("unavailable", "timeout"), "store_unavailable", "timeout"),)
        for found, code, reason in cases:
            vault = stores.FakeVault(self.vaults.Refused, probe=found)
            self.answers[:] = []
            result = self.signin(vault=vault, answers=(), allowed=[])
            self.assertError(result, code, 3)
            self.assertEqual(result[1]["error"].get("reason"), reason)
            self.assertEqual(self.stored(vault), [])

    def test_the_store_outcomes_are_store_failed_with_their_reason(self):
        refused = self.vaults.Refused
        for reason in ("unchanged", "removed", "failed"):
            self.said[:] = []
            vault = stores.FakeVault(refused, store=refused("failed", reason))
            code, envelope, _, _ = self.signin(vault=vault, allowed=[])
            self.assertEqual(
                (code, envelope["error"]["code"], envelope["error"]["reason"]),
                (3, "store_failed", reason),
            )
            again = [line for line in self.said_lines() if "run signin again" in line]
            self.assertEqual(len(again), 1 if reason == "removed" else 0, reason)
            self.assertEqual(self.said_lines()[: len(dialog())], dialog())

    def test_a_store_that_cannot_write_keeps_its_reason(self):
        refused = self.vaults.Refused
        cases = (
            (refused("unavailable", "line_too_long"), "store_unavailable"),
            (refused("locked", "collection"), "store_locked"),
        )
        for error, code in cases:
            result = self.signin(vault=stores.FakeVault(refused, store=error), allowed=[])
            self.assertError(result, code, 3)
            self.assertEqual(result[1]["error"]["reason"], error.reason)

    def test_the_saved_value_is_the_encoded_key(self):
        self.signin(key=(S.OTHER_KEY_ID, S.OTHER_SECRET))
        self.assertEqual(
            self.stored(self.empty), [self.model.encode(S.OTHER_KEY_ID, S.OTHER_SECRET)]
        )
        self.assertEqual(self.model.decode(self.empty.value), (S.OTHER_KEY_ID, S.OTHER_SECRET))
        self.assertEqual(self.empty.items[0][0].service, "ai.branespace.skill.higgsfield")


class RotationTests(TerminalCase):
    """5.6 steps 4 and 8: the key a reply held must be rotated; the marker goes with a new key."""

    def test_the_same_key_is_key_not_rotated_before_any_request(self):
        marker = self.mark()
        before = marker.read_bytes()
        for secret in (S.FAKE_SECRET, S.OTHER_SECRET):
            code, envelope, network, _ = self.signin(key=(S.FAKE_KEY_ID, secret))
            self.assertEqual(
                (code, envelope["error"]["code"]), (2, "key_not_rotated"), "the key ID decides"
            )
            self.assertEqual((network.requests, self.empty.calls), ([], []))
            self.assertNotIn(CHECKING, self.said_lines())
        self.assertEqual(marker.read_bytes(), before, "the marker stays")

    def test_a_different_key_is_saved_and_removes_the_marker(self):
        marker = self.mark()
        result = self.signin(key=(S.OTHER_KEY_ID, S.OTHER_SECRET))
        self.assertOk(result)
        self.assertFalse(marker.exists())
        self.assertEqual(
            self.stored(self.empty), [self.model.encode(S.OTHER_KEY_ID, S.OTHER_SECRET)]
        )

    def test_the_marker_stays_when_the_new_key_is_not_saved(self):
        marker = self.mark()
        refused = self.vaults.Refused
        for vault, answers in (
            (stores.FakeVault(refused, store=refused("failed", "removed")), ("yes",)),
            (self.empty, ("no",)),
        ):
            self.signin(key=(S.OTHER_KEY_ID, S.OTHER_SECRET), vault=vault, answers=answers)
            self.assertTrue(marker.exists())
        self.signin(net.error_reply(401), key=(S.OTHER_KEY_ID, S.OTHER_SECRET))
        self.assertTrue(marker.exists())

    def test_a_marker_of_another_key_is_no_rotation_refusal(self):
        self.mark(key_id=S.OTHER_KEY_ID)
        self.assertOk(self.signin(key=(S.FAKE_KEY_ID, S.FAKE_SECRET)))
        self.assertFalse((self.root / "reflected.json").exists())


class TerminalRuleTests(TerminalCase):
    """signin, signout and caps need the user's terminal; on Windows PWD is not needed (M018)."""

    def test_the_terminal_words_refuse_before_the_store(self):
        for argv in (["signin"], ["signout"], ["caps"], ["caps", "--images=1", "--videos=1"]):
            for hooks in (
                {"terminal": lambda: False},
                {"pwd": None},
                self.turns[0].hooks("hf_terminal.py"),
            ):
                result = self.run_script("terminal", argv, vault=self.empty, allowed=[], **hooks)
                self.assertError(result, "terminal_required", 2)
                self.assertEqual((self.empty.items, self.said), ([], []))

    def test_signin_on_windows_needs_no_pwd(self):
        data = self.assertOk(self.signin(nt=True, pwd=None))
        self.assertEqual(data["saved"], True)
        result = self.signin(
            nt=True, pwd=None, cwd="C:\\Users\\T\\agent-session-workspaces\\x\\work", allowed=[]
        )
        self.assertError(result, "terminal_required", 2)

    def test_the_self_check_accepts_windows_for_hf_terminal_only(self):
        rest, terminal = self.rest, self.terminal
        self.assertEqual(terminal.PROGRAM.platforms, ("posix", "nt"))
        place = (terminal.NAME, terminal.WORDS, (), terminal.USER_WORDS, terminal.PROGRAM.platforms)
        probe = {"flags": GOOD, "environ": {}, "version": (3, 9, 6), "os_name": "nt"}
        probe["dont_write_bytecode"] = True
        for word in USER_WORDS:
            self.assertIsNone(
                rest.self_check(
                    [word],
                    place,
                    str(self.temp),
                    "C:\\x\\hf_terminal.py",
                    lambda: True,
                    None,
                    probe,
                )
            )
        for name in ("review", "write"):
            module = self.script(name)
            agent = (module.NAME, module.WORDS, module.TURN_WORDS, (), module.PROGRAM.platforms)
            found = rest.self_check(
                [module.WORDS[0]], agent, str(self.temp), "x", lambda: True, None, probe
            )
            self.assertEqual(found.code, "unsupported_platform", name)
        agent = (rest.NAME, tuple(rest.FORMS), rest.TURN_WORDS, (), rest.PLATFORMS)
        self.assertEqual(
            rest.self_check(["check"], agent, "/", "x", bool, None, probe).code,
            "unsupported_platform",
        )

    def test_windows_terminal_words_do_not_require_pwd(self):
        place = (self.terminal.NAME, self.terminal.WORDS, (), USER_WORDS, ("posix", "nt"))
        probe = {"flags": GOOD, "environ": {}, "version": (3, 9, 6), "os_name": "nt"}
        probe["dont_write_bytecode"] = True
        for named in (None, "", "D:\\elsewhere"):
            for word in USER_WORDS:
                found = self.rest.self_check(
                    [word],
                    place,
                    "C:\\Users\\T",
                    "C:\\x\\hf_terminal.py",
                    lambda: True,
                    named,
                    probe,
                )
                self.assertIsNone(found, (word, named))
        posix = dict(probe, os_name="posix", environ={"HOME": "/h"}, home="/h")
        found = self.rest.self_check(
            ["signin"], place, str(self.temp), "/x/hf_terminal.py", lambda: True, None, posix
        )
        self.assertEqual(found.code, "terminal_required", "POSIX still needs PWD")


class SignoutTests(TerminalCase):
    """5.6: probe, the typed yes, delete, probe missing; the unresolved note."""

    def signout(self, vault, answers=("yes",), **hooks):
        self.answers[:] = list(answers)
        return self.run_script("terminal", ["signout"], vault=vault, **hooks)

    def test_signout_deletes_after_the_typed_yes(self):
        vault = stores.FakeVault(self.vaults.Refused, self.value)
        data = self.assertOk(self.signout(vault))
        self.assertEqual(data, {"deleted": True, "store": "keychain", "unresolved": 0})
        self.assertEqual(vault.calls, ["probe", "delete", "probe"])
        self.assertEqual(
            self.said_lines(),
            ["Type yes to delete the saved Higgsfield key from the login Keychain:"],
        )

    def test_signout_without_a_saved_key_asks_nothing(self):
        data = self.assertOk(self.signout(self.empty, answers=()))
        self.assertEqual(
            (data, self.said, self.empty.calls),
            ({"deleted": False, "store": "keychain", "unresolved": 0}, [], ["probe"]),
        )

    def test_signout_needs_the_typed_yes(self):
        for typed in ("no", "", "YES"):
            vault = stores.FakeVault(self.vaults.Refused, self.value)
            self.assertError(self.signout(vault, answers=(typed,), allowed=[]), "input_invalid", 2)
            self.assertEqual(vault.calls, ["probe"], typed)

    def test_a_key_still_there_after_the_delete_is_store_failed(self):
        vault = stores.FakeVault(self.vaults.Refused, self.value, after_delete=self.value)
        result = self.signout(vault)
        self.assertError(result, "store_failed", 3)
        self.assertEqual(
            (result[1]["error"]["reason"], vault.calls), ("failed", ["probe", "delete", "probe"])
        )

    def test_store_refusals_of_signout(self):
        refused = self.vaults.Refused
        result = self.signout(stores.FakeVault(refused, self.value, probe=("locked", "keychain")))
        self.assertError(result, "store_locked", 3)
        result = self.signout(
            stores.FakeVault(refused, self.value, delete=refused("failed", "failed"))
        )
        self.assertError(result, "store_failed", 3)
        vault = stores.FakeVault(refused, probe=[("unreadable", None), ("missing", None)])
        self.assertEqual(
            self.assertOk(self.signout(vault))["deleted"], True, "a foreign item may go too"
        )

    def test_the_unresolved_note(self):
        data, tail = self.estimated()
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.error_reply(500))
        self.assertError(result, "outcome_unknown", 5)
        self.said[:] = []
        data = self.assertOk(self.signout(stores.FakeVault(self.vaults.Refused, self.value)))
        self.assertEqual(data["unresolved"], 1)
        notes = [
            line for line in self.said_lines() if "status, save and resolve need a key" in line
        ]
        self.assertEqual(len(notes), 1)
        self.assertTrue(notes[0].startswith("1 "))


class CapsTests(TerminalCase):
    """7.8: the counts of the last 24 hours and the caps; new caps after a typed yes, durably."""

    def caps(self, *options, answers=("yes",), **hooks):
        self.answers[:] = list(answers)
        return self.run_script("terminal", ["caps"] + list(options), **hooks)

    def caps_file(self):
        return json.loads((self.root / "caps.json").read_text(encoding="ascii"))

    def test_caps_shows_the_window_and_asks_nothing(self):
        data = self.assertOk(self.caps(answers=()))
        expected = {
            "since": SINCE,
            "images": {"used": 0, "cap": 10},
            "videos": {"used": 0, "cap": 2},
        }
        self.assertEqual(data, expected)
        line = "Caps for the last 24 hours (since " + SINCE + "): images 0 of 10, videos 0 of 2."
        self.assertEqual(self.said_lines(), [line])
        self.assertFalse((self.root / "caps.json").exists())

    def test_new_caps_are_saved_after_the_typed_yes(self):
        result = self.caps("--images=5", "--videos=1")
        data = self.assertOk(result)
        self.assertEqual(
            (data["saved"], data["images"]["cap"], data["videos"]["cap"]), (True, 5, 1)
        )
        prompt = "New caps: images 5, videos 1. Type yes to save:"
        self.assertEqual(self.said_lines()[1:], [prompt])
        found = self.caps_file()
        self.assertEqual(
            found,
            {
                "schema": "branespace.skill.higgsfield.caps.v1",
                "images": 5,
                "videos": 1,
                "updated": "2026-10-15T12:00:00Z",
            },
        )
        info = os.lstat(str(self.root / "caps.json"))
        self.assertEqual((stat.S_IMODE(info.st_mode), info.st_nlink), (0o600, 1))
        self.assertFalse((self.root / ".caps.json.tmp").exists())

    def test_saved_caps_are_shown_next_time(self):
        self.caps("--images=3", "--videos=0")
        self.said[:] = []
        data = self.assertOk(self.caps(answers=()))
        self.assertEqual((data["images"]["cap"], data["videos"]["cap"]), (3, 0))
        self.assertEqual(
            self.said_lines(),
            ["Caps for the last 24 hours (since " + SINCE + "): images 0 of 3, videos 0 of 0."],
        )

    def test_the_bounds_are_0_to_50_images_and_0_to_10_videos(self):
        for images, videos in (("0", "0"), ("50", "10")):
            data = self.assertOk(self.caps("--images=" + images, "--videos=" + videos))
            self.assertEqual(
                (data["images"]["cap"], data["videos"]["cap"]), (int(images), int(videos))
            )
        for options, option, rule in (
            (("--images=51", "--videos=1"), "images", "range"),
            (("--images=1", "--videos=11"), "videos", "range"),
        ):
            result = self.caps(*options, allowed=[])
            self.assertError(result, "bad_arguments", 2)
            self.assertEqual(
                (result[1]["error"]["option"], result[1]["error"]["rule"]), (option, rule)
            )
        self.assertEqual(self.caps_file()["images"], 50, "the refused values changed nothing")

    def test_without_the_typed_yes_nothing_is_saved(self):
        for typed in ("no", "", "YES"):
            result = self.caps("--images=5", "--videos=1", answers=(typed,))
            self.assertError(result, "input_invalid", 2)
            self.assertFalse((self.root / "caps.json").exists(), typed)

    def test_the_window_counts_a_generation_of_the_last_24_hours(self):
        self.submitted_receipt()
        data = self.assertOk(self.caps(answers=()))
        self.assertEqual(
            (data["images"], data["videos"]), ({"used": 1, "cap": 10}, {"used": 0, "cap": 2})
        )


if __name__ == "__main__":
    unittest.main()
