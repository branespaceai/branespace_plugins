"""whoami and the seven read commands: requests, projections, caps, windows and the budget."""

from __future__ import annotations

import hashlib
import json
import unittest

from tests.fakes import (
    COLLECTION,
    CUTOFF,
    INSTALLATION,
    ORDER,
    PRODUCT,
    SHOP,
    SHOP_ID,
    VARIANT,
    ScriptTestCase,
    collection_data,
    collection_node,
    connection,
    graphql,
    identity,
    inventory_data,
    level_node,
    line_node,
    note_value,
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
# Shopify's documented refusal of protected customer data: message, locations and path only.
PCD_ERROR = {
    "message": "This app is not approved to access the Order object. Secret message.",
    "locations": [{"line": 1, "column": 1}],
    "path": ["orders"],
}
WHOAMI_KEYS = ["api_version", "commands", "credential_kind", "installation", "scopes", "shop"]
WHOAMI_KEYS += ["token_lifetime_seconds"]
ROW_KEYS = {
    "products": ["handle", "id", "status", "title", "updated_at", "vendor"],
    "orders": ["created_at", "financial_status", "fulfillment_status", "id", "name", "total"]
    + ["updated_at"],
}


class Reads(ScriptTestCase):
    def read(self, argv, data, scopes=None, **keywords):
        steps = [token_reply(), identity() if scopes is None else identity(scopes=scopes)]
        return self.execute(argv, *steps, graphql(data), **keywords)


class WhoamiTests(Reads):
    def test_shop_access_and_commands(self):
        code, envelope, opener, text = self.execute(["whoami", S], token_reply(), identity())
        self.assertEqual((code, sent(opener)), (0, ["token", "Identity"]))
        data = envelope["data"]
        self.assertEqual(sorted(data), WHOAMI_KEYS)
        self.assertEqual(
            data["shop"],
            {"id": SHOP_ID, "name": "Acme Store", "domain": SHOP, "currency": "EUR"},
        )
        self.assertEqual(data["installation"], INSTALLATION)
        self.assertEqual(data["scopes"], sorted(self.shopify.ALLOWED_SCOPES))
        self.assertEqual(set(data["commands"].values()), {True})
        self.assertEqual(data["api_version"], "2026-10")
        self.assertTrue(envelope["untrusted"])
        self.assertEqual((envelope["next"], envelope["coverage"]), (None, None))

    def test_commands_follow_the_granted_scopes(self):
        steps = (token_reply(), identity(scopes=("read_products",)))
        commands = self.execute(["whoami", S], *steps)[1]["data"]["commands"]
        self.assertEqual(
            {word for word, ok in commands.items() if not ok}, {"inventory", "orders", "order"}
        )
        steps = (token_reply(), identity(scopes=("read_orders",)))
        commands = self.execute(["whoami", S], *steps)[1]["data"]["commands"]
        self.assertEqual({word for word, ok in commands.items() if ok}, {"orders"})
        commands = self.execute(["whoami", S], token_reply(), identity(scopes=()))[1]["data"][
            "commands"
        ]
        self.assertEqual(set(commands.values()), {False})

    def test_a_scope_outside_the_allow_list_stops_every_command(self):
        for extra in ("write_products", "read_all_orders", "read_customers", "write_script_tags"):
            scopes = ("read_products", extra)
            for argv in (["whoami", S], ["products", S], ["orders", S]):
                result = self.execute(argv, token_reply(), identity(scopes=scopes))
                self.assertError(result, "scope_excess", 4)
                self.assertEqual(result[1]["error"]["scopes"], [extra])
                self.assertEqual(sent(result[2]), ["token", "Identity"])
        many = ["write_x" + chr(97 + i % 26) * (1 + i // 26) for i in range(60)]
        result = self.execute(["whoami", S], token_reply(), identity(scopes=many))
        self.assertEqual(len(result[1]["error"]["scopes"]), 50)

    def test_a_missing_scope_sends_only_identity(self):
        for argv, scopes, missing in (
            (["products", S], ("read_inventory",), "read_products"),
            (["inventory", S, "--variant=" + VARIANT], ("read_products",), "read_inventory"),
            (["orders", S], ("read_products", "read_inventory"), "read_orders"),
            (["order", S, "--order=" + ORDER], ("read_orders",), "read_products"),
        ):
            result = self.execute(argv, token_reply(), identity(scopes=scopes))
            self.assertError(result, "scope_missing", 4)
            self.assertEqual(
                (result[1]["error"]["scope"], sent(result[2])), (missing, ["token", "Identity"])
            )

    def test_a_write_scope_implies_its_read_never_the_reverse(self):
        has = self.shopify.has_scope
        self.assertTrue(has(["write_products"], "read_products"))
        self.assertFalse(has(["read_products"], "write_products"))
        self.assertFalse(has(["write_inventory"], "read_products"))

    def test_identity_must_be_the_requested_shop_and_well_formed(self):
        for keywords in (
            {"shop": "other-store.myshopify.com"},
            {"shop": "ACME-STORE.myshopify.com"},
            {"installation": "gid://shopify/AppInstallation/0"},
            {"installation": "gid://shopify/Shop/5005"},
            {"currency": "eur"},
            {"scopes": ("read products",)},
        ):
            result = self.execute(["whoami", S], token_reply(), identity(**keywords))
            self.assertError(result, "bad_response", 1)
        too_many = graphql({"shop": None, "currentAppInstallation": {}})
        self.assertError(self.execute(["whoami", S], token_reply(), too_many), "bad_response", 1)


class ProductTests(Reads):
    def test_products_request_rows_and_coverage(self):
        nodes = [product_node(1), product_node(2, title="Same"), product_node(3, title="Same")]
        code, envelope, opener, _ = self.read(["products", S], {"products": connection(nodes)})
        self.assertEqual((code, sent(opener)), (0, ["token", "Identity", "Products"]))
        self.assertEqual(variables(opener.requests[2]), {"after": None, "query": None})
        rows = envelope["data"]["rows"]
        self.assertEqual([sorted(row) for row in rows], [ROW_KEYS["products"]] * 3)
        self.assertEqual(
            [row["id"] for row in rows[1:]], ["gid://shopify/Product/2", "gid://shopify/Product/3"]
        )
        self.assertEqual(envelope["data"]["search"], None)
        self.assertEqual((envelope["data"]["page"], envelope["data"]["pages_fetched"]), (1, 1))
        self.assertIn("Not a complete catalog", envelope["coverage"])
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "none"))

    def test_search_is_quoted_and_escaped(self):
        data = {"products": connection([])}
        _, envelope, opener, _ = self.read(["products", S, '--search=a"b\\c d'], data)
        self.assertEqual(variables(opener.requests[2])["query"], 'title:"a\\"b\\\\c d"')
        self.assertEqual(envelope["data"]["search"], 'a"b\\c d')

    def test_untrusted_text_is_escaped(self):
        nodes = [product_node(1, title="Linen \u202e shirt", vendor="Caf\u00e9 \u200b")]
        code, _, _, text = self.read(["products", S], {"products": connection(nodes)})
        self.assertEqual(code, 0)
        self.assertIn("Linen \\u202e shirt", text)
        self.assertIn("Caf\\u00e9 \\u200b", text)

    def test_pages_and_fields_are_bounded(self):
        for data in (
            {"products": connection([product_node(i) for i in range(1, 22)])},
            {"products": {"pageInfo": {"hasNextPage": True, "endCursor": None}, "nodes": []}},
            {"products": {"pageInfo": {"hasNextPage": "true", "endCursor": "c"}, "nodes": []}},
            {"products": {"pageInfo": {"hasNextPage": True, "endCursor": "c\n"}, "nodes": []}},
            {"products": {"pageInfo": {"hasNextPage": True, "endCursor": "c" * 4097}, "nodes": []}},
            {"products": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": ["x"]}},
            {"products": {"nodes": []}},
            {"products": None},
            {"other": connection([])},
            {"products": connection([product_node(1, title="t" * 2001)])},
            {"products": connection([product_node(1, status="S" * 61)])},
            {"products": connection([product_node(1, handle="h" * 1001)])},
            {"products": connection([product_node(1, vendor=None)])},
            {"products": connection([product_node(1, title="a\0b")])},
            {"products": connection([product_node(1, id="gid://shopify/Product/01")])},
            {"products": connection([dict(product_node(1), id=None)])},
            {"products": connection([{k: v for k, v in product_node(1).items() if k != "vendor"}])},
        ):
            self.assertError(self.read(["products", S], data), "bad_response", 1)
        self.assertEqual(
            self.read(
                ["products", S], {"products": connection([product_node(1, title="t" * 2000)])}
            )[0],
            0,
        )

    def test_one_product_with_variants_and_a_note_whose_value_is_never_printed(self):
        secret_note = "Note text that must stay out of the output"
        data = product_data(
            [variant_node(1), variant_node(2, sku=None)], note=note_value(secret_note)
        )
        code, envelope, opener, text = self.read(["product", S, "--product=" + PRODUCT], data)
        self.assertEqual(code, 0)
        self.assertEqual(variables(opener.requests[2]), {"id": PRODUCT, "after": None})
        product = envelope["data"]["product"]
        self.assertEqual(
            sorted(product),
            ["description", "handle", "id", "note", "status", "title", "updated_at", "vendor"],
        )
        digest = hashlib.sha256(secret_note.encode()).hexdigest()
        self.assertEqual(
            product["note"],
            {
                "id": "gid://shopify/Metafield/7007",
                "type": "multi_line_text_field",
                "value_sha256": digest,
                "value_chars": len(secret_note),
            },
        )
        self.assertNotIn(secret_note, text)
        self.assertNotIn("fake-compare-digest", text)
        variants = envelope["data"]["variants"]
        self.assertEqual(variants[0]["price"], {"amount": "19.90", "currency": "EUR"})
        self.assertIsNone(variants[1]["sku"])
        self.assertIn("Pages are not a snapshot", envelope["coverage"])

    def test_product_reply_rules(self):
        argv = ["product", S, "--product=" + PRODUCT]
        self.assertError(self.read(argv, {"product": None}), "not_found", 6)
        self.assertEqual(self.read(argv, product_data())[1]["data"]["product"]["note"], None)
        missing = product_data()
        del missing["product"]["metafield"]
        for data in (
            missing,
            product_data(id="gid://shopify/Product/9"),
            product_data(note=note_value(namespace="other")),
            product_data(note=note_value(compareDigest="")),
            product_data(note=note_value(value=None)),
            product_data([variant_node(1, price="1e3")]),
            product_data([variant_node(1, price="-1.00")]),
            product_data([variant_node(1, price=19.9)]),
            product_data(description="d" * 12017),
            {"product": "x"},
        ):
            self.assertError(self.read(argv, data), "bad_response", 1)
        self.assertEqual(self.read(argv, product_data(description="d" * 12016))[0], 0)

    def test_collections_and_one_collection(self):
        code, envelope, _, _ = self.read(
            ["collections", S], {"collections": connection([collection_node(1)])}
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            sorted(envelope["data"]["rows"][0]), ["handle", "id", "title", "updated_at"]
        )
        argv = ["collection", S, "--collection=" + COLLECTION]
        code, envelope, opener, _ = self.read(argv, collection_data([product_node(5)]))
        self.assertEqual(
            (code, variables(opener.requests[2])), (0, {"id": COLLECTION, "after": None})
        )
        self.assertEqual(
            sorted(envelope["data"]["collection"]),
            ["description", "handle", "id", "title", "updated_at"],
        )
        self.assertEqual(envelope["data"]["products"][0]["id"], "gid://shopify/Product/5")
        self.assertError(self.read(argv, {"collection": None}), "not_found", 6)
        self.assertError(self.read(argv, collection_data(id=PRODUCT)), "bad_response", 1)


class InventoryTests(Reads):
    argv = ["inventory", S, "--variant=" + VARIANT]

    def test_levels_with_unknown_kept_apart_from_zero(self):
        levels = [level_node(1), level_node(2, {"on_hand": 0, "committed": -2})]
        code, envelope, opener, _ = self.read(self.argv, inventory_data(levels))
        self.assertEqual((code, variables(opener.requests[2])), (0, {"id": VARIANT, "after": None}))
        data = envelope["data"]
        self.assertEqual((data["variant"], data["tracked"]), (VARIANT, True))
        self.assertEqual(data["inventory_item"], "gid://shopify/InventoryItem/8008")
        first, second = data["levels"]
        self.assertEqual(first["id"], "gid://shopify/InventoryLevel/1?inventory_item_id=8008")
        self.assertEqual(
            first["location"], {"id": "gid://shopify/Location/1", "name": "Warehouse 1"}
        )
        self.assertEqual(second["quantities"], {"on_hand": 0, "committed": -2})
        self.assertNotIn("available", second["quantities"])
        self.assertIn("unknown, not zero", envelope["coverage"])

    def test_quantities_and_ids_are_strict(self):
        suffixed = level_node(1)
        suffixed["location"]["id"] += "?inventory_item_id=8008"
        bad_level = level_node(1)
        bad_level["id"] = "gid://shopify/InventoryLevel/1?inventory_item_id=x"
        for data in (
            inventory_data([level_node(1, {"available": "5"})]),
            inventory_data([level_node(1, {"available": True})]),
            inventory_data([level_node(1, {"available": 1.5})]),
            inventory_data([level_node(1, {"incoming": 1})]),
            inventory_data(
                [dict(level_node(1), quantities=[{"name": "available", "quantity": 1}] * 2)]
            ),
            inventory_data(
                [dict(level_node(1), quantities=[{"name": "on_hand", "quantity": 1}] * 4)]
            ),
            inventory_data([suffixed]),
            inventory_data([bad_level]),
            inventory_data(tracked="yes"),
            inventory_data(variant="gid://shopify/ProductVariant/9"),
        ):
            self.assertError(self.read(self.argv, data), "bad_response", 1)
        self.assertError(self.read(self.argv, {"productVariant": None}), "not_found", 6)


class OrderTests(Reads):
    def test_orders_of_the_last_60_days_without_customer_fields(self):
        nodes = [order_node(1), order_node(2, displayFinancialStatus=None, createdAt=CUTOFF)]
        code, envelope, opener, _ = self.read(["orders", S], {"orders": connection(nodes)})
        self.assertEqual(code, 0)
        self.assertEqual(
            variables(opener.requests[2]), {"after": None, "query": "created_at:>='" + CUTOFF + "'"}
        )
        data = envelope["data"]
        self.assertEqual(data["cutoff"], CUTOFF)
        self.assertEqual([sorted(row) for row in data["rows"]], [ROW_KEYS["orders"]] * 2)
        self.assertEqual(data["rows"][0]["total"], {"amount": "59.70", "currency": "EUR"})
        self.assertIsNone(data["rows"][1]["financial_status"])
        self.assertIn("without customer fields", envelope["coverage"])

    def test_an_order_before_the_cutoff_refuses_the_page(self):
        for created in (
            "2026-07-23T14:13:19Z",
            "2026-07-23T16:13:19+02:00",
            "2020-01-01T00:00:00Z",
        ):
            nodes = [order_node(1), order_node(2, createdAt=created)]
            result = self.read(["orders", S], {"orders": connection(nodes)})
            self.assertError(result, "outside_window", 1)
            self.assertNotIn("#1", result[3])
            argv = ["order", S, "--order=" + ORDER]
            self.assertError(self.read(argv, order_data(createdAt=created)), "outside_window", 1)
        self.assertEqual(
            self.read(["order", S, "--order=" + ORDER], order_data(createdAt=CUTOFF))[0], 0
        )

    def test_order_replies_are_strict(self):
        for node in (
            order_node(1, currentTotalPriceSet=None),
            order_node(1, currentTotalPriceSet={"shopMoney": None}),
            order_node(1, createdAt="yesterday"),
            order_node(1, createdAt="2026-02-30T10:00:00Z"),
            order_node(1, name="n" * 201),
            order_node(1, displayFulfillmentStatus="F" * 81),
        ):
            self.assertError(
                self.read(["orders", S], {"orders": connection([node])}), "bad_response", 1
            )

    def test_protected_customer_data_refusals_withhold_the_message(self):
        access = {"message": "Secret message", "extensions": {"code": "ACCESS_DENIED"}}
        for argv in (["orders", S], ["order", S, "--order=" + ORDER]):
            for errors in (
                [PCD_ERROR],
                [access],
                [PCD_ERROR, {"message": "x", "extensions": {"code": "OTHER"}}],
            ):
                result = self.execute(argv, token_reply(), identity(), graphql(None, errors=errors))
                self.assertError(result, "order_data_refused", 4)
                self.assertNotIn("Secret message", result[3])
                self.assertNotIn("approved", result[3])
        result = self.execute(
            ["products", S], token_reply(), identity(), graphql(None, errors=[PCD_ERROR])
        )
        self.assertError(result, "graphql_error", 1)
        self.assertEqual(result[1]["error"]["codes"], [])

    def test_one_order_with_lines_and_withheld_custom_titles(self):
        custom = line_node(2, variant=False, title="Engraving for Jane Example", sku="JANE-1")
        data = order_data([line_node(1), custom])
        code, envelope, opener, text = self.read(["order", S, "--order=" + ORDER], data)
        self.assertEqual((code, variables(opener.requests[2])), (0, {"id": ORDER, "after": None}))
        order, (line, withheld) = envelope["data"]["order"], envelope["data"]["lines"]
        self.assertEqual(order["id"], ORDER)
        self.assertEqual(sorted(order), ROW_KEYS["orders"])
        self.assertEqual(line["variant"], {"id": VARIANT, "product": PRODUCT})
        self.assertEqual((line["title"], line["sku"], line["quantity"]), ("Line 1", "SKU-1", 2))
        self.assertEqual(
            withheld,
            {
                "id": "gid://shopify/LineItem/2",
                "quantity": 2,
                "variant": None,
                "title_withheld": True,
            },
        )
        self.assertNotIn("Jane", text)
        self.assertNotIn("JANE", text)
        self.assertIn("are withheld", envelope["coverage"])
        for line in (
            line_node(1, quantity=-1),
            line_node(1, quantity=True),
            {"id": "gid://shopify/LineItem/1", "quantity": 1, "variant": None},
        ):
            self.assertError(
                self.read(["order", S, "--order=" + ORDER], order_data([line])), "bad_response", 1
            )
        self.assertError(
            self.read(["order", S, "--order=" + ORDER], {"order": None}), "not_found", 6
        )


def _variant_line(**fields):
    return order_data([line_node(1, **fields)])


# Each documented field limit (commands.md, Output): (name, argv, data for a value of n characters,
# limit). A value at the limit passes; one character more refuses the whole reply.
FIELD_LIMITS = (
    (
        "product title",
        ["products", S],
        lambda n: {"products": connection([product_node(1, title="t" * n)])},
        2000,
    ),
    (
        "vendor",
        ["products", S],
        lambda n: {"products": connection([product_node(1, vendor="v" * n)])},
        2000,
    ),
    (
        "product handle",
        ["products", S],
        lambda n: {"products": connection([product_node(1, handle="h" * n)])},
        1000,
    ),
    (
        "product status",
        ["products", S],
        lambda n: {"products": connection([product_node(1, status="S" * n)])},
        60,
    ),
    (
        "variant title",
        ["product", S, "--product=" + PRODUCT],
        lambda n: product_data([variant_node(1, title="t" * n)]),
        2000,
    ),
    (
        "variant SKU",
        ["product", S, "--product=" + PRODUCT],
        lambda n: product_data([variant_node(1, sku="s" * n)]),
        1000,
    ),
    (
        "collection title",
        ["collections", S],
        lambda n: {"collections": connection([collection_node(1, title="t" * n)])},
        2000,
    ),
    (
        "collection handle",
        ["collections", S],
        lambda n: {"collections": connection([collection_node(1, handle="h" * n)])},
        1000,
    ),
    (
        "location name",
        ["inventory", S, "--variant=" + VARIANT],
        lambda n: inventory_data(
            [dict(level_node(1), location={"id": "gid://shopify/Location/1", "name": "w" * n})]
        ),
        2000,
    ),
    (
        "order name",
        ["orders", S],
        lambda n: {"orders": connection([order_node(1, name="n" * n)])},
        200,
    ),
    (
        "financial status",
        ["orders", S],
        lambda n: {"orders": connection([order_node(1, displayFinancialStatus="F" * n)])},
        80,
    ),
    (
        "fulfillment status",
        ["orders", S],
        lambda n: {"orders": connection([order_node(1, displayFulfillmentStatus="F" * n)])},
        80,
    ),
    (
        "line-item title",
        ["order", S, "--order=" + ORDER],
        lambda n: _variant_line(title="t" * n),
        2000,
    ),
    ("line-item SKU", ["order", S, "--order=" + ORDER], lambda n: _variant_line(sku="s" * n), 1000),
)


class FieldLimitTests(Reads):
    def test_each_field_passes_at_its_limit_and_refuses_one_more(self):
        for name, argv, build, limit in FIELD_LIMITS:
            self.assertEqual(self.read(argv, build(limit))[0], 0, name)
            self.assertError(self.read(argv, build(limit + 1)), "bad_response", 1)


class BudgetTests(Reads):
    def test_a_shortened_page_fills_the_output_to_the_last_byte_and_no_further(self):
        """The description is cut in steps of one escaped character (six bytes), so six
        consecutive title lengths include one whose output ends exactly at the limit."""
        variants = [variant_node(i, title="v" * 2000, sku="s" * 1000) for i in range(1, 21)]
        sizes = []
        for pad in range(12):
            data = product_data(variants, title="t" * (100 + pad), description="\u00e9" * 12000)
            code, envelope, _, text = self.read(["product", S, "--product=" + PRODUCT], data)
            self.assertEqual((code, envelope["truncated"]), (0, True))
            sizes.append(len(text.encode("ascii")))
        self.assertEqual(max(sizes), self.shopify.STDOUT_BUDGET - 1, sizes)

    def test_one_page_over_the_budget_drops_rows_from_its_end(self):
        nodes = [product_node(i, title="\u00e9" * 2000) for i in range(1, 21)]
        data = {"products": connection(nodes, more=True, cursor="c1")}
        code, envelope, _, text = self.read(["products", S], data)
        self.assertEqual(code, 0)
        self.assertTrue(envelope["truncated"])
        rows, omitted = envelope["data"]["rows"], envelope["data"]["omitted"]["rows"]
        self.assertEqual(len(rows) + omitted, 20)
        self.assertEqual(
            [row["id"] for row in rows],
            [f"gid://shopify/Product/{i}" for i in range(1, len(rows) + 1)],
        )
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "truncated"))
        self.assertGreater(len(text), 60000)

    def test_then_the_description_is_shortened(self):
        variants = [variant_node(i, title="v" * 2000) for i in range(1, 21)]
        data = product_data(variants, description="\u00e9" * 12000)
        code, envelope, _, _ = self.read(["product", S, "--product=" + PRODUCT], data)
        self.assertEqual(code, 0)
        product, omitted = envelope["data"]["product"], envelope["data"]["omitted"]
        self.assertEqual((envelope["data"]["variants"], omitted["variants"]), ([], 20))
        self.assertTrue(product["description_truncated"])
        self.assertEqual(len(product["description"]) + omitted["description"], 12000)
        self.assertTrue(envelope["truncated"])

    def test_text_that_fits_is_kept_whole(self):
        data = product_data([variant_node(1)], description="\u00e9" * 5000)
        envelope = self.read(["product", S, "--product=" + PRODUCT], data)[1]
        self.assertFalse(envelope["truncated"])
        self.assertEqual(len(envelope["data"]["product"]["description"]), 5000)
        self.assertNotIn("omitted", envelope["data"])
        self.assertEqual(
            json.loads(json.dumps(envelope))["data"]["variants"][0]["id"],
            "gid://shopify/ProductVariant/1",
        )


if __name__ == "__main__":
    unittest.main()
