"""The read commands: projections, coverage, the allowlist, integrity checks, cuts and escapes."""

from __future__ import annotations

import json
import unittest

from tests.fakes import (
    ATTACHMENT,
    DOWNLOAD_URL,
    OTHER_PROJECT,
    OTHER_WORKSPACE,
    POLICY,
    PROJECT,
    SECTION,
    SUBTASK,
    TASK,
    THIRD_PROJECT,
    USER,
    WORKSPACE,
    ScriptTestCase,
    attachment_node,
    membership,
    page,
    project_node,
    section_node,
    sent,
    single,
    story_node,
    task_node,
    token_info,
    user_node,
    workspace_node,
)

TASK_KEYS = [
    "assignee",
    "completed",
    "due_at",
    "due_on",
    "gid",
    "memberships",
    "memberships_outside",
]
TASK_KEYS += ["modified_at", "name", "parent", "subtype", "workspace"]
FULL_KEYS = sorted(
    TASK_KEYS + ["custom_fields", "notes", "num_subtasks", "stamp", "start_at", "start_on"]
)
EVERY_PROJECT = {"workspace_ids": [WORKSPACE], "project_ids": []}


class Reads(ScriptTestCase):
    def listing(self, argv, parent, *pages, **keywords):
        return self.execute(argv, single(parent), *pages, **keywords)


class WhoamiAndWorkspaceTests(Reads):
    def test_whoami_shows_the_user_policy_and_token_expiry(self):
        code, envelope, opener, _ = self.execute(
            ["whoami"], single(user_node(email="x")), token_info()
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            envelope["data"],
            {
                "user": {"gid": USER, "name": "Pat Example"},
                "credential_kind": "personal_access_token",
                "policy_counts": {"workspaces": 1, "projects": 1},
                "project_scope": "listed",
                "token_active": True,
                "token_expires_at": "2036-09-14T10:13:20Z",
                "scopes": None,
            },
        )
        self.assertTrue(envelope["untrusted"])
        self.assertNotIn("default", json.dumps(envelope), "a PAT's scope is never printed")
        self.assertNotIn("fake-client-id", json.dumps(envelope))
        self.assertEqual(json.dumps(envelope["data"]).count("email"), 0)

    def test_workspaces_print_only_allowed_ones_and_count_the_rest(self):
        rows = [workspace_node(), workspace_node(OTHER_WORKSPACE, name="Guest org")]
        code, envelope, _, text = self.execute(["workspaces"], page(rows))
        self.assertEqual(code, 0)
        self.assertEqual(
            envelope["data"]["rows"],
            [{"gid": WORKSPACE, "name": "Workspace 1", "organization": True, "allowed": True}],
        )
        self.assertEqual(envelope["data"]["withheld"], 1)
        self.assertNotIn("Guest org", text)
        self.assertNotIn(OTHER_WORKSPACE, text)
        self.assertIn("only counted in withheld", envelope["coverage"])

    def test_workspace_rows_must_be_workspaces(self):
        for row in (
            dict(workspace_node(), resource_type="project"),
            dict(workspace_node(), gid="1/2"),
            "x",
        ):
            self.assertError(self.execute(["workspaces"], page([row])), "bad_response", 1)


