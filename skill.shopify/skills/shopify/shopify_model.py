"""Fixed GraphQL documents, id rules and bounded projections of the Branespace shopify skill.

shopify_admin.py loads this module by its explicit path, after its own prefix checks. It is never
run on its own and never imported through the import path. Standard library only, Python 3.9 or later.
Every function raises ValueError, KeyError or TypeError on a reply it does not accept.
"""

import hashlib
import json
import math
import re
from datetime import datetime

PAGE_SIZE, NOTE_NAMESPACE, NOTE_KEY = 20, "branespace_demo", "review_note"
MAX_TITLE, MAX_HANDLE, MAX_STATUS, MAX_ORDER_NAME, MAX_ORDER_STATUS = 2000, 1000, 60, 200, 80
MAX_DESCRIPTION, DESCRIPTION_SLACK, MAX_NOTE, MAX_CURSOR = 12000, 16, 100000, 4096
MAX_SCOPES, MAX_SHOP_NAME, MAX_TIME, MAX_DIGEST, MAX_MONEY = 500, 300, 100, 2048, 60
MAX_WAIT_SECONDS, QUANTITY_NAMES = 60, ("available", "on_hand", "committed")

# The only GraphQL the skill ever sends: queries, each with a fixed name and exact variables.
DOCUMENTS = {
    "Identity": "query Identity { shop { id name myshopifyDomain currencyCode }"
    " currentAppInstallation { id accessScopes { handle } } }",
    "Products": "query Products($after:String,$query:String) {"
    " products(first:20,after:$after,query:$query,sortKey:TITLE) {"
    " pageInfo { hasNextPage endCursor } nodes { id title handle status vendor updatedAt } } }",
    "Product": "query Product($id:ID!,$after:String) { product(id:$id) {"
    " id title handle status vendor updatedAt description(truncateAt:12000)"
    ' metafield(namespace: "branespace_demo", key: "review_note")'
    " { id namespace key type value compareDigest } variants(first:20,after:$after) {"
    " pageInfo { hasNextPage endCursor } nodes { id title sku price } } } }",
    "Collections": "query Collections($after:String) {"
    " collections(first:20,after:$after,sortKey:TITLE) {"
    " pageInfo { hasNextPage endCursor } nodes { id title handle updatedAt } } }",
    "Collection": "query Collection($id:ID!,$after:String) { collection(id:$id) {"
    " id title handle updatedAt description(truncateAt:12000) products(first:20,after:$after) {"
    " pageInfo { hasNextPage endCursor } nodes { id title handle status vendor updatedAt } } } }",
    "Orders": "query Orders($after:String,$query:String!) {"
    " orders(first:20,after:$after,query:$query,sortKey:CREATED_AT,reverse:true) {"
    " pageInfo { hasNextPage endCursor } nodes { id name createdAt updatedAt"
    " displayFinancialStatus displayFulfillmentStatus"
    " currentTotalPriceSet { shopMoney { amount currencyCode } } } } }",
    "Order": "query Order($id:ID!,$after:String) { order(id:$id) { id name createdAt updatedAt"
    " displayFinancialStatus displayFulfillmentStatus"
    " currentTotalPriceSet { shopMoney { amount currencyCode } } lineItems(first:20,after:$after)"
    " { pageInfo { hasNextPage endCursor } nodes { id title sku quantity"
    " variant { id product { id } } } } } }",
    "Inventory": "query Inventory($id:ID!,$after:String) { productVariant(id:$id) {"
    " id inventoryItem { id tracked inventoryLevels(first:20,after:$after) {"
    " pageInfo { hasNextPage endCursor } nodes { id location { id name }"
    ' quantities(names:["available","on_hand","committed"]) { name quantity } } } } } }',
}
VARIABLES = {"Identity": (), "Products": ("after", "query"), "Product": ("id", "after")}
VARIABLES.update(Collections=("after",), Collection=("id", "after"), Orders=("after", "query"))
VARIABLES.update(Order=("id", "after"), Inventory=("id", "after"))
# The top-level field each paging command reads from its document's data.
ROOTS = {"products": "products", "product": "product", "collections": "collections"}
ROOTS.update(collection="collection", inventory="productVariant", orders="orders", order="order")

