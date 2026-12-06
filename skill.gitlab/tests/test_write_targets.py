"""A note goes only on the issue or merge request the user named, and a write succeeds only with
the link glab prints for it, in each form GitLab gives.

GitLab now links an ordinary issue as /-/work_items/NUMBER, the form that tasks and other work
items share, and older GitLab, and incidents still, as /-/issues/NUMBER (found on 2026-12-04).
glab prints these links unchanged and checks no type before `glab issue note` posts, so the skill
accepts both forms for the same host, project and number, and only `issue_type` `issue` or, from
2026-12-05 (the owner's decision), `incident` lets a note go on an issue. A Service Desk ticket can
have the type `issue`, and GitLab's Support Bot is the author of every ticket, so an issue whose
`author` is `support-bot` takes no note either (found on 2026-12-05).
"""

from __future__ import annotations

import re
import unittest
from collections import Counter

from tests.support import (
    COMMANDS_MD,
    ISSUE_NOTES_JQ,
    ISSUE_VIEW_JQ,
    ITEM_LINK_FORMS,
    NOTE_ANCHOR,
    NOTE_ISSUE_TYPES,
    README_MD,
    SAFETY_MD,
    SKILL_MD,
    SUPPORT_BOT,
    WRITES,
    item_link,
    may_note_on,
    normalized,
    read_text,
    write_succeeded,
)

_HOST = "gitlab.com"
_PROJECT = "example-group/example-project"
_LINK = "https://gitlab.com/example-group/example-project/-/"
_OTHER_PROJECT = "https://gitlab.com/example-group/other-project/-/"


def _issue(**changes: object) -> dict:
    """The "read issue" fields the check uses, for issue 17 of the project, with changes."""
    return {
        "iid": 17,
        "issue_type": "issue",
        "author": "example-user",
        "discussion_locked": False,
        "web_url": _LINK + "work_items/17",
        **changes,
    }


def _merge_request(**changes: object) -> dict:
    """The "read merge request" fields the check uses, for merge request 17, with changes."""
    return {
        "iid": 17,
        "discussion_locked": False,
        "web_url": _LINK + "merge_requests/17",
        **changes,
    }


