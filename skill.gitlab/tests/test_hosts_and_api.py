"""Every command pins its host: project URLs and glab api forms that would let glab pick
another host, another shape or a value from the working folder's Git remote are refused."""

from __future__ import annotations

import unittest

from tests.support import METHOD_GET, OUTPUT_JSON, PROJECT_JQ, classify

_URL = "https://gitlab.com/example-group/example-project"


class HostTests(unittest.TestCase):
    def test_project_urls_that_do_not_pin_the_host_are_refused(self) -> None:
        # The project must be the https URL, on HOST, with a path of two or more parts: glab
        # reads HOST/PROJECT without the scheme as a group named HOST on gitlab.com.
        view = ("repo", "view", _URL, OUTPUT_JSON)
        bad = (
        ("GLAB", "repo", "view", "gitlab.com/o/r", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "o/r", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "http://gitlab.com/o/r", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://www.gitlab.com/o/r", OUTPUT_JSON,
         "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://GitLab.com/o/r", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com:443/o/r", OUTPUT_JSON,
         "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://user@gitlab.com/o/r", OUTPUT_JSON,
         "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/o/r/", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/o/r.git", OUTPUT_JSON,
         "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/o", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/o/r?x=1", OUTPUT_JSON,
         "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/o/r#x", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/-/r", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/.o/r", OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/o/../r", OUTPUT_JSON,
         "--jq=" + PROJECT_JQ),
        ("GLAB", "repo", "view", "https://gitlab.com/o/r", OUTPUT_JSON, "--jq=.runners_token"),
        ("GLAB", "repo", "view", "https://gitlab.com/o/r", OUTPUT_JSON),
        ("GLAB", "repo", "view", "https://gitlab.com/o/r", "--web"),
        ("GLAB", *view, "--jq=" + PROJECT_JQ, "--branch=main"),
        ("GLAB", "repo", "list", "--group=o", "--per-page=30", OUTPUT_JSON),
        ("GLAB", "project", "view", _URL, OUTPUT_JSON, "--jq=" + PROJECT_JQ),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_project_urls_on_gitlab_com_and_one_own_host_are_accepted(self) -> None:
        for url in (
            _URL,
            "https://gitlab.example.com/platform/tools/deploy-bot",
            "https://gitlab.com/Example-Group/example.project_2",
            "https://gitlab.com/" + "/".join(["g"] * 20) + "/project",
        ):
            arguments = ("GLAB", "repo", "view", url, OUTPUT_JSON, "--jq=" + PROJECT_JQ)
            self.assertEqual(classify(arguments), "view project", url)
        too_deep = "https://gitlab.com/" + "/".join(["g"] * 21) + "/project"
        with self.assertRaises(AssertionError):
            classify(("GLAB", "repo", "view", too_deep, OUTPUT_JSON, "--jq=" + PROJECT_JQ))


class ApiTests(unittest.TestCase):
    def test_other_api_shapes_are_refused(self) -> None:
        # glab api: only the four GET forms, with --hostname, and nothing glab would fill in.
        tree = "projects/a%2Fb/repository/tree?ref=main&per_page=100&page=1"
        raw = "projects/a%2Fb/repository/files/README.md/raw?ref=main"
        bad = (
        ("GLAB", "api", tree, METHOD_GET),
        ("GLAB", "api", tree, "--hostname=gitlab.com"),
        ("GLAB", "api", tree, "--method=POST", "--hostname=gitlab.com"),
        ("GLAB", "api", tree, "-X", "GET", "--hostname=gitlab.com"),
        ("GLAB", "api", tree, METHOD_GET, "--hostname=gitlab.com", "--paginate"),
        ("GLAB", "api", tree, METHOD_GET, "--hostname=gitlab.com", "--include"),
        ("GLAB", "api", tree, METHOD_GET, "--hostname=www.gitlab.com"),
        ("GLAB", "api", tree, METHOD_GET, "--hostname=gitlab.com:8443"),
        ("GLAB", "api", tree, METHOD_GET, "--hostname=https://gitlab.com"),
        ("GLAB", "api", tree, "-f", "x=1", "--hostname=gitlab.com"),
        ("GLAB", "api", "graphql", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/:fullpath/repository/tree?ref=main&per_page=100&page=1",
         METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/:id/repository/files/a/raw?ref=main", METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", "https://example.com/api/v4/projects/a%2Fb/repository/tree?ref=main"
         "&per_page=100&page=1", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/issues", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/commits/main", METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/merge_requests/5/diffs", METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/jobs/1/trace", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/variables", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a/b/repository/tree?ref=main&per_page=100&page=1",
         METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2fb/repository/tree?ref=main&per_page=100&page=1",
         METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a/repository/tree?ref=main&per_page=100&page=1",
         METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/tree?ref=main&per_page=100&page=1"
         "&recursive=true", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/tree?ref=main&per_page=50&page=1",
         METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/tree?ref=main&per_page=100&page=0",
         METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/tree?path=docs/guides&ref=main"
         "&per_page=100&page=1", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/tree?path=..%2Fx&ref=main&per_page=100"
         "&page=1", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/tree?path=%2E%2E&ref=main&per_page=100"
         "&page=1", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/files/a%2F%2Fb/raw?ref=main", METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/files/a b.md/raw?ref=main", METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/files/a%0Ab/raw?ref=main", METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/files/README.md/raw?ref=main&lfs=true",
         METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/files/README.md/raw", METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", "projects/a%2Fb/repository/files/README.md?ref=main", METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", raw.replace("ref=main", "ref=-main"), METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", raw.replace("ref=main", "ref=a..b"), METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", raw.replace("ref=main", "ref=main&ref=other"), METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", raw.replace("ref=main", "ref=feature/x"), METHOD_GET,
         "--hostname=gitlab.com"),
        ("GLAB", "api", raw + "#x", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "groups/o/projects?simple=true&with_shared=true"
         "&order_by=last_activity_at&per_page=30", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "groups/o/projects?simple=false&with_shared=false"
         "&order_by=last_activity_at&per_page=30", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "users/-me/projects?simple=true&order_by=last_activity_at"
         "&per_page=30", METHOD_GET, "--hostname=gitlab.com"),
        ("GLAB", "api", "users/a%2Fb/projects?simple=true&order_by=last_activity_at"
         "&per_page=30", METHOD_GET, "--hostname=gitlab.com"),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)


if __name__ == "__main__":
    unittest.main()
