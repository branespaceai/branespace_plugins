"""classify() accepts the documented requests and refuses everything that reaches past them."""

from __future__ import annotations

import re
import unittest

from tests.policy import check_url, classify
from tests.support import (
    AGENTS_MD,
    API,
    COMMANDS_MD,
    CURL_REFUSED_FOLDERS,
    MAX_ARGUMENT_BYTES,
    MAX_PAGE,
    PREFIX,
    README_MD,
    READS,
    ROUTES,
    SETUP_MD,
    SHORT_LINK_FORMS,
    SKILL_MD,
    WRITES,
    compact,
    marked,
    normalized,
    read_text,
    request,
    url,
)

CURL = "/usr/bin/curl"
CONFIG = "/Users/alice/.config/brane-trello/trello.curl"
LINUX_CONFIG = "/home/bob/.config/brane-trello/trello.curl"
BOARD = "5b6893f01cb3228998cf629e"
LIST = "560bf44ea68b16bd0fc2a9a9"
CARD = "5e568d33e9b5e88bb99996d0"
SHORT = "Fqd6NosI"
MARKER = "3f9c2a7e5b1d4c8f" + "a6e0b2d4c6e8f0a1"
# The IDs each form's URL takes, filled in with real values.
VALUES = {
    "ME": {}, "BOARDS": {}, "BOARD": {"BOARD_ID": BOARD}, "LISTS": {"BOARD_ID": BOARD},
    "LABELS": {"BOARD_ID": BOARD}, "MEMBERS": {"BOARD_ID": BOARD}, "LIST": {"LIST_ID": LIST},
    "LIST_CARDS": {"LIST_ID": LIST}, "CARD": {"CARD_ID": CARD}, "CHECKLISTS": {"CARD_ID": CARD},
    "COMMENTS": {"CARD_ID": CARD, "PAGE": "0"}, "CREATE_CARD": {}, "UPDATE_CARD": {"CARD_ID": CARD},
    "ARCHIVE_CARD": {"CARD_ID": CARD}, "ADD_COMMENT": {"CARD_ID": CARD},
}
BODIES = {
    "CREATE_CARD": compact({"idList": LIST, "name": "Call the venue",
                            "desc": marked("Ask about the date.", MARKER)}),
    "UPDATE_CARD": compact({"name": "Call the venue today"}),
    "ARCHIVE_CARD": '{"closed":true}',
    "ADD_COMMENT": compact({"text": marked("Called.", MARKER)}),
}


def real(form: str, *, config: str = CONFIG, curl: str = CURL, **values: str) -> tuple[str, ...]:
    """A filled-in request for one form, with real values everywhere."""
    filled = dict(VALUES[form], **values)
    return request(form, config=config, curl=curl, body=BODIES.get(form), **filled)