class NoteTargetTests(unittest.TestCase):
    def test_read_issue_prints_the_fields_the_check_needs(self) -> None:
        self.assertEqual(NOTE_ISSUE_TYPES, {"issue", "incident"})
        for expression in (ISSUE_VIEW_JQ, ISSUE_NOTES_JQ):
            names = re.findall(r"[a-z_]+", expression)
            for field in ("issue_type", "author", "discussion_locked", "web_url"):
                self.assertIn(field, names, field)
            self.assertIn("author: .author.username", expression)
        self.assertEqual(SUPPORT_BOT, "support-bot")

    def test_an_issue_takes_a_note_in_either_link_form(self) -> None:
        for read in (
            _issue(),
            _issue(web_url=_LINK + "issues/17"),
            # PROJECT may differ in upper and lower case.
            _issue(web_url="https://gitlab.com/Example-Group/Example-Project/-/work_items/17"),
            _issue(web_url="https://gitlab.com/EXAMPLE-GROUP/example-project/-/issues/17"),
            # Incidents keep the legacy link and take notes again from 2026-12-05.
            _issue(issue_type="incident", web_url=_LINK + "issues/17"),
            _issue(issue_type="incident"),
            # Any author but the Support Bot, including none (a deleted user's issues show `ghost`).
            _issue(author="ghost"),
            _issue(author=None),
        ):
            self.assertTrue(may_note_on("issue", read, _HOST, _PROJECT, "17"), read)
        own = _issue(web_url="https://gitlab.example.com/platform/tools/deploy-bot/-/work_items/5")
        self.assertTrue(
            may_note_on("issue", own, "gitlab.example.com", "platform/tools/deploy-bot", "5")
        )
        self.assertTrue(may_note_on("merge request", _merge_request(), _HOST, _PROJECT, "17"))

    def test_other_work_items_and_other_links_take_no_note(self) -> None:
        refused = (
            # Other types share both link forms, and glab would post on them.
            _issue(issue_type="task"),
            _issue(issue_type="test_case", web_url=_LINK + "issues/17"),
            _issue(issue_type="ticket", web_url=_LINK + "issues/17"),
            _issue(issue_type="objective"),
            _issue(issue_type="ISSUE"),
            _issue(issue_type="Incident"),
            _issue(issue_type=["incident"]),
            _issue(issue_type=None),
            {name: value for name, value in _issue().items() if name != "issue_type"},
            # The Support Bot is the author of every Service Desk ticket, whatever its type.
            _issue(author="support-bot"),
            _issue(author="support-bot", web_url=_LINK + "issues/17"),
            _issue(issue_type="incident", author="support-bot"),
            {name: value for name, value in _issue().items() if name != "author"},
            # Another number, project or host.
            _issue(web_url=_LINK + "work_items/18"),
            _issue(web_url=_LINK + "issues/170"),
            _issue(web_url=_LINK + "work_items/017"),
            _issue(web_url=_OTHER_PROJECT + "work_items/17"),
            _issue(web_url=_OTHER_PROJECT + "issues/17"),
            _issue(web_url="https://gitlab.com/example-group/example-project-2/-/work_items/17"),
            _issue(web_url="https://gitlab.com/example-group/example-project/sub/-/issues/17"),
            _issue(web_url="https://gitlab.com/example-group/-/work_items/17"),
            _issue(web_url="https://gitlab.com/groups/example-group/-/work_items/17"),
            _issue(web_url="https://gitlab.example.com/example-group/example-project/-/issues/17"),
            _issue(web_url="https://www.gitlab.com/example-group/example-project/-/work_items/17"),
            _issue(web_url="https://GitLab.com/example-group/example-project/-/work_items/17"),
            _issue(web_url="http://gitlab.com/example-group/example-project/-/work_items/17"),
            # A merge request or an epic where an issue is expected.
            _issue(web_url=_LINK + "merge_requests/17"),
            _issue(web_url=_LINK + "epics/17"),
            # Anything more or less than the link.
            _issue(web_url=_LINK + "work_items/17#note_1"),
            _issue(web_url=_LINK + "work_items/17/"),
            _issue(web_url=_LINK + "issues/17?x=1"),
            _issue(web_url=_LINK + "work_items/17 "),
            _issue(web_url=_LINK + "work_items/17\n"),
            _issue(web_url=_LINK + "issues/17/-/work_items/17"),
            _issue(web_url=_LINK + "work_items"),
            _issue(web_url=None),
            # A locked discussion, in either link form.
            _issue(discussion_locked=True),
            _issue(web_url=_LINK + "issues/17", discussion_locked=True),
        )
        for read in refused:
            self.assertFalse(may_note_on("issue", read, _HOST, _PROJECT, "17"), read)
        # Only ASCII letters may differ in case: U+212A KELVIN SIGN lower-cases to k.
        kelvin = _issue(web_url="https://gitlab.com/\u212ait-group/kit/-/work_items/17")
        self.assertFalse(may_note_on("issue", kelvin, _HOST, "kit-group/kit", "17"))
        upper = _issue(web_url="https://gitlab.com/Kit-Group/KIT/-/work_items/17")
        self.assertTrue(may_note_on("issue", upper, _HOST, "kit-group/kit", "17"))

    def test_a_merge_request_takes_a_note_only_under_its_own_link(self) -> None:
        refused = (
            _merge_request(iid=18),
            _merge_request(iid="17"),
            _merge_request(iid=None),
            _merge_request(web_url=_LINK + "merge_requests/18"),
            # An issue's or work item's link where a merge request is expected.
            _merge_request(web_url=_LINK + "work_items/17"),
            _merge_request(web_url=_LINK + "issues/17"),
            _merge_request(web_url=_OTHER_PROJECT + "merge_requests/17"),
            _merge_request(web_url=_LINK + "merge_requests/17#note_1"),
            _merge_request(discussion_locked=True),
        )
        for read in refused:
            self.assertFalse(may_note_on("merge request", read, _HOST, _PROJECT, "17"), read)
        # A read of one kind never stands for the other.
        for read in (_issue(), _issue(web_url=_LINK + "issues/17")):
            self.assertFalse(may_note_on("merge request", read, _HOST, _PROJECT, "17"), read)
        self.assertFalse(may_note_on("issue", _merge_request(), _HOST, _PROJECT, "17"))


