"""classify() accepts exactly the documented requests and rejects everything around them."""

from __future__ import annotations

import unittest

from tests.policy import _PATTERNS, check_url, classify
from tests.support import (
    API,
    CONFIG_INDEX,
    CREATES,
    FORMS,
    MAX_ARGUMENTS,
    PLACEHOLDER_BODIES,
    PREFIX,
    READS,
    ROUTES,
    TAILS,
    WRITES,
    image_body,
    request,
    url,
    video_body,
)

_CONFIG = "/Users/alice/.config/brane-runway/runway.curl"
_HEAD = ("/usr/bin/curl", *PREFIX[1:CONFIG_INDEX], _CONFIG, *PREFIX[CONFIG_INDEX + 1 :])
_TASK_ID = "17f20503-6c24-4c16-946b-35dbbce2af2f"
_TASK_URL = url("TASK", TASK_ID=_TASK_ID)
_ORG_URL = API + "organization"
_USAGE_URL = API + "organization/usage"
_IMAGE_URL = API + "text_to_image"
_TEXT_VIDEO_URL = API + "text_to_video"
_IMAGE_VIDEO_URL = API + "image_to_video"
_LINK = "https://images.example.com/lamp.png"
_IMAGE = image_body()
_TEXT_VIDEO = video_body()
_IMAGE_VIDEO = video_body(frames=[(_LINK, "first")])
_BODIES = {_IMAGE_URL: _IMAGE, _TEXT_VIDEO_URL: _TEXT_VIDEO, _IMAGE_VIDEO_URL: _IMAGE_VIDEO}
# Routes of the developer API that this skill never uses, each as Runway's reference names it.
_FORBIDDEN_ROUTES = (
    "uploads", "video_to_video", "image_upscale", "video_upscale", "video_to_hdr",
    "character_performance", "sound_effect", "speech_to_speech", "text_to_speech",
    "voice_dubbing", "voice_isolation", "voices", "voices/preview", "avatars",
    "avatars/" + _TASK_ID, "avatar_conversations", "avatar_usage", "avatar_videos", "documents",
    "documents/" + _TASK_ID, "realtime_sessions", "realtime_sessions/" + _TASK_ID,
    "generate/video", "generate/image", "generate/audio", "routers", "routers/" + _TASK_ID,
    "routers/" + _TASK_ID + "/requests", "recipes/product_ad", "recipes/ad_localization",
    "workflows", "workflows/" + _TASK_ID, "workflow_invocations/" + _TASK_ID,
    "organization/webapp/usage", "organization/webapp/audit_logs",
    "organization/webapp/audit_logs/" + _TASK_ID, "tasks",
)


def _request(*tail: str) -> tuple[str, ...]:
    return (*_HEAD, *tail)


