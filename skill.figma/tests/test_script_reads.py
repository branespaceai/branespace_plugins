"""whoami, meta, tree, node, versions and comments: requests, projections and caps."""

from __future__ import annotations

import hashlib
import unittest
from urllib.parse import parse_qs, urlsplit

from tests.fakes import (
    BRANCH_KEY,
    KEY,
    OLDER_VERSION,
    VERSION,
    ScriptTestCase,
    comment,
    file_body,
    frame,
    me_body,
    meta_body,
    nodes_body,
    respond,
)

FILES = "https://api.figma.com/v1/files/"


def query(request):
    parts = urlsplit(request["url"])
    return parts.path, {name: values[0] for name, values in parse_qs(parts.query).items()}


class WhoamiAndMetaTests(ScriptTestCase):
    def test_whoami_prints_only_id_and_handle(self):
        code, envelope, opener, text = self.execute(["whoami"], respond(me_body()))
        self.assertEqual(code, 0)
        self.assertEqual(envelope["data"], {"user": {"id": "1001", "handle": "Pat Example"}})
        self.assertNotIn("example.invalid", text)
        self.assertNotIn("img_url", text)
        self.assertEqual(envelope["calls"], [{"endpoint": "me", "tier": 3}])
        self.assertTrue(envelope["untrusted"])
        self.assertEqual(opener.requests[0]["url"], "https://api.figma.com/v1/me")

    def test_meta_from_a_branch_link_reads_the_branch_key(self):
        link = f"https://www.figma.com/design/{KEY}/branch/{BRANCH_KEY}/T?node-id=2-1"
        code, envelope, opener, text = self.execute(
            ["meta", "--file=" + link], respond(meta_body())
        )
        self.assertEqual(code, 0)
        self.assertIs(envelope["untrusted"], True)
        self.assertEqual(opener.requests[0]["url"], FILES + BRANCH_KEY + "/meta")
        data = envelope["data"]
        self.assertEqual(
            (data["key"], data["branch_of"], data["link_node"]), (BRANCH_KEY, KEY, "2:1")
        )
        self.assertEqual(data["version"], VERSION)
        self.assertEqual(
            sorted(data),
            sorted(
                ["key", "branch_of", "link_node", "name", "version", "role", "link_access"]
                + ["editor_type", "folder_name", "last_touched_at"]
            ),
        )
        for absent in ("thumbnail", "creator", "figma.com/design"):
            self.assertNotIn(absent, text)

    def test_meta_needs_a_valid_version(self):
        body = meta_body()
        body["file"]["version"] = "1/2"
        self.assertError(self.execute(["meta", "--file=" + KEY], respond(body)), "bad_response", 1)
        self.assertError(self.execute(["meta", "--file=" + KEY], respond({})), "bad_response", 1)