class AcceptedTests(unittest.TestCase):
    def test_each_form_with_real_values(self) -> None:
        for form in ROUTES:
            self.assertEqual(classify(real(form)), form)
            self.assertEqual(classify(real(form, config=LINUX_CONFIG)), form)

    def test_placeholders_go_together(self) -> None:
        for form in ROUTES:
            self.assertEqual(classify(request(form)), form)

    def test_short_links_in_board_and_card_reads(self) -> None:
        for form in SHORT_LINK_FORMS:
            name = "BOARD_ID" if "BOARD_ID" in ROUTES[form] else "CARD_ID"
            for value in (SHORT, "NQNX2tzL", "abcdefgh", "12345678"):
                self.assertEqual(classify(real(form, **{name: value})), form, value)

    def test_ids_keep_their_letter_case(self) -> None:
        for value in (BOARD.upper(), "ABCDEF0123456789abcdef01"):
            self.assertEqual(classify(real("BOARD", BOARD_ID=value)), "BOARD")
            self.assertEqual(classify(real("UPDATE_CARD", CARD_ID=value)), "UPDATE_CARD")

    def test_every_comment_page(self) -> None:
        for page in range(MAX_PAGE + 1):
            self.assertEqual(classify(real("COMMENTS", PAGE=str(page))), "COMMENTS")

    def test_curl_paths_and_homes(self) -> None:
        for curl in ("/usr/bin/curl", "/opt/homebrew/bin/curl", "/usr/local/bin/curl",
                     "/home/linuxbrew/.linuxbrew/bin/curl", "/Users/alice/bin/curl"):
            self.assertEqual(classify(real("ME", curl=curl)), "ME")
        # A folder whose name only begins like a refused one is not refused.
        for curl in ("/mntdata/bin/curl", "/networks/curl", "/Networking/curl", "/netbsd/curl", "/procfs/curl",
                     "/proc2/curl", "/tmpfs/curl", "/media2/curl", "/devices/curl", "/variable/curl",
                     "/privatebin/curl", "/Volumes2/curl"):
            self.assertEqual(classify(real("ME", curl=curl)), "ME", curl)
        for config in ("/Users/a.b-c_d/.config/brane-trello/trello.curl",
                       "/home/x/.config/brane-trello/trello.curl"):
            self.assertEqual(classify(real("ME", config=config)), "ME")


