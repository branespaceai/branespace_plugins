"""The signed continuation and --pages=N: the window, repeats, policy, budget and deadline."""

from __future__ import annotations

import base64
import json
import unittest

from tests.fakes import (
    FAKE_PAT,
    OAUTH_CREDENTIAL,
    POLICY,
    PROJECT,
    WALL,
    WORKSPACE,
    FakeOpener,
    ScriptTestCase,
    oauth_steps,
    page,
    project_node,
    query,
    single,
    task_node,
    workspace_node,
)

TASKS = ["tasks", "--project=" + PROJECT]


def task_page(start, offset=None, count=25, **fields):
    rows = [
        task_node(str(1300000000100000 + number), **fields)
        for number in range(start, start + count)
    ]
    return page(rows, offset)


def payload(token):
    part = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


def offsets(opener):
    return [dict(query(r)).get("offset") for r in opener.requests if "/tasks?" in r["url"]]


class PagingTests(ScriptTestCase):
    def first(self, argv, *pages, **keywords):
        return self.execute(argv, single(project_node()), *pages, **keywords)

    def test_a_signed_next_carries_the_listing_to_page_two(self):
        argv = TASKS + ["--filter=incomplete"]
        code, envelope, _, _ = self.first(argv, task_page(0, "offset-a"))
        self.assertEqual((code, envelope["next_status"]), (0, "more"))
        token = envelope["next"]
        self.assertRegex(token, r"\Atasks-2\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{22}\Z")
        self.assertLessEqual(len("--next=" + token), 7700)
        state = payload(token)
        self.assertEqual(
            {key: state[key] for key in ("v", "k", "g", "f", "n", "o", "p", "a", "d", "t")},
            {"v": 1, "k": "tasks", "g": PROJECT, "f": "incomplete", "n": None, "o": None}
            | {"p": 2, "a": "offset-a", "d": [], "t": WALL},
        )
        self.assertRegex(state["y"], r"\A[0-9a-f]{16}\Z")
        code, envelope, opener, _ = self.first(["tasks", "--next=" + token], task_page(25))
        self.assertEqual(code, 0)
        self.assertEqual(
            query(opener.requests[1])[2:], [("completed_since", "now"), ("offset", "offset-a")]
        )
        data = envelope["data"]
        self.assertEqual(
            (data["page"], data["pages_fetched"], data["filter"]), (2, 1, "incomplete")
        )
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "none"))

    def test_a_forged_or_foreign_next_is_refused_before_any_request(self):
        token = self.first(TASKS, task_page(0, "offset-a"))[1]["next"]
        head, body, tag = token.split(".")
        forged_tag = head + "." + body + "." + ("A" if tag[0] != "A" else "B") + tag[1:]
        for change in (
            {"p": 3},
            {"g": "1200000000000099"},
            {"f": "incomplete"},
            {"k": "subtasks"},
            {"v": 2},
        ):
            raw = json.dumps(dict(payload(token), **change), sort_keys=True, separators=(",", ":"))
            forged = (
                head + "." + base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=") + "." + tag
            )
            result = self.execute(["tasks", "--next=" + forged])
            self.assertError(result, "next_invalid", 2)
            self.assertEqual(result[2].requests, [])
        for value in (forged_tag, token.replace("tasks-2", "tasks-3", 1)):
            result = self.execute(["tasks", "--next=" + value])
            self.assertError(result, "next_invalid", 2)
            self.assertEqual(result[2].requests, [])
        self.assertError(self.execute(["subtasks", "--next=" + token]), "bad_arguments", 2)

    def test_a_changed_policy_or_credential_ends_every_next(self):
        token = self.first(TASKS, task_page(0, "offset-a"))[1]["next"]
        widened = self.home_with(
            "widened", policy=dict(POLICY, project_ids=[PROJECT, "1200000000000077"])
        )
        self.assertError(
            self.execute(["tasks", "--next=" + token], home=widened), "next_invalid", 2
        )
        # One more workspace, the same projects: the policy digest still changes.
        spaces = self.home_with(
            "spaces", policy=dict(POLICY, workspace_ids=[WORKSPACE, "1100000000000077"])
        )
        result = self.execute(["tasks", "--next=" + token], home=spaces)
        self.assertError(result, "next_invalid", 2)
        self.assertEqual(result[2].requests, [], "refused before any request")
        other = self.home_with("other", credential={"access_token": "x" + FAKE_PAT})
        self.assertError(self.execute(["tasks", "--next=" + token], home=other), "next_invalid", 2)
        oauth = self.home_with("oauth", credential=OAUTH_CREDENTIAL)
        self.assertError(self.execute(["tasks", "--next=" + token], home=oauth), "next_invalid", 2)
        same = self.home_with("same", policy=json.loads(json.dumps(POLICY)))
        steps = (single(project_node()), task_page(25))
        self.assertEqual(self.execute(["tasks", "--next=" + token], *steps, home=same)[0], 0)

    def test_an_oauth_next_is_keyed_by_the_refresh_token(self):
        oauth = self.home_with("oauth", credential=OAUTH_CREDENTIAL)
        steps = (*oauth_steps(), single(project_node()), task_page(0, "offset-a"))
        token = self.execute(TASKS, *steps, home=oauth)[1]["next"]
        steps = (*oauth_steps(), single(project_node()), task_page(25))
        self.assertEqual(self.execute(["tasks", "--next=" + token], *steps, home=oauth)[0], 0)
        rotated = self.home_with(
            "rotated", credential=dict(OAUTH_CREDENTIAL, refresh_token="other-refresh")
        )
        self.assertError(
            self.execute(["tasks", "--next=" + token], home=rotated), "next_invalid", 2
        )

    def test_a_next_expires_after_15_minutes(self):
        token = self.first(TASKS, task_page(0, "offset-a"))[1]["next"]
        for now, ok in (
            (WALL + 900, True),
            (WALL + 901, False),
            (WALL - 60, True),
            (WALL - 61, False),
        ):
            steps = (single(project_node()), task_page(25)) if ok else ()
            result = self.execute(["tasks", "--next=" + token], *steps, wall=lambda now=now: now)
            if ok:
                self.assertEqual(result[0], 0, now)
            else:
                self.assertError(result, "next_expired", 2)
                self.assertEqual(result[2].requests, [])

    def test_the_window_ends_at_page_ten(self):
        token, envelope = None, None
        for number in range(1, 11):
            argv = ["tasks", "--next=" + token] if token else TASKS
            envelope = self.first(argv, task_page(number * 25, "offset-" + str(number)))[1]
            self.assertEqual(envelope["data"]["page"], number)
            token = envelope["next"]
            if number < 10:
                self.assertEqual(len(payload(token)["d"]), number - 1)
        self.assertEqual((token, envelope["next_status"]), (None, "window_end"))

    def test_a_repeated_offset_stops_the_window_even_across_commands(self):
        envelope = self.first(TASKS, task_page(0, "offset-a"))[1]
        envelope = self.first(["tasks", "--next=" + envelope["next"]], task_page(25, "offset-b"))[1]
        self.assertEqual(envelope["next_status"], "more")
        envelope = self.first(["tasks", "--next=" + envelope["next"]], task_page(50, "offset-a"))[1]
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "repeated"))
        envelope = self.first(
            TASKS + ["--pages=3"], task_page(0, "offset-a"), task_page(25, "offset-a")
        )[1]
        self.assertEqual(
            (envelope["data"]["pages_fetched"], envelope["next_status"]), (2, "repeated")
        )

    def test_next_page_uri_and_path_are_never_followed(self):
        reply = page([task_node()], "offset-a")
        reply.body = json.dumps(
            {
                "data": [task_node()],
                "next_page": {
                    "offset": "offset-a",
                    "uri": "https://evil.test/x?token=1",
                    "path": "/../x",
                },
            }
        ).encode()
        code, envelope, _, _ = self.first(TASKS, reply)
        _, _, opener, _ = self.first(["tasks", "--next=" + envelope["next"]], task_page(25))
        self.assertTrue(
            all(
                r["url"].startswith("https://app.asana.com/api/1.0/projects/")
                for r in opener.requests
            )
        )
        self.assertEqual(offsets(opener), ["offset-a"])

    def test_page_shapes_are_strict(self):
        for value in (
            {"data": [task_node()] * 26, "next_page": None},
            {"data": [task_node()]},
            {"data": {}, "next_page": None},
            {"data": [task_node()], "next_page": {"offset": ""}},
            {"data": [task_node()], "next_page": {"offset": "a" * 8193}},
            {"data": [task_node()], "next_page": {"offset": "a\nb"}},
            {"data": [task_node()], "next_page": {"offset": 7}},
            {"data": [task_node()], "next_page": "offset"},
            {"data": ["x"], "next_page": None},
        ):
            reply = page([])
            reply.body = json.dumps(value).encode()
            self.assertError(self.first(TASKS, reply), "bad_response", 1)
        code, envelope, _, _ = self.first(TASKS, page([task_node()] * 25, "a" * 8192))
        self.assertEqual((code, envelope["next_status"]), (0, "too_long"))
        self.assertIsNone(envelope["next"], "too_long carries no next")


