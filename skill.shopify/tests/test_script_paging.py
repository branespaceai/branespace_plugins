"""The signed continuation and --pages=N: window, same source, cutoff, budget and deadline."""

from __future__ import annotations

import base64
import json
import unittest

from tests.fakes import (
    CLIENT_CREDENTIAL,
    CUTOFF,
    FAKE_SECRET,
    INSTALLATION,
    ORDER,
    OTHER_SHOP,
    PRODUCT,
    SHOP,
    WALL,
    FakeOpener,
    ScriptTestCase,
    connection,
    graphql,
    identity,
    make_home,
    order_data,
    order_node,
    product_data,
    product_node,
    sent,
    token_reply,
    variables,
    variant_node,
)

S = "--shop=" + SHOP


def products_page(start, more=True, cursor=None, count=20, **fields):
    nodes = [product_node(number, **fields) for number in range(start, start + count)]
    return graphql({"products": connection(nodes, more, cursor or f"c{start}")})


def payload(token):
    part = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


class PagingTests(ScriptTestCase):
    def first(self, argv, *pages, **keywords):
        return self.execute(argv, token_reply(), identity(), *pages, **keywords)

    def test_a_signed_next_carries_the_listing_to_page_two(self):
        code, envelope, _, _ = self.first(["products", S, "--search=Linen"], products_page(1))
        self.assertEqual((code, envelope["next_status"]), (0, "more"))
        token = envelope["next"]
        self.assertRegex(token, r"\Aproducts-2\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{22}\Z")
        self.assertLessEqual(len("--next=" + token), 7700)
        state = payload(token)
        self.assertEqual(
            {k: state[k] for k in ("v", "k", "s", "i", "o", "q", "c", "p", "a", "u", "t")},
            {"v": 1, "k": "products", "s": SHOP, "i": INSTALLATION, "o": None, "q": "Linen"}
            | {"c": None, "p": 2, "a": "c1", "u": None, "t": WALL},
        )
        code, envelope, opener, _ = self.first(
            ["products", S, "--next=" + token], products_page(21, more=False)
        )
        self.assertEqual(code, 0)
        self.assertEqual(variables(opener.requests[2]), {"after": "c1", "query": 'title:"Linen"'})
        data = envelope["data"]
        self.assertEqual((data["page"], data["pages_fetched"], data["search"]), (2, 1, "Linen"))
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "none"))

    def test_a_forged_or_foreign_next_is_refused_before_any_request(self):
        token = self.first(["products", S], products_page(1))[1]["next"]
        head, body, tag = token.split(".")
        forged_tag = head + "." + body + "." + ("A" if tag[0] != "A" else "B") + tag[1:]
        state = dict(payload(token), p=5)
        raw = json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
        forged_body = head + "." + base64.urlsafe_b64encode(raw).decode().rstrip("=") + "." + tag
        for value in (forged_tag, forged_body, token.replace("products-2", "products-3", 1)):
            result = self.execute(["products", S, "--next=" + value])
            self.assertError(result, "next_invalid", 2)
            self.assertEqual(result[2].requests, [])
        other = make_home(
            self.temp / "other",
            credential=dict(CLIENT_CREDENTIAL, shop=OTHER_SHOP),
            shop=OTHER_SHOP,
        )
        result = self.execute(["products", "--shop=" + OTHER_SHOP, "--next=" + token], home=other)
        self.assertError(result, "next_invalid", 2)
        rotated = make_home(
            self.temp / "rotated",
            credential=dict(CLIENT_CREDENTIAL, client_secret="x" + FAKE_SECRET),
        )
        self.assertError(
            self.execute(["products", S, "--next=" + token], home=rotated), "next_invalid", 2
        )
        self.assertError(self.execute(["product", S, "--next=" + token]), "bad_arguments", 2)

    def test_a_next_expires_after_15_minutes(self):
        token = self.first(["products", S], products_page(1))[1]["next"]
        for now, ok in (
            (WALL + 900, True),
            (WALL + 901, False),
            (WALL - 60, True),
            (WALL - 61, False),
        ):
            steps = (token_reply(), identity(), products_page(21, more=False)) if ok else ()
            result = self.execute(
                ["products", S, "--next=" + token], *steps, wall=lambda now=now: now
            )
            if ok:
                self.assertEqual(result[0], 0, now)
            else:
                self.assertError(result, "next_expired", 2)
                self.assertEqual(result[2].requests, [])

    def test_a_reinstalled_app_invalidates_the_next(self):
        token = self.first(["products", S], products_page(1))[1]["next"]
        reinstalled = identity(installation="gid://shopify/AppInstallation/5006")
        result = self.execute(["products", S, "--next=" + token], token_reply(), reinstalled)
        self.assertError(result, "next_invalid", 2)
        self.assertEqual(sent(result[2]), ["token", "Identity"])

    def test_the_window_ends_at_page_five_and_a_repeated_cursor_stops(self):
        token = None
        for page in range(1, 6):
            argv = ["products", S] + (["--next=" + token] if token else [])
            envelope = self.first(argv, products_page(page * 20, cursor=f"c{page}"))[1]
            self.assertEqual(envelope["data"]["page"], page)
            token = envelope["next"]
        self.assertEqual((token, envelope["next_status"]), (None, "window_end"))
        envelope = self.first(["products", S], products_page(1))[1]
        repeated = products_page(21, cursor="c1")
        envelope = self.first(["products", S, "--next=" + envelope["next"]], repeated)[1]
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "repeated"))

    def test_a_cursor_too_long_for_one_argument_ends_the_listing(self):
        envelope = self.first(["products", S], products_page(1, cursor="\u00e9" * 2000))[1]
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "too_long"))
        self.assertEqual(len(envelope["data"]["rows"]), 20)

    def test_product_pages_check_the_same_source_but_not_updated_at(self):
        argv = ["product", S, "--product=" + PRODUCT]
        first = product_data([variant_node(1)], more=True, cursor="v1")
        token = self.first(argv, graphql(first))[1]["next"]
        self.assertIsNotNone(payload(token)["u"])
        later = product_data([variant_node(2)], updatedAt="2026-09-21T09:00:00Z", vendor="Other")
        code, envelope, _, _ = self.first(["product", S, "--next=" + token], graphql(later))
        self.assertEqual(code, 0)
        self.assertNotIn("description", envelope["data"]["product"])
        self.assertEqual(envelope["data"]["variants"][0]["id"], "gid://shopify/ProductVariant/2")
        for changes in (
            {"title": "Renamed"},
            {"status": "DRAFT"},
            {
                "note": {
                    "id": "gid://shopify/Metafield/1",
                    "namespace": "branespace_demo",
                    "key": "review_note",
                    "type": "json",
                    "value": "{}",
                    "compareDigest": "d",
                }
            },
        ):
            note = changes.pop("note", None)
            changed = product_data([variant_node(2)], note=note, **changes)
            result = self.first(["product", S, "--next=" + token], graphql(changed))
            self.assertError(result, "source_changed", 2)

    def test_order_pages_keep_the_cutoff(self):
        argv = ["order", S, "--order=" + ORDER]
        envelope = self.first(argv, graphql(order_data(more=True, cursor="l1")))[1]
        token = envelope["next"]
        self.assertEqual(payload(token)["c"], CUTOFF)
        later = graphql(order_data(createdAt="2026-07-01T00:00:00Z"))
        self.assertError(self.first(["order", S, "--next=" + token], later), "outside_window", 1)
        changed = graphql(order_data(updatedAt="2026-09-21T10:00:00Z"))
        self.assertError(self.first(["order", S, "--next=" + token], changed), "source_changed", 2)

    def test_orders_pages_keep_the_cutoff_in_the_query(self):
        page = graphql({"orders": connection([order_node(1)], True, "o1")})
        token = self.first(["orders", S], page)[1]["next"]
        later = graphql({"orders": connection([order_node(2)])})
        code, envelope, opener, _ = self.first(
            ["orders", S, "--next=" + token], later, wall=lambda: WALL + 600
        )
        self.assertEqual((code, envelope["data"]["cutoff"]), (0, CUTOFF))
        self.assertEqual(variables(opener.requests[2])["query"], "created_at:>='" + CUTOFF + "'")

    def test_orders_refuse_an_order_older_than_the_cutoff_on_a_later_page(self):
        page = graphql({"orders": connection([order_node(1)], True, "o1")})
        token = self.first(["orders", S], page)[1]["next"]
        old = graphql({"orders": connection([order_node(77, created="2020-01-01T00:00:00Z")])})
        result = self.first(["orders", S, "--next=" + token], old)
        self.assertError(result, "outside_window", 1)
        self.assertNotIn("2020-01-01", result[3])


