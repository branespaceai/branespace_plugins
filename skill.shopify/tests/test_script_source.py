"""Static checks of both scripts: Python 3.9 syntax, stdlib only, fixed documents and fields."""

from __future__ import annotations

import ast
import hashlib
import re
import unittest

from tests.support import MODEL, SCRIPT, SCRIPT_FILES, SKILL_DIR, load_script

ADMIN_IMPORTS = {"base64", "collections", "contextlib", "hashlib", "hmac", "http", "importlib"}
ADMIN_IMPORTS |= {"json", "os", "pwd", "re", "ssl", "stat", "sys", "time", "unicodedata", "urllib"}
MODEL_IMPORTS = {"datetime", "hashlib", "json", "math", "re"}
# Modules that never load OpenSSL, so they may come before the prefix refusal; the modules that
# do (hashlib, hmac, http.client, ssl, urllib.request) come after it, as does the model.
BEFORE_REFUSAL = {"collections", "contextlib", "json", "os", "pwd", "re", "stat", "sys", "time"}
BEFORE_REFUSAL |= {"unicodedata"}
AFTER_REFUSAL = {"base64", "hashlib", "hmac", "http.client", "importlib.util", "ssl"}
AFTER_REFUSAL |= {"urllib.error", "urllib.parse", "urllib.request"}
ALLOWED_OS = {"O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK", "O_RDONLY", "close", "environ", "fstat"}
ALLOWED_OS |= {"getuid", "name", "open", "path", "read"}
ALLOWED_OS_PATH = {"abspath", "dirname", "join"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint"}
FORBIDDEN_WORDS = ("subprocess", "pickle", "webbrowser", "shelve", "marshal", "ctypes", "socket")
FORBIDDEN_WORDS += ("sleep", "getenv", "putenv", "Authorization", "Bearer", "DELETE", "PUT")
FORBIDDEN_WORDS += ("PATCH", "sys.path", "metafieldsSet", "write_products", "compareDigest:")
# A module loader can write files too (set_data); the script needs only get_data.
FORBIDDEN_WORDS += ("set_data", "__loader__")
# Each fixed document, pinned. A change needs a review of the fields below and of the egress text.
DOCUMENT_SHA256 = {
    "Identity": "f948f5c5d85af4f9926e76ba9a5f4f621776a215600445ac7db4c30cb82f97a1",
    "Products": "7f0402ee5208872e23105586d3b4821c1ab7e9b05c99baea6c87154e64db542e",
    "Product": "76b8e981d54a5e1cd4e0008dad741dd573ce44a4276f5461597ef046552cfa5b",
    "Collections": "389e3ecbb514c1a587fbed05feb88168cd85040121a5f7db89b364bbcbaa79b0",
    "Collection": "24e79c0e84c820fa131fdd7cc526c3718f78c5db860eed398cf0d05f4e2b8e52",
    "Orders": "6f81823abd0cf42adb273a9264871a4a837154b16fb2017476c41c6241c36e8b",
    "Order": "ca65f34471a2b5d0464a2802a6689ce43be251a7b50d74ab9718ac99975348e3",
    "Inventory": "71953f22dc374fb469692de2af710626b13705e4a59b7bf995934d1f9e8e59b4",
}
# The Admin API type of each object field the documents select. A field with a selection that is
# not listed here fails the test, so no new object, such as a customer, can enter unseen.
TYPE_OF = {
    ("Query", "shop"): "Shop",
    ("Query", "currentAppInstallation"): "AppInstallation",
    ("AppInstallation", "accessScopes"): "AccessScope",
    ("Query", "products"): "ProductConnection",
    ("Query", "product"): "Product",
    ("Query", "collections"): "CollectionConnection",
    ("Query", "collection"): "Collection",
    ("Query", "orders"): "OrderConnection",
    ("Query", "order"): "Order",
    ("Query", "productVariant"): "ProductVariant",
    ("Product", "metafield"): "Metafield",
    ("Product", "variants"): "ProductVariantConnection",
    ("Collection", "products"): "ProductConnection",
    ("Order", "currentTotalPriceSet"): "MoneyBag",
    ("MoneyBag", "shopMoney"): "MoneyV2",
    ("Order", "lineItems"): "LineItemConnection",
    ("LineItem", "variant"): "ProductVariant",
    ("ProductVariant", "product"): "Product",
    ("ProductVariant", "inventoryItem"): "InventoryItem",
    ("InventoryItem", "inventoryLevels"): "InventoryLevelConnection",
    ("InventoryLevel", "location"): "Location",
    ("InventoryLevel", "quantities"): "InventoryQuantity",
}
for _kind in ("Product", "ProductVariant", "Collection", "Order", "LineItem", "InventoryLevel"):
    TYPE_OF[(_kind + "Connection", "pageInfo")] = "PageInfo"
    TYPE_OF[(_kind + "Connection", "nodes")] = _kind
CONNECTION = {"pageInfo", "nodes"}
# Exactly the fields selected per type: no customer, email, phone, address, note, tag, custom
# attribute, transaction or refund field.
FIELDS = {
    "Query": {"shop", "currentAppInstallation", "products", "product", "collections"}
    | {"collection", "orders", "order", "productVariant"},
    "Shop": {"id", "name", "myshopifyDomain", "currencyCode"},
    "AppInstallation": {"id", "accessScopes"},
    "AccessScope": {"handle"},
    "PageInfo": {"hasNextPage", "endCursor"},
    "Product": {"id", "title", "handle", "status", "vendor", "updatedAt", "description"}
    | {"metafield", "variants"},
    "Metafield": {"id", "namespace", "key", "type", "value", "compareDigest"},
    "ProductVariant": {"id", "title", "sku", "price", "product", "inventoryItem"},
    "Collection": {"id", "title", "handle", "updatedAt", "description", "products"},
    "Order": {"id", "name", "createdAt", "updatedAt", "displayFinancialStatus"}
    | {"displayFulfillmentStatus", "currentTotalPriceSet", "lineItems"},
    "MoneyBag": {"shopMoney"},
    "MoneyV2": {"amount", "currencyCode"},
    "LineItem": {"id", "title", "sku", "quantity", "variant"},
    "InventoryItem": {"id", "tracked", "inventoryLevels"},
    "InventoryLevel": {"id", "location", "quantities"},
    "Location": {"id", "name"},
    "InventoryQuantity": {"name", "quantity"},
}
for _kind in ("Product", "ProductVariant", "Collection", "Order", "LineItem", "InventoryLevel"):
    FIELDS[_kind + "Connection"] = CONNECTION
_TOKEN = re.compile(r'\s*(?:([_A-Za-z][_0-9A-Za-z]*)|("(?:[^"\\]|\\.)*")|(-?[0-9]+)|(.))')
_URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s'\"`)]*")


def tokens(document):
    position, result = 0, []
    while position < len(document.rstrip()):
        match = _TOKEN.match(document, position)
        result.append(next(group for group in match.groups() if group is not None))
        position = match.end()
    return result


def selections(document):
    """Return [(parent type, field, arguments)] of every selected field, by a minimal parser."""
    items, found = tokens(document), []
    assert items[0] == "query" and items[2] in ("(", "{"), items[:3]
    index = 3
    if items[2] == "(":
        index = items.index(")") + 2
    stack = ["Query"]
    while index < len(items):
        item = items[index]
        if item == "}":
            stack.pop()
            index += 1
            continue
        field, arguments, index = item, {}, index + 1
        if items[index] == "(":
            close = items.index(")", index)
            body = [part for part in items[index + 1 : close] if part not in (",", "$")]
            arguments = {
                body[i]: body[i + 2] for i in range(0, len(body) - 2, 3) if body[i + 1] == ":"
            }
            index = close + 1
        found.append((stack[-1], field, arguments))
        if index < len(items) and items[index] == "{":
            stack.append(TYPE_OF[(stack[-1], field)])
            index += 1
    assert stack == [], stack
    return found


def _tree(path=SCRIPT):
    return ast.parse(path.read_text(encoding="ascii"))


def _strings(tree):
    """Every string constant except docstrings."""
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


def _imported(nodes):
    names = set()
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Import):
                names.update(alias.name for alias in inner.names)
            elif isinstance(inner, ast.ImportFrom):
                names.add(inner.module)
    return names