class ManyPagesTests(ScriptTestCase):
    def run_pages(self, argv, *pages, clock=None):
        return self.execute(argv, single(project_node()), *pages, clock=clock)

    def test_four_pages_in_one_command(self):
        pages = [task_page(25 * i, "offset-" + str(i)) for i in range(4)]
        code, envelope, opener, _ = self.run_pages(TASKS + ["--pages=4"], *pages)
        self.assertEqual((code, len(opener.requests)), (0, 5))
        data = envelope["data"]
        self.assertEqual((data["page"], data["pages_fetched"], len(data["rows"])), (1, 4, 100))
        self.assertEqual(offsets(opener), [None, "offset-0", "offset-1", "offset-2"])
        self.assertEqual((envelope["next_status"], payload(envelope["next"])["p"]), ("more", 5))
        self.assertEqual(len(payload(envelope["next"])["d"]), 3)

    def test_from_page_p_at_most_eleven_minus_p_pages(self):
        token = None
        for number in range(1, 9):
            argv = ["tasks", "--next=" + token] if token else TASKS
            token = self.run_pages(argv, task_page(number * 25, "offset-" + str(number)))[1]["next"]
        self.assertEqual(payload(token)["p"], 9)
        pages = [task_page(1000 + 25 * i, "offset-x" + str(i)) for i in range(2)]
        code, envelope, opener, _ = self.run_pages(
            ["tasks", "--next=" + token, "--pages=4"], *pages
        )
        self.assertEqual((code, envelope["data"]["pages_fetched"], len(opener.requests)), (0, 2, 3))
        self.assertEqual(envelope["next_status"], "window_end")

    def test_a_page_over_the_budget_is_held_back_and_next_starts_at_it(self):
        wide = "\u00e9" * 250
        pages = [task_page(25 * i, "offset-" + str(i), name=wide) for i in range(4)]
        code, envelope, opener, _ = self.run_pages(TASKS + ["--pages=4"], *pages)
        self.assertEqual(code, 0)
        data = envelope["data"]
        self.assertEqual((data["pages_fetched"], envelope["next_status"]), (1, "budget"))
        self.assertFalse(envelope["truncated"])
        self.assertEqual(len(data["rows"]), 25)
        self.assertEqual(len(opener.requests), 3, "the held-back page was fetched once")
        state = payload(envelope["next"])
        self.assertEqual((state["p"], state["a"]), (2, "offset-0"))

    def test_one_page_over_the_budget_drops_rows_and_offers_no_next(self):
        wide = "\u00e9" * 500
        reply = task_page(0, "offset-a", name=wide)
        code, envelope, _, text = self.run_pages(TASKS, reply)
        self.assertEqual(code, 0)
        self.assertTrue(envelope["truncated"])
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "truncated"))
        kept = len(envelope["data"]["rows"])
        self.assertEqual(envelope["data"]["omitted"], {"rows": 25 - kept})
        self.assertGreater(kept, 0)
        self.assertLess(len(text), 65536)

    def test_a_page_that_cannot_start_in_time_ends_the_command(self):
        pages = [task_page(25 * i, "offset-" + str(i)) for i in range(4)]
        opener = FakeOpener(single(project_node()), *pages)
        clock = lambda: 1000.0 if len(opener.requests) < 3 else 1065.0  # noqa: E731
        code, envelope, _, _ = self.execute(TASKS + ["--pages=4"], opener=opener, clock=clock)
        self.assertEqual((code, envelope["next_status"]), (0, "deadline"))
        self.assertEqual((envelope["data"]["pages_fetched"], len(opener.requests)), (2, 3))
        self.assertEqual(
            (payload(envelope["next"])["p"], payload(envelope["next"])["a"]), (3, "offset-1")
        )

    def test_an_error_on_a_later_page_discards_every_page(self):
        broken = page([task_node(memberships=[])])
        result = self.run_pages(
            TASKS + ["--pages=3"], task_page(0, "offset-a", name="First page row"), broken
        )
        self.assertError(result, "bad_response", 1)
        self.assertNotIn("First page row", result[3])

    def test_workspaces_page_without_a_parent_read(self):
        reply = page([workspace_node()], "offset-a")
        code, envelope, opener, _ = self.execute(["workspaces"], reply)
        self.assertEqual((code, len(opener.requests)), (0, 1))
        self.assertEqual(
            (payload(envelope["next"])["g"], payload(envelope["next"])["k"]), (None, "workspaces")
        )
        self.assertEqual(envelope["data"]["rows"][0]["gid"], WORKSPACE)


if __name__ == "__main__":
    unittest.main()
