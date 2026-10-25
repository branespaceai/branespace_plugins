"""classify() accepts exactly the documented requests and rejects everything around them."""

from __future__ import annotations

import unittest

from tests.policy import _PATTERNS, check_url, classify
from tests.support import (
    API,
    CONFIG_INDEX,
    FORMS,
    MAX_ARGUMENTS,
    MAX_PAGE,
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

_CONFIG = "/Users/alice/.config/brane-clickup/clickup.curl"
_HEAD = ("/usr/bin/curl", *PREFIX[1:CONFIG_INDEX], _CONFIG)
_TEAM = "9012345678"
_SPACE = "90120000001"
_FOLDER = "90120000002"
_LIST = "901200000003"
_TASK = "86b1x2y3z"
_COMMENT = "90120000000123456"
_SINCE = "1788220800000"
_UNTIL = "1790812800000"
_MARKER = "3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1"
_TASK_BODY = task_body(
    name="Prepare the beta review", text="Agenda and owners.", marker=_MARKER, status="to do"
)
_COMMENT_BODY = comment_body(text="Shipped.", marker=_MARKER)
_TASK_URL = url("TASK", TASK_ID=_TASK)
_TASKS_URL = url("LIST_TASKS", LIST_ID=_LIST, PAGE="0")
_CREATE_URL = url("CREATE_TASK", LIST_ID=_LIST)
_COMMENT_URL = url("POST_COMMENT", TASK_ID=_TASK)
# The route of a List's first task page, for variations of its query.
_ROUTE = _TASKS_URL[len(API) :]


def _request(*tail: str) -> tuple[str, ...]:
    return (*_HEAD, *tail)


class AcceptedTests(unittest.TestCase):
    def test_concrete_requests_are_accepted(self) -> None:
        good = {
            _request(API + "user"): "USER",
            _request(API + "team"): "WORKSPACES",
            _request(url("SPACES", TEAM_ID=_TEAM)): "SPACES",
            _request(url("SPACE", SPACE_ID=_SPACE)): "SPACE",
            _request(url("FOLDERS", SPACE_ID=_SPACE)): "FOLDERS",
            _request(url("FOLDER", FOLDER_ID=_FOLDER)): "FOLDER",
            _request(url("FOLDER_LISTS", FOLDER_ID=_FOLDER)): "FOLDER_LISTS",
            _request(url("FOLDERLESS_LISTS", SPACE_ID=_SPACE)): "FOLDERLESS_LISTS",
            _request(url("LIST", LIST_ID=_LIST)): "LIST",
            _request(_TASKS_URL): "LIST_TASKS",
            _request(url("LIST_OPEN_TASKS", LIST_ID=_LIST, PAGE="2")): "LIST_OPEN_TASKS",
            _request(url("LIST_TASKS_SINCE", LIST_ID=_LIST, PAGE="0", SINCE_MS=_SINCE)):
                "LIST_TASKS_SINCE",
            _request(url("LIST_TASKS_BETWEEN", LIST_ID=_LIST, PAGE="1", SINCE_MS=_SINCE,
                         UNTIL_MS=_UNTIL)): "LIST_TASKS_BETWEEN",
            _request(url("WORKSPACE_TASKS", TEAM_ID=_TEAM, PAGE="0")): "WORKSPACE_TASKS",
            _request(url("WORKSPACE_TASKS_SINCE", TEAM_ID=_TEAM, PAGE="3", SINCE_MS=_SINCE)):
                "WORKSPACE_TASKS_SINCE",
            _request(url("WORKSPACE_TASKS_BETWEEN", TEAM_ID=_TEAM, PAGE="0", SINCE_MS=_SINCE,
                         UNTIL_MS=_UNTIL)): "WORKSPACE_TASKS_BETWEEN",
            _request(_TASK_URL): "TASK",
            _request(url("COMMENTS", TASK_ID=_TASK)): "COMMENTS",
            _request(url("OLDER_COMMENTS", TASK_ID=_TASK, START_MS="1790856123456",
                         COMMENT_ID=_COMMENT)): "OLDER_COMMENTS",
            _request("--json", _TASK_BODY, _CREATE_URL): "CREATE_TASK",
            _request("--json", _COMMENT_BODY, _COMMENT_URL): "POST_COMMENT",
        }
        for arguments, form in good.items():
            self.assertEqual(classify(arguments), form, arguments)
        self.assertEqual(sorted(good.values()), sorted(FORMS))
        linux = request("USER", curl="/usr/bin/curl",
                        config="/home/alice/.config/brane-clickup/clickup.curl")
        self.assertEqual(classify(linux), "USER")
        homebrew = ("/opt/homebrew/opt/curl/bin/curl", *_HEAD[1:], API + "user")
        self.assertEqual(classify(homebrew), "USER")
        # Folders whose names only start like a refused one are other folders.
        for program in ("/usr/local/bin/curl", "/home/linuxbrew/.linuxbrew/bin/curl",
                        "/snap/bin/curl", "/nix/var/nix/profiles/default/bin/curl",
                        "/devtools/bin/curl", "/Users/SharedTools/bin/curl",
                        "/mediatools/bin/curl", "/run/current-system/sw/bin/curl",
                        "/Library/Cachesx/curl"):
            self.assertEqual(classify((program, *_HEAD[1:], API + "user")), "USER", program)

    def test_values_at_their_limits_are_accepted(self) -> None:
        good = (
            (url("LIST", LIST_ID="1"), "LIST"),
            (url("LIST", LIST_ID="9" * 19), "LIST"),
            (url("SPACES", TEAM_ID="1" + "0" * 18), "SPACES"),
            (url("TASK", TASK_ID="a"), "TASK"),
            (url("TASK", TASK_ID="0"), "TASK"),
            (url("TASK", TASK_ID="z9" * 16), "TASK"),
            (url("LIST_TASKS", LIST_ID=_LIST, PAGE="0"), "LIST_TASKS"),
            (url("LIST_TASKS", LIST_ID=_LIST, PAGE=str(MAX_PAGE)), "LIST_TASKS"),
            (url("LIST_TASKS", LIST_ID=_LIST, PAGE="10"), "LIST_TASKS"),
            (url("LIST_TASKS_BETWEEN", LIST_ID=_LIST, PAGE="0", SINCE_MS="1000000000000",
                 UNTIL_MS="9999999999999"), "LIST_TASKS_BETWEEN"),
            (url("LIST_TASKS_BETWEEN", LIST_ID=_LIST, PAGE="0", SINCE_MS=_SINCE,
                 UNTIL_MS=str(int(_SINCE) + 1)), "LIST_TASKS_BETWEEN"),
            (url("OLDER_COMMENTS", TASK_ID=_TASK, START_MS="1000000000000", COMMENT_ID="1"),
             "OLDER_COMMENTS"),
        )
        for value, form in good:
            self.assertEqual(classify(_request(value)), form, value)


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
            (*prefix[:15], "~/.config/brane-clickup/clickup.curl", task),
            (*prefix[:15], "/Users/alice/.config/brane-clickup/../x/clickup.curl", task),
            (*prefix[:15], "/Users/alice/../bob/.config/brane-clickup/clickup.curl", task),
            (*prefix[:15], "/Users/./alice/.config/brane-clickup/clickup.curl", task),
            (*prefix[:15], "/Users/alice/.config/brane-monday/clickup.curl", task),
            (*prefix[:15], "/Users/alice/.config/brane-clickup/clickup.curl.bak", task),
            (*prefix[:15], "/Users/alice/.config/brane-clickup/monday.curl", task),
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
            (*prefix, "-H", "Authorization: x", task),
            (*prefix, "-H", "@" + _CONFIG, task),
            (*prefix, "--header", "Accept: application/json", task),
            (*prefix, "--json", "@" + _CONFIG, _CREATE_URL),
            (*prefix, "--json", "@-", _COMMENT_URL),
            (*prefix, "--json", _TASK_BODY, "--json", _TASK_BODY, _CREATE_URL),
            (*prefix, "-d", _TASK_BODY, _CREATE_URL),
            (*prefix, "--data-raw", _COMMENT_BODY, _COMMENT_URL),
            (*prefix, "--data-binary", "@" + _CONFIG, _CREATE_URL),
            (*prefix, "-F", "attachment=@" + _CONFIG, API + f"task/{_TASK}/attachment"),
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
            (*prefix, "--resolve", "api.clickup.com:443:203.0.113.5", task),
            (*prefix, "--connect-to", "::evil.example:443", task),
            (*prefix, "--retry", "3", task),
            (*prefix, "-Z", task),
            (*prefix, "-g", task),
            (*prefix, task, "--next", *prefix[1:], task),
            # Methods and other ways of sending.
            (*prefix, "-X", "PUT", "--json", _TASK_BODY, _CREATE_URL),
            (*prefix, "-X", "DELETE", task),
            (*prefix, "-X", "DELETE", url("COMMENTS", TASK_ID=_TASK)),
            (*prefix, "-X", "POST", *create),
            (*prefix, "-X", "GET", task),
            (*prefix, "-XDELETE", task),
            (*prefix, "--request", "DELETE", task),
            (*prefix, "-G", task),
            (*prefix, "--url-query", "custom_task_ids=true", task),
            (*prefix, "--json", "BODY", _CREATE_URL),
            (*prefix, *create[:2]),
            (*prefix, "--json", _TASK_BODY),
            (*prefix, _CREATE_URL, "--json", _TASK_BODY),
            # Bodies on reads, on the wrong route and on routes the skill never writes.
            (*prefix, "--json", _COMMENT_BODY, task),
            (*prefix, "--json", _TASK_BODY, _TASKS_URL),
            (*prefix, "--json", _COMMENT_BODY, _CREATE_URL),
            (*prefix, "--json", _TASK_BODY, _COMMENT_URL),
            (*prefix, "--json", "COMMENT_BODY", _CREATE_URL),
            (*prefix, "--json", "TASK_BODY", _COMMENT_URL),
            (*prefix, "--json", _TASK_BODY, API + f"task/{_TASK}"),
            (*prefix, "--json", _COMMENT_BODY, API + f"list/{_LIST}"),
            (*prefix, "--json", _TASK_BODY, API + f"list/{_LIST}/task/{_TASK}"),
            (*prefix, "--json", "{}", API + f"task/{_TASK}/merge"),
            (*prefix, "--json", "{}", API + f"task/{_TASK}/checklist"),
            (*prefix, "--json", "{}", API + f"task/{_TASK}/field/x"),
            (*prefix, "--json", "{}", API + f"task/{_TASK}/tag/urgent"),
            (*prefix, "--json", "{}", API + f"task/{_TASK}/time"),
            (*prefix, "--json", "{}", API + f"comment/{_COMMENT}/reply"),
            (*prefix, "--json", "{}", API + f"list/{_LIST}/comment"),
            (*prefix, "--json", "{}", API + f"team/{_TEAM}/webhook"),
            (*prefix, "--json", "{}", API + f"team/{_TEAM}/goal"),
            (*prefix, "--json", "{}", API + f"team/{_TEAM}/guest"),
            (*prefix, "--json", "{}", API + f"team/{_TEAM}/user"),
            (*prefix, "--json", "{}", API + f"space/{_SPACE}/folder"),
            (*prefix, "--json", "{}", API + f"folder/{_FOLDER}/list"),
            (*prefix, "--json", "{}", API + "oauth/token"),
            # Other hosts, schemes, versions and a second URL.
            (*prefix, "https://evil.example.com/api/v2/user"),
            (*prefix, "http://api.clickup.com/api/v2/user"),
            (*prefix, "https://api.clickup.com.evil.example/api/v2/user"),
            (*prefix, "https://user@api.clickup.com/api/v2/user"),
            (*prefix, "https://api.clickup.com:8443/api/v2/user"),
            (*prefix, "https://API.clickup.com/api/v2/user"),
            (*prefix, "https://api.clickup.com/api/v2/User"),
            (*prefix, "https://api.clickup.com/api/v3/workspaces/" + _TEAM + "/docs"),
            (*prefix, "https://api.clickup.com/api/v1/user"),
            (*prefix, "https://api.clickup.com/api/v2/../v3/workspaces"),
            (*prefix, "https://app.clickup.com/t/" + _TASK),
            (*prefix, "https://app.clickup.com/api?client_id=x"),
            (*prefix, "https://mcp.clickup.com/mcp"),
            (*prefix, "https://t123456.p.clickup-attachments.com/t123456/x/error-logs.txt"),
            (*prefix, "https://attachments-public.clickup.com/profilePictures/183_abc.jpg"),
            (*prefix, "https://sharing.clickup.com/" + _TEAM + "/t/h/" + _TASK + "/token"),
            (*prefix, "https://api.clickup.com/api/v2/task/" + _TASK + "?include_subtasks=true"
                      "&sharing=true"),
            (*prefix, "file:///etc/passwd"),
            (*prefix, "--url", "https://evil.example.com/", task),
            (*prefix, task, task),
            (*prefix, API + "user", API + "team"),
            # Read routes the skill never calls, and documented routes cut short or extended.
            *((*prefix, API + route) for route in (
                f"team/{_TEAM}", f"team/{_TEAM}/webhook", f"team/{_TEAM}/time_entries",
                f"team/{_TEAM}/goal", f"team/{_TEAM}/member", f"team/{_TEAM}/guest/183",
                f"team/{_TEAM}/user/183", f"team/{_TEAM}/view", f"team/{_TEAM}/group",
                f"team/{_TEAM}/taskTemplate?page=0", f"list/{_LIST}/field",
                f"list/{_LIST}/member", f"list/{_LIST}/view", f"list/{_LIST}/comment",
                f"task/{_TASK}/member", f"task/{_TASK}/time_in_status",
                f"task/{_TASK}/attachment", f"comment/{_COMMENT}/reply", f"space/{_SPACE}/tag",
                f"task/{_TASK}", f"task/{_TASK}/", f"task/{_TASK}?include_subtasks=true/",
                f"list/{_LIST}/", f"list/{_LIST}/task", f"team/{_TEAM}/space",
                f"space/{_SPACE}/folder", f"space/{_SPACE}/list", f"folder/{_FOLDER}/list",
                f"team/{_TEAM}/task", "user/", "user?x=1", "team/", "",
            )),
            # Query strings: another key or value, another order, a duplicate, a fragment.
            *((*prefix, API + route) for route in (
                f"task/{_TASK}?include_subtasks=true&custom_task_ids=true&team_id={_TEAM}",
                f"task/{_TASK}?custom_task_ids=true&team_id={_TEAM}",
                f"task/DEV-12?custom_task_ids=true&team_id={_TEAM}&include_subtasks=true",
                f"task/{_TASK}?include_subtasks=true&include_markdown_description=true",
                f"task/{_TASK}?include_subtasks=false",
                f"task/{_TASK}?include_subtasks=True",
                f"task/{_TASK}?include_subtasks=true#x",
                f"task/{_TASK}?include_subtasks=true&",
                f"folder/{_FOLDER}?include_subfolders=true",
                f"team/{_TEAM}/space?archived=true",
                f"team/{_TEAM}/space?archived=false&archived=false",
                f"space/{_SPACE}/folder?archived=FALSE",
                f"team/{_TEAM}/task?page=0&include_closed=false&subtasks=true&order_by=id"
                "&reverse=false&assignees%5B%5D=183",
                f"team/{_TEAM}/task?page=0&include_closed=true&subtasks=true&order_by=id"
                "&reverse=false&statuses%5B%5D=open",
                f"team/{_TEAM}/task?page=0&include_closed=true&subtasks=true&order_by=id"
                "&reverse=false&archived=false",
                _ROUTE.replace(
                    "include_closed=true", "include_closed=maybe"),
                _ROUTE.replace(
                    "include_timl=true", "include_timl=false"),
                _ROUTE.replace(
                    "order_by=id", "order_by=created"),
                _ROUTE.replace(
                    "reverse=false", "reverse=true"),
                _ROUTE.replace(
                    "subtasks=true", "subtasks=false"),
                _ROUTE.replace(
                    "archived=false", "archived=true"),
                _ROUTE.replace(
                    "&include_timl=true", ""),
                _ROUTE + "&page=1",
                _ROUTE + "&page_size=10",
                _ROUTE + "&date_updated_gt=" + _SINCE,
                _ROUTE + "&date_created_lt=" + _UNTIL,
                _ROUTE + "&custom_task_ids=true",
                _ROUTE + "&assignees%5B%5D=183",
                f"list/{_LIST}/task?include_closed=true&page=0&subtasks=true&order_by=id"
                "&reverse=false&archived=false&include_timl=true",
                f"list/{_LIST}/task?page=0&include_closed=true&subtasks=true&order_by=id"
                f"&reverse=false&archived=false&include_timl=false&date_created_gt={_SINCE}",
                f"list/{_LIST}/task?page=0&include_closed=true&subtasks=true&order_by=id"
                f"&reverse=false&archived=false&include_timl=true&date_created_lt={_UNTIL}"
                f"&date_created_gt={_SINCE}",
                f"task/{_TASK}/comment?start_id={_COMMENT}&start=1790856123456",
                f"task/{_TASK}/comment?start=1790856123456",
                f"task/{_TASK}/comment?start_id={_COMMENT}",
                f"task/{_TASK}/comment?start=1790856123456&start_id={_COMMENT}"
                "&custom_task_ids=true",
                f"task/{_TASK}/comment?custom_task_ids=true&team_id={_TEAM}",
            )),
            # Globbing characters, which curl expands into several requests.
            (*prefix, API + f"team/{_TEAM}/task?page=0&include_closed=true&subtasks=true"
                            "&order_by=id&reverse=false&assignees[]=183"),
            (*prefix, API + "task/{" + _TASK + ",abc}?include_subtasks=true"),
            (*prefix, API + "list/[1-9]"),
            (*prefix, url("LIST_TASKS", LIST_ID=_LIST, PAGE="[0-9]")),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_key_files_outside_the_home_folder_are_rejected(self) -> None:
        for config in (
            "~/.config/brane-clickup/clickup.curl", ".config/brane-clickup/clickup.curl",
            "/Users/alice/.config/brane-clickup/../x/clickup.curl",
            "/Users/alice/../bob/.config/brane-clickup/clickup.curl",
            "/Users/./alice/.config/brane-clickup/clickup.curl",
            "/Users/alice/.config/brane-notion/clickup.curl",
            "/Users/alice/.config/brane-clickup/clickup.curl.bak",
            "/Users/alice/x/.config/brane-clickup/clickup.curl",
            "/Users/Shared/.config/brane-clickup/clickup.curl",
            "/Users/shared/.config/brane-clickup/clickup.curl",
            "/tmp/.config/brane-clickup/clickup.curl", "/root/.config/brane-clickup/clickup.curl",
            "/Volumes/usb/.config/brane-clickup/clickup.curl",
            "/Users/al\u0456ce/.config/brane-clickup/clickup.curl",
            "/Users/alice\n/.config/brane-clickup/clickup.curl", "/Users/alice/.netrc", "",
        ):
            with self.assertRaises(AssertionError, msg=config):
                classify(request("USER", curl="/usr/bin/curl", config=config))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        # On a disk that ignores case, /usr/bin/env would run curl for CURL, which must not read
        # a real key file; a real curl never reads a file named CONFIG in the working folder.
        for arguments in (request("USER", config=_CONFIG), request("USER", curl="/usr/bin/curl"),
                          ("CURL", *_HEAD[1:], _TASK_URL)):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # A real command carries no placeholder in its URL or body.
        real = {"curl": "/usr/bin/curl", "config": _CONFIG}
        for arguments in (
            request("LIST", LIST_ID="LIST_ID", **real), request("TASK", **real),
            request("LIST_TASKS", LIST_ID=_LIST, **real),
            request("CREATE_TASK", LIST_ID=_LIST, **real),
            request("CREATE_TASK", LIST_ID=_LIST, body="TASK_BODY", **real),
            request("POST_COMMENT", TASK_ID=_TASK, **real),
            request("CREATE_TASK", LIST_ID=_LIST, **real,
                    body=task_body(name="NAME", text="Agenda.", marker=_MARKER, status="to do")),
            request("CREATE_TASK", LIST_ID=_LIST, **real,
                    body=task_body(name="Plan", text="Agenda.", marker=_MARKER, status="STATUS")),
            request("POST_COMMENT", TASK_ID=_TASK, **real,
                    body=comment_body(text="TEXT", marker="MARKER")),
        ):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # The documents' placeholders stay accepted together, and real values in a real command.
        self.assertEqual(classify(request("CREATE_TASK")), "CREATE_TASK")
        self.assertEqual(classify(request("CREATE_TASK", LIST_ID=_LIST, body=_TASK_BODY, **real)),
                         "CREATE_TASK")

    def test_placeholder_values_of_other_shapes_are_rejected(self) -> None:
        bad = (
            # Numeric IDs: 1 to 19 digits, not starting with 0.
            *(url("LIST", LIST_ID=value) for value in (
                "0", "0123", "1" * 20, "12a", "-1", "1.5", "1e5", "\u0661\u0662", "%31",
                "LIST", "list_id", " 1", "1 ")),
            *(url("SPACES", TEAM_ID=value) for value in ("0", "abc", "9" * 20)),
            *(url("FOLDER", FOLDER_ID=value) for value in ("", "01", "f1")),
            # Task IDs: 1 to 32 lower-case letters and digits; never a custom task ID.
            *(url("TASK", TASK_ID=value) for value in (
                "", "86B1X2Y3Z", "DEV-12", "dev-12", "a-b", "a" * 33, "a_b", "a.b", ".", "..",
                "a/b", "%2e%2e",
                "a b", "\u00e9t\u00e9", "TASK", "task_id")),
            *(url("COMMENTS", TASK_ID=value) for value in ("..", "a%2Fb", "Ab")),
            # Pages from 0 to 999.
            *(url("LIST_TASKS", LIST_ID=_LIST, PAGE=value) for value in (
                str(MAX_PAGE + 1), "01", "00", "-1", "1e3", "", " 1", "+1", "page")),
            *(url("WORKSPACE_TASKS", TEAM_ID=_TEAM, PAGE=value) for value in (
                str(MAX_PAGE + 1), "x")),
            # Times: 13 digits, the earlier one first.
            *(url("LIST_TASKS_SINCE", LIST_ID=_LIST, PAGE="0", SINCE_MS=value) for value in (
                "999999999999", "10000000000000", "0790812800000", "1790812800.000",
                "2026-10-01", "-1790812800000", "")),
            url("LIST_TASKS_BETWEEN", LIST_ID=_LIST, PAGE="0", SINCE_MS=_UNTIL, UNTIL_MS=_SINCE),
            url("LIST_TASKS_BETWEEN", LIST_ID=_LIST, PAGE="0", SINCE_MS=_SINCE, UNTIL_MS=_SINCE),
            url("WORKSPACE_TASKS_BETWEEN", TEAM_ID=_TEAM, PAGE="0", SINCE_MS=_UNTIL,
                UNTIL_MS=_SINCE),
            # Comment cursors: a 13-digit date and a numeric comment ID.
            *(url("OLDER_COMMENTS", TASK_ID=_TASK, START_MS=start, COMMENT_ID=comment)
              for start, comment in (
                  ("179085612345", _COMMENT), ("1790856123456", "abc"),
                  ("1790856123456", "0123"), ("1790856123456", "1" * 20),
                  ("1790856123456", ""), ("", _COMMENT))),
        )
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                classify(_request(value))

    def test_argument_limits(self) -> None:
        # The count cap is checked first, before the exact tail would refuse the same request.
        with self.assertRaisesRegex(AssertionError, f"more than {MAX_ARGUMENTS} arguments"):
            classify(_request(*(["-q"] * MAX_ARGUMENTS), API + "user"))
        with self.assertRaises(AssertionError):
            classify(_request("--json", "{" + " " * 8192 + "}", _CREATE_URL))
        # The home folder's name is free text, so only the per-argument cap bounds that path.
        prefix, suffix = "/Users/", "/.config/brane-clickup/clickup.curl"
        for size, accepted in ((8192, True), (8193, False)):
            config = prefix + "a" * (size - len(prefix) - len(suffix)) + suffix
            self.assertEqual(len(config), size)
            arguments = request("USER", curl="/usr/bin/curl", config=config)
            if accepted:
                self.assertEqual(classify(arguments), "USER")
            else:
                with self.assertRaises(AssertionError):
                    classify(arguments)

    def test_each_layer_refuses_on_its_own(self) -> None:
        # The argument count cap is a margin: a read has 17 arguments and a write 19.
        for form in FORMS:
            self.assertEqual(len(request(form)), 19 if form in WRITES else 17, form)
        self.assertLess(19, MAX_ARGUMENTS)
        # Globbing characters are refused before any route is tried, and no route takes them.
        for value in (API + "list/[1-9]", API + "task/{a,b}", API + "user]"):
            with self.assertRaisesRegex(AssertionError, "never holds", msg=value):
                check_url(value, write=False)
        # The tail decides between a read and a write: a body needs a write route, and a write
        # route alone is no read.
        with self.assertRaisesRegex(AssertionError, "documented write URLs"):
            classify(_request("--json", _TASK_BODY, _TASK_URL))
        with self.assertRaisesRegex(AssertionError, "documented read URLs"):
            classify(_request(_CREATE_URL))
        with self.assertRaisesRegex(AssertionError, "the tail is one URL"):
            classify(_request(_CREATE_URL, "--json", _TASK_BODY))
        with self.assertRaisesRegex(AssertionError, "SINCE_MS is smaller than UNTIL_MS"):
            classify(_request(url("LIST_TASKS_BETWEEN", LIST_ID=_LIST, PAGE="0",
                                  SINCE_MS=_UNTIL, UNTIL_MS=_SINCE)))
        # The program, the key file and the placeholders each refuse on their own.
        for arguments, message in (
            (("/tmp/curl", *_HEAD[1:], _TASK_URL), "other accounts or removable disks"),
            (("/usr/local/../tmp/curl", *_HEAD[1:], _TASK_URL), "absolute path"),
            (request("USER", curl="/usr/bin/curl", config="/tmp/.config/brane-clickup/"
                     "clickup.curl"), "home folder"),
            (request("USER", config=_CONFIG), "CURL is a placeholder"),
            (request("USER", curl="/usr/bin/curl"), "CONFIG is a placeholder"),
            (_request(url("TASK", TASK_ID="TASK_ID")), "no placeholder in its URL"),
            (_request("--json", "TASK_BODY", _CREATE_URL), "placeholder body"),
            (_request("--json", task_body(name="NAME", text="x", marker=_MARKER, status="to do"),
                      _CREATE_URL), "no placeholder in its body"),
        ):
            with self.assertRaisesRegex(AssertionError, message, msg=arguments):
                classify(arguments)
        # Every pattern matches its whole route only: no suffix, query or fragment is added.
        for form, pattern in _PATTERNS.items():
            route = ROUTES[form]
            self.assertIsNotNone(pattern.fullmatch(route), form)
            for suffix in ("/", "?x=1", "&x=1", "#x", "%20", "/..", " "):
                self.assertIsNone(pattern.fullmatch(route + suffix), (form, suffix))
            for prefix in ("/", "v2/", "x"):
                self.assertIsNone(pattern.fullmatch(prefix + route), (form, prefix))
        # Each tail of SKILL.md is accepted as its own form only.
        for form, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), form)
            self.assertEqual(form in READS, len(tail) == 1, form)


if __name__ == "__main__":
    unittest.main()