class WriteOutcomeTests(unittest.TestCase):
    def test_the_link_glab_prints_means_success(self) -> None:
        for stdout in (
            _LINK + "work_items/42\n",
            _LINK + "issues/42\n",
            _LINK + "work_items/42",
            "https://gitlab.com/Example-Group/example-project/-/work_items/9999999999\n",
        ):
            self.assertTrue(write_succeeded("create issue", 0, stdout, _HOST, _PROJECT), stdout)
        for stdout in (_LINK + "work_items/17#note_2950001234\n", _LINK + "issues/17#note_1\n"):
            self.assertTrue(
                write_succeeded("note on issue", 0, stdout, _HOST, _PROJECT, "17"), stdout
            )
        note = _LINK + "merge_requests/17#note_5\n"
        self.assertTrue(write_succeeded("note on merge request", 0, note, _HOST, _PROJECT, "17"))

    def test_anything_else_is_no_success(self) -> None:
        new_issue = _LINK + "work_items/42\n"
        own_host = "https://gitlab.example.com/example-group/example-project/-/issues/42\n"
        cases = (
            # The expected link without exit code 0.
            ("create issue", 1, new_issue, None),
            ("create issue", None, new_issue, None),
            # A new issue: never a note, a merge request, an epic, another project or host.
            ("create issue", 0, _LINK + "work_items/42#note_1\n", None),
            ("create issue", 0, _LINK + "merge_requests/42\n", None),
            ("create issue", 0, _LINK + "epics/42\n", None),
            ("create issue", 0, _OTHER_PROJECT + "work_items/42\n", None),
            ("create issue", 0, _OTHER_PROJECT + "issues/42\n", None),
            ("create issue", 0, own_host, None),
            # Exactly one URL on one line, and nothing else.
            ("create issue", 0, "", None),
            ("create issue", 0, "\n", None),
            ("create issue", 0, new_issue + _LINK + "work_items/43\n", None),
            ("create issue", 0, "- Creating issue in " + _PROJECT + "\n" + new_issue, None),
            ("create issue", 0, new_issue + "\n", None),
            ("create issue", 0, " " + new_issue, None),
            ("create issue", 0, new_issue.replace("\n", "\r\n"), None),
            ("create issue", 0, _LINK + "work_items/\n", None),
            ("create issue", 0, _LINK + "work_items/0\n", None),
            ("create issue", 0, '{"error":{"message":"500 Internal Server Error"}}\n', None),
            # A note on an issue: that issue's number, in either form, with the note's anchor.
            ("note on issue", 0, _LINK + "work_items/18#note_5\n", "17"),
            ("note on issue", 0, _LINK + "issues/18#note_5\n", "17"),
            ("note on issue", 0, _LINK + "work_items/17\n", "17"),
            ("note on issue", 0, _LINK + "issues/17#note_\n", "17"),
            ("note on issue", 0, _LINK + "work_items/17#note_x\n", "17"),
            ("note on issue", 0, _LINK + "work_items/17#note_5#note_6\n", "17"),
            ("note on issue", 0, _LINK + "issues/17#note_5\n" + _LINK + "issues/17#note_6\n", "17"),
            ("note on issue", 0, _LINK + "merge_requests/17#note_5\n", "17"),
            ("note on issue", 0, _OTHER_PROJECT + "work_items/17#note_5\n", "17"),
            # A note on a merge request: never an issue's or work item's link.
            ("note on merge request", 0, _LINK + "work_items/17#note_5\n", "17"),
            ("note on merge request", 0, _LINK + "issues/17#note_5\n", "17"),
            ("note on merge request", 0, _LINK + "merge_requests/18#note_5\n", "17"),
            ("note on merge request", 0, _LINK + "merge_requests/17\n", "17"),
        )
        self.assertEqual({label for label, *_ in cases}, set(WRITES))
        for label, exit_code, stdout, number in cases:
            self.assertFalse(
                write_succeeded(label, exit_code, stdout, _HOST, _PROJECT, number),
                (label, exit_code, stdout, number),
            )

    def test_each_target_has_its_own_link_forms(self) -> None:
        self.assertEqual(set(ITEM_LINK_FORMS), {"issue", "merge request"})
        for target, url in (
            ("issue", _LINK + "work_items/17"),
            ("issue", _LINK + "issues/17"),
            ("merge request", _LINK + "merge_requests/17"),
        ):
            self.assertTrue(item_link(url, target, _HOST, _PROJECT, "17"), url)
            self.assertTrue(item_link(url + "#note_9", target, _HOST, _PROJECT, "17", note=True))
            other = "merge request" if target == "issue" else "issue"
            self.assertFalse(item_link(url, other, _HOST, _PROJECT, "17"), (other, url))


class DocumentTests(unittest.TestCase):
    def test_skill_and_reference_name_exactly_the_modelled_links(self) -> None:
        forms = {
            form + anchor
            for target_forms in ITEM_LINK_FORMS.values()
            for form in target_forms
            for anchor in ("", NOTE_ANCHOR)
        } | {form.replace("NUMBER", "N") for form in ITEM_LINK_FORMS["issue"]}
        named = re.compile(r"https://HOST/PROJECT/-/[a-z_]+/[A-Z]+(?:#note_ID)?")
        for path in (SKILL_MD, COMMANDS_MD):
            self.assertEqual(set(named.findall(read_text(path))), forms, path.name)

    def test_documents_name_both_issue_links_together(self) -> None:
        # Wherever a document names an issue's /-/issues/ link of older GitLab, it names the
        # /-/work_items/ link of current GitLab with the same ending, and the other way round.
        ending = r"(NUMBER#note_ID|NUMBER|N)\b"
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD):
            text = normalized(read_text(path))
            current = Counter(re.findall(r"/-/work_items/" + ending, text))
            older = Counter(re.findall(r"/-/issues/" + ending, text))
            self.assertTrue(current, path.name)
            self.assertEqual(current, older, path.name)


if __name__ == "__main__":
    unittest.main()