class ManyPagesTests(ScriptTestCase):
    def run_pages(self, argv, *pages, clock=None):
        return self.execute(argv, token_reply(), identity(), *pages, clock=clock)

    def test_five_pages_in_one_command(self):
        pages = [products_page(1 + 20 * i, cursor=f"c{i}") for i in range(5)]
        code, envelope, opener, _ = self.run_pages(["products", S, "--pages=5"], *pages)
        self.assertEqual((code, len(opener.requests)), (0, 7))
        data = envelope["data"]
        self.assertEqual((data["page"], data["pages_fetched"], len(data["rows"])), (1, 5, 100))
        self.assertEqual(
            [variables(r)["after"] for r in opener.requests[2:]], [None, "c0", "c1", "c2", "c3"]
        )
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "window_end"))

    def test_from_page_p_at_most_six_minus_p_pages(self):
        envelope = self.run_pages(
            ["products", S, "--pages=3"],
            *[products_page(1 + 20 * i, cursor=f"c{i}") for i in range(3)],
        )[1]
        self.assertEqual(
            (envelope["data"]["pages_fetched"], payload(envelope["next"])["p"]), (3, 4)
        )
        code, envelope, opener, _ = self.run_pages(
            ["products", S, "--next=" + envelope["next"], "--pages=5"],
            products_page(61, cursor="c3"),
            products_page(81, cursor="c4"),
        )
        self.assertEqual(
            (code, envelope["data"]["page"], envelope["data"]["pages_fetched"]), (0, 4, 2)
        )
        self.assertEqual((len(opener.requests), envelope["next_status"]), (4, "window_end"))

    def test_a_short_listing_stops_early_and_a_repeated_cursor_stops(self):
        envelope = self.run_pages(
            ["products", S, "--pages=4"],
            products_page(1, cursor="c1"),
            products_page(21, more=False),
        )[1]
        self.assertEqual((envelope["data"]["pages_fetched"], envelope["next_status"]), (2, "none"))
        envelope = self.run_pages(
            ["products", S, "--pages=4"],
            products_page(1, cursor="c1"),
            products_page(21, cursor="c1"),
        )[1]
        self.assertEqual(
            (envelope["data"]["pages_fetched"], envelope["next_status"]), (2, "repeated")
        )
        self.assertIsNone(envelope["next"])

    def test_a_page_over_the_budget_is_held_back_and_next_starts_at_it(self):
        wide = "\u00e9" * 200
        pages = [products_page(1 + 20 * i, cursor=f"c{i}", title=wide) for i in range(4)]
        code, envelope, opener, _ = self.run_pages(["products", S, "--pages=4"], *pages)
        self.assertEqual(code, 0)
        data = envelope["data"]
        self.assertEqual(
            (data["pages_fetched"], len(data["rows"]), envelope["next_status"]), (2, 40, "budget")
        )
        self.assertFalse(envelope["truncated"])
        self.assertEqual(len(opener.requests), 5, "the held-back page was fetched once")
        state = payload(envelope["next"])
        self.assertEqual((state["p"], state["a"]), (3, "c1"))
        code, envelope, opener, _ = self.run_pages(
            ["products", S, "--next=" + envelope["next"]],
            products_page(41, cursor="c2", title=wide),
        )
        self.assertEqual(
            (code, variables(opener.requests[2])["after"], envelope["data"]["rows"][0]["id"]),
            (0, "c1", "gid://shopify/Product/41"),
        )

    def test_a_page_that_cannot_start_in_time_ends_the_command(self):
        pages = [products_page(1 + 20 * i, cursor=f"c{i}") for i in range(5)]
        opener = FakeOpener(token_reply(), identity(), *pages)
        # 15 seconds are left once two pages have been read: the third cannot start.
        clock = lambda: 1000.0 if len(opener.requests) < 4 else 1065.0  # noqa: E731
        code, envelope, _, _ = self.execute(
            ["products", S, "--pages=5"], opener=opener, clock=clock
        )
        self.assertEqual((code, envelope["next_status"]), (0, "deadline"))
        self.assertEqual((envelope["data"]["pages_fetched"], len(opener.requests)), (2, 4))
        self.assertEqual(
            (payload(envelope["next"])["p"], payload(envelope["next"])["a"]), (3, "c1")
        )
        late = lambda: 1000.0 if len(opener.requests) < 2 else 1065.0  # noqa: E731
        opener = FakeOpener(token_reply(), identity())
        result = self.execute(["products", S, "--pages=5"], opener=opener, clock=late)
        self.assertError(result, "deadline_exceeded", 8)

    def test_orders_refuse_an_old_order_on_the_second_page_of_one_command(self):
        first = graphql({"orders": connection([order_node(1)], True, "o1")})
        old = graphql({"orders": connection([order_node(2, created="2026-07-23T14:13:19Z")])})
        result = self.run_pages(["orders", S, "--pages=3"], first, old)
        self.assertError(result, "outside_window", 1)
        self.assertNotIn("gid://shopify/Order/1", result[3], "no row of the first page is kept")
        self.assertEqual(len(result[2].requests), 4)

    def test_an_error_on_a_later_page_discards_every_page(self):
        broken = graphql({"products": connection([product_node(1, id="gid://shopify/Product/0")])})
        result = self.run_pages(
            ["products", S, "--pages=3"], products_page(1, title="First page title"), broken
        )
        self.assertError(result, "bad_response", 1)
        self.assertNotIn("First page title", result[3])
        changed = graphql(product_data([variant_node(2)], title="Renamed", more=True, cursor="v2"))
        first = graphql(product_data([variant_node(1)], more=True, cursor="v1"))
        result = self.run_pages(["product", S, "--product=" + PRODUCT, "--pages=2"], first, changed)
        self.assertError(result, "source_changed", 2)


if __name__ == "__main__":
    unittest.main()
