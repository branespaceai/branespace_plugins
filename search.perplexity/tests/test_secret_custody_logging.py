"""Real transport calls with every logger at DEBUG and both standard streams captured.

The canary key must reach the loopback server's `Authorization` header and nothing else:
no log record, no stdout or stderr byte (Python or file-descriptor level), no warning,
no child-process argument, no failure value and no raised exception chain.
"""

from __future__ import annotations

import contextlib
import io
import json
import logging
import os
import sys
import tempfile
import traceback
import unittest
import urllib.request
import warnings
from collections.abc import Mapping
from types import SimpleNamespace
from unittest.mock import patch

import branespace_perplexity_http_transport as transport
import perplexity_search_provider as provider
from tests.raw_stall_server import RawHTTPStallServer
from tests.support import (
    ProviderOperationContext,
    perplexity_response,
    search_result,
    web_search_request,
)
from tests.test_http_transport_real_child import (
    ResponseServer,
    capture_transport_processes,
    loopback_child_program,
)

CANARY = "perplexity-canary-5d1f0b7e-not-a-real-key"


def canary_request(url: str) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        data=b'{"query":"canary search","max_results":2,"search_type":"web"}',
        headers={"Authorization": f"Bearer {CANARY}", "Content-Type": "application/json"},
        method="POST",
    )