class ProjectTests(Reads):
    def test_projects_check_the_workspace_before_any_request(self):
        result = self.execute(["projects", "--workspace=" + OTHER_WORKSPACE])
        self.assertError(result, "outside_allowlist", 5)
        self.assertEqual(result[2].requests, [])

    def test_projects_print_only_allowed_projects_with_a_project_list(self):
        rows = [project_node(), project_node(OTHER_PROJECT, name="Hidden project")]
        code, envelope, _, text = self.execute(["projects", "--workspace=" + WORKSPACE], page(rows))
        self.assertEqual(code, 0)
        self.assertEqual([row["gid"] for row in envelope["data"]["rows"]], [PROJECT])
        self.assertEqual(
            (envelope["data"]["withheld"], envelope["data"]["workspace"]), (1, {"gid": WORKSPACE})
        )
        self.assertNotIn("Hidden project", text)
        self.assertIn("may time out for large domains", envelope["coverage"])
        everything = self.home_with("all", policy=EVERY_PROJECT)
        code, envelope, _, _ = self.execute(
            ["projects", "--workspace=" + WORKSPACE], page(rows), home=everything
        )
        self.assertEqual(
            ([row["gid"] for row in envelope["data"]["rows"]], envelope["data"]["withheld"]),
            ([PROJECT, OTHER_PROJECT], 0),
        )

    def test_a_project_row_of_another_workspace_fails_the_page(self):
        rows = [project_node(), project_node(OTHER_PROJECT, workspace=OTHER_WORKSPACE)]
        result = self.execute(["projects", "--workspace=" + WORKSPACE], page(rows))
        self.assertError(result, "bad_response", 1)

    def test_one_project_with_notes(self):
        code, envelope, opener, _ = self.execute(
            ["project", "--project=" + PROJECT], single(project_node(notes="Goals"))
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            envelope["data"]["project"],
            {
                "gid": PROJECT,
                "name": "Project 2",
                "archived": False,
                "workspace": {"gid": WORKSPACE, "name": "Workspace 1"},
                "modified_at": "2026-09-20T10:00:00.000Z",
                "view": "list",
                "notes": "Goals",
            },
        )
        self.assertEqual(envelope["coverage"], self.model.COVERAGE["project"])

    def test_project_checks_before_and_after_the_request(self):
        result = self.execute(["project", "--project=" + OTHER_PROJECT])
        self.assertError(result, "outside_allowlist", 5)
        self.assertEqual(result[2].requests, [])
        moved = single(project_node(workspace=OTHER_WORKSPACE, name="Secret name"))
        result = self.execute(["project", "--project=" + PROJECT], moved)
        self.assertError(result, "outside_allowlist", 5)
        self.assertNotIn("Secret name", result[3])
        for reply in (
            single(project_node(OTHER_PROJECT)),
            single(dict(project_node(), archived="no")),
            single(dict(project_node(), workspace=None)),
            single(dict(project_node(), resource_type="task")),
            page([project_node()]),
        ):
            self.assertError(
                self.execute(["project", "--project=" + PROJECT], reply), "bad_response", 1
            )
        everything = self.home_with("all", policy=EVERY_PROJECT)
        self.assertEqual(
            self.execute(
                ["project", "--project=" + OTHER_PROJECT],
                single(project_node(OTHER_PROJECT, notes="")),
                home=everything,
            )[0],
            0,
        )


