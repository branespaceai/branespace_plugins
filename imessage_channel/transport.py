"""One explicitly opened, exact-account direct-text transport; no agent authority."""

from __future__ import annotations

import hashlib
import os
import stat
import threading
from datetime import UTC, datetime
from pathlib import Path

from .routing import MAX_TEXT_BYTES, REPLY_PREFIX, InvalidEvidence, Route, admit_text
from .rpc import RpcClient, RpcUnavailable


class SendOutcomeUnknown(RuntimeError):
    """Dispatch may have happened. Neither this adapter nor its caller may retry."""


def helper_identity(path: str) -> tuple[str, str]:
    """Read only a locally selected executable; does not execute or install it."""
    try:
        selected = Path(path)
        if not selected.is_absolute():
            raise ValueError
        resolved = selected.resolve(strict=True)
        info = resolved.stat()
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 64 * 1024 * 1024:
            raise ValueError
        if not os.access(resolved, os.X_OK):
            raise ValueError
        with resolved.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        return str(resolved), "sha256:" + digest
    except OSError, TypeError, ValueError:
        raise RpcUnavailable("helper_identity_unavailable") from None


def open_native_helper(path: str, expected_digest: str) -> RpcClient:
    actual_path, digest = helper_identity(path)
    if digest != expected_digest:
        raise RpcUnavailable("helper_identity_changed")
    client = RpcClient((actual_path, "rpc"))
    try:
        client.open()
    except BaseException:
        client.close()
        raise
    return client


class DirectTextTransport:
    def __init__(self, rpc: RpcClient, route: Route):
        self._rpc = rpc
        self._route = route
        self._subscription = None
        self._enabled_at = None
        self._closed = False
        self._send_guard = threading.Lock()

    @staticmethod
    def destinations(rpc: RpcClient) -> tuple[dict, ...]:
        value = rpc.call("chats.list", {"limit": 200})
        if type(value) is not dict or type(value.get("chats")) is not list:
            raise RpcUnavailable("invalid_chat_list")
        if len(value["chats"]) > 200 or any(type(chat) is not dict for chat in value["chats"]):
            raise RpcUnavailable("invalid_chat_list")
        return tuple(value["chats"])

    def _current(self) -> dict:
        if self._closed:
            raise RpcUnavailable("route_stopped")
        matches = [
            chat
            for chat in self.destinations(self._rpc)
            if type(chat.get("id")) is int and chat["id"] == self._route.chat_id
        ]
        if len(matches) != 1:
            self.close()
            raise RpcUnavailable("route_unavailable")
        try:
            self._route.require_current(matches[0])
        except InvalidEvidence:
            self.close()
            raise
        return matches[0]

    def start(self) -> None:
        if self._subscription is not None or self._enabled_at is not None:
            raise RpcUnavailable("route_not_restartable")
        self._current()
        self._enabled_at = datetime.now(UTC)
        try:
            result = self._rpc.call(
                "watch.subscribe",
                {
                    "chat_id": self._route.chat_id,
                    "since_rowid": 0,
                    "attachments": True,
                    "include_reactions": False,
                    "buffer_limit": 128,
                },
            )
        except RpcUnavailable:
            self.close()
            raise
        subscription = result.get("subscription") if type(result) is dict else None
        if type(subscription) is not int or subscription < 1:
            self.close()
            raise RpcUnavailable("invalid_subscription")
        self._subscription = subscription

    def receive(self, *, timeout: float = 0.0):
        if self._subscription is None or self._closed:
            raise RpcUnavailable("route_not_listening")
        packet = self._rpc.poll(timeout=timeout)
        if packet is None:
            return None
        params = packet["params"]
        if (
            set(params) != {"subscription", "message"}
            or type(params["subscription"]) is not int
            or params["subscription"] != self._subscription
        ):
            self.close()
            raise RpcUnavailable("subscription_changed")
        # A changed account pauses the route; an unrelated/own message is discarded.
        chat = self._current()
        try:
            return admit_text(
                params["message"],
                route=self._route,
                observed_chat=chat,
                enabled_at=self._enabled_at,
                now=datetime.now(UTC),
            )
        except InvalidEvidence:
            return None

    def send(self, text: str) -> str:
        if (
            type(text) is not str
            or not text.startswith(REPLY_PREFIX + " ")
            or "\0" in text
            or len(text.encode("utf-8")) > MAX_TEXT_BYTES
        ):
            raise ValueError("invalid_outbound_text")
        with self._send_guard:
            self._current()
            try:
                result = self._rpc.call(
                    "send",
                    {
                        "chat_guid": self._route.chat_guid,
                        "text": text,
                        "service": "imessage",
                        "transport": "applescript",
                        "allow_sms_fallback": False,
                    },
                )
                if (
                    type(result) is not dict or result.get("ok") is not True
                    or result.get("transport", "applescript") != "applescript"
                    or result.get("service", "iMessage") != "iMessage"
                    or result.get("chat_guid", self._route.chat_guid) != self._route.chat_guid
                ):
                    raise RpcUnavailable("invalid_send_result")
            except RpcUnavailable, OSError, ValueError:
                self.close()
                raise SendOutcomeUnknown("send_outcome_unknown") from None
            return "accepted"

    def close(self) -> None:
        self._closed = True
        # Closing the dedicated helper revokes this subscription without another call.
        self._rpc.close()
