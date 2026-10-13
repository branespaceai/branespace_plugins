"""The link ceremony against the fake signal-cli; the page and QR renderer are injected."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from signal_channel import signal_cli
from signal_channel.linking import LinkPage, qr_document, run_link, status_document
from signal_channel.qr import QrUnavailable
from signal_channel.rpc import RpcClient
from tests.doubles import ACI, NUMBER, URI, isolated_state, script

PNG = "data:image/png;base64," + "A" * 128


class Page:
    def __init__(self, *, opens=True, locked=False):
        self.shown, self.opened, self._opens, self._locked = [], 0, opens, locked

    def show(self, document):
        if self._locked and self.shown:
            # Windows cannot replace a file that a browser still holds open.
            raise PermissionError(13, "sharing violation")
        self.shown.append(document)

    def open(self):
        self.opened += 1
        return self._opens


class LinkTests(unittest.TestCase):
    def link(self, *, render=lambda uri: PNG, page=None, seconds=20, **behavior):
        state = isolated_state()
        state.__enter__()
        self.addCleanup(state.__exit__, None, None, None)
        cli, _ = signal_cli.find()
        data = Path(tempfile.mkdtemp())
        script(data, **behavior)
        client = RpcClient(
            signal_cli.link_command(cli, data),
            cwd=str(data),
            env=signal_cli.environment(cli.executable),
            notifications=frozenset(),
        )
        client.open()
        self.addCleanup(client.close, grace=0.5)
        page = page or Page()
        rendered = []

        def draw(uri):
            rendered.append(uri)
            return render(uri)

        return run_link(client, page, render=draw, seconds=seconds), page, rendered

    def test_a_scanned_code_links_exactly_the_reported_account(self):
        outcome, page, rendered = self.link()
        self.assertEqual(
            (outcome["state"], outcome["aci"], outcome["number"]), ("completed", ACI, NUMBER)
        )
        self.assertEqual(rendered, [URI])
        self.assertIn(PNG, page.shown[0])
        self.assertIn("Signal linked", page.shown[-1])
        self.assertIn("Linked devices lists Branespace", outcome["message"])
        self.assertNotIn(URI, outcome["message"])

    def test_a_page_the_browser_holds_open_never_changes_the_outcome(self):
        for behavior, state in (
            ("ok", "completed"),
            ("refused", "failed"),
            ("error_after_store", "outcome_unknown"),
            ("exit", "outcome_unknown"),
        ):
            with self.subTest(behavior=behavior):
                outcome, page, _ = self.link(page=Page(locked=True), finishLink=behavior)
                self.assertEqual(outcome["state"], state)
                self.assertEqual(len(page.shown), 1)

    def test_a_refused_link_without_stored_keys_fails(self):
        outcome, page, _ = self.link(finishLink="refused")
        self.assertEqual(outcome["state"], "failed")
        self.assertIn("Linked devices", outcome["message"])
        self.assertIn("Linking stopped", page.shown[-1])

    def test_uncertain_links_stay_unknown(self):
        for behavior in ("error_after_store", "mismatch", "exit"):
            with self.subTest(behavior=behavior):
                outcome, _, _ = self.link(finishLink=behavior)
                self.assertEqual(outcome["state"], "outcome_unknown")
                self.assertIn("remove it in Signal", outcome["message"])

    def test_a_silent_scan_wait_is_bounded_and_unknown(self):
        outcome, _, _ = self.link(finishLink="hang", seconds=1)
        self.assertEqual(outcome["state"], "outcome_unknown")

    def test_nothing_is_shown_for_a_bad_start(self):
        for behavior, code in (
            ({"startLink": -3}, "link_start_failed"),
            ({"uri": "https://example.com/?x=1"}, "invalid_link"),
            ({"uri": URI + "&redirect=https://evil"}, "invalid_link"),
        ):
            with self.subTest(code=code):
                outcome, page, rendered = self.link(**behavior)
                self.assertEqual((outcome["state"], outcome["reason_code"]), ("failed", code))
                self.assertEqual((page.shown, rendered), ([], []))

    def test_the_code_must_be_drawn_and_shown(self):
        def broken(uri):
            raise QrUnavailable("qr_unavailable")

        for options, code in (
            ({"render": broken}, "qr_unavailable"),
            ({"render": lambda uri: "data:image/gif;base64,AAAA"}, "qr_unavailable"),
            ({"page": Page(opens=False)}, "link_page_unavailable"),
        ):
            with self.subTest(code=code):
                outcome, _, _ = self.link(**options)
                self.assertEqual((outcome["state"], outcome["reason_code"]), ("failed", code))

    def test_pages_are_script_free_escaped_and_private(self):
        document = qr_document(PNG)
        self.assertIn("default-src 'none'; img-src data:", document)
        self.assertNotIn("<script", document)
        self.assertIn("no-referrer", document)
        self.assertIn("&lt;b&gt;", status_document("<b>", "x"))
        opened = []
        page = LinkPage(lambda path: opened.append(path) or True)
        page.show(document)
        self.assertEqual(oct(page.path.stat().st_mode & 0o777), "0o600")
        self.assertEqual(oct(page.path.parent.stat().st_mode & 0o777), "0o700")
        self.assertTrue(page.open() and page.open())
        self.assertEqual(len(opened), 1)
        page.close()
        self.assertFalse(page.path.parent.exists())


if __name__ == "__main__":
    unittest.main()