class SectionAndTaskListTests(Reads):
    def test_sections_of_the_listed_project_only(self):
        code, envelope, _, _ = self.listing(
            ["sections", "--project=" + PROJECT], project_node(), page([section_node()])
        )
        self.assertEqual(code, 0)
        self.assertEqual(envelope["data"]["rows"], [{"gid": SECTION, "name": "Section 5"}])
        self.assertEqual(envelope["data"]["project"], {"gid": PROJECT, "name": "Project 2"})
        result = self.listing(
            ["sections", "--project=" + PROJECT],
            project_node(),
            page([section_node(project=OTHER_PROJECT)]),
        )
        self.assertError(result, "bad_response", 1)

    def test_the_parent_read_enforces_the_allowlist_on_every_page(self):
        moved = project_node(workspace=OTHER_WORKSPACE)
        for argv in (["sections", "--project=" + PROJECT], ["tasks", "--project=" + PROJECT]):
            result = self.execute(argv, single(moved))
            self.assertError(result, "outside_allowlist", 5)
            self.assertEqual(len(result[2].requests), 1)
            self.assertError(
                self.execute(argv, single(project_node(OTHER_PROJECT))), "bad_response", 1
            )
        self.assertError(
            self.execute(["tasks", "--project=" + OTHER_PROJECT]), "outside_allowlist", 5
        )

    def test_task_rows_carry_memberships_split_by_the_allowlist(self):
        shared = task_node(
            memberships=[membership(), membership(OTHER_PROJECT, None)], name="Shared"
        )
        code, envelope, _, text = self.listing(
            ["tasks", "--project=" + PROJECT], project_node(), page([shared])
        )
        self.assertEqual(code, 0)
        (row,) = envelope["data"]["rows"]
        self.assertEqual(sorted(row), TASK_KEYS)
        self.assertEqual(
            row["memberships"],
            [
                {
                    "project": {"gid": PROJECT, "name": "Project 2"},
                    "section": {"gid": SECTION, "name": "Section"},
                }
            ],
        )
        self.assertEqual(row["memberships_outside"], 1)
        self.assertNotIn(OTHER_PROJECT, text)
        self.assertNotIn("Project 8", text)
        self.assertIn("A task can be in several projects", envelope["coverage"])
        self.assertIsNone(envelope["data"]["filter"])
        everything = self.home_with("all", policy=EVERY_PROJECT)
        envelope = self.listing(
            ["tasks", "--project=" + PROJECT], project_node(), page([shared]), home=everything
        )[1]
        self.assertEqual(
            (
                len(envelope["data"]["rows"][0]["memberships"]),
                envelope["data"]["rows"][0]["memberships_outside"],
            ),
            (2, 0),
        )

    def test_a_task_row_without_the_listed_project_or_in_another_workspace_fails_the_page(self):
        for row in (
            task_node(memberships=[membership(OTHER_PROJECT)]),
            task_node(memberships=[]),
            task_node(workspace=OTHER_WORKSPACE),
            dict(task_node(), completed="yes"),
            dict(task_node(), due_on=7),
            dict(task_node(), memberships=[{"project": None}]),
            dict(task_node(), memberships=[membership()] * 101),
        ):
            result = self.listing(
                ["tasks", "--project=" + PROJECT],
                project_node(),
                page([task_node(name="Kept"), row]),
            )
            self.assertError(result, "bad_response", 1)
            self.assertNotIn("Kept", result[3])

    def test_the_same_gid_through_two_projects_is_one_task_and_same_names_stay_distinct(self):
        both = POLICY | {"project_ids": [PROJECT, OTHER_PROJECT]}
        home = self.home_with("both", policy=both)
        twice = task_node(memberships=[membership(), membership(OTHER_PROJECT)])
        first = self.listing(
            ["tasks", "--project=" + PROJECT], project_node(), page([twice]), home=home
        )[1]
        second = self.listing(
            ["tasks", "--project=" + OTHER_PROJECT],
            project_node(OTHER_PROJECT),
            page([twice]),
            home=home,
        )[1]
        self.assertEqual(first["data"]["rows"][0]["gid"], second["data"]["rows"][0]["gid"])
        same = [
            task_node("1300000000000011", name="Same"),
            task_node("1300000000000012", name="Same"),
        ]
        rows = self.listing(["tasks", "--project=" + PROJECT], project_node(), page(same))[1][
            "data"
        ]["rows"]
        self.assertEqual([row["gid"] for row in rows], ["1300000000000011", "1300000000000012"])


