"""Fixed requests, opener hardening, caps, status mapping, Retry-After and the request counter."""

from __future__ import annotations

import http.client
import json
import os
import socket
import ssl
import unittest
import urllib.error
import urllib.request
from types import SimpleNamespace
from unittest import mock

from tests.fakes import (
    ATTACHMENT,
    FAKE_PAT,
    PROJECT,
    TASK,
    WORKSPACE,
    FakeClock,
    FakeOpener,
    FakeResponse,
    ScriptTestCase,
    attachment_node,
    http_error,
    page,
    project_node,
    query,
    respond,
    section_node,
    sent,
    single,
    story_node,
    task_node,
    token_info,
    user_node,
    workspace_node,
)

PRIVATE = "private-error-body-text"
TASK_ARGV = ["task", "--task=" + TASK]
HEADERS = {
    "Accept": "application/json",
    "Accept-encoding": "identity",
    "Authorization": "Bearer " + FAKE_PAT,
    "User-agent": "branespace-skill-asana/0.1.0",
}


def task_reply():
    return single(task_node(full=True))


class OpenerTests(ScriptTestCase):
    def test_environment_proxies_are_ignored(self):
        proxies = {"https_proxy": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"}
        proxies.update({"http_proxy": "http://127.0.0.1:9", "ALL_PROXY": "http://127.0.0.1:9"})
        with mock.patch.dict(os.environ, proxies):
            opener, default = self.asana.build_opener(), urllib.request.build_opener()
        proxy = urllib.request.ProxyHandler
        self.assertTrue(any(isinstance(h, proxy) for h in default.handlers))
        self.assertFalse(any(isinstance(h, proxy) for h in opener.handlers))
        self.assertFalse(any(hasattr(h, "proxy_open") for h in opener.handlers))
        self.assertFalse(
            any(isinstance(h, urllib.request.HTTPCookieProcessor) for h in opener.handlers)
        )

    def test_redirects_are_never_followed(self):
        handlers = self.asana.build_opener().handlers
        redirects = [h for h in handlers if isinstance(h, urllib.request.HTTPRedirectHandler)]
        self.assertEqual([type(h) for h in redirects], [self.asana.NoRedirect])
        request = urllib.request.Request("https://app.asana.com/api/1.0/users/me")
        for code in (301, 302, 303, 307, 308):
            self.assertIsNone(
                redirects[0].redirect_request(request, None, code, "", {}, "https://evil.test/")
            )

    def test_tls_verifies_certificates_and_host_names_with_tls_1_2_or_later(self):
        (https,) = [
            h
            for h in self.asana.build_opener().handlers
            if isinstance(h, urllib.request.HTTPSHandler)
        ]
        context = getattr(https, "_context", None)
        self.assertIsInstance(context, ssl.SSLContext)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        lenient = SimpleNamespace(minimum_version=None)
        with mock.patch.object(ssl, "create_default_context", return_value=lenient):
            self.assertIs(self.asana.tls_context(), lenient)
        self.assertEqual(lenient.minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_building_the_opener_opens_no_socket(self):
        with mock.patch.object(socket, "socket", side_effect=AssertionError("socket")):
            self.asana.build_opener()


class RequestShapeTests(ScriptTestCase):
    def test_exact_urls_and_query_order_per_command(self):
        m = self.model
        s, t = single, task_node
        cases = (
            (
                ["whoami"],
                (s(user_node()), token_info()),
                [("/users/me", [("opt_fields", m.USER_FIELDS)])],
            ),
            (
                ["workspaces"],
                (page([workspace_node()]),),
                [("/workspaces", [("opt_fields", m.WORKSPACE_FIELDS), ("limit", "25")])],
            ),
            (
                ["projects", "--workspace=" + WORKSPACE],
                (page([project_node()]),),
                [
                    (
                        "/workspaces/" + WORKSPACE + "/projects",
                        [
                            ("opt_fields", m.PROJECT_LIST_FIELDS),
                            ("limit", "25"),
                            ("archived", "false"),
                        ],
                    )
                ],
            ),
            (
                ["project", "--project=" + PROJECT],
                (s(project_node(notes="")),),
                [("/projects/" + PROJECT, [("opt_fields", m.PROJECT_FIELDS)])],
            ),
            (
                ["sections", "--project=" + PROJECT],
                (s(project_node()), page([section_node()])),
                [
                    ("/projects/" + PROJECT, [("opt_fields", m.PROJECT_ACCESS_FIELDS)]),
                    (
                        "/projects/" + PROJECT + "/sections",
                        [("opt_fields", m.SECTION_FIELDS), ("limit", "25")],
                    ),
                ],
            ),
            (
                ["tasks", "--project=" + PROJECT, "--filter=incomplete"],
                (s(project_node()), page([t()])),
                [
                    ("/projects/" + PROJECT, [("opt_fields", m.PROJECT_ACCESS_FIELDS)]),
                    (
                        "/projects/" + PROJECT + "/tasks",
                        [
                            ("opt_fields", m.TASK_LIST_FIELDS),
                            ("limit", "25"),
                            ("completed_since", "now"),
                        ],
                    ),
                ],
            ),
            (TASK_ARGV, (task_reply(),), [("/tasks/" + TASK, [("opt_fields", m.TASK_FIELDS)])]),
            (
                ["subtasks", "--task=" + TASK],
                (s(t()), page([])),
                [
                    ("/tasks/" + TASK, [("opt_fields", m.TASK_LIST_FIELDS)]),
                    (
                        "/tasks/" + TASK + "/subtasks",
                        [("opt_fields", m.TASK_LIST_FIELDS), ("limit", "25")],
                    ),
                ],
            ),
            (
                ["stories", "--task=" + TASK, "--kind=comments", "--order=newest"],
                (s(t()), page([story_node()])),
                [
                    ("/tasks/" + TASK, [("opt_fields", m.TASK_LIST_FIELDS)]),
                    (
                        "/tasks/" + TASK + "/stories",
                        [
                            ("opt_fields", m.STORY_FIELDS),
                            ("limit", "25"),
                            ("resource_subtype", "comment_added"),
                            ("sort_ascending", "false"),
                        ],
                    ),
                ],
            ),
            (
                ["attachments", "--task=" + TASK],
                (s(t()), page([attachment_node()])),
                [
                    ("/tasks/" + TASK, [("opt_fields", m.TASK_LIST_FIELDS)]),
                    (
                        "/attachments",
                        [("opt_fields", m.ATTACHMENT_FIELDS), ("limit", "25"), ("parent", TASK)],
                    ),
                ],
            ),
        )
        for argv, steps, expected in cases:
            code, _, opener, _ = self.execute(argv, *steps)
            self.assertEqual(code, 0, argv)
            gets = [r for r in opener.requests if r["method"] == "GET"]
            got = [
                (r["url"].split("?")[0][len("https://app.asana.com/api/1.0") :], query(r))
                for r in gets
            ]
            self.assertEqual(got, expected, argv)
            for request in gets:
                self.assertTrue(request["url"].startswith("https://app.asana.com/api/1.0/"))
                self.assertEqual(request["headers"], HEADERS, "no Content-Type or cookie on GET")
                self.assertIsNone(request["data"])
        self.assertNotIn("email", " ".join(m.FIELD_LISTS))
        self.assertNotIn("html_", " ".join(m.FIELD_LISTS))

    def test_the_token_check_is_one_exact_form_post(self):
        _, _, opener, _ = self.execute(["whoami"], single(user_node()), token_info())
        check = opener.requests[1]
        self.assertEqual(
            (check["method"], check["url"]), ("POST", "https://app.asana.com/-/token_info")
        )
        self.assertEqual(check["data"], ("token=" + FAKE_PAT).encode("ascii"))
        self.assertEqual(
            check["headers"],
            {
                "Accept": "application/json",
                "Accept-encoding": "identity",
                "Content-type": "application/x-www-form-urlencoded",
                "User-agent": "branespace-skill-asana/0.1.0",
            },
        )

    def test_only_the_fixed_routes_keys_and_values_are_sent(self):
        ctx = self.asana._Context(FakeOpener(), FakeClock(), lambda: 0, None, "task", 1, {})
        ctx.token = FAKE_PAT
        f = [("opt_fields", self.model.TASK_FIELDS)]
        for path, pairs in (
            ("/tasks/" + TASK + "/dependencies", f),
            ("/sections/1", f),
            ("/stories/1", f),
            ("/tasks", f),
            ("/tasks/1/../2", f),
            ("/workspaces/1/tasks/search", f),
            ("/tasks/" + TASK, [("opt_fields", "gid,email")]),
            ("/tasks/" + TASK, [("opt_fields", self.model.TASK_FIELDS + ",html_notes")]),
            ("/tasks/" + TASK, f + [("limit", "100")]),
            ("/tasks/" + TASK, f + [("text", "x")]),
            ("/tasks/" + TASK, [("limit", "25")] + f),
            ("/tasks/" + TASK, f + f),
            ("/attachments", f + [("parent", "1/2")]),
            ("/tasks/" + TASK + "/stories", f + [("sort_ascending", "true")]),
            ("/tasks/" + TASK + "/stories", f + [("resource_subtype", "assigned")]),
            ("/tasks/" + TASK, []),
        ):
            with self.assertRaises(self.asana.Failure) as caught:
                self.asana.api_get(ctx, "x", path, pairs)
            self.assertEqual(caught.exception.code, "request_refused", (path, pairs))
        for url in ("https://app.asana.com/-/oauth_revoke", "https://app.asana.com/api/1.0/tasks"):
            with self.assertRaises(self.asana.Failure):
                self.asana._form_post(ctx, "x", url, (("token", "x"),), "token")
        ctx.token = FAKE_PAT + "\n"
        with self.assertRaises(self.asana.Failure) as caught:
            self.asana.api_get(ctx, "x", "/tasks/" + TASK, f)
        self.assertEqual((caught.exception.code, ctx.opener.requests), ("request_refused", []))

    def test_the_counter_stops_a_listing_that_would_page_forever_at_five_api_requests(self):
        def forever(request):
            number = len(opener.requests)
            return page([task_node()], offset="offset-" + str(number))

        opener = FakeOpener(single(project_node()), *([forever] * 20))
        ctx = self.asana._Context(
            opener, FakeClock(), lambda: 1790000000, str(self.home), "tasks", 60000, {}
        )
        with (
            mock.patch.object(self.asana, "MAX_PAGE", 99),
            self.assertRaises(self.asana.Failure) as caught,
        ):
            self.asana.HANDLERS["tasks"](ctx, "tasks", {"project": PROJECT, "pages": "9"})
        self.assertEqual(caught.exception.code, "request_refused")
        self.assertEqual(len(opener.requests), 5, "one parent read and four pages, never a sixth")
        self.assertEqual((self.asana.MAX_API_REQUESTS, self.asana.MAX_REQUESTS), (5, 7))

    def test_at_most_seven_requests_in_all(self):
        ctx = self.asana._Context(FakeOpener(), FakeClock(), lambda: 0, None, "task", 1, {})
        ctx.token, ctx.calls = FAKE_PAT, [{}] * 7
        with self.assertRaises(self.asana.Failure) as caught:
            self.asana._form_post(ctx, "x", self.asana.TOKEN_INFO_URL, (("token", "x"),), "token")
        self.assertEqual((caught.exception.code, ctx.opener.requests), ("request_refused", []))


class StatusMappingTests(ScriptTestCase):
    def failed(self, steps, code, exit_code, argv=TASK_ARGV):
        result = self.execute(argv, *steps)
        self.assertError(result, code, exit_code)
        self.assertNotIn(PRIVATE, result[3])
        return result[1]["error"], result[2]

    def test_api_statuses(self):
        for status, code, exit_code in (
            (400, "request_refused", 1),
            (401, "unauthorized", 4),
            (402, "premium_required", 4),
            (403, "forbidden", 4),
            (404, "not_found", 6),
            (409, "asana_unavailable", 8),
            (424, "asana_unavailable", 8),
            (429, "rate_limited", 7),
            (451, "legal_blocked", 4),
            (301, "asana_unavailable", 8),
            (302, "asana_unavailable", 8),
            (500, "asana_unavailable", 8),
            (501, "asana_unavailable", 8),
            (503, "asana_unavailable", 8),
            (504, "asana_unavailable", 8),
        ):
            error, opener = self.failed([http_error(status)], code, exit_code)
            self.assertEqual((error["http_status"], len(opener.requests)), (status, 1))

    def test_error_bodies_are_never_read(self):
        error = http_error(403)
        self.failed([error], "forbidden", 4)
        self.assertTrue(error.fp is None or error.fp.closed)

    def test_retry_after_is_whole_seconds_from_1_to_86400_rounded_up(self):
        for value, expected in (
            ("7", 7),
            ("7.2", 8),
            ("0.5", 1),
            ("86400", 86400),
            ("0", None),
            ("-1", None),
            ("86401", None),
            ("1e3", None),
            ("Wed, 21 Oct 2026 07:28:00 GMT", None),
            ("", None),
        ):
            headers = {"Retry-After": value} if value else {}
            error, opener = self.failed([http_error(429, headers)], "rate_limited", 7)
            self.assertEqual(error["retry_after_seconds"], expected, value)
            self.assertEqual(len(opener.requests), 1, "no second request after 429")

    def test_a_reply_other_than_200_is_not_success(self):
        for status in (201, 204, 299):
            error, _ = self.failed([respond({"data": {}}, status=status)], "asana_unavailable", 8)
            self.assertEqual(error["http_status"], status)

    def test_network_failures_are_not_retried(self):
        verification = ssl.SSLCertVerificationError("certificate verify failed")
        for failure, code in (
            (urllib.error.URLError("refused"), "network_error"),
            (socket.timeout("timed out"), "network_error"),
            (ConnectionResetError("reset"), "network_error"),
            (http.client.RemoteDisconnected("gone"), "network_error"),
            (ssl.SSLError("handshake"), "network_error"),
            (verification, "tls_failed"),
            (urllib.error.URLError(verification), "tls_failed"),
        ):
            error, opener = self.failed([failure], code, 8)
            self.assertEqual((sorted(error), len(opener.requests)), (["code", "message"], 1))

    def test_failure_while_reading_the_body(self):
        def broken(response):
            raise http.client.IncompleteRead(b"partial")

        self.failed([FakeResponse(b'{"data":', on_read=broken)], "network_error", 8)


class CapsTests(ScriptTestCase):
    limit = 4 * 1024 * 1024

    def test_content_length_over_the_cap_is_refused_unread(self):
        reply = respond({"data": {}}, headers={"Content-Length": str(self.limit + 1)})
        self.assertError(self.execute(TASK_ARGV, reply), "bad_response", 1)
        self.assertEqual((reply.read1_calls, reply.closed), (0, True))

    def test_a_streamed_body_over_the_cap_is_refused(self):
        over = b'{"data": {}, "x": "' + b"a" * self.limit + b'"}'
        self.assertError(self.execute(TASK_ARGV, respond(over)), "bad_response", 1)

    def test_only_identity_encoding_is_accepted(self):
        for value in ("gzip", "deflate", "br", "identity, gzip"):
            reply = respond({"data": task_node(full=True)}, headers={"Content-Encoding": value})
            self.assertError(self.execute(TASK_ARGV, reply), "bad_response", 1)
        reply = respond({"data": task_node(full=True)}, headers={"Content-Encoding": "identity"})
        self.assertEqual(self.execute(TASK_ARGV, reply)[0], 0)

    def test_json_must_be_a_strict_object_with_data_and_no_errors(self):
        for body in (
            b"[]",
            b"null",
            b'{"data": NaN}',
            b'{"data": 1e400}',
            b'{"data": "\xff"}',
            b'{"data": {}, "data": {}}',
            b"",
            b'{"a":' * 100000 + b"1" + b"}" * 100000,
            json.dumps({"data": task_node(full=True), "errors": []}).encode(),
            json.dumps({"errors": [{"message": PRIVATE}]}).encode(),
            json.dumps({"dat": {}}).encode(),
        ):
            result = self.execute(TASK_ARGV, respond(body))
            self.assertError(result, "bad_response", 1)
            self.assertNotIn(PRIVATE, result[3])

    def test_bodies_are_read_in_bounded_chunks(self):
        reply = respond({"data": task_node(full=True)}, chunk=3)
        self.assertEqual(self.execute(TASK_ARGV, reply)[0], 0)
        self.assertGreater(reply.read1_calls, 10)
        self.assertTrue(reply.closed)

    def test_set_cookie_is_ignored(self):
        reply = respond({"data": task_node(full=True)}, headers={"Set-Cookie": "session=x"})
        code, envelope, _, text = self.execute(TASK_ARGV, reply)
        self.assertEqual(code, 0)
        self.assertNotIn("session", text)


class DeadlineTests(ScriptTestCase):
    def test_a_trickling_body_stops_at_the_command_deadline(self):
        reply = respond({"data": {}, "pad": "a" * 200}, chunk=1)
        result = self.execute(TASK_ARGV, reply, clock=FakeClock(step=1.0))
        self.assertError(result, "deadline_exceeded", 8)
        self.assertTrue(reply.closed)

    def test_no_request_starts_with_less_than_20_seconds_left(self):
        result = self.execute(TASK_ARGV, task_reply(), clock=FakeClock(step=61.0))
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(result[1]["calls"], [])

    def test_the_socket_timeout_is_at_most_25_seconds_and_never_passes_the_deadline(self):
        _, _, opener, _ = self.execute(TASK_ARGV, task_reply())
        self.assertEqual([request["timeout"] for request in opener.requests], [25])
        for left in (22.0, 20.5):
            readings = iter([1000.0] + [1080.0 - left] * 50)
            result = self.execute(
                TASK_ARGV, task_reply(), clock=lambda readings=readings: next(readings)
            )
            self.assertEqual([request["timeout"] for request in result[2].requests], [left])


class OutputContractTests(ScriptTestCase):
    def test_the_last_output_guard_refuses_what_cannot_be_trimmed(self):
        with mock.patch.object(self.asana, "STDOUT_BUDGET", 600):
            result = self.execute(["whoami"], single(user_node()), token_info())
        self.assertError(result, "output_too_large", 1)
        self.assertNotIn("Pat Example", result[3])

    def test_an_unexpected_error_names_only_its_type(self):
        def broken(ctx, command, options):
            raise FileNotFoundError(2, "No such file", "/Users/someone/private/path")

        with mock.patch.dict(self.asana.HANDLERS, {"whoami": broken}):
            code, envelope, _, text = self.execute(["whoami"])
        self.assertEqual((code, envelope["error"]["type"]), (1, "FileNotFoundError"))
        self.assertNotIn("someone", text)

    def test_every_error_code_has_one_fixed_ascii_message(self):
        for code, (exit_code, message) in self.asana.ERRORS.items():
            self.assertIn(exit_code, (1, 2, 3, 4, 5, 6, 7, 8, 9), code)
            self.assertTrue(message and all(32 <= ord(c) <= 126 for c in message), code)
            self.assertNotIn("://", message)
        for code in ("network_error", "tls_failed", "deadline_exceeded", "asana_unavailable"):
            self.assertTrue(self.asana.ERRORS[code][1].endswith("no retry was made."), code)

    def test_calls_name_route_templates_never_gids(self):
        steps = (single(task_node()), page([attachment_node()]))
        envelope = self.execute(["attachments", "--task=" + TASK], *steps)[1]
        self.assertEqual(
            envelope["calls"],
            [
                {"endpoint": "GET /tasks/{task}", "status": 200},
                {"endpoint": "GET /attachments", "status": 200},
            ],
        )
        self.assertNotIn(TASK, json.dumps(envelope["calls"]))
        self.assertNotIn(ATTACHMENT, json.dumps(envelope["calls"]))
        # Fresh parent replies for every run: the opener calls a step with the request.
        project = lambda request: single(project_node())  # noqa: E731
        task = lambda request: single(task_node())  # noqa: E731
        for argv, steps, endpoints in (
            (
                ["projects", "--workspace=" + WORKSPACE],
                [page([])],
                ["/workspaces/{workspace}/projects"],
            ),
            (
                ["sections", "--project=" + PROJECT],
                [project, page([section_node()])],
                ["/projects/{project}", "/projects/{project}/sections"],
            ),
            (
                ["tasks", "--project=" + PROJECT],
                [project, page([task_node()])],
                ["/projects/{project}", "/projects/{project}/tasks"],
            ),
            (
                ["subtasks", "--task=" + TASK],
                [task, page([])],
                ["/tasks/{task}", "/tasks/{task}/subtasks"],
            ),
            (
                ["stories", "--task=" + TASK],
                [task, page([story_node()])],
                ["/tasks/{task}", "/tasks/{task}/stories"],
            ),
            (
                ["project", "--project=" + PROJECT],
                [single(project_node(notes=""))],
                ["/projects/{project}"],
            ),
            (TASK_ARGV, [task_reply()], ["/tasks/{task}"]),
        ):
            calls = self.execute(argv, *steps)[1]["calls"]
            self.assertEqual([call["endpoint"] for call in calls], ["GET " + e for e in endpoints])
            for gid in (WORKSPACE, PROJECT, TASK):
                self.assertNotIn(gid, json.dumps(calls), argv)
        self.assertEqual(
            sent(self.execute(["whoami"], single(user_node()), token_info())[2])[1],
            "POST /-/token_info",
        )


if __name__ == "__main__":
    unittest.main()
