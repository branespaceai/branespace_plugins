"""Explicit device linking. Nothing here listens or sends messages."""

from __future__ import annotations

import html
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

from .local_state import open_private_file
from .qr import QrUnavailable
from .routing import InvalidEvidence, signal_aci, signal_number
from .rpc import RpcClient, RpcError, RpcUnavailable
from .signal_cli import DEVICE_NAME

LINK_SECONDS = 180
_URI = re.compile(
    r"sgnl://linkdevice\?uuid=[A-Za-z0-9_%+/=-]{8,200}&pub_key=[A-Za-z0-9_%+/=-]{8,300}"
)
_PNG = re.compile(r"data:image/png;base64,[A-Za-z0-9+/]{64,65000}={0,2}")
_STYLE = (
    "body{font:16px/1.5 -apple-system,system-ui,sans-serif;margin:0;background:#f5f5f7;color:#1d1d1f}"
    "main{max-width:34rem;margin:8vh auto;padding:2rem;background:#fff;border-radius:16px;"
    "text-align:center}img{width:320px;height:320px;padding:24px;background:#fff;"
    "image-rendering:pixelated}p{margin:.75rem 0}.hint{color:#6e6e73;font-size:14px}"
)


def _document(title: str, body: str, *, refresh: bool) -> str:
    # Local, script-free page; the only data is the PNG QR image drawn in this process.
    meta = '<meta http-equiv="refresh" content="3">' if refresh else ""
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline'\">"
        f'<meta name="referrer" content="no-referrer">{meta}'
        f"<title>{html.escape(title)} · Branespace</title><style>{_STYLE}</style></head>"
        f"<body><main><h1>{html.escape(title)}</h1>{body}</main></body></html>"
    )


def qr_document(png: str) -> str:
    return _document(
        "Link Signal",
        (
            "<p>On your phone, open Signal → Settings → Linked devices → Link new device, "
            "then scan this code.</p>"
            f'<img alt="Signal device-linking QR code" src="{html.escape(png, quote=True)}">'
            '<p class="hint">Keep this page private: anyone who scans it could link their own '
            "Signal account to this computer. This page updates by itself.</p>"
        ),
        refresh=True,
    )


def status_document(title: str, text: str) -> str:
    return _document(title, f"<p>{html.escape(text)}</p>", refresh=False)


class LinkPage:
    """One private temporary page, rewritten atomically and deleted afterwards."""

    def __init__(self, opener):
        self._directory = Path(tempfile.mkdtemp(prefix="branespace-signal-link-"))
        self.path = self._directory / "link.html"
        self._opener = opener
        self._opened = False

    def show(self, document: str) -> None:
        temporary = self._directory / ".link.html.tmp"
        descriptor = open_private_file(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(document)
        os.replace(temporary, self.path)

    def open(self) -> bool:
        if not self._opened:
            self._opened = self._opener(self.path) is True
        return self._opened

    def close(self, *, linger: float = 0.0) -> None:
        # Let an open tab load the final, non-refreshing page before deletion.
        if self._opened and linger:
            time.sleep(linger)
        shutil.rmtree(self._directory, ignore_errors=True)


def _status(page: LinkPage, title: str, text: str) -> None:
    # Informational only; the outcome never depends on it. On Windows, replacing
    # the page can fail while a browser still has it open.
    try:
        page.show(status_document(title, text))
    except OSError:
        pass


def _outcome(state, code, message, aci=None, number=None):
    return {"state": state, "reason_code": code, "message": message, "aci": aci, "number": number}


def _accounts(client: RpcClient):
    """signal-cli's local accounts as (aci, number) pairs; None when unreadable."""
    try:
        value = client.call("listAccounts", {}, timeout=15)
        if type(value) is not list or len(value) > 4 or any(type(i) is not dict for i in value):
            return None
        return [(signal_aci(item.get("aci")), signal_number(item.get("number"))) for item in value]
    except RpcError, RpcUnavailable, InvalidEvidence:
        return None


def run_link(client: RpcClient, page: LinkPage, *, render, seconds: float = LINK_SECONDS):
    """Drive one link ceremony. A lost result after a scan stays uncertain for the phone."""
    uncertain = (
        "Linking did not finish reliably. If you scanned the code, your phone may list "
        "this computer: remove it in Signal → Settings → Linked devices before linking again. "
        "No message was sent."
    )
    try:
        started = client.call("startLink", {}, timeout=30)
    except RpcError, RpcUnavailable:
        return _outcome(
            "failed", "link_start_failed", "Signal did not start linking. Nothing was linked."
        )
    uri = started.get("deviceLinkUri") if type(started) is dict else None
    if type(uri) is not str or _URI.fullmatch(uri) is None:
        return _outcome(
            "failed", "invalid_link", "Signal returned an invalid link. Nothing was linked."
        )
    try:
        png = render(uri)
        if type(png) is not str or _PNG.fullmatch(png) is None:
            raise QrUnavailable("qr_unavailable")
    except QrUnavailable:
        return _outcome(
            "failed",
            "qr_unavailable",
            "The QR code could not be drawn. Nothing was linked.",
        )
    page.show(qr_document(png))
    if not page.open():
        return _outcome(
            "failed",
            "link_page_unavailable",
            "The QR code page could not be opened in a browser on this computer. Nothing was "
            "linked.",
        )
    try:
        value = client.call(
            "finishLink", {"deviceLinkUri": uri, "deviceName": DEVICE_NAME}, timeout=seconds
        )
    except RpcError:
        # Signal refused or timed out the link. Only a stored account would be uncertain.
        accounts = _accounts(client)
        _status(page, "Linking stopped", "Return to Branespace to try again.")
        if accounts == []:
            return _outcome(
                "failed",
                "link_not_finished",
                "Linking did not finish and no account was saved on this computer. If you "
                "scanned the code, check Signal → Settings → Linked devices and remove this "
                "computer if it is listed. No message was sent.",
            )
        return _outcome("outcome_unknown", "link_unconfirmed", uncertain)
    except RpcUnavailable:
        _status(page, "Linking did not finish", "Return to Branespace.")
        return _outcome("outcome_unknown", "link_unconfirmed", uncertain)
    try:
        if type(value) is not dict:
            raise InvalidEvidence("invalid_identity")
        aci, number = signal_aci(value.get("aci")), signal_number(value.get("number"))
    except InvalidEvidence:
        _status(page, "Linking did not finish", "Return to Branespace.")
        return _outcome("outcome_unknown", "invalid_identity", uncertain)
    # The saved account must be exactly the one Signal reported, and the only one.
    if _accounts(client) != [(aci, number)]:
        _status(page, "Linking did not finish", "Return to Branespace.")
        return _outcome("outcome_unknown", "linked_identity_unavailable", uncertain)
    shown = number or "your Signal account"
    _status(page, "Signal linked", f"Linked to {shown}. You can close this tab.")
    return _outcome(
        "completed",
        "device_linked",
        f"Linked to {shown}. Check that this is your account and that Signal → Settings → "
        f"Linked devices lists {DEVICE_NAME}. Nothing was sent.",
        aci,
        number,
    )