class TreeTests(ScriptTestCase):
    def tree(self, *steps):
        return self.execute(["tree", "--file=" + KEY, "--version=" + VERSION], *steps)

    def test_request_rows_and_coverage(self):
        frames = [frame("2:1", "Overview"), frame("3:1", "Overview", visible=False)]
        components = {f"8:{i}": {"name": f"C{i}", "key": f"k{i}"} for i in range(60)}
        branches = [{"key": f"B{i}", "name": f"Branch {i}"} for i in range(40)]
        body = file_body(frames, components=components, branches=branches)
        code, envelope, opener, _ = self.tree(respond(body))
        self.assertEqual(code, 0)
        self.assertIs(envelope["untrusted"], True)
        path, params = query(opener.requests[0])
        self.assertEqual(path, "/v1/files/" + KEY)
        self.assertEqual(params, {"depth": "2", "version": VERSION, "branch_data": "true"})
        data = envelope["data"]
        rows = {row["id"]: row for row in data["rows"]}
        self.assertEqual(sorted(rows), ["0:0", "1:1", "2:1", "3:1"])
        self.assertEqual(rows["2:1"]["name"], rows["3:1"]["name"])
        self.assertEqual(
            rows["3:1"],
            {
                "id": "3:1",
                "name": "Overview",
                "type": "FRAME",
                "parent": "1:1",
                "depth": 2,
                "visible": False,
                "children": 0,
            },
        )
        self.assertEqual(len(data["components"]), 50)
        self.assertEqual(len(data["branches"]), 30)
        self.assertEqual(data["branches"][0], {"key": "B0", "name": "Branch 0"})
        self.assertIn("depth-2 file structure only", envelope["coverage"])
        self.assertIn("not a complete file", envelope["coverage"])
        self.assertEqual(envelope["calls"], [{"endpoint": "file", "tier": 1}])

    def test_a_different_version_is_refused(self):
        body = file_body([frame("2:1")], version=OLDER_VERSION)
        result = self.tree(respond(body))
        self.assertError(result, "version_mismatch", 2)
        self.assertNotIn("data", result[1])

    def test_node_budget_is_500_per_command(self):
        frames = [frame(f"2:{i}", f"Frame {i}") for i in range(600)]
        code, envelope, _, _ = self.tree(respond(file_body(frames)))
        self.assertEqual(code, 0)
        shown = len(envelope["data"]["rows"]) + envelope["data"].get("omitted", {}).get("rows", 0)
        self.assertEqual(shown, 500)
        self.assertTrue(envelope["data"]["capped"])
        self.assertIn("node cap reached", envelope["coverage"])

    def test_stdout_stays_within_64_kib(self):
        frames = [frame(f"2:{i}", "\u202e" + "n" * 499) for i in range(300)]
        styles = {f"S:{i}": {"name": "s", "description": "d" * 1200} for i in range(50)}
        code, envelope, _, text = self.tree(respond(file_body(frames, styles=styles)))
        self.assertEqual(code, 0)
        self.assertLess(len(text.encode("ascii")), 65536)
        self.assertTrue(envelope["truncated"])
        omitted = envelope["data"]["omitted"]
        self.assertEqual(omitted["styles"], 50)
        self.assertGreater(omitted["rows"], 0)
        self.assertEqual(len(envelope["data"]["rows"]) + omitted["rows"], 302)

    def test_bad_branch_keys_are_refused(self):
        body = file_body([frame("2:1")], branches=[{"key": "a/b", "name": "x"}])
        self.assertError(self.tree(respond(body)), "bad_response", 1)

    def test_untrusted_text_is_escaped(self):
        body = file_body([frame("2:1", "Pay \u202enoitces\u200b <script>")])
        code, envelope, _, text = self.tree(respond(body))
        self.assertEqual(code, 0)
        self.assertIn("\\u202e", text)
        self.assertIn("\\u200b", text)
        self.assertNotIn("\u202e", text)