class AcceptedTests(unittest.TestCase):
    def test_concrete_requests_are_accepted(self) -> None:
        good = {
            _request(_ORG_URL): "ORG",
            _request("--json", "{}", _USAGE_URL): "USAGE",
            _request(_TASK_URL): "TASK",
            _request("--json", _IMAGE, _IMAGE_URL): "IMAGE",
            _request("--json", _TEXT_VIDEO, _TEXT_VIDEO_URL): "TEXT_VIDEO",
            _request("--json", _IMAGE_VIDEO, _IMAGE_VIDEO_URL): "IMAGE_VIDEO",
            _request("-X", "DELETE", _TASK_URL): "CANCEL",
        }
        for arguments, form in good.items():
            self.assertEqual(classify(arguments), form, arguments)
        self.assertEqual(sorted(good.values()), sorted(FORMS))
        linux = request("ORG", curl="/usr/bin/curl",
                        config="/home/alice/.config/brane-runway/runway.curl")
        self.assertEqual(classify(linux), "ORG")
        homebrew = ("/opt/homebrew/opt/curl/bin/curl", *_HEAD[1:], _ORG_URL)
        self.assertEqual(classify(homebrew), "ORG")
        for program in ("/usr/local/bin/curl", "/home/linuxbrew/.linuxbrew/bin/curl",
                        "/snap/bin/curl", "/nix/var/nix/profiles/default/bin/curl",
                        "/run/current-system/sw/bin/curl"):
            self.assertEqual(classify((program, *_HEAD[1:], _ORG_URL)), "ORG", program)
        # A folder whose name only starts like a shared one, such as /devtools, is not shared.
        for program in ("/devtools/bin/curl", "/Users/SharedTools/bin/curl",
                        "/mediatools/bin/curl", "/Library/Cachesx/curl"):
            self.assertEqual(classify((program, *_HEAD[1:], _ORG_URL)), "ORG", program)
        # The placeholders never mix with real values: on a disk that ignores case, /usr/bin/env
        # would run curl for CURL, which must not read the real key file either.
        with self.assertRaisesRegex(AssertionError, "placeholder"):
            classify(("CURL", *_HEAD[1:], _ORG_URL))

    def test_task_ids_at_their_limits_are_accepted(self) -> None:
        for task_id in ("00000000-0000-0000-0000-000000000000",
                        "ffffffff-ffff-ffff-ffff-ffffffffffff", _TASK_ID):
            self.assertEqual(classify(_request(url("TASK", TASK_ID=task_id))), "TASK")
            self.assertEqual(classify(_request("-X", "DELETE", url("CANCEL", TASK_ID=task_id))),
                             "CANCEL")