class TaskTests(Reads):
    def test_one_task_with_notes_custom_fields_memberships_and_stamp(self):
        code, envelope, _, _ = self.execute(
            ["task", "--task=" + TASK], single(task_node(full=True))
        )
        self.assertEqual(code, 0)
        task = envelope["data"]["task"]
        self.assertEqual(sorted(task), FULL_KEYS)
        self.assertEqual(
            task["custom_fields"],
            [{"gid": "1700000000000001", "name": "Priority", "type": "enum", "value": "High"}],
        )
        self.assertRegex(task["stamp"], r"\A[0-9a-f]{64}\Z")
        self.assertIn("inherited through parent tasks, outside the allowlist", envelope["coverage"])

    def test_the_stamp_covers_memberships_even_when_modified_at_is_unchanged(self):
        first = self.execute(["task", "--task=" + TASK], single(task_node(full=True)))[1]["data"][
            "task"
        ]["stamp"]
        moved = task_node(full=True, memberships=[membership(), membership(OTHER_PROJECT)])
        second = self.execute(["task", "--task=" + TASK], single(moved))[1]["data"]["task"]["stamp"]
        self.assertNotEqual(first, second)
        again = self.execute(["task", "--task=" + TASK], single(task_node(full=True)))[1]["data"][
            "task"
        ]["stamp"]
        self.assertEqual(first, again)
        field = dict(task_node(full=True)["custom_fields"][0], display_value="Low")
        revalued = task_node(full=True, custom_fields=[field])
        third = self.execute(["task", "--task=" + TASK], single(revalued))[1]["data"]["task"]
        self.assertNotEqual(first, third["stamp"], "a custom-field value is in the stamp")

    def test_the_direct_membership_rule(self):
        for row, code in (
            (
                task_node(full=True, memberships=[membership(OTHER_PROJECT, None)], name="Secret"),
                "outside_allowlist",
            ),
            (task_node(full=True, memberships=[], parent=TASK, name="Secret"), "outside_allowlist"),
            (task_node(full=True, workspace=OTHER_WORKSPACE, name="Secret"), "outside_allowlist"),
            (task_node(SUBTASK, full=True), "bad_response"),
            (dict(task_node(full=True), notes=None), "bad_response"),
            (dict(task_node(full=True), resource_type="story"), "bad_response"),
        ):
            result = self.execute(["task", "--task=" + TASK], single(row))
            self.assertError(result, code, 5 if code == "outside_allowlist" else 1)
            self.assertNotIn("Secret", result[3])
        everything = self.home_with("all", policy=EVERY_PROJECT)
        orphan = task_node(full=True, memberships=[], parent=TASK)
        self.assertEqual(
            self.execute(["task", "--task=" + TASK], single(orphan), home=everything)[0], 0
        )

    def test_long_texts_are_cut_and_flagged_never_silently(self):
        m = self.model
        long = task_node(full=True, name="n" * 501, notes="x" * 20001)
        long["custom_fields"] = [
            {"gid": "1", "name": "f" * 501, "resource_subtype": "text", "display_value": "v" * 1501}
        ]
        long["assignee"] = {"gid": USER, "name": "a" * 501}
        task = self.execute(["task", "--task=" + TASK], single(long))[1]["data"]["task"]
        self.assertEqual((len(task["name"]), len(task["notes"])), (m.MAX_NAME, m.MAX_TASK_NOTES))
        self.assertEqual(task["cut"], ["name", "notes"])
        self.assertEqual(task["custom_fields"][0]["cut"], ["name", "value"])
        self.assertEqual(task["assignee"]["cut"], ["name"])
        fits = task_node(full=True, name="n" * 500, notes="x" * 20000)
        task = self.execute(["task", "--task=" + TASK], single(fits))[1]["data"]["task"]
        self.assertNotIn("cut", task)

    def test_an_oversized_task_drops_notes_then_fields_and_says_so(self):
        big = task_node(full=True, notes="\u0001" * 20000)
        code, envelope, _, text = self.execute(["task", "--task=" + TASK], single(big))
        self.assertEqual(code, 0)
        self.assertTrue(envelope["truncated"])
        self.assertGreater(envelope["data"]["omitted"]["notes"], 0)
        self.assertLess(len(text), 65536)

    def test_hidden_and_bidirectional_characters_print_as_escapes(self):
        tricky = task_node(full=True, name="a\u202eb\u200bc\u2066d", notes="line\nnext ```")
        code, _, _, text = self.execute(["task", "--task=" + TASK], single(tricky))
        self.assertEqual(code, 0)
        for escape in ("\\u202e", "\\u200b", "\\u2066", "\\n"):
            self.assertIn(escape, text)


