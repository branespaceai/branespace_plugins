"""Explicit device linking and unlinking. Nothing here listens or sends messages."""

from __future__ import annotations

import html
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

from .local_state import open_private_file
from .routing import InvalidEvidence, normalize_jid, phone_label
from .rpc import RpcClient, RpcUnavailable

LINK_NOTIFICATIONS = frozenset(("qr", "paired", "linked", "closed"))
LOGOUT_NOTIFICATIONS = frozenset(("logged_out", "closed"))
LINK_SECONDS = 200
_PNG = re.compile(r"data:image/png;base64,[A-Za-z0-9+/]{16,262144}={0,2}")
_STYLE = (
    "body{font:16px/1.5 -apple-system,system-ui,sans-serif;margin:0;background:#f5f5f7;color:#1d1d1f}"
    "main{max-width:34rem;margin:8vh auto;padding:2rem;background:#fff;border-radius:16px;"
    "text-align:center}img{width:320px;height:320px;image-rendering:pixelated}"
    "p{margin:.75rem 0}.hint{color:#6e6e73;font-size:14px}"
)


def _document(title: str, body: str, *, refresh: bool) -> str:
    # Local, script-free page; the only external data is the helper's PNG QR image.
    meta = '<meta http-equiv="refresh" content="2">' if refresh else ""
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
        "Link WhatsApp",
        (
            "<p>On your phone, open WhatsApp → Settings → Linked devices → Link a device, "
            "then scan this code.</p>"
            f'<img alt="WhatsApp device-linking QR code" src="{html.escape(png, quote=True)}">'
            '<p class="hint">The code refreshes automatically. Keep this page private; anyone '
            "who scans it could link their own WhatsApp account to this computer.</p>"
        ),
        refresh=True,
    )


def status_document(title: str, text: str, *, refresh: bool = False) -> str:
    return _document(title, f"<p>{html.escape(text)}</p>", refresh=refresh)


class LinkPage:
    """One private temporary page, rewritten atomically and deleted afterwards."""

    def __init__(self, opener):
        self._directory = Path(tempfile.mkdtemp(prefix="branespace-whatsapp-link-"))
        self.path = self._directory / "link.html"
        self._opener = opener
        self._opened = False

    def show(self, document: str) -> bool:
        """Replace the page; False when it could not be written, leaving any page stale.

        Windows refuses to replace a file that a browser or scanner holds open. A
        stale page is only cosmetic: the helper, not the page, carries the ceremony,
        so a link that is uncertain after the scan stays uncertain.
        """
        temporary = self._directory / ".link.html.tmp"
        try:
            descriptor = open_private_file(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(document)
            os.replace(temporary, self.path)
        except OSError:
            return False
        return True

    def open(self) -> bool:
        if not self._opened and self.path.is_file():
            self._opened = self._opener(self.path) is True
        return self._opened

    def close(self, *, linger: float = 0.0) -> None:
        # Let an open tab load the final, non-refreshing page before deletion.
        if self._opened and linger:
            time.sleep(linger)
        shutil.rmtree(self._directory, ignore_errors=True)


def _outcome(state, code, message, account=None, lid=""):
    return {"state": state, "reason_code": code, "message": message, "account": account, "lid": lid}


def run_link(
    client: RpcClient, page: LinkPage, *, seconds: float = LINK_SECONDS, clock=time.monotonic
):
    """Drive one link ceremony. After a scan, failures stay uncertain for the phone."""
    deadline, paired = clock() + seconds, False

    def stopped(code):
        if paired:
            page.show(
                status_document(
                    "Linking did not finish",
                    (
                        "Your phone may list this computer as a linked device. Remove it in "
                        "WhatsApp → Linked devices, then return to Branespace."
                    ),
                )
            )
            return _outcome(
                "outcome_unknown",
                code,
                (
                    "WhatsApp accepted the scan, but linking did not finish. Your phone may list "
                    "this computer as a linked device: remove it in WhatsApp → Linked devices "
                    "before linking again. No message was sent."
                ),
            )
        page.show(status_document("Linking stopped", "Return to Branespace to try again."))
        return _outcome(
            "failed",
            code,
            "Linking stopped before the code was scanned. "
            "No device was linked and nothing was sent. Try Link WhatsApp again.",
        )

    while True:
        remaining = deadline - clock()
        if remaining <= 0:
            return stopped("link_timeout")
        try:
            item = client.poll(timeout=min(remaining, 0.5))
        except RpcUnavailable:
            return stopped("helper_stopped")
        if item is None:
            continue
        method, params = item
        if method == "qr" and not paired:
            png = params.get("png") if set(params) == {"png"} else None
            if type(png) is not str or _PNG.fullmatch(png) is None:
                return stopped("invalid_qr")
            page.show(qr_document(png))
            if not page.open():
                return _outcome(
                    "failed",
                    "link_page_unavailable",
                    (
                        "The QR code page could not be opened in a browser on the computer "
                        "running Branespace. Linking needs its desktop session and default "
                        "browser. No device was linked."
                    ),
                )
        elif method == "paired" and params == {} and not paired:
            paired = True
            page.show(status_document("Scanned", "Finishing linking…", refresh=True))
        elif method == "linked" and paired and set(params) == {"account", "lid"}:
            try:
                account = normalize_jid(params["account"], server="s.whatsapp.net")
                lid = "" if params["lid"] == "" else normalize_jid(params["lid"], server="lid")
            except InvalidEvidence:
                return stopped("invalid_identity")
            if (account, lid) != (params["account"], params["lid"]):
                return stopped("invalid_identity")
            page.show(
                status_document(
                    "WhatsApp linked", f"Linked to {phone_label(account)}. You can close this tab."
                )
            )
            return _outcome(
                "completed",
                "device_linked",
                (
                    f"Linked to {phone_label(account)}. Check that this is your account and that "
                    "WhatsApp → Linked devices lists this computer. Nothing was sent."
                ),
                account,
                lid,
            )
        elif method == "closed" and not paired and params.get("reason") == "qr_expired":
            page.show(status_document("Code expired", "Return to Branespace to try again."))
            return _outcome(
                "failed",
                "qr_expired",
                (
                    "The QR code expired before it was scanned. No device was linked and nothing "
                    "was sent. Try Link WhatsApp again."
                ),
            )
        elif method in ("closed", "linked"):
            return stopped("link_stopped")
        # A stray code refresh after the scan is ignored; it cannot restart linking.


def run_logout(client: RpcClient, *, seconds: float = 60, clock=time.monotonic) -> bool | None:
    """True when WhatsApp confirmed removal; None when the outcome is unknown."""
    deadline = clock() + seconds
    while (remaining := deadline - clock()) > 0:
        try:
            item = client.poll(timeout=min(remaining, 0.5))
        except RpcUnavailable:
            return None
        if item is None:
            continue
        method, params = item
        if (
            method == "logged_out"
            and set(params) == {"already"}
            and type(params["already"]) is bool
        ):
            return True
        return None
    return None