class RefusedTests(unittest.TestCase):
    def assertRefused(self, arguments: tuple) -> None:  # noqa: N802
        with self.assertRaises(AssertionError, msg=repr(arguments)):
            classify(arguments)

    def test_other_hosts_and_schemes(self) -> None:
        for target in (
            "https://trello.com/1/members/me?fields=username,fullName",
            "https://www.trello.com/1/members/me?fields=username,fullName",
            "http://api.trello.com/1/members/me?fields=username,fullName",
            "https://api.trello.com.example.com/1/members/me?fields=username,fullName",
            "https://api.trello.com:443/1/members/me?fields=username,fullName",
            "https://user@api.trello.com/1/members/me?fields=username,fullName",
            "HTTPS://api.trello.com/1/members/me?fields=username,fullName",
            "https://API.TRELLO.COM/1/members/me?fields=username,fullName",
            "https://api.atlassian.com/1/members/me?fields=username,fullName",
            "https://api.trello.com/2/members/me?fields=username,fullName",
            "file:///etc/passwd",
            "https://example.com/1/members/me",
        ):
            self.assertRefused((*real("ME")[:-1], target))

    def test_other_routes_and_queries(self) -> None:
        for route in (
            "tokens/x", "members/me", "members/me?fields=all", "members/me?fields=email",
            "members/me?fields=username,fullName,email", "members/me?fields=username,fullName&tokens=all",
            "members/me/tokens", "members/me/boards", "members/me/boards?filter=all",
            "members/me/boards?filter=closed&fields=name,shortLink,dateLastActivity",
            "search?query=x", "membersSearch?query=x", "webhooks", "notifications",
            "organizations/x", "authorize", "OAuthGetRequestToken", "batch?urls=/members/me",
            f"boards/{BOARD}", f"boards/{BOARD}?fields=all", f"boards/{BOARD}/cards",
            f"boards/{BOARD}/lists?filter=all&fields=name,closed,pos",
            f"boards/{BOARD}/labels?fields=name,color&limit=50",
            f"boards/{BOARD}/labels?fields=name,color",
            f"boards/{BOARD}/actions", f"boards/{BOARD}/members?fields=all",
            f"lists/{LIST}", f"lists/{LIST}/cards", f"lists/{LIST}/cards?filter=closed",
            f"cards/{CARD}", f"cards/{CARD}?fields=all", f"cards/{CARD}/attachments",
            f"cards/{CARD}/actions?filter=all&fields=data,date,idMemberCreator"
            "&memberCreator_fields=username,fullName&page=0",
            f"cards/{CARD}/actions?filter=commentCard&fields=data,date,idMemberCreator"
            "&memberCreator_fields=username,fullName",
            f"cards/{CARD}/actions?filter=commentCard&fields=data,date,idMemberCreator"
            "&memberCreator_fields=username,fullName&page=0&limit=1000",
            "members/me?fields=username,fullName&key=x",
            "members/me?fields=username,fullName&token=x",
            "members/me?fields=username,fullName#x", "members/me?fields=username,fullName/",
            "members/me/?fields=username,fullName", "members//me?fields=username,fullName",
            "members/../members/me?fields=username,fullName", "Members/me?fields=username,fullName",
            "members/me?fields=username,fullName&x=[1-9]", "members/{me,x}?fields=username",
            "",
        ):
            self.assertRefused((*real("ME")[:-1], API + route))

    def test_ids_of_the_wrong_shape_or_place(self) -> None:
        for value in ("", "5b6893f01cb3228998cf629", "5b6893f01cb3228998cf629e0",
                      "5b6893f01cb3228998cf629g", "Fqd6NosI1", "Fqd6Nos", "Fqd6-osI",
                      "Fqd6 osI", "me", "../x", "%35b6893f01cb3228998cf629e", "BOARD_ID"):
            self.assertRefused(real("BOARD", BOARD_ID=value))
        # A list, and every write, takes only the 24-character ID from a reply.
        for form in ("LIST", "LIST_CARDS"):
            self.assertRefused(real(form, LIST_ID=SHORT))
        for form in ("UPDATE_CARD", "ARCHIVE_CARD", "ADD_COMMENT"):
            self.assertRefused(real(form, CARD_ID=SHORT))

    def test_pages_out_of_range(self) -> None:
        for page in ("20", "99", "-1", "00", "01", "1.0", "", "x", "PAGE "):
            self.assertRefused(real("COMMENTS", PAGE=page))

    def test_a_route_with_the_wrong_kind_of_request(self) -> None:
        # A read with a body, a write without one, and a body on another route.
        for form in READS:
            self.assertRefused((*real(form)[:-1], "--json", BODIES["UPDATE_CARD"], real(form)[-1]))
        for form in WRITES:
            self.assertRefused((*real(form)[: len(PREFIX)], real(form)[-1]))
        self.assertRefused(real("ME")[:-1] + ("--json", BODIES["ADD_COMMENT"],
                                              url("UPDATE_CARD", CARD_ID=CARD)))
        self.assertRefused(real("ME")[:-1] + ("-X", "PUT", "--json", BODIES["UPDATE_CARD"],
                                              url("ADD_COMMENT", CARD_ID=CARD)))
        self.assertRefused(real("ME")[:-1] + ("-X", "PUT", "--json", BODIES["CREATE_CARD"],
                                              url("CREATE_CARD")))
        # A new card or a comment sent as a PUT, an update or an archive sent as a POST.
        create, update = real("CREATE_CARD"), real("UPDATE_CARD")
        self.assertRefused((*create[: len(PREFIX)], "-X", "PUT", *create[len(PREFIX):]))
        self.assertRefused((*update[: len(PREFIX)], *update[len(PREFIX) + 2:]))

    def test_other_methods_and_extra_options(self) -> None:
        me = url("ME")
        card = url("UPDATE_CARD", CARD_ID=CARD)
        update = BODIES["UPDATE_CARD"]
        for tail in (
            ("-X", "DELETE", card), ("-X", "DELETE", "--json", update, card),
            ("-X", "POST", "--json", update, card), ("-X", "GET", me), ("-X", "put", "--json",
                                                                         update, card),
            ("--request", "PUT", "--json", update, card), ("-XPUT", "--json", update, card),
            ("-X", "PUT", "-X", "PUT", "--json", update, card),
            ("-X", "PUT", "--json", update, "--json", update, card),
            ("--json", update, "-X", "PUT", card),
            ("-H", "Authorization: x", me), ("-v", me), ("-L", me), ("-K", CONFIG, me),
            ("--url", me, me), (me, me), ("-o", "/Users/alice/out", me), ("-k", me),
            ("--next", me), ("-G", me), ("-g", me), ("--url-query", "text=hi", me),
            ("--json", "@/etc/passwd", url("CREATE_CARD")),
            ("--json", "@" + CONFIG, url("ADD_COMMENT", CARD_ID=CARD)),
            ("-d", BODIES["CREATE_CARD"], url("CREATE_CARD")),
            ("--data-binary", BODIES["CREATE_CARD"], url("CREATE_CARD")),
            ("-F", "file=@/etc/passwd", url("CREATE_CARD")),
            ("-T", "/etc/passwd", url("CREATE_CARD")),
        ):
            self.assertRefused((*real("ME")[: len(PREFIX)], *tail))

    def test_the_prefix_is_exact(self) -> None:
        base = list(real("ME"))
        changes = (
            lambda a: a.pop(1),  # no -q
            lambda a: a.insert(3, "-q"),  # -q not first
            lambda a: a.__setitem__(11, "600"),  # a longer --max-time
            lambda a: a.__setitem__(13, "70000000"),  # a larger --max-filesize
            lambda a: a.__setitem__(3, "=https,file"),  # another scheme
            lambda a: a.__setitem__(5, "+file"),  # a redirect to a file
            lambda a: a.__setitem__(7, "5"),  # redirects
            lambda a: a.__setitem__(slice(16, 16), ["--max-time", "600"]),  # given again
            lambda a: a.__setitem__(slice(16, 16), ["--proto", "+file"]),  # added to
            lambda a: a.__setitem__(8, "-s"),  # errors hidden
            lambda a: a.__setitem__(9, "--fail"),  # no error body
            lambda a: a.__setitem__(14, "--config"),  # another spelling
        )
        for change in changes:
            arguments = list(base)
            change(arguments)
            self.assertRefused(tuple(arguments))
        self.assertRefused(("CURL_HOME=/tmp", *base))
        self.assertRefused(("/usr/bin/env", *base))

    def test_every_document_names_the_refused_folders(self) -> None:
        # SKILL.md, commands.md, setup.md, README.md and AGENTS.md list the folders that CURL is
        # never under, in the same order and in any letter case, as the policy refuses them: macOS's
        # disks usually ignore letter case, so `/TMP` is `/tmp`.
        pattern = re.compile(
            r"under (`/tmp`.*?), in any letter case, or a top-level folder whose name starts with a dot"
        )
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, README_MD, AGENTS_MD):
            (listed,) = pattern.findall(normalized(read_text(path)))
            self.assertEqual(tuple(re.findall(r"`([^`]+)`", listed)), CURL_REFUSED_FOLDERS,
                             path.name)
        for folder in (*CURL_REFUSED_FOLDERS, "/.vol", "/.nofollow"):
            for spelled in (folder, folder.lower(), folder.upper()):
                self.assertRefused(real("ME", curl=spelled + "/bin/curl"))

    def test_curl_path(self) -> None:
        for curl in (
            "curl", "./curl", "bin/curl", "~/bin/curl", "/tmp/curl", "/private/tmp/curl",
            "/var/folders/x/curl", "/Volumes/USB/curl", "/System/Volumes/Data/Users/x/curl",
            "/media/usb/curl", "/run/media/u/usb/curl", "/run/shm/curl", "/run/lock/curl",
            "/dev/fd/curl", "/proc/self/root/tmp/curl", "/proc/1/cwd/curl", "/mnt/usb/curl",
            "/mnt/c/curl", "/Network/Servers/x/curl", "/net/host/curl", "/Users/Shared/curl",
            "/users/shared/curl", "/Library/Caches/curl", "/Library/AppStore/curl", "/.vol/1/curl",
            "/.nofollow/usr/bin/curl", "/usr/bin/../../tmp/curl", "/usr/bin/./curl",
            "/usr/bin/curl.exe", "/usr/bin/wget", "/bin/sh", "/usr/bin/curl ",
            "/usr/bin/cur\u0142", "/usr/bin/c\u0443rl",
        ):
            self.assertRefused(real("ME", curl=curl))

    def test_key_file_path(self) -> None:
        for config in (
            "~/.config/brane-trello/trello.curl", ".config/brane-trello/trello.curl",
            "/Users/Shared/.config/brane-trello/trello.curl",
            "/Users/shared/.config/brane-trello/trello.curl",
            "/tmp/.config/brane-trello/trello.curl", "/root/.config/brane-trello/trello.curl",
            "/Users/alice/.config/brane-trello/Trello.curl",
            "/Users/alice/.config/brane-trello/trello.curl.bak",
            "/Users/alice/.config/brane-todoist/todoist.curl",
            "/Users/alice/.config/brane-trello/../brane-trello/trello.curl",
            "/Users/../alice/.config/brane-trello/trello.curl",
            "/Users/alice/x/.config/brane-trello/trello.curl", "/Users/alice/.curlrc",
            "/Users/al ice/.config/brane-trello/trello.curl",
            "/Users/../.config/brane-trello/trello.curl",
            "/home/./.config/brane-trello/trello.curl",
            "/Users/al\u0456ce/.config/brane-trello/trello.curl",
        ):
            self.assertRefused(real("ME", config=config))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        self.assertRefused(("CURL", *PREFIX[1:-1], CONFIG, url("ME")))
        self.assertRefused((CURL, *PREFIX[1:], url("ME")))
        for form in ("BOARD", "LIST", "CARD", "COMMENTS", "UPDATE_CARD"):
            self.assertRefused(request(form, curl=CURL, config=CONFIG, body=BODIES.get(form)))
        for form, name in (("CREATE_CARD", "CARD_BODY"), ("UPDATE_CARD", "UPDATE_BODY"),
                           ("ARCHIVE_CARD", "ARCHIVE_BODY"), ("ADD_COMMENT", "COMMENT_BODY")):
            self.assertRefused(real(form)[:-2] + (name, real(form)[-1]))
        # A body's placeholders are the documents' too.
        for body in (compact({"idList": "LIST_ID", "name": "x", "desc": marked("y", MARKER)}),
                     compact({"idList": LIST, "name": "NAME", "desc": marked("y", MARKER)}),
                     compact({"idList": LIST, "name": "x",
                              "desc": "TEXT\n\n[branespace-trello:MARKER]"})):
            self.assertRefused(real("CREATE_CARD")[:-2] + (body, url("CREATE_CARD")))
        for body in ({"name": "NAME"}, {"desc": "TEXT"}, {"due": "DUE"}, {"idList": "LIST_ID"},
                     {"pos": "POS"}, {"idLabels": "LABEL_IDS"}, {"idMembers": "MEMBER_IDS"}):
            self.assertRefused(real("UPDATE_CARD")[:-2] + (compact(body), real("UPDATE_CARD")[-1]))

    def test_argument_limits(self) -> None:
        text = "\U0001f600" * 2100
        self.assertGreater(len(compact({"text": marked(text, MARKER)}).encode()),
                           MAX_ARGUMENT_BYTES)
        self.assertRefused(real("ADD_COMMENT")[:-2] + (compact({"text": marked(text, MARKER)}),
                                                       real("ADD_COMMENT")[-1]))
        me = real("ME")
        self.assertRefused((*me[:-1], *(["-q"] * 120), me[-1]))
        self.assertRefused((*me[:-1], 1))  # type: ignore[arg-type]

    def test_check_url_takes_only_the_forms_asked_for(self) -> None:
        with self.assertRaises(AssertionError):
            check_url(url("UPDATE_CARD", CARD_ID=CARD), forms=READS)
        with self.assertRaises(AssertionError):
            check_url(url("CARD", CARD_ID=CARD), forms=WRITES)
        self.assertEqual(check_url(url("CARD", CARD_ID=CARD), forms=READS), "CARD")


if __name__ == "__main__":
    unittest.main()