class SubtaskTests(Reads):
    def test_subtasks_outside_the_allowlist_are_withheld_and_counted(self):
        rows = [
            task_node(SUBTASK, parent=TASK),
            task_node("1300000000000013", parent=TASK, memberships=[], name="Inherited secret"),
            task_node(
                "1300000000000014",
                parent=TASK,
                memberships=[membership(OTHER_PROJECT)],
                name="Other secret",
            ),
        ]
        code, envelope, _, text = self.listing(
            ["subtasks", "--task=" + TASK], task_node(), page(rows)
        )
        self.assertEqual(code, 0)
        self.assertEqual([row["gid"] for row in envelope["data"]["rows"]], [SUBTASK])
        self.assertEqual(envelope["data"]["withheld"], 2)
        for secret in (
            "Inherited secret",
            "Other secret",
            "1300000000000013",
            "1300000000000014",
            OTHER_PROJECT,
        ):
            self.assertNotIn(secret, text)
        self.assertIn("One level only, no recursion", envelope["coverage"])

    def test_a_subtask_of_another_parent_fails_the_page(self):
        for parent in (SUBTASK, None):
            rows = [task_node(SUBTASK, parent=TASK), task_node("1300000000000015", parent=parent)]
            self.assertError(
                self.listing(["subtasks", "--task=" + TASK], task_node(), page(rows)),
                "bad_response",
                1,
            )

    def test_the_parent_must_be_allowed_and_be_the_task_asked_for(self):
        result = self.execute(
            ["subtasks", "--task=" + TASK],
            single(task_node(memberships=[membership(OTHER_PROJECT)])),
        )
        self.assertError(result, "outside_allowlist", 5)
        self.assertEqual(len(result[2].requests), 1)
        self.assertError(
            self.execute(["subtasks", "--task=" + TASK], single(task_node(SUBTASK))),
            "bad_response",
            1,
        )


class StoryTests(Reads):
    def test_comments_and_activity_are_told_apart_by_subtype_only(self):
        rows = [
            story_node(),
            story_node(
                "1600000000000002", subtype="assigned", text="comment_added: looks like one"
            ),
        ]
        code, envelope, _, _ = self.listing(["stories", "--task=" + TASK], task_node(), page(rows))
        self.assertEqual(code, 0)
        self.assertEqual(
            [(row["subtype"], row["kind"]) for row in envelope["data"]["rows"]],
            [("comment_added", "comment"), ("assigned", "activity")],
        )
        self.assertEqual(
            sorted(envelope["data"]["rows"][0]),
            ["author", "created_at", "gid", "kind", "subtype", "text"],
        )
        self.assertEqual((envelope["data"]["kind"], envelope["data"]["order"]), (None, None))
        self.assertNotIn("Newest first", envelope["coverage"])
        system = story_node(created_by=None, subtype="section_changed")
        self.assertIsNone(
            self.listing(["stories", "--task=" + TASK], task_node(), page([system]))[1]["data"][
                "rows"
            ][0]["author"]
        )

    def test_comments_only_refuses_any_other_story(self):
        argv = ["stories", "--task=" + TASK, "--kind=comments"]
        envelope = self.listing(argv, task_node(), page([story_node()]))[1]
        self.assertEqual(envelope["data"]["kind"], "comments")
        result = self.listing(
            argv,
            task_node(),
            page([story_node(), story_node("1600000000000002", subtype="assigned")]),
        )
        self.assertError(result, "bad_response", 1)

    def test_newest_first_carries_asanas_warning(self):
        envelope = self.listing(
            ["stories", "--task=" + TASK, "--order=newest"], task_node(), page([story_node()])
        )[1]
        self.assertIn("Asana may truncate the feed before ordering", envelope["coverage"])
        self.assertIn("the true newest stories can be missing", envelope["coverage"])
        self.assertEqual(envelope["data"]["order"], "newest")
        self.assertIn("comments and activity, newest first.", envelope["coverage"])
        self.assertNotIn("oldest", envelope["coverage"], "one order only")
        for argv in (
            ["stories", "--task=" + TASK],
            ["stories", "--task=" + TASK, "--kind=comments"],
        ):
            coverage = self.listing(argv, task_node(), page([story_node()]))[1]["coverage"]
            self.assertIn("comments and activity, oldest first.", coverage)
            self.assertNotIn("newest", coverage, "Asana's default order is oldest first")
        argv = ["stories", "--task=" + TASK, "--kind=comments", "--order=newest"]
        coverage = self.listing(argv, task_node(), page([story_node()]))[1]["coverage"]
        self.assertIn("newest first.", coverage)
        self.assertIn("Comments only", coverage)
        self.assertNotIn("oldest", coverage)

    def test_a_story_of_another_task_fails_the_page(self):
        for target in (
            {"gid": SUBTASK, "resource_type": "task"},
            {"gid": TASK, "resource_type": "project"},
            None,
        ):
            row = dict(story_node(), target=target)
            self.assertError(
                self.listing(["stories", "--task=" + TASK], task_node(), page([row])),
                "bad_response",
                1,
            )

    def test_story_text_is_cut_at_10000_and_html_is_never_requested(self):
        long = story_node(text="t" * 10001)
        row = self.listing(["stories", "--task=" + TASK], task_node(), page([long]))[1]["data"][
            "rows"
        ][0]
        self.assertEqual((len(row["text"]), row["cut"]), (10000, ["text"]))
        self.assertNotIn("html", self.model.STORY_FIELDS)