class _EveryRecord(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.texts: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        # Everything a formatter or a structured handler could write out.
        self.texts.append(logging.Formatter().format(record))
        self.texts.append(repr(vars(record)))


@contextlib.contextmanager
def every_logger_at_debug():
    handler = _EveryRecord()
    root = logging.getLogger()
    manager = logging.Logger.manager
    loggers = [root]
    loggers.extend(item for item in manager.loggerDict.values() if isinstance(item, logging.Logger))
    saved = [(item, item.level, item.disabled, item.propagate) for item in loggers]
    saved_disable = manager.disable
    logging.disable(logging.NOTSET)
    for item in loggers:
        item.setLevel(logging.DEBUG)
        item.disabled = False
        item.propagate = True
    # Loggers created later start at NOTSET and inherit the root's DEBUG level.
    root.addHandler(handler)
    try:
        yield handler
    finally:
        root.removeHandler(handler)
        for item, level, disabled, propagate in saved:
            item.setLevel(level)
            item.disabled = disabled
            item.propagate = propagate
        logging.disable(saved_disable)


@contextlib.contextmanager
def captured_standard_streams():
    captured = SimpleNamespace()
    python_out, python_err = io.StringIO(), io.StringIO()
    with tempfile.TemporaryFile() as fd_out, tempfile.TemporaryFile() as fd_err:
        for stream in (sys.stdout, sys.stderr, sys.__stdout__, sys.__stderr__):
            if stream is not None:
                stream.flush()
        saved_out, saved_err = os.dup(1), os.dup(2)
        try:
            os.dup2(fd_out.fileno(), 1)
            os.dup2(fd_err.fileno(), 2)
            with contextlib.redirect_stdout(python_out), contextlib.redirect_stderr(python_err):
                yield captured
        finally:
            for stream in (sys.stdout, sys.stderr, sys.__stdout__, sys.__stderr__):
                if stream is not None:
                    stream.flush()
            os.dup2(saved_out, 1)
            os.dup2(saved_err, 2)
            os.close(saved_out)
            os.close(saved_err)
            fd_out.seek(0)
            fd_err.seek(0)
            captured.text = "\n".join(
                (
                    python_out.getvalue(),
                    python_err.getvalue(),
                    fd_out.read().decode("utf-8", errors="replace"),
                    fd_err.read().decode("utf-8", errors="replace"),
                )
            )


def chained_text(error: BaseException) -> str:
    # The whole chain a logger's exc_info would print, plus the error's own fields.
    return "".join(traceback.format_exception(error)) + repr(getattr(error, "__dict__", {}))


class SecretCustodyLoggingTests(unittest.TestCase):
    def test_canary_key_reaches_only_the_request_header(self) -> None:
        results: list[object] = []
        raised: list[BaseException] = []
        received_keys: list[str] = []
        with (
            every_logger_at_debug() as records,
            captured_standard_streams() as streams,
            warnings.catch_warnings(record=True) as warned,
            capture_transport_processes() as processes,
        ):
            warnings.simplefilter("always")
            logging.getLogger(__name__).debug("logging is open at DEBUG")
            results.extend(self._provider_calls(received_keys))
            raised.extend(self._transport_failures(received_keys))

        self.assertIn("logging is open at DEBUG", "\n".join(records.texts))
        self.assertGreaterEqual(len(received_keys), 10)
        self.assertEqual(set(received_keys), {f"Bearer {CANARY}"})
        self.assertTrue(any(isinstance(result, Mapping) for result in results))
        self.assertGreaterEqual(len(processes), len(received_keys))
        places = {
            "log records": "\n".join(records.texts),
            "standard streams": streams.text,
            "warnings": "\n".join(str(item.message) for item in warned),
            "results": "\n".join(repr(result) + str(result) for result in results),
            "exceptions": "\n".join(chained_text(error) for error in raised),
            "process arguments": "\n".join(repr(process.args) for process in processes),
        }
        for place, text in places.items():
            with self.subTest(place=place):
                self.assertNotIn(CANARY, text)

    def _provider_calls(self, received_keys: list[str]) -> list[object]:
        payload = web_search_request(query="canary search", max_sources=2)
        success = perplexity_response(search_result("https://example.test/a", "A", "Passage"))
        bodies = [
            (200, json.dumps(success).encode("utf-8")),
            (200, b"not json"),
            (200, b'{"results": []}'),
        ]
        for status in (400, 401, 402, 403, 404, 408, 409, 422, 429, 500, 503, 504):
            bodies.append((status, f"private {status} {CANARY}".encode("ascii")))
        results: list[object] = []
        for status, body in bodies:
            with ResponseServer(status=status, body=body) as server:
                url = server.url()
                with (
                    loopback_child_program(url),
                    patch.object(provider, "PERPLEXITY_SEARCH_URL", url),
                ):
                    results.append(
                        provider.handle_web_search(
                            SimpleNamespace(payload=payload),
                            ProviderOperationContext(api_key=CANARY),
                        )
                    )
            received_keys.extend(headers["authorization"] for headers in server.request_headers)
        # No transport may run for a refused key, so nothing can leave the computer.
        with patch.object(provider, "_run_perplexity_http_transport_process") as unreachable:
            for bad_key in (CANARY + "\n", CANARY + " x", "\t" + CANARY, CANARY + "\x7f"):
                results.append(
                    provider.handle_web_search(
                        SimpleNamespace(payload=payload),
                        ProviderOperationContext(api_key=bad_key),
                    )
                )
        unreachable.assert_not_called()
        return results

    def _transport_failures(self, received_keys: list[str]) -> list[BaseException]:
        failures: list[BaseException] = []
        cases = (
            {"status": 302, "redirect_url": "http://127.0.0.1:9/collect"},
            {"status": 200, "body": b"x" * 64},
        )
        for options in cases:
            with ResponseServer(**options) as server:
                url = server.url()
                with loopback_child_program(url):
                    try:
                        transport.run_perplexity_http_transport_process(
                            canary_request(url), timeout=2, max_response_bytes=16
                        )
                    except transport.PerplexityHttpTransportError as error:
                        failures.append(error)
            received_keys.extend(headers["authorization"] for headers in server.request_headers)
        stall = RawHTTPStallServer()
        with stall:
            url = stall.url()
            with loopback_child_program(url):
                try:
                    transport.run_perplexity_http_transport_process(
                        canary_request(url), timeout=0.3
                    )
                except transport.PerplexityHttpTransportError as error:
                    failures.append(error)
            self.assertTrue(stall.wait_for_request())
        stall.assert_clean()
        self.assertEqual(len(failures), 3)
        return failures


if __name__ == "__main__":
    unittest.main()