class NodeTests(ScriptTestCase):
    def node(self, *steps, node="2:1"):
        argv = ["node", "--file=" + KEY, "--version=" + VERSION, "--node=" + node]
        return self.execute(argv, *steps)

    def test_request_and_full_projection(self):
        text_layer = {"id": "2:2", "name": "Title", "type": "TEXT", "characters": "x" * 6001}
        fills = [{"type": "SOLID", "color": {"r": 1, "g": 0.5, "b": 0, "a": 1}}] * 12
        styles = {f"fill{i}": f"S:{i}" for i in range(25)}
        document = frame(
            "2:1",
            "Overview",
            [text_layer, frame("2:3", "Overview")],
            absoluteBoundingBox={"x": 0, "y": 0, "width": 1200, "height": 800},
            layoutMode="VERTICAL",
            itemSpacing=24,
            fills=fills,
            styles=styles,
            componentId="8:2",
            style={"fontFamily": "Inter", "fontSize": 32, "fills": [1]},
        )
        code, envelope, opener, _ = self.node(respond(nodes_body("2:1", document)))
        self.assertEqual(code, 0)
        self.assertIs(envelope["untrusted"], True)
        path, params = query(opener.requests[0])
        self.assertEqual(path, f"/v1/files/{KEY}/nodes")
        self.assertEqual(params, {"ids": "2:1", "version": VERSION, "depth": "2"})
        node = envelope["data"]["node"]
        self.assertEqual(node["bounds"], {"x": 0, "y": 0, "width": 1200, "height": 800})
        self.assertEqual(node["layout"], {"layoutMode": "VERTICAL", "itemSpacing": 24})
        self.assertEqual(node["typography"], {"fontFamily": "Inter", "fontSize": 32})
        self.assertEqual(len(node["fills"]), 8)
        self.assertEqual(len(node["style_ids"]), 20)
        self.assertEqual((node["component_id"], node["children"]), ("8:2", 2))
        rows = envelope["data"]["rows"]
        self.assertEqual([row["id"] for row in rows], ["2:2", "2:3"])
        self.assertIn("not all descendants", envelope["coverage"])

    def test_long_text_is_capped_and_flagged(self):
        document = {"id": "2:2", "name": "Body", "type": "TEXT", "characters": "y" * 6001}
        code, envelope, _, _ = self.node(respond(nodes_body("2:2", document)), node="2-2")
        self.assertEqual(code, 0)
        self.assertEqual(len(envelope["data"]["node"]["text"]), 6000)
        self.assertTrue(envelope["data"]["node"]["text_truncated"])

    def test_long_escaped_text_is_shortened_to_fit_after_the_rows(self):
        # Each astral character prints as a 12-byte escape, so 6,000 of them pass 64 KiB.
        children = [frame("2:3", "Child"), frame("2:4", "Child")]
        text = "\U0001f600" * 6000
        document = frame("2:2", "Body", children, type="TEXT", characters=text)
        code, envelope, _, printed = self.node(respond(nodes_body("2:2", document)), node="2:2")
        self.assertEqual(code, 0, printed[:300])
        self.assertLess(len(printed.encode("ascii")), 65536)
        data, node = envelope["data"], envelope["data"]["node"]
        self.assertTrue(envelope["truncated"] and node["text_truncated"])
        self.assertEqual((data["rows"], data["omitted"]["rows"]), ([], 2))
        self.assertGreater(len(node["text"]), 4000)
        self.assertEqual(len(node["text"]) + data["omitted"]["text"], 6000)
        self.assertEqual(node["text"], text[: len(node["text"])])
        self.assertEqual(envelope["calls"], [{"endpoint": "nodes", "tier": 1}])

    def test_text_that_fits_is_kept_whole(self):
        document = frame("2:2", "Body", type="TEXT", characters="\u3042" * 6000)
        code, envelope, _, _ = self.node(respond(nodes_body("2:2", document)), node="2:2")
        self.assertEqual(code, 0)
        self.assertFalse(envelope["truncated"] or envelope["data"]["node"]["text_truncated"])
        self.assertEqual(len(envelope["data"]["node"]["text"]), 6000)
        self.assertNotIn("omitted", envelope["data"])

    def test_version_and_document_checks(self):
        older = nodes_body("2:1", frame("2:1"), version=OLDER_VERSION)
        self.assertError(self.node(respond(older)), "version_mismatch", 2)
        other = nodes_body("2:1", frame("9:9"))
        self.assertError(self.node(respond(other)), "node_unavailable", 5)
        missing = {"version": VERSION, "nodes": {"2:1": None}}
        self.assertError(self.node(respond(missing)), "node_unavailable", 5)
        self.assertError(self.node(respond({"version": VERSION})), "node_unavailable", 5)