class AttachmentListTests(Reads):
    def test_attachments_print_metadata_only(self):
        rows = [
            attachment_node(
                download_url=DOWNLOAD_URL, view_url=DOWNLOAD_URL, permanent_url=DOWNLOAD_URL
            ),
            attachment_node("1400000000000005", host="gdrive", name="Plan.txt", size=None),
            attachment_node("1400000000000006", name="photo.PNG"),
            attachment_node("1400000000000007", name="README.MD"),
        ]
        code, envelope, _, text = self.listing(
            ["attachments", "--task=" + TASK], task_node(), page(rows)
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            envelope["data"]["rows"][0],
            {
                "gid": ATTACHMENT,
                "name": "notes.txt",
                "host": "asana",
                "created_at": "2026-09-20T10:00:00.000Z",
                "size": 24,
                "text_readable": True,
            },
        )
        self.assertEqual(
            [row["text_readable"] for row in envelope["data"]["rows"]], [True, False, False, True]
        )
        self.assertNotIn("asana-download", text)
        self.assertNotIn("download_url", self.model.ATTACHMENT_FIELDS)
        self.assertIn("No download address is printed", envelope["coverage"])

    def test_an_attachment_of_another_task_fails_the_page(self):
        for parent in (
            {"gid": SUBTASK, "resource_type": "task"},
            {"gid": TASK, "resource_type": "project"},
            None,
        ):
            row = dict(attachment_node(), parent=parent)
            self.assertError(
                self.listing(["attachments", "--task=" + TASK], task_node(), page([row])),
                "bad_response",
                1,
            )
        long = attachment_node(name="n" * 256 + ".txt")
        row = self.listing(["attachments", "--task=" + TASK], task_node(), page([long]))[1]["data"][
            "rows"
        ][0]
        self.assertEqual((len(row["name"]), row["cut"]), (255, ["name"]))
        for bad in (
            dict(attachment_node(), size=-1),
            dict(attachment_node(), size="24"),
            dict(attachment_node(), name=None),
        ):
            self.assertError(
                self.listing(["attachments", "--task=" + TASK], task_node(), page([bad])),
                "bad_response",
                1,
            )

    def test_every_listing_names_its_requests(self):
        _, _, opener, _ = self.listing(["attachments", "--task=" + TASK], task_node(), page([]))
        self.assertEqual(sent(opener), ["GET /api/1.0/tasks/" + TASK, "GET /api/1.0/attachments"])
        self.assertEqual(THIRD_PROJECT[-1], "7")


if __name__ == "__main__":
    unittest.main()