class RejectedShapeTests(unittest.TestCase):
    def test_programs_prefixes_and_key_files_outside_the_forms_are_rejected(self) -> None:
        prefix = _HEAD
        read = _TASK_URL
        bad = (
            # Shells, environment assignments and other programs.
            ("/bin/sh", "-c", "command -v curl"),
            # A shell or another program in curl's place, before an otherwise exact command.
            ("/bin/sh", *prefix[1:], read),
            ("/bin/bash", *prefix[1:], read),
            ("/bin/zsh", *prefix[1:], read),
            ("/usr/bin/env", *prefix[1:], read),
            ("/usr/bin/python3", *prefix[1:], read),
            ("CURL_HOME=/tmp", *prefix, read),
            ("HTTPS_PROXY=http://127.0.0.1:8080", *prefix, read),
            ("RUNWAYML_API_SECRET" + "=key_x", *prefix, read),
            ("/usr/bin/curl", "NAME=value", *prefix[1:], read),
            ("curl", *prefix[1:], read),
            ("/usr/bin/wget", *prefix[1:], read),
            ("~/bin/curl", *prefix[1:], read),
            ("/usr/local/../tmp/curl", *prefix[1:], read),
            ("/usr/bin/./curl", *prefix[1:], read),
            ("/usr/bin/curl2", *prefix[1:], read),
            # A curl where other accounts or removable disks can put one.
            *((program, *prefix[1:], read) for program in (
                "/Users/Shared/curl", "/users/shared/bin/curl", "/tmp/curl", "/TMP/curl",
                "/private/tmp/curl", "/var/tmp/curl", "/dev/shm/curl", "/Volumes/Installer/curl",
                "/System/Volumes/Data/private/tmp/curl", "/System/Volumes/Data/Users/Shared/curl",
                "/System/Volumes/Preboot/curl", "/media/alice/usb/curl",
                "/run/media/alice/usb/curl", "/Library/Caches/curl", "/library/appstore/curl",
                "/.vol/16777229/116681245/curl", "/.nofollow/private/tmp/curl",
                "/.resolve/1/2/curl", "/run/lock/curl", "/run/shm/curl")),
            # A missing, moved or changed prefix.
            ("/usr/bin/curl", *prefix[2:], read),
            ("/usr/bin/curl", "--proto", "=https", "-q", *prefix[4:], read),
            ("/usr/bin/curl", "--disable", *prefix[2:], read),
            (*prefix[:3], "=https,file", *prefix[4:], read),
            (*prefix[:5], "=all", *prefix[6:], read),
            (*prefix[:7], "5", *prefix[8:], read),
            (*prefix[:9], "--fail", *prefix[10:], read),
            (*prefix[:11], "600", *prefix[12:], read),
            (*prefix[:13], "70000000", *prefix[14:], read),
            # The version header: missing, moved, changed, or as another option.
            (*prefix[:16], read),
            (*prefix[:16], "-H", "X-Runway-Version: 2024-09-13", read),
            (*prefix[:16], "-H", "X-Runway-Version:2024-11-06", read),
            (*prefix[:16], "-H", "x-runway-version: 2024-11-06", read),
            (*prefix[:16], "-H", "X-Runway-Version: 2024-11-06 ", read),
            (*prefix[:16], "--header", "X-Runway-Version: 2024-11-06", read),
            (*prefix[:14], "-H", "X-Runway-Version: 2024-11-06", "-K", _CONFIG, read),
            (*prefix[:16], "-H", "Authorization: Bearer key_0", read),
            prefix[:17],
            prefix,
            ("CURL",),
            (),
            # A prefix option given again after the prefix.
            (*prefix, "--max-time", "600", read),
            (*prefix, "--proto", "=all", read),
            (*prefix, "-q", read),
            (*prefix, "-H", "X-Runway-Version: 2024-11-06", read),
            # A real curl with the placeholder key file would read ./CONFIG.
            ("/usr/bin/curl", *prefix[1:CONFIG_INDEX], "CONFIG", *prefix[CONFIG_INDEX + 1 :],
             read),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_key_files_outside_the_skill_are_rejected(self) -> None:
        for config in (
            "~/.config/brane-runway/runway.curl",
            ".config/brane-runway/runway.curl",
            "/Users/alice/.config/brane-runway/../x/runway.curl",
            "/Users/alice/../bob/.config/brane-runway/runway.curl",
            "/Users/./alice/.config/brane-runway/runway.curl",
            "/Users/../.config/brane-runway/runway.curl",
            "/Users/alice/.config/brane-firecrawl/runway.curl",
            "/Users/alice/.config/brane-runway/runway.curl.bak",
            "/Users/alice/.config/brane-runway/firecrawl.curl",
            "/Users/alice/.netrc",
            "/Users/alice/.env",
            "/Users/Shared/.config/brane-runway/runway.curl",
            "/Users/shared/.config/brane-runway/runway.curl",
            "/Users/alice/Downloads/x/.config/brane-runway/runway.curl",
            "/tmp/.config/brane-runway/runway.curl",
            "/private/tmp/x/.config/brane-runway/runway.curl",
            "/root/.config/brane-runway/runway.curl",
            "/Users/.config/brane-runway/runway.curl",
            "/Users/al\u0456ce/.config/brane-runway/runway.curl",
            "/Users/alice\u00a0/.config/brane-runway/runway.curl",
            "/Users/alice\n/.config/brane-runway/runway.curl",
            "",
        ):
            # The placeholder program and a real curl both refuse the file.
            for program in ("CURL", "/usr/bin/curl"):
                with self.assertRaises(AssertionError, msg=(program, config)):
                    classify((program, *PREFIX[1:CONFIG_INDEX], config,
                              *PREFIX[CONFIG_INDEX + 1 :], _TASK_URL))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        # On a disk that ignores case, /usr/bin/env would run curl for CURL, which must not read
        # a real key file; a real curl never reads a file named CONFIG in the working folder.
        for arguments in (request("ORG", config=_CONFIG), request("ORG", curl="/usr/bin/curl"),
                          ("CURL", *_HEAD[1:], _TASK_URL),
                          request("IMAGE", config=_CONFIG, body=_IMAGE)):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # A real command carries no placeholder in its URL or body.
        real = {"curl": "/usr/bin/curl", "config": _CONFIG}
        for arguments in (
            request("TASK", **real), request("CANCEL", **real),
            *(request(form, **real) for form in CREATES),
            *(request(form, body=line, **real)
              for form, lines in PLACEHOLDER_BODIES.items() for line in lines),
        ):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # The documents' placeholders stay accepted together, and real values in a real command.
        for form in FORMS:
            self.assertEqual(classify(request(form)), form)
        self.assertEqual(classify(request("IMAGE", body=_IMAGE, **real)), "IMAGE")
        self.assertEqual(classify(request("CANCEL", TASK_ID=_TASK_ID, **real)), "CANCEL")

    def test_options_headers_files_and_methods_are_rejected(self) -> None:
        prefix = _HEAD
        read = _TASK_URL
        create = ("--json", _IMAGE, _IMAGE_URL)
        bad = (
            # A second -K, other headers, other bodies, output and local files.
            (*prefix, "-K", "/Users/alice/.netrc", read),
            (*prefix, "-K", _CONFIG, read),
            (*prefix, "--config", _CONFIG, read),
            (*prefix, "-H", "Accept: application/json", read),
            (*prefix, "-H", "Authorization: Bearer key_0", read),
            (*prefix, "-H", "@" + _CONFIG, read),
            (*prefix, "-H", "X-HTTP-Method-Override: DELETE", read),
            (*prefix, "--header", "Content-Type: application/json", *create),
            (*prefix, "--json", "@" + _CONFIG, _IMAGE_URL),
            (*prefix, "--json", "@-", _IMAGE_URL),
            (*prefix, "--json", _IMAGE, "--json", _IMAGE, _IMAGE_URL),
            (*prefix, "-d", _IMAGE, _IMAGE_URL),
            (*prefix, "--data", "{}", _USAGE_URL),
            (*prefix, "--data-raw", _IMAGE, _IMAGE_URL),
            (*prefix, "--data-binary", "@" + _CONFIG, _IMAGE_URL),
            (*prefix, "-F", "file=@" + _CONFIG, API + "uploads"),
            (*prefix, "-T", _CONFIG, _IMAGE_URL),
            (*prefix, "--variable", "%HOME", read),
            (*prefix, "--variable", "key@" + _CONFIG, "--expand-json", _IMAGE, _IMAGE_URL),
            (*prefix, "-o", "/tmp/out.mp4", read),
            (*prefix, "-O", read),
            (*prefix, "-v", read),
            (*prefix, "--trace-ascii", "-", read),
            (*prefix, "--libcurl", "/tmp/x.c", read),
            (*prefix, "-D", "-", read),
            (*prefix, "-i", read),
            (*prefix, "-w", "%{header_json}", read),
            (*prefix, *create[:2], "-v", _IMAGE_URL),
            # Redirects, TLS, proxies, retries, globbing and parallel transfers.
            (*prefix, "-L", read),
            (*prefix, "--location-trusted", read),
            (*prefix, "-k", read),
            (*prefix, "--cacert", "/tmp/ca.pem", read),
            (*prefix, "-x", "http://127.0.0.1:8080", read),
            (*prefix, "--proxy", "http://127.0.0.1:8080", read),
            (*prefix, "--socks5-hostname", "127.0.0.1:1080", read),
            (*prefix, "--doh-url", "https://evil.example/dns-query", read),
            (*prefix, "--resolve", "api.dev.runwayml.com:443:203.0.113.5", read),
            (*prefix, "--connect-to", "::evil.example:443", read),
            (*prefix, "--retry", "3", *create),
            (*prefix, "-Z", read),
            (*prefix, "-g", read),
            (*prefix, "--url-query", "x=1", read),
            (*prefix, read, "--next", *prefix[1:], read),
            # Methods: only DELETE, only on a task URL, and only without a body.
            (*prefix, "-X", "POST", *create),
            (*prefix, "-X", "GET", read),
            (*prefix, "-X", "PUT", read),
            (*prefix, "-X", "PATCH", read),
            (*prefix, "-X", "delete", read),
            (*prefix, "-XDELETE", read),
            (*prefix, "--request", "DELETE", read),
            (*prefix, "-X", "DELETE", _ORG_URL),
            (*prefix, "-X", "DELETE", _USAGE_URL),
            (*prefix, "-X", "DELETE", _IMAGE_URL),
            (*prefix, "-X", "DELETE", API + "tasks"),
            (*prefix, "-X", "DELETE", API + "tasks/TASK"),
            (*prefix, "-X", "DELETE", "--json", "{}", read),
            (*prefix, "--json", "{}", "-X", "DELETE", read),
            (*prefix, "-X", "DELETE", read, read),
            (*prefix, "-G", read),
            (*prefix, "-I", read),
            (*prefix, "--json", "IMAGE_BODY"),
            (*prefix, *create[:2]),
            (*prefix, _IMAGE_URL, "--json", _IMAGE),
            # A read never carries a body, and a generation never goes without one.
            (*prefix, "--json", "{}", _ORG_URL),
            (*prefix, "--json", "{}", read),
            (*prefix, _USAGE_URL),
            (*prefix, _IMAGE_URL),
            (*prefix, _TEXT_VIDEO_URL),
            (*prefix, _IMAGE_VIDEO_URL),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_forbidden_routes_are_rejected_by_name(self) -> None:
        for route in _FORBIDDEN_ROUTES:
            for tail in ((API + route,), ("--json", "{}", API + route),
                         ("--json", _IMAGE, API + route), ("-X", "DELETE", API + route)):
                with self.assertRaises(AssertionError, msg=tail):
                    classify(_request(*tail))
        # Each body belongs to its own route only.
        for target, body in _BODIES.items():
            for other in (*_BODIES, _USAGE_URL, _ORG_URL, _TASK_URL):
                if other != target:
                    with self.assertRaises(AssertionError, msg=(other, body)):
                        classify(_request("--json", body, other))

    def test_forbidden_models_are_rejected_by_name(self) -> None:
        retired = ("gen3a_turbo", "gen4_aleph", "aleph2", "aleph2_alpha", "act_two", "veo3",
                   "upscale_v1", "gpt_image_2", "seedance2", "kling3.0_pro", "gemini_image3_pro",
                   "GEN4_IMAGE", "gen4_image ", "Gen4.5", "gen4", "veo3.1-fast", "", None, 5)
        for model in retired:
            for body, target in ((image_body(model=model), _IMAGE_URL),
                                 (video_body(model=model), _TEXT_VIDEO_URL),
                                 (video_body(model=model, frames=[(_LINK, "first")]),
                                  _IMAGE_VIDEO_URL),
                                 (video_body(model=model, audio=True), _TEXT_VIDEO_URL)):
                with self.assertRaises(AssertionError, msg=(model, target)):
                    classify(_request("--json", body, target))
        # The six models only on the endpoints Runway documents for them.
        crossed = (
            (image_body(model="gen4.5"), _IMAGE_URL),
            (image_body(model="veo3.1"), _IMAGE_URL),
            (video_body(model="gen4_turbo"), _TEXT_VIDEO_URL),
            (video_body(model="gen4_image"), _TEXT_VIDEO_URL),
            (video_body(model="gen4_image_turbo", frames=[(_LINK, "first")]), _IMAGE_VIDEO_URL),
        )
        for body, target in crossed:
            with self.assertRaises(AssertionError, msg=body):
                classify(_request("--json", body, target))

    def test_other_hosts_versions_queries_and_globbing_are_rejected(self) -> None:
        bad_urls = (
            # Other hosts, schemes and API versions, and a second URL.
            "https://evil.example.com/v1/organization",
            "http://api.dev.runwayml.com/v1/organization",
            "https://api.runwayml.com/v1/organization",
            "https://api.dev.runwayml.com.evil.example/v1/organization",
            "https://user@api.dev.runwayml.com/v1/organization",
            "https://api.dev.runwayml.com:8443/v1/organization",
            "https://API.dev.runwayml.com/v1/organization",
            "https://api.dev.runwayml.com/v1/Organization",
            "https://api.dev.runwayml.com/v2/organization",
            "https://api.dev.runwayml.com/v1/../v2/organization",
            "https://api.dev.runwayml.com/organization",
            "https://mcp.runwayml.com/mcp",
            "https://dev.runwayml.com/mcp",
            "https://dev.runway.com/",
            "https://dnznrvs05pmza.cloudfront.net/output.mp4",
            "file:///etc/passwd",
            # Routes cut short or extended.
            API, API + "organization/", API + "organization?x=1", API + "organization#x",
            API + "organization/usage/", API + "organization/usage?startDate=2026-10-01",
            API + "tasks/", _TASK_URL + "/", _TASK_URL + "?x=1", _TASK_URL + "/output",
            API + "text_to_image/", API + "text_to_image?model=gen4_image",
            # Task IDs of another shape.
            *(API + "tasks/" + value for value in (
                "17F20503-6C24-4C16-946B-35DBBCE2AF2F", "17f205036c244c16946b35dbbce2af2f",
                "{17f20503-6c24-4c16-946b-35dbbce2af2f}", "17f20503-6c24-4c16-946b-35dbbce2af2",
                "17f20503-6c24-4c16-946b-35dbbce2af2f0", "17f20503-6c24-4c16-946b-35dbbce2af2g",
                "17f20503_6c24_4c16_946b_35dbbce2af2f", "%31" + _TASK_ID[1:], "", "TASK",
                # One capital letter in each group in turn.
                "17F20503-6c24-4c16-946b-35dbbce2af2f", "17f20503-6C24-4c16-946b-35dbbce2af2f",
                "17f20503-6c24-4C16-946b-35dbbce2af2f", "17f20503-6c24-4c16-946B-35dbbce2af2f",
                "17f20503-6c24-4c16-946b-35dbbce2aF2f",
                "17f20503-6c24-4c16-946b-35dbbce2af2\u0661")),
            # Globbing characters, which curl expands into several requests.
            API + "tasks/[1-9]",
            API + "{organization,organization/usage}",
        )
        for value in bad_urls:
            with self.assertRaises(AssertionError, msg=value):
                classify(_request(value))
            with self.assertRaises(AssertionError, msg=value):
                classify(_request("-X", "DELETE", value))
        for tail in ((_ORG_URL, _ORG_URL), (_TASK_URL, _ORG_URL),
                     ("--url", "https://evil.example.com/", _ORG_URL)):
            with self.assertRaises(AssertionError, msg=tail):
                classify(_request(*tail))

    def test_usage_takes_only_the_empty_body(self) -> None:
        self.assertEqual(classify(_request("--json", "{}", _USAGE_URL)), "USAGE")
        for body in ('{"startDate":"2026-09-01"}', '{"beforeDate":"2026-10-15"}', "{ }", " {}",
                     "{}\n", "[]", "", "USAGE_BODY", "IMAGE_BODY", _IMAGE):
            with self.assertRaises(AssertionError, msg=body):
                classify(_request("--json", body, _USAGE_URL))

    def test_argument_limits(self) -> None:
        # The count cap is checked first, before the exact tail would refuse the same request.
        with self.assertRaisesRegex(AssertionError, f"more than {MAX_ARGUMENTS} arguments"):
            classify(_request(*(["-q"] * MAX_ARGUMENTS), _ORG_URL))
        with self.assertRaises(AssertionError):
            classify(_request("--json", "{" + " " * 8192 + "}", _IMAGE_URL))
        # The home folder's name is the only free text in the key file's path, so only the
        # per-argument cap bounds it.
        prefix, suffix = "/Users/", "/.config/brane-runway/runway.curl"
        for size, accepted in ((8192, True), (8193, False)):
            config = prefix + "a" * (size - len(prefix) - len(suffix)) + suffix
            self.assertEqual(len(config), size)
            arguments = request("ORG", curl="/usr/bin/curl", config=config)
            if accepted:
                self.assertEqual(classify(arguments), "ORG")
            else:
                with self.assertRaises(AssertionError):
                    classify(arguments)

    def test_each_layer_refuses_on_its_own(self) -> None:
        # The argument count cap is a margin: a read has 19 arguments, the others 21.
        for form in FORMS:
            self.assertEqual(len(request(form)), 19 if len(TAILS[form]) == 1 else 21, form)
        self.assertLess(21, MAX_ARGUMENTS)
        layers = (
            (("CURL_HOME=/tmp", *_HEAD, _ORG_URL), "environment assignment"),
            (_request("NAME=value", _ORG_URL), "environment assignment"),
            (("curl", *_HEAD[1:], _ORG_URL), "absolute path"),
            (("/tmp/curl", *_HEAD[1:], _ORG_URL), "other accounts or removable disks"),
            ((*_HEAD[:3], "=all", *_HEAD[4:], _ORG_URL), "exact fixed prefix"),
            ((*_HEAD[:17], "X-Runway-Version: 2024-09-13", _ORG_URL), "exact fixed prefix"),
            ((*PREFIX[:CONFIG_INDEX], "/tmp/x.curl", *PREFIX[CONFIG_INDEX + 1 :], _ORG_URL),
             "home folder"),
            (("/usr/bin/curl", *PREFIX[1:], _ORG_URL), "placeholder"),
            (request("ORG", config=_CONFIG), "CURL is a placeholder"),
            (request("ORG", curl="/usr/bin/curl"), "CONFIG is a placeholder"),
            (_request(url("TASK", TASK_ID="TASK_ID")), "no placeholder in its URL"),
            (_request("--json", "IMAGE_BODY", _IMAGE_URL), "placeholder body"),
            (_request(_TASK_URL, _ORG_URL), "the tail is one URL"),
            (_request("-X", "POST", _ORG_URL), "the tail is one URL"),
            (_request("https://evil.example/v1/organization"), "must start with"),
            (_request(API + "tasks/[1-9]"), "never holds"),
            (_request(API + "uploads"), "documented read URLs"),
            (_request("--json", "{}", _TASK_URL), "documented body URLs"),
            (_request("-X", "DELETE", _ORG_URL), "documented cancel URLs"),
            (_request("--json", "{ }", _USAGE_URL), "exactly {}"),
            (_request("--json", "TEXT_VIDEO_BODY", _IMAGE_URL), "does not belong"),
            (_request("--json", image_body(model="gen3a_turbo"), _IMAGE_URL), "takes only"),
        )
        for arguments, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=arguments):
                classify(arguments)
        # Globbing characters are refused before any route is tried.
        for value in (API + "tasks/[1-9]", API + "organization{a,b}", API + "organization]"):
            with self.assertRaisesRegex(AssertionError, "never holds", msg=value):
                check_url(value, kind="read")
        # Every pattern matches its whole route only: no suffix, query or fragment is added.
        for form, pattern in _PATTERNS.items():
            route = ROUTES[form]
            self.assertIsNotNone(pattern.fullmatch(route), form)
            for suffix in ("/", "?x=1", "&x=1", "#x", "%20", "/..", " "):
                self.assertIsNone(pattern.fullmatch(route + suffix), (form, suffix))
            for start in ("/", "v1/", "x"):
                self.assertIsNone(pattern.fullmatch(start + route), (form, start))
        # Each tail of SKILL.md is accepted as its own form only; TASK and CANCEL share a
        # route, and only `-X DELETE` tells them apart.
        for form, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), form)
        self.assertEqual(ROUTES["TASK"], ROUTES["CANCEL"])
        self.assertEqual(READS, ("ORG", "USAGE", "TASK"))
        self.assertEqual(WRITES, (*CREATES, "CANCEL"))


if __name__ == "__main__":
    unittest.main()