class VersionsTests(ScriptTestCase):
    def versions(self, body, *extra):
        return self.execute(["versions", "--file=" + KEY, *extra], respond(body))

    def body(self, count=2, next_page=None):
        rows = [
            {
                "id": str(100 + i),
                "created_at": f"2026-09-2{i % 9}T08:00:00Z",
                "label": f"Label {i}",
                "description": f"Description {i}",
                "user": {"id": "1001", "handle": "Pat", "email": "pat@example.invalid"},
                "thumbnail_url": "https://s3-alpha.figma.com/v/placeholder",
            }
            for i in range(count)
        ]
        return {"versions": rows, "pagination": {"next_page": next_page} if next_page else {}}

    def test_request_and_rows(self):
        code, envelope, opener, text = self.versions(self.body())
        self.assertEqual(code, 0)
        self.assertIs(envelope["untrusted"], True)
        path, params = query(opener.requests[0])
        self.assertEqual((path, params), (f"/v1/files/{KEY}/versions", {"page_size": "20"}))
        self.assertEqual(
            envelope["data"]["versions"][0],
            {
                "id": "100",
                "created_at": "2026-09-20T08:00:00Z",
                "label": "Label 0",
                "description": "Description 0",
                "author": "Pat",
            },
        )
        self.assertEqual(
            (envelope["data"]["next"], envelope["data"]["next_status"]), (None, "none")
        )
        self.assertNotIn("example.invalid", text)
        self.assertEqual(envelope["calls"], [{"endpoint": "versions", "tier": 2}])
        _, _, opener, _ = self.versions(self.body(), "--page-size=50", "--before=99")
        self.assertEqual(query(opener.requests[0])[1], {"page_size": "50", "before": "99"})

    def test_after_pages_the_other_way(self):
        """SKILL.md tells the Agent to use --after when next names after; it must stay after."""
        code, _, opener, _ = self.versions(self.body(), "--after=7")
        self.assertEqual(code, 0)
        parts = urlsplit(opener.requests[0]["url"])
        self.assertEqual(parse_qs(parts.query), {"page_size": ["20"], "after": ["7"]})

    def test_continuation_is_validated(self):
        base = FILES + KEY + "/versions"
        for url, expected in (
            (base + "?page_size=30&before=99", ({"before": "99"}, "ok")),
            (base + "?after=7", ({"after": "7"}, "ok")),
            (f"https://evil.example/v1/files/{KEY}/versions?before=99", (None, "refused")),
            (f"http://api.figma.com/v1/files/{KEY}/versions?before=99", (None, "refused")),
            (FILES + "OtherKey/versions?before=99", (None, "refused")),
            (base + "?before=99&after=7", (None, "refused")),
            (base + "?page_size=30", (None, "refused")),
            (base + "?before=99#x", (None, "refused")),
            (base + "?before=99&page_size=100", (None, "refused")),
            (base + "?before=99&before=98", (None, "refused")),
            (base + "?before=99&token=x", (None, "refused")),
            (base + "?before=a/b", (None, "refused")),
        ):
            envelope = self.versions(self.body(next_page=url))[1]
            self.assertEqual((envelope["data"]["next"], envelope["data"]["next_status"]), expected)

    def test_more_than_fifty_rows_is_refused(self):
        self.assertError(self.versions(self.body(count=51)), "bad_response", 1)


class CommentsTests(ScriptTestCase):
    def comments(self, rows):
        return self.execute(["comments", "--file=" + KEY], respond({"comments": rows}))

    def test_rows_message_cap_and_hash(self):
        long_message = "m" * 2500
        extra = {"client_meta": {"node_id": "2:1", "node_offset": {"x": 5, "y": 6}, "z": "drop"}}
        rows = [
            comment("c1", "Please check the spacing.", **extra),
            comment("c2", long_message, "c1"),
        ]
        rows[0]["reactions"] = [{"emoji": ":eyes:", "user": {"id": "2"}}]
        code, envelope, opener, text = self.comments(rows)
        self.assertEqual(code, 0)
        self.assertIs(envelope["untrusted"], True)
        self.assertEqual(opener.requests[0]["url"], FILES + KEY + "/comments")
        first, second = envelope["data"]["comments"]
        self.assertEqual(
            sorted(first),
            sorted(
                ["id", "parent_id", "author", "user_id", "created_at", "resolved_at", "node_id"]
                + ["client_meta", "message", "message_truncated", "message_sha256"]
            ),
        )
        self.assertEqual(first["client_meta"], {"node_id": "2:1", "node_offset": {"x": 5, "y": 6}})
        self.assertEqual((second["parent_id"], len(second["message"])), ("c1", 2000))
        self.assertTrue(second["message_truncated"])
        digest = hashlib.sha256(long_message.encode("utf-8")).hexdigest()
        self.assertEqual(second["message_sha256"], digest)
        self.assertNotIn("eyes", text)
        self.assertIn("current discussion, not version-specific", envelope["coverage"])
        self.assertIn("complete returned collection", envelope["coverage"])

    def test_at_most_200_rows(self):
        code, envelope, _, _ = self.comments([comment(f"c{i}", "hi") for i in range(250)])
        self.assertEqual(code, 0)
        data = envelope["data"]
        self.assertEqual(len(data["comments"]) + data.get("omitted", {}).get("comments", 0), 200)
        self.assertTrue(data["capped"])
        self.assertIn("cap reached, more may exist", envelope["coverage"])

    def test_a_comment_from_another_file_is_refused(self):
        rows = [comment("c1", "hi", file_key="SomeOtherKey")]
        self.assertError(self.comments(rows), "bad_response", 1)

    def test_bidi_controls_are_printed_as_escapes(self):
        code, _, _, text = self.comments([comment("c1", "ok \u202e evil", handle="M\u200ba")])
        self.assertEqual(code, 0)
        self.assertIn("ok \\u202e evil", text)
        self.assertIn("M\\u200ba", text)


if __name__ == "__main__":
    unittest.main()
