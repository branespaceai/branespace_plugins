"""classify() accepts exactly the documented requests and rejects everything around them."""

from __future__ import annotations

import unittest

from tests.policy import _PATTERNS, check_filter, check_inbox, check_url, classify
from tests.support import (
    API,
    CONFIG_INDEX,
    FORMS,
    LISTS,
    MAX_ARGUMENTS,
    MAX_CURSOR,
    MAX_FILTER,
    PREFIX,
    READS,
    ROUTES,
    TAILS,
    WRITES,
    comment_body,
    request,
    task_body,
    url,
)

_CONFIG = "/Users/alice/.config/brane-todoist/todoist.curl"
_HEAD = ("/usr/bin/curl", *PREFIX[1:CONFIG_INDEX], _CONFIG)
_PROJECT = "6XGgm6PHrGgMpCFX"
_SECTION = "6fFPHV272WWh3gpW"
_TASK = "6XGgmFVcrG5RRjVr"
_CURSOR = "14540000435w8hj8pXXwPQJJch.X9DBH8ya2Xenok55"
_MARKER = "3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1"
_TASK_BODY = task_body(project=_PROJECT, name="Prepare the beta review",
                       text="Agenda and owners.", marker=_MARKER)
_COMMENT_BODY = comment_body(task=_TASK, text="Shipped.", marker=_MARKER)
_TASK_URL = url("TASK", TASK_ID=_TASK)
_TASKS_URL = url("PROJECT_TASKS", PROJECT_ID=_PROJECT)
_FILTER_URL = url("FILTER_TASKS")
_CREATE_URL = url("CREATE_TASK")
_COMMENT_URL = url("ADD_COMMENT")
_TODAY = ("--url-query", "query=today | overdue")


def _request(*tail: str) -> tuple[str, ...]:
    return (*_HEAD, *tail)


class AcceptedTests(unittest.TestCase):
    def test_concrete_requests_are_accepted(self) -> None:
        good = {
            _request(url("PROJECTS")): "PROJECTS",
            _request(url("PROJECT", PROJECT_ID=_PROJECT)): "PROJECT",
            _request(url("SECTIONS", PROJECT_ID=_PROJECT)): "SECTIONS",
            _request(url("LABELS")): "LABELS",
            _request(_TASKS_URL): "PROJECT_TASKS",
            _request(url("SECTION_TASKS", SECTION_ID=_SECTION)): "SECTION_TASKS",
            _request(*_TODAY, _FILTER_URL): "FILTER_TASKS",
            _request(_TASK_URL): "TASK",
            _request(url("COMMENTS", TASK_ID=_TASK)): "COMMENTS",
            _request("--json", _TASK_BODY, _CREATE_URL): "CREATE_TASK",
            _request("--json", _COMMENT_BODY, _COMMENT_URL): "ADD_COMMENT",
        }
        for arguments, form in good.items():
            self.assertEqual(classify(arguments), form, arguments)
        self.assertEqual(sorted(good.values()), sorted(FORMS))
        # Every list takes the cursor of a later page at the end of the same URL.
        for form in LISTS:
            values = {name: _PROJECT for name in ("PROJECT_ID", "SECTION_ID", "TASK_ID")
                      if name in ROUTES[form]}
            arguments = request(form, curl="/usr/bin/curl", config=_CONFIG, cursor=_CURSOR,
                                query="query=today" if form == "FILTER_TASKS" else None, **values)
            self.assertEqual(classify(arguments), form, arguments)
        linux = request("PROJECTS", curl="/usr/bin/curl",
                        config="/home/alice/.config/brane-todoist/todoist.curl")
        self.assertEqual(classify(linux), "PROJECTS")
        homebrew = ("/opt/homebrew/opt/curl/bin/curl", *_HEAD[1:], url("PROJECTS"))
        self.assertEqual(classify(homebrew), "PROJECTS")
        # Folders whose names only start like a refused one are other folders.
        for program in ("/usr/local/bin/curl", "/home/linuxbrew/.linuxbrew/bin/curl",
                        "/snap/bin/curl", "/nix/var/nix/profiles/default/bin/curl",
                        "/devtools/bin/curl", "/Users/SharedTools/bin/curl",
                        "/mediatools/bin/curl", "/run/current-system/sw/bin/curl",
                        "/Library/Cachesx/curl"):
            self.assertEqual(classify((program, *_HEAD[1:], url("PROJECTS"))), "PROJECTS",
                             program)

    def test_values_at_their_limits_are_accepted(self) -> None:
        good = (
            (url("PROJECT", PROJECT_ID="0" * 16), "PROJECT"),
            (url("PROJECT", PROJECT_ID="zZ9" * 5 + "a"), "PROJECT"),
            (url("TASK", TASK_ID="ABCDEFGHIJKLMNOP"), "TASK"),
            (url("PROJECTS", cursor="a.b"), "PROJECTS"),
            (url("PROJECTS", cursor="-_." + "x"), "PROJECTS"),
            (url("LABELS", cursor="a" * (MAX_CURSOR - 2) + ".b"), "LABELS"),
            (url("COMMENTS", TASK_ID=_TASK, cursor="eyJ4.eQ"), "COMMENTS"),
        )
        for value, form in good:
            self.assertEqual(classify(_request(value)), form, value)

    def test_filters_at_their_limits_are_accepted(self) -> None:
        for text in ("today", "today | overdue", "#Work & p1", "@urgent", "!subtask",
                     "(today | overdue) & #Work", "search: Milk \\& Cookies", "f" * MAX_FILTER,
                     "due before: 2026-12-01", "assigned to: me", "query=x", "a=b@c",
                     "+1 day", "#Caf\u00e9 \u2013 Plan", "##Work", "/Section", "p1 & 7 days"):
            check_filter(text)
            self.assertEqual(classify(_request("--url-query", "query=" + text, _FILTER_URL)),
                             "FILTER_TASKS", text)