class SourceTests(unittest.TestCase):
    def test_both_scripts_parse_as_python_3_9(self):
        self.assertEqual(sorted(p.name for p in SKILL_DIR.glob("*.py")), sorted(SCRIPT_FILES))
        for name in SCRIPT_FILES:
            source = (SKILL_DIR / name).read_text(encoding="ascii")
            ast.parse(source, filename=name, feature_version=(3, 9))
            compile(source, name, "exec", dont_inherit=True)
            self.assertNotIn("__future__", source)

    def test_size_budgets(self):
        for path, lines in ((SCRIPT, 900), (MODEL, 400)):
            data = path.read_bytes()
            self.assertLess(len(data), 64 * 1024, path.name)
            self.assertLessEqual(data.count(b"\n"), lines, path.name)
            self.assertFalse(data.startswith(b"#!"), "no shebang: the scripts are never executable")

    def test_standard_library_imports_only_at_module_level(self):
        for path, allowed in ((SCRIPT, ADMIN_IMPORTS), (MODEL, MODEL_IMPORTS)):
            tree = _tree(path)
            top = {name.split(".")[0] for name in _imported(tree.body)}
            self.assertEqual(top, allowed, path.name)
            nested = [
                node
                for function in ast.walk(tree)
                if isinstance(function, (ast.FunctionDef, ast.ClassDef))
                for node in ast.walk(function)
                if isinstance(node, (ast.Import, ast.ImportFrom))
            ]
            self.assertEqual(nested, [], path.name)

    def test_no_dangerous_calls_words_or_writes(self):
        for path in (SCRIPT, MODEL):
            tree = _tree(path)
            called = {
                node.func.id
                for node in ast.walk(tree)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            }
            self.assertEqual(called & FORBIDDEN_CALLS, set(), path.name)
            source = path.read_text(encoding="ascii")
            for word in FORBIDDEN_WORDS:
                self.assertNotRegex(source, rf"(?<![A-Za-z_]){re.escape(word)}(?![A-Za-z_])", word)
            self.assertNotIn("mutation", source.lower(), "the script has no write document at all")

    def test_os_use_is_limited_to_the_reviewed_set(self):
        used, used_path = set(), set()
        for path in (SCRIPT, MODEL):
            for node in ast.walk(_tree(path)):
                if not isinstance(node, ast.Attribute):
                    continue
                if isinstance(node.value, ast.Name) and node.value.id == "os":
                    used.add(node.attr)
                inner = node.value
                named = isinstance(inner, ast.Attribute) and isinstance(inner.value, ast.Name)
                if named and (inner.value.id, inner.attr) == ("os", "path"):
                    used_path.add(node.attr)
        self.assertLessEqual(used, ALLOWED_OS)
        self.assertLessEqual(used_path, ALLOWED_OS_PATH)

    def test_the_environment_is_read_only_for_home_and_variable_names(self):
        tree = _tree()
        uses = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and node.attr in ("environ", "environb")
        ]
        calls = [
            ast.unparse(node)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and any(node.func.value is use for use in uses)
        ]
        self.assertEqual(len(uses), 3)
        self.assertEqual(sorted(calls), ["os.environ.get('HOME')"] * 2 + ["os.environ.keys()"])
        self.assertNotIn("environ", MODEL.read_text(encoding="ascii"))

    def test_url_and_path_literals(self):
        shopify = load_script()
        urls, paths = set(), set()
        for path in (SCRIPT, MODEL):
            for value in _strings(_tree(path)):
                urls.update(_URL.findall(value))
                if value.startswith("/") and len(value) > 1:
                    paths.add(value)
        self.assertEqual(urls, {"https://", "gid://shopify/", "gid://shopify/InventoryLevel/"})
        self.assertEqual(paths, {"/admin/oauth/access_token", "/admin/api/2026-10/graphql.json"})
        self.assertEqual(
            (shopify.TOKEN_PATH, shopify.API_VERSION), ("/admin/oauth/access_token", "2026-10")
        )
        self.assertEqual(
            shopify.GRAPHQL_PATH, "/admin/api/" + shopify.API_VERSION + "/graphql.json"
        )
        self.assertEqual(shopify.CREDENTIAL_FOLDER, (".config", "branespace-shopify"))
        for node in ast.walk(_tree()):
            if isinstance(node, ast.keyword) and node.arg == "method":
                self.assertEqual(ast.unparse(node.value), "'POST'")

    def test_the_documents_are_pinned_and_select_only_the_allowed_fields(self):
        documents = load_script().MODEL.DOCUMENTS
        self.assertEqual(
            {
                name: hashlib.sha256(text.encode("ascii")).hexdigest()
                for name, text in documents.items()
            },
            DOCUMENT_SHA256,
        )
        selected = {}
        for name, document in documents.items():
            self.assertTrue(
                document.startswith("query " + name + " ")
                or document.startswith("query " + name + "(")
            )
            for parent, field, arguments in selections(document):
                selected.setdefault(parent, set()).add(field)
                if TYPE_OF.get((parent, field), "").endswith("Connection"):
                    self.assertEqual(arguments.get("first"), "20", (name, field))
        self.assertEqual(selected, FIELDS)

    def test_the_parser_sees_a_widened_document(self):
        widened = load_script().MODEL.DOCUMENTS["Order"].replace("id name", "id name email", 1)
        self.assertIn(("Order", "email", {}), selections(widened))
        with self.assertRaises(KeyError):
            selections(widened.replace("email", "customer { id }", 1))

    def test_a_run_as_a_program_refuses_before_openssl_and_the_model_load(self):
        body = _tree().body
        blocks = [
            (index, ast.unparse(node))
            for index, node in enumerate(body)
            if isinstance(node, ast.If) and "__name__ == '__main__'" in ast.unparse(node.test)
        ]
        self.assertEqual(
            [text for _, text in blocks],
            [
                "if __name__ == '__main__':\n    _REFUSAL = self_check()\n"
                "    if _REFUSAL is not None:\n        sys.exit(run(sys.argv[1:], refusal=_REFUSAL))",
                "if __name__ == '__main__':\n    sys.exit(run(sys.argv[1:], home=os.environ.get('HOME')))",
            ],
        )
        refusal = blocks[0][0]
        self.assertEqual(blocks[-1][0], len(body) - 1)
        self.assertEqual(_imported(body[:refusal]), BEFORE_REFUSAL)
        self.assertEqual(_imported(body[refusal + 1 :]), AFTER_REFUSAL)
        loader = [
            ast.unparse(node) for node in body[refusal + 1 :] if "_load_model(" in ast.unparse(node)
        ]
        self.assertTrue(loader and "spec_from_file_location" in ast.unparse(_tree()))


if __name__ == "__main__":
    unittest.main()