# Per-kind id rules: a GID with 1 to 20 digits and no leading zero. Only an InventoryLevel id may
# carry the ?inventory_item_id= suffix.
_NUMBER = "[1-9][0-9]{0,19}"
KINDS = ("Shop", "AppInstallation", "Product", "ProductVariant", "Collection", "Order")
KINDS += ("LineItem", "InventoryItem", "Location", "Metafield", "InventoryLevel")
_GID = {kind: re.compile("gid://shopify/" + kind + "/" + _NUMBER) for kind in KINDS}
_GID["InventoryLevel"] = re.compile(
    "gid://shopify/InventoryLevel/" + _NUMBER + r"(?:\?inventory_item_id=" + _NUMBER + ")?"
)
_SCOPE, _CURRENCY = re.compile("[a-z_]{1,64}"), re.compile("[A-Z]{3}")
_TYPE, _AMOUNT = re.compile("[a-z0-9_.]{1,64}"), re.compile(r"[0-9]+(?:\.[0-9]+)?")
_CODE = re.compile("[A-Z_]{1,64}")
_TIME = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,9})?"
    r"(Z|[+-][0-9]{2}:[0-9]{2})"
)
_EPOCH = datetime(1970, 1, 1)


def _refuse(value):
    raise ValueError("refused JSON value")


def _unique(pairs):
    keys = [key for key, _ in pairs]
    return dict(pairs) if len(keys) == len(set(keys)) else _refuse(pairs)


def _finite(digits):
    value = float(digits)
    return value if math.isfinite(value) else _refuse(digits)


def strict_json(raw):
    """UTF-8 JSON without duplicate keys, NaN, Infinity or integers of over 40 digits."""
    hooks = {"object_pairs_hook": _unique, "parse_constant": _refuse, "parse_float": _finite}
    hooks["parse_int"] = lambda digits: int(digits) if len(digits) <= 40 else _refuse(digits)
    try:
        return json.loads(raw.decode("utf-8"), **hooks)
    except RecursionError:
        raise ValueError("too deep") from None


def _numbers(mapping, keys):
    """The known keys' finite numbers. A null counts as absent, as for a query never costed."""
    if not isinstance(mapping, dict):
        raise ValueError("cost")
    present = [key for key in keys if mapping.get(key) is not None]
    if not all(
        type(mapping[key]) in (int, float) and math.isfinite(mapping[key]) for key in present
    ):
        raise ValueError("cost")
    return {key: mapping[key] for key in present}


def cost(extensions):
    """extensions.cost with its finite numbers, or None; unknown keys and nulls are left out."""
    if not isinstance(extensions, dict):
        raise ValueError("extensions")
    if "cost" not in extensions:
        return None
    result = _numbers(extensions["cost"], ("requestedQueryCost", "actualQueryCost"))
    if "throttleStatus" in extensions["cost"]:
        keys = ("maximumAvailable", "currentlyAvailable", "restoreRate")
        result["throttleStatus"] = _numbers(extensions["cost"]["throttleStatus"], keys)
    return result


def wait(spent):
    """Seconds until the requested cost is likely restored, 1 to 60, from extensions.cost."""
    spent = spent or {}
    throttle = spent.get("throttleStatus") or {}
    requested, available = spent.get("requestedQueryCost"), throttle.get("currentlyAvailable")
    rate = throttle.get("restoreRate")
    if None in (requested, available, rate) or requested <= 0 or rate <= 0 or available < 0:
        return 1
    return max(1, min(MAX_WAIT_SECONDS, math.ceil((requested - available) / rate)))


def error_code(error):
    """An enum-shaped extensions.code, None when there is none, or "" when it is malformed."""
    extensions = error.get("extensions")
    code = extensions.get("code") if isinstance(extensions, dict) else None
    if code is None:
        return None
    return code if isinstance(code, str) and _CODE.fullmatch(code) else ""


def gid(value, kind):
    if not isinstance(value, str) or not _GID[kind].fullmatch(value):
        raise ValueError(kind)
    return value


def text(value, maximum, empty=True, nullable=False):
    """A bounded string without NUL; never cut, so a longer value refuses the whole reply."""
    if value is None and nullable:
        return None
    ok = isinstance(value, str) and len(value) <= maximum and "\0" not in value
    if not ok or (not empty and not value.strip()):
        raise ValueError("text")
    return value


def epoch(value):
    """Seconds since 1970 of an ISO 8601 time with a Z or numeric offset."""
    match = _TIME.fullmatch(text(value, MAX_TIME, empty=False))
    if match is None:
        raise ValueError("time")
    moment = datetime(*(int(part) for part in match.groups()[:6]))
    zone = match.group(7)
    offset = 0 if zone == "Z" else int(zone[1:3]) * 3600 + int(zone[4:6]) * 60
    return int((moment - _EPOCH).total_seconds()) - (offset if zone[0] == "+" else -offset)


def money(amount, currency):
    """An exact non-negative decimal string with a three-letter currency code."""
    if not isinstance(amount, str) or len(amount) > MAX_MONEY or not _AMOUNT.fullmatch(amount):
        raise ValueError("amount")
    if not isinstance(currency, str) or not _CURRENCY.fullmatch(currency):
        raise ValueError("currency")
    return {"amount": amount, "currency": currency}