class RejectedShapeTests(unittest.TestCase):
    def test_rejected_shapes_stay_rejected(self) -> None:
        prefix = _HEAD
        task = _TASK_URL
        create = ("--json", _TASK_BODY, _CREATE_URL)
        bad = (
            # Shells, environment assignments and other programs.
            ("/bin/sh", "-c", "command -v curl"),
            ("CURL_HOME=/tmp", *prefix, task),
            ("/usr/bin/curl", "NAME=value", *prefix[1:], task),
            ("curl", *prefix[1:], task),
            ("/usr/bin/wget", *prefix[1:], task),
            ("~/bin/curl", *prefix[1:], task),
            ("/usr/local/../tmp/curl", *prefix[1:], task),
            ("/usr/bin/./curl", *prefix[1:], task),
            # curl from a folder that other accounts or removable disks can fill, in any case.
            *((program, *prefix[1:], task) for program in (
                "/Users/Shared/curl", "/users/shared/bin/curl", "/tmp/curl", "/TMP/curl",
                "/private/tmp/curl", "/var/tmp/curl", "/dev/shm/curl", "/Volumes/Installer/curl",
                "/System/Volumes/Data/private/tmp/curl", "/System/Volumes/Data/Users/Shared/curl",
                "/media/alice/usb/curl", "/run/media/alice/usb/curl", "/Library/Caches/curl",
                "/library/appstore/curl", "/.vol/16777229/116681245/curl",
                "/.nofollow/private/tmp/curl", "/.resolve/1/2/curl", "/run/lock/curl",
                "/run/shm/curl")),
            # A missing, moved or changed prefix or key file.
            ("/usr/bin/curl", *prefix[2:], task),
            ("/usr/bin/curl", "--proto", "=https", "-q", *prefix[4:], task),
            ("/usr/bin/curl", "--disable", *prefix[2:], task),
            (*prefix[:3], "=https,file", *prefix[4:], task),
            (*prefix[:5], "=all", *prefix[6:], task),
            (*prefix[:7], "5", *prefix[8:], task),
            (*prefix[:11], "600", *prefix[12:], task),
            (*prefix[:11], "60", *prefix[12:], task),
            (*prefix[:13], "70000000", *prefix[14:], task),
            (*prefix[:15], "/Users/alice/.netrc", task),
            (*prefix[:15], "~/.config/brane-todoist/todoist.curl", task),
            (*prefix[:15], "/Users/alice/.config/brane-todoist/../x/todoist.curl", task),
            (*prefix[:15], "/Users/alice/../bob/.config/brane-todoist/todoist.curl", task),
            (*prefix[:15], "/Users/./alice/.config/brane-todoist/todoist.curl", task),
            (*prefix[:15], "/Users/alice/.config/brane-clickup/todoist.curl", task),
            (*prefix[:15], "/Users/alice/.config/brane-todoist/todoist.curl.bak", task),
            (*prefix[:15], "/Users/alice/.config/brane-todoist/clickup.curl", task),
            (*prefix[:14], task),
            prefix[:15],
            prefix,
            ("CURL",),
            (*prefix, "--max-time", "600", task),
            (*prefix, "--proto", "=all", task),
            (*prefix, "-q", task),
            # A second -K, headers, other bodies, output and local files.
            (*prefix, "-K", "/Users/alice/.netrc", task),
            (*prefix, "-K", _CONFIG, task),
            (*prefix, "-H", "Content-Type: application/json", task),
            (*prefix, "-H", "Authorization: Bearer x", task),
            (*prefix, "-H", "X-Request-Id: 1", *create),
            (*prefix, "-H", "@" + _CONFIG, task),
            (*prefix, "--header", "Accept: application/json", task),
            (*prefix, "--json", "@" + _CONFIG, _CREATE_URL),
            (*prefix, "--json", "@-", _COMMENT_URL),
            (*prefix, "--json", _TASK_BODY, "--json", _TASK_BODY, _CREATE_URL),
            (*prefix, "-d", _TASK_BODY, _CREATE_URL),
            (*prefix, "--data-raw", _COMMENT_BODY, _COMMENT_URL),
            (*prefix, "--data-binary", "@" + _CONFIG, _CREATE_URL),
            (*prefix, "-F", "file=@" + _CONFIG, API + "uploads"),
            (*prefix, "-T", _CONFIG, _CREATE_URL),
            (*prefix, "--variable", "%HOME", task),
            (*prefix, "--variable", "token@" + _CONFIG, "--expand-json", _TASK_BODY, _CREATE_URL),
            (*prefix, "-o", "/tmp/out", task),
            (*prefix, "-O", task),
            (*prefix, "-v", task),
            (*prefix, "--trace-ascii", "-", task),
            (*prefix, "-D", "-", task),
            (*prefix, "-i", task),
            (*prefix, "-w", "%{header_json}", task),
            (*prefix, *create[:2], "-v", _CREATE_URL),
            # Redirects, TLS, proxies, retries, globbing and parallel transfers.
            (*prefix, "-L", task),
            (*prefix, "--location-trusted", task),
            (*prefix, "-k", task),
            (*prefix, "--cacert", "/tmp/ca.pem", task),
            (*prefix, "-x", "http://127.0.0.1:8080", task),
            (*prefix, "--proxy", "http://127.0.0.1:8080", task),
            (*prefix, "--socks5-hostname", "127.0.0.1:1080", task),
            (*prefix, "--doh-url", "https://evil.example/dns-query", task),
            (*prefix, "--resolve", "api.todoist.com:443:203.0.113.5", task),
            (*prefix, "--connect-to", "::evil.example:443", task),
            (*prefix, "--retry", "3", task),
            (*prefix, "-Z", task),
            (*prefix, "-g", task),
            (*prefix, task, "--next", *prefix[1:], task),
            # Methods and other ways of sending.
            (*prefix, "-X", "DELETE", task),
            (*prefix, "-X", "DELETE", url("PROJECT", PROJECT_ID=_PROJECT)),
            (*prefix, "-X", "POST", *create),
            (*prefix, "-X", "GET", task),
            (*prefix, "-X", "PUT", "--json", _TASK_BODY, _CREATE_URL),
            (*prefix, "-XDELETE", task),
            (*prefix, "--request", "DELETE", task),
            (*prefix, "-G", task),
            (*prefix, "--url-query", "ids=" + _TASK, url("TASK", TASK_ID=_TASK)),
            (*prefix, "--json", "BODY", _CREATE_URL),
            (*prefix, *create[:2]),
            (*prefix, "--json", _TASK_BODY),
            (*prefix, _CREATE_URL, "--json", _TASK_BODY),
            # Bodies on reads, on the wrong route and on routes the skill never writes: a body
            # posted to an object's own URL updates it.
            (*prefix, "--json", _COMMENT_BODY, task),
            (*prefix, "--json", _TASK_BODY, task),
            (*prefix, "--json", _TASK_BODY, _TASKS_URL),
            (*prefix, "--json", _COMMENT_BODY, _CREATE_URL),
            (*prefix, "--json", _TASK_BODY, _COMMENT_URL),
            (*prefix, "--json", "COMMENT_BODY", _CREATE_URL),
            (*prefix, "--json", "TASK_BODY", _COMMENT_URL),
            (*prefix, "--json", _TASK_BODY, url("PROJECT", PROJECT_ID=_PROJECT)),
            (*prefix, "--json", "{}", API + f"tasks/{_TASK}/close"),
            (*prefix, "--json", "{}", API + f"tasks/{_TASK}/reopen"),
            (*prefix, "--json", "{}", API + f"tasks/{_TASK}/move"),
            (*prefix, "--json", "{}", API + "tasks/quick"),
            (*prefix, "--json", "{}", API + "projects"),
            (*prefix, "--json", "{}", API + f"projects/{_PROJECT}/archive"),
            (*prefix, "--json", "{}", API + f"projects/{_PROJECT}/join"),
            (*prefix, "--json", "{}", API + "sections"),
            (*prefix, "--json", "{}", API + f"sections/{_SECTION}"),
            (*prefix, "--json", "{}", API + "labels"),
            (*prefix, "--json", "{}", API + "labels/shared/rename"),
            (*prefix, "--json", "{}", API + f"comments/{_TASK}"),
            (*prefix, "--json", "{}", API + f"comments/{_TASK}/reactions"),
            (*prefix, "--json", "{}", API + "reminders"),
            (*prefix, "--json", "{}", API + "filters"),
            (*prefix, "--json", "{}", API + "sync"),
            (*prefix, "--json", "{}", API + "uploads"),
            (*prefix, "--json", "{}", API + "templates/import_into_project_from_file"),
            # Other hosts, schemes, versions and a second URL.
            (*prefix, "https://evil.example.com/api/v1/projects?limit=50"),
            (*prefix, "http://api.todoist.com/api/v1/projects?limit=50"),
            (*prefix, "https://api.todoist.com.evil.example/api/v1/projects?limit=50"),
            (*prefix, "https://user@api.todoist.com/api/v1/projects?limit=50"),
            (*prefix, "https://api.todoist.com:8443/api/v1/projects?limit=50"),
            (*prefix, "https://API.todoist.com/api/v1/projects?limit=50"),
            (*prefix, "https://api.todoist.com/api/v1/Projects?limit=50"),
            (*prefix, "https://api.todoist.com/rest/v2/projects"),
            (*prefix, "https://api.todoist.com/sync/v9/sync"),
            (*prefix, "https://api.todoist.com/api/v9/sync"),
            (*prefix, "https://api.todoist.com/api/v1/../v9/sync"),
            (*prefix, f"https://app.todoist.com/app/task/{_TASK}"),
            (*prefix, "https://app.todoist.com/oauth/authorize?client_id=x"),
            (*prefix, "https://api.todoist.com/oauth/access_token"),
            (*prefix, "https://ai.todoist.net/mcp"),
            (*prefix, "https://files.todoist.com/abcdef/agenda.pdf"),
            (*prefix, "https://todoist.com/api/v1/projects?limit=50"),
            (*prefix, "file:///etc/passwd"),
            (*prefix, "--url", "https://evil.example.com/", task),
            (*prefix, task, task),
            (*prefix, url("PROJECTS"), url("LABELS")),
            # Read routes the skill never calls, among them the user's own record and the sync
            # route, whose replies hold the API token, and documented routes cut short or
            # extended.
            *((*prefix, API + route) for route in (
                "user", "user/", "sync", "projects", "projects/", "projects/archived",
                "projects/search?query=x", f"projects/{_PROJECT}/collaborators",
                f"projects/{_PROJECT}/full", "projects/permissions", "sections",
                f"sections/{_SECTION}", "sections/archived", "sections/search?query=x",
                "labels", f"labels/{_PROJECT}", "labels/2147509004", "labels/shared",
                "labels/search?query=x", "tasks", "tasks/", "tasks/filter",
                "tasks/filter?limit=50", "tasks/completed",
                "tasks/completed/by_completion_date", "tasks/completed/by_due_date",
                "tasks/completed/stats", f"tasks/{_TASK}/", "comments", f"comments/{_TASK}",
                "activities", "backups", "backups/download", "uploads", "reminders",
                "location_reminders", "folders", "filters", "workspaces", "templates",
                "notification_setting", f"id_mappings/tasks/{_TASK}", "emails", "access_tokens",
                "revoke", "",
            )),
            # Query strings: another key or value, another order, a duplicate, a fragment.
            *((*prefix, API + route) for route in (
                "projects?limit=200", "projects?limit=50&limit=50", "projects?limit=051",
                "projects?limit=50&workspace_id=1", "projects?folder_id=1&limit=50",
                "projects?limit=50#x", "projects?limit=50&", "projects?limit=50&cursor=",
                "projects?limit=50&cursor=abc", "projects?limit=50&cursor=a.b.c",
                "projects?limit=50&cursor=a+b.c", "projects?limit=50&cursor=a%2Bb.c",
                "projects?limit=50&cursor=.b", "projects?limit=50&cursor=a.",
                "projects?cursor=a.b&limit=50", "projects?limit=50&cursor=a.b&cursor=c.d",
                f"projects/{_PROJECT}?public_key=x",
                f"sections?limit=50&project_id={_PROJECT}",
                f"sections?project_id={_PROJECT}&limit=50&public_key=x",
                "sections?workspace_id=1&limit=50",
                "labels?limit=50&omit_personal=true",
                f"tasks?project_id={_PROJECT}&limit=50&label=urgent",
                f"tasks?project_id={_PROJECT}&limit=50&ids={_TASK}",
                f"tasks?parent_id={_TASK}&limit=50",
                f"tasks?ids={_TASK}&limit=50",
                "tasks?label=urgent&limit=50",
                f"tasks?project_id={_PROJECT}&section_id={_SECTION}&limit=50",
                f"tasks?project_id={_PROJECT}", f"tasks?project_id={_PROJECT}&limit=10",
                f"tasks/{_TASK}?public_key=x",
                f"comments?project_id={_PROJECT}&limit=50",
                f"comments?task_id={_TASK}&project_id={_PROJECT}&limit=50",
                f"comments?task_id={_TASK}",
            )),
            # The filter route without its one filter, or with another query.
            (*prefix, _FILTER_URL),
            (*prefix, API + "tasks/filter?query=today&limit=50"),
            (*prefix, API + "tasks/filter?limit=50&query=today"),
            (*prefix, *_TODAY, API + "tasks/filter?limit=50&lang=de"),
            (*prefix, *_TODAY, API + "tasks/filter"),
            (*prefix, *_TODAY, API + "tasks?limit=50"),
            (*prefix, *_TODAY, _TASK_URL),
            (*prefix, *_TODAY, *_TODAY, _FILTER_URL),
            (*prefix, *_TODAY, "--url-query", "lang=de", _FILTER_URL),
            (*prefix, "--url-query", "lang=de", _FILTER_URL),
            (*prefix, "--url-query", "today", _FILTER_URL),
            (*prefix, "--url-query", "=today", _FILTER_URL),
            (*prefix, "--url-query", "+query=today", _FILTER_URL),
            (*prefix, "--url-query", "@" + _CONFIG, _FILTER_URL),
            (*prefix, "--url-query", "query@" + _CONFIG, _FILTER_URL),
            (*prefix, "--url-query", "Query=today", _FILTER_URL),
            (*prefix, "--url-query", "query =today", _FILTER_URL),
            (*prefix, "--url-query", "query=", _FILTER_URL),
            (*prefix, "--json", _TASK_BODY, *_TODAY, _FILTER_URL),
            (*prefix, *_TODAY, "--json", _TASK_BODY, _CREATE_URL),
            # Globbing characters, which curl expands into several requests.
            (*prefix, API + "tasks/{" + _TASK + "," + _PROJECT + "}"),
            (*prefix, API + "projects/[1-9]"),
            (*prefix, url("PROJECTS") + "&cursor=a[0-9].b"),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_filters_outside_the_rule_are_rejected(self) -> None:
        for text in ("", " ", "f" * (MAX_FILTER + 1), " today", "today ", "today\n| overdue",
                     "today\t| overdue", 'search: "milk"', "today, overdue", "today,",
                     "today\u200b", "to\u202eday", "today\u00a0| overdue", "\u2028", None, 5):
            with self.assertRaises(AssertionError, msg=text):
                check_filter(text)
            if isinstance(text, str):
                with self.assertRaises(AssertionError, msg=text):
                    classify(_request("--url-query", "query=" + text, _FILTER_URL))

    def test_key_files_outside_the_home_folder_are_rejected(self) -> None:
        for config in (
            "~/.config/brane-todoist/todoist.curl", ".config/brane-todoist/todoist.curl",
            "/Users/alice/.config/brane-todoist/../x/todoist.curl",
            "/Users/alice/../bob/.config/brane-todoist/todoist.curl",
            "/Users/./alice/.config/brane-todoist/todoist.curl",
            "/Users/alice/.config/brane-notion/todoist.curl",
            "/Users/alice/.config/brane-todoist/todoist.curl.bak",
            "/Users/alice/x/.config/brane-todoist/todoist.curl",
            "/Users/Shared/.config/brane-todoist/todoist.curl",
            "/Users/shared/.config/brane-todoist/todoist.curl",
            "/tmp/.config/brane-todoist/todoist.curl", "/root/.config/brane-todoist/todoist.curl",
            "/Volumes/usb/.config/brane-todoist/todoist.curl",
            "/Users/al\u0456ce/.config/brane-todoist/todoist.curl",
            "/Users/alice\n/.config/brane-todoist/todoist.curl", "/Users/alice/.netrc", "",
        ):
            with self.assertRaises(AssertionError, msg=config):
                classify(request("PROJECTS", curl="/usr/bin/curl", config=config))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        # On a disk that ignores case, /usr/bin/env would run curl for CURL, which must not read
        # a real key file; a real curl never reads a file named CONFIG in the working folder.
        for arguments in (request("PROJECTS", config=_CONFIG),
                          request("PROJECTS", curl="/usr/bin/curl"),
                          ("CURL", *_HEAD[1:], _TASK_URL)):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # A real command carries no placeholder in its URL, its filter or its body.
        real = {"curl": "/usr/bin/curl", "config": _CONFIG}
        for arguments in (
            request("PROJECT", PROJECT_ID="PROJECT_ID", **real), request("TASK", **real),
            request("PROJECT_TASKS", **real),
            request("PROJECTS", cursor="CURSOR", **real),
            request("COMMENTS", TASK_ID=_TASK, cursor="CURSOR", **real),
            request("FILTER_TASKS", **real),
            request("CREATE_TASK", **real),
            request("CREATE_TASK", body="TASK_BODY", **real),
            request("ADD_COMMENT", **real),
            request("CREATE_TASK", **real, body=task_body(project="PROJECT_ID", name="Plan",
                                                         text="Agenda.", marker=_MARKER)),
            request("CREATE_TASK", **real, body=task_body(project=_PROJECT, name="NAME",
                                                         text="Agenda.", marker=_MARKER)),
            request("ADD_COMMENT", **real, body=comment_body(task="TASK_ID", text="Shipped.",
                                                            marker=_MARKER)),
            request("ADD_COMMENT", **real, body=comment_body(task=_TASK, text="TEXT",
                                                            marker="MARKER")),
        ):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # The documents' placeholders stay accepted together, and real values in a real command.
        self.assertEqual(classify(request("CREATE_TASK")), "CREATE_TASK")
        self.assertEqual(classify(request("FILTER_TASKS")), "FILTER_TASKS")
        self.assertEqual(classify(request("CREATE_TASK", body=_TASK_BODY, **real)),
                         "CREATE_TASK")

    def test_ids_and_cursors_of_other_shapes_are_rejected(self) -> None:
        bad = (
            *(url("PROJECT", PROJECT_ID=value) for value in (
                "", "6XGgm6PHrGgMpCF", "6XGgm6PHrGgMpCFXa", "6XGgm6PHrGgMpC-X", "6XGgm6PHrGgMpC_X",
                "6XGgm6PHrGgMpC.X", "2995104339", "tmp-6XGgm6PHrGgMp", "PROJECTID",
                "6XGgm6PHrGgMpC%58", "6XGgm6PHrGgMpC\u00e9X", "6XGgm6PHrGgMpCF ", "archived",
                "..", "a/b")),
            *(url("SECTIONS", PROJECT_ID=value) for value in ("x", "6XGgm6PHrGgMpCFX&y=1")),
            *(url("TASK", TASK_ID=value) for value in ("filter", "completed", "quick", "x" * 17)),
            *(url("COMMENTS", TASK_ID=value) for value in ("..", "a%2Fb")),
            *(url("PROJECTS") + "&cursor=" + value for value in (
                "", "a", "a.", ".a", "a..b", "a.b.c", "a b.c", "a+b.c", "a/b.c", "a=.b",
                "a%2E.b", "a.b&limit=200", "a.b#x", "\u00e9.b")),
            url("PROJECTS") + "&cursor=" + "a" * MAX_CURSOR + ".b",
            url("PROJECT", PROJECT_ID=_PROJECT) + "&cursor=a.b",
            url("TASK", TASK_ID=_TASK) + "&cursor=a.b",
        )
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                classify(_request(value))
        with self.assertRaises(AssertionError):
            classify(_request(*_TODAY, url("PROJECTS", cursor="a.b")))

    def test_argument_limits(self) -> None:
        # The count cap is checked first, before the exact tail would refuse the same request.
        with self.assertRaisesRegex(AssertionError, f"more than {MAX_ARGUMENTS} arguments"):
            classify(_request(*(["-q"] * MAX_ARGUMENTS), url("PROJECTS")))
        with self.assertRaises(AssertionError):
            classify(_request("--json", "{" + " " * 8192 + "}", _CREATE_URL))
        # The home folder's name is free text, so only the per-argument cap bounds that path.
        prefix, suffix = "/Users/", "/.config/brane-todoist/todoist.curl"
        for size, accepted in ((8192, True), (8193, False)):
            config = prefix + "a" * (size - len(prefix) - len(suffix)) + suffix
            self.assertEqual(len(config), size)
            arguments = request("PROJECTS", curl="/usr/bin/curl", config=config)
            if accepted:
                self.assertEqual(classify(arguments), "PROJECTS")
            else:
                with self.assertRaises(AssertionError):
                    classify(arguments)

    def test_each_layer_refuses_on_its_own(self) -> None:
        # The argument count cap is a margin: a read has 17 arguments, a filter or a write 19.
        for form in FORMS:
            expected = 19 if form in (*WRITES, "FILTER_TASKS") else 17
            self.assertEqual(len(request(form)), expected, form)
        self.assertLess(19, MAX_ARGUMENTS)
        # Globbing characters are refused before any route is tried, and no route takes them.
        for value in (API + "projects/[1-9]", API + "tasks/{a,b}", API + "labels]"):
            with self.assertRaisesRegex(AssertionError, "never holds", msg=value):
                check_url(value, kind="read")
        # The tail decides between a read, the filtered list and a write: a body needs a write
        # route, a write route alone is no read, and the filter route needs its one filter.
        with self.assertRaisesRegex(AssertionError, "documented write URLs"):
            classify(_request("--json", _TASK_BODY, _TASK_URL))
        with self.assertRaisesRegex(AssertionError, "documented read URLs"):
            classify(_request(_CREATE_URL))
        with self.assertRaisesRegex(AssertionError, "documented read URLs"):
            classify(_request(_FILTER_URL))
        with self.assertRaisesRegex(AssertionError, "documented filter URLs"):
            classify(_request(*_TODAY, _TASKS_URL))
        with self.assertRaisesRegex(AssertionError, "starts with query="):
            classify(_request("--url-query", "lang=de", _FILTER_URL))
        with self.assertRaisesRegex(AssertionError, "no comma"):
            classify(_request("--url-query", "query=today, overdue", _FILTER_URL))
        with self.assertRaisesRegex(AssertionError, "the tail is one URL"):
            classify(_request(_CREATE_URL, "--json", _TASK_BODY))
        with self.assertRaisesRegex(AssertionError, f"at most {MAX_CURSOR} characters"):
            classify(_request(url("PROJECTS", cursor="a" * MAX_CURSOR + ".b")))
        # The program, the key file and the placeholders each refuse on their own.
        for arguments, message in (
            (("/tmp/curl", *_HEAD[1:], _TASK_URL), "other accounts or removable disks"),
            (("/usr/local/../tmp/curl", *_HEAD[1:], _TASK_URL), "absolute path"),
            (request("PROJECTS", curl="/usr/bin/curl", config="/tmp/.config/brane-todoist/"
                     "todoist.curl"), "home folder"),
            (request("PROJECTS", config=_CONFIG), "CURL is a placeholder"),
            (request("PROJECTS", curl="/usr/bin/curl"), "CONFIG is a placeholder"),
            (_request(url("TASK", TASK_ID="TASK_ID")), "no placeholder in its URL"),
            (_request("--url-query", "query=FILTER", _FILTER_URL), "placeholder filter"),
            (_request("--json", "TASK_BODY", _CREATE_URL), "placeholder body"),
            (_request("--json", task_body(project=_PROJECT, name="NAME", text="x",
                                          marker=_MARKER), _CREATE_URL),
             "no placeholder in its body"),
        ):
            with self.assertRaisesRegex(AssertionError, message, msg=arguments):
                classify(arguments)
        # Every pattern matches its whole route only: no suffix, query or fragment is added,
        # apart from a list's cursor.
        for form, pattern in _PATTERNS.items():
            route = ROUTES[form]
            self.assertIsNotNone(pattern.fullmatch(route), form)
            for suffix in ("/", "?x=1", "&x=1", "#x", "%20", "/..", " ", "&cursor="):
                self.assertIsNone(pattern.fullmatch(route + suffix), (form, suffix))
            for prefix in ("/", "v1/", "x"):
                self.assertIsNone(pattern.fullmatch(prefix + route), (form, prefix))
            self.assertEqual(pattern.fullmatch(route + "&cursor=a.b") is not None,
                             form in LISTS, form)
        # Each tail of SKILL.md is accepted as its own form only.
        for form, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), form)
            self.assertEqual(form in READS and form != "FILTER_TASKS", len(tail) == 1, form)