def signature(source):
    canonical = json.dumps(source, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def page(connection):
    """Return (nodes, has_next, end_cursor) of one connection of at most 20 objects."""
    nodes, info = connection["nodes"], connection["pageInfo"]
    if not isinstance(nodes, list) or len(nodes) > PAGE_SIZE:
        raise ValueError("nodes")
    if any(not isinstance(node, dict) for node in nodes) or not isinstance(info, dict):
        raise ValueError("nodes")
    more, cursor = info["hasNextPage"], info["endCursor"]
    if type(more) is not bool or (more and cursor is None):
        raise ValueError("pageInfo")
    if cursor is not None:
        text(cursor, MAX_CURSOR, empty=False)
        if any(ord(character) < 32 or ord(character) == 127 for character in cursor):
            raise ValueError("cursor")
    return nodes, more, cursor


def identity(data, shop):
    """The shop and app installation, checked against the requested shop domain."""
    store, installation = data["shop"], data["currentAppInstallation"]
    if not isinstance(store, dict) or not isinstance(installation, dict):
        raise ValueError("identity")
    if store["myshopifyDomain"] != shop:
        raise ValueError("another shop answered")
    scopes, handles = installation["accessScopes"], set()
    if not isinstance(scopes, list) or len(scopes) > MAX_SCOPES:
        raise ValueError("scopes")
    for scope in scopes:
        handle = scope["handle"]
        if not isinstance(handle, str) or not _SCOPE.fullmatch(handle):
            raise ValueError("scope")
        handles.add(handle)
    details = {"id": gid(store["id"], "Shop"), "name": text(store["name"], MAX_SHOP_NAME)}
    details.update(domain=shop, currency=money("0", store["currencyCode"])["currency"])
    installed = gid(installation["id"], "AppInstallation")
    return {"shop": details, "installation": installed, "scopes": sorted(handles)}


def product_row(raw):
    return {
        "id": gid(raw["id"], "Product"),
        "title": text(raw["title"], MAX_TITLE),
        "handle": text(raw["handle"], MAX_HANDLE),
        "status": text(raw["status"], MAX_STATUS),
        "vendor": text(raw["vendor"], MAX_TITLE),
        "updated_at": text(raw["updatedAt"], MAX_TIME, empty=False),
    }


def note(raw):
    """The review-note field as id, type, value hash and length; its value is never printed."""
    if raw is None:
        return None, None
    if not isinstance(raw, dict) or (raw["namespace"], raw["key"]) != (NOTE_NAMESPACE, NOTE_KEY):
        raise ValueError("note")
    kind, value, digest = raw["type"], text(raw["value"], MAX_NOTE), raw["compareDigest"]
    if not isinstance(kind, str) or not _TYPE.fullmatch(kind):
        raise ValueError("note type")
    if not isinstance(digest, str) or not 1 <= len(digest) <= MAX_DIGEST:
        raise ValueError("compareDigest")
    if any(not 33 <= ord(character) <= 126 for character in digest):
        raise ValueError("compareDigest")
    sha = hashlib.sha256(value.encode("utf-8", "surrogatepass")).hexdigest()
    shown = {"id": gid(raw["id"], "Metafield"), "type": kind}
    shown.update(value_sha256=sha, value_chars=len(value))
    return shown, digest


def _description(raw):
    return text(raw["description"], MAX_DESCRIPTION + DESCRIPTION_SLACK)


def _product_page(raw, currency):
    header = product_row(raw)
    header["description"] = _description(raw)
    header["note"], digest = note(raw["metafield"])
    nodes, more, cursor = page(raw["variants"])
    rows = []
    for node in nodes:
        row = {"id": gid(node["id"], "ProductVariant"), "title": text(node["title"], MAX_TITLE)}
        row["sku"] = text(node["sku"], MAX_HANDLE, nullable=True)
        row["price"] = money(node["price"], currency)
        rows.append(row)
    noted = header["note"]
    # Not updatedAt: Shopify moves it when an order adjusts tracked inventory.
    source = {"id": header["id"], "title": header["title"], "status": header["status"]}
    source.update(note_id=noted["id"] if noted else None, note_digest=digest)
    return header, rows, more, cursor, signature(source), []


def _collection_row(raw):
    return {
        "id": gid(raw["id"], "Collection"),
        "title": text(raw["title"], MAX_TITLE),
        "handle": text(raw["handle"], MAX_HANDLE),
        "updated_at": text(raw["updatedAt"], MAX_TIME, empty=False),
    }


def _collection_page(raw, currency):
    header = _collection_row(raw)
    header["description"] = _description(raw)
    nodes, more, cursor = page(raw["products"])
    source = signature({"id": header["id"], "updated_at": header["updated_at"]})
    return header, [product_row(node) for node in nodes], more, cursor, source, []


def _level(raw):
    location, quantities, mapped = raw["location"], raw["quantities"], {}
    if not isinstance(location, dict) or not isinstance(quantities, list) or len(quantities) > 3:
        raise ValueError("level")
    for quantity in quantities:
        name, value = quantity["name"], quantity["quantity"]
        if name not in QUANTITY_NAMES or type(value) is not int or name in mapped:
            raise ValueError("quantity")
        mapped[name] = value
    shown = {"id": gid(location["id"], "Location"), "name": text(location["name"], MAX_TITLE)}
    return {"id": gid(raw["id"], "InventoryLevel"), "location": shown, "quantities": mapped}


def _inventory_page(raw, currency):
    item = raw["inventoryItem"]
    if not isinstance(item, dict) or type(item["tracked"]) is not bool:
        raise ValueError("inventoryItem")
    header = {"variant": gid(raw["id"], "ProductVariant")}
    header.update(inventory_item=gid(item["id"], "InventoryItem"), tracked=item["tracked"])
    nodes, more, cursor = page(item["inventoryLevels"])
    source = signature({"variant": header["variant"]})
    return header, [_level(node) for node in nodes], more, cursor, source, []


def order_row(raw):
    """An order without any customer field, and its creation time in seconds."""
    total = raw["currentTotalPriceSet"]
    if not isinstance(total, dict) or not isinstance(total["shopMoney"], dict):
        raise ValueError("total")
    amount, created = total["shopMoney"], text(raw["createdAt"], MAX_TIME, empty=False)
    financial, fulfillment = raw["displayFinancialStatus"], raw["displayFulfillmentStatus"]
    row = {"id": gid(raw["id"], "Order"), "name": text(raw["name"], MAX_ORDER_NAME)}
    row.update(created_at=created, updated_at=text(raw["updatedAt"], MAX_TIME, empty=False))
    row["financial_status"] = text(financial, MAX_ORDER_STATUS, nullable=True)
    row["fulfillment_status"] = text(fulfillment, MAX_ORDER_STATUS, nullable=True)
    row["total"] = money(amount["amount"], amount["currencyCode"])
    return row, epoch(created)


def _line(raw):
    """A line item; without a variant its title and SKU are withheld, as possibly personal."""
    quantity, variant = raw["quantity"], raw["variant"]
    if type(quantity) is not int or quantity < 0 or "title" not in raw or "sku" not in raw:
        raise ValueError("line")
    line = {"id": gid(raw["id"], "LineItem")}
    if variant is None:
        line.update(quantity=quantity, variant=None, title_withheld=True)
        return line
    if not isinstance(variant, dict) or not isinstance(variant["product"], dict):
        raise ValueError("variant")
    line.update(title=text(raw["title"], MAX_TITLE), sku=text(raw["sku"], MAX_HANDLE, True, True))
    reference = {"id": gid(variant["id"], "ProductVariant")}
    reference["product"] = gid(variant["product"]["id"], "Product")
    line.update(quantity=quantity, variant=reference)
    return line


def _order_page(raw, currency):
    header, created = order_row(raw)
    nodes, more, cursor = page(raw["lineItems"])
    source = signature({"id": header["id"], "updated_at": header["updated_at"]})
    return header, [_line(node) for node in nodes], more, cursor, source, [created]


def _listing(project):
    def extract(connection, currency):
        nodes, more, cursor = page(connection)
        rows, created = [], []
        for node in nodes:
            row = project(node)
            if isinstance(row, tuple):
                row, moment = row
                created.append(moment)
            rows.append(row)
        return None, rows, more, cursor, None, created

    return extract


_DETAILS = {"product": _product_page, "collection": _collection_page}
_DETAILS.update(inventory=_inventory_page, order=_order_page)
_LISTINGS = {"products": _listing(product_row), "collections": _listing(_collection_row)}
_LISTINGS["orders"] = _listing(order_row)


def extract(command, data, object_id, currency):
    """Return (header, rows, has_next, end_cursor, source, created) for one page of a paging
    command, or None when the requested object is null; created lists order creation times."""
    root = data[ROOTS[command]]
    if command in _LISTINGS:
        if not isinstance(root, dict):
            raise ValueError("connection")
        return _LISTINGS[command](root, currency)
    if root is None:
        return None
    if not isinstance(root, dict) or root["id"] != object_id:
        raise ValueError("another object answered")
    return _DETAILS[command](root, currency)