class AccountCheckTests(unittest.TestCase):
    """The account check takes the one project that Todoist marks as the user's Inbox."""

    def _page(self, *projects: dict) -> dict:
        return {"results": list(projects), "next_cursor": None}

    def test_one_inbox_with_an_id_and_a_creator_is_accepted(self) -> None:
        inbox = {"id": _PROJECT, "name": "Inbox", "inbox_project": True, "creator_uid": "1234567"}
        other = {"id": "6Jf8VQXxpwv56VQ7", "name": "Work", "inbox_project": False,
                 "creator_uid": "7654321"}
        workspace = {"id": "6X7gfV9G7rWm5hW8", "name": "Team", "creator_uid": "7654321"}
        self.assertEqual(check_inbox(self._page(other, inbox, workspace)), (_PROJECT, "1234567"))

    def test_other_pages_are_rejected(self) -> None:
        inbox = {"id": _PROJECT, "inbox_project": True, "creator_uid": "1234567"}
        for reply in (
            self._page(), self._page({**inbox, "inbox_project": False}),
            self._page({**inbox, "inbox_project": "true"}), self._page(inbox, dict(inbox)),
            self._page({**inbox, "id": "6XGgm6PHrGgMpCF"}), self._page({**inbox, "id": None}),
            self._page({**inbox, "creator_uid": None}), self._page({**inbox, "creator_uid": 1}),
            self._page({**inbox, "creator_uid": "12a"}), {"results": None}, [], None,
            {"projects": [inbox]},
        ):
            with self.assertRaises(AssertionError, msg=reply):
                check_inbox(reply)


if __name__ == "__main__":
    unittest.main()
