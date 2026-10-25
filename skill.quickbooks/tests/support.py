"""Shared facts and parsers for the QuickBooks skill tests.

The constants here are the single test-side statement of the command policy: the prefix, the
forms, the hosts, the statements, the body lines and the user's terminal lines. Every document
is checked against them, so a change to the allowed requests has to change this file,
policy.py, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "quickbooks"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"
HELPER = ROOT / "tools" / "qbo_session.py"

# Every document the tests read for command forms, fences and terminal lines.
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.quickbooks"
SKILL_NAME = "quickbooks"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, CONFIG, then the one Accept header.
ACCEPT = "Accept: application/json"
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG",
    "-H", ACCEPT,
)
CONFIG_INDEX = PREFIX.index("CONFIG")
SANDBOX_HOST = "sandbox-quickbooks.api.intuit.com"
PRODUCTION_HOST = "quickbooks.api.intuit.com"
HOSTS = {"sandbox": SANDBOX_HOST, "production": PRODUCTION_HOST}
MINOR = "minorversion=75"

# The example values the documents use.
ALICE_REALM = "9130355047398462"
ALICE_SANDBOX = f"/Users/alice/.config/brane-quickbooks/sandbox-{ALICE_REALM}.curl"
ALICE_PRODUCTION = f"/Users/alice/.config/brane-quickbooks/production-{ALICE_REALM}.curl"
EXAMPLE_RID = "9f3b6c2e-4d1a-4c8b-9e7f-2a1b3c4d5e6f"
RID_PATTERN = "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
ID_PATTERN = "[1-9][0-9]{0,19}"

_REPORT = ("--url-query", "start_date=START", "--url-query", "end_date=END",
           "--url-query", "accounting_method=METHOD", "--url-query", "summarize_column_by=Total",
           "--url-query", MINOR)
_WRITE = ("--url-query", "requestid=RID", "--url-query", MINOR)
_BASE = "https://HOST/v3/company/REALM/"
_SANDBOX_BASE = f"https://{SANDBOX_HOST}/v3/company/REALM/"
# Each form's tail after the prefix, exactly as SKILL.md's Allowed requests shows it.
TAILS = {
    "COMPANY": ("--url-query", MINOR, _BASE + "companyinfo/REALM"),
    "PREFS": ("--url-query", MINOR, _BASE + "preferences"),
    "READ": ("--url-query", MINOR, _BASE + "ENTITY/ID"),
    "QUERY": ("--url-query", "query=STATEMENT", "--url-query", MINOR, _BASE + "query"),
    "PROFIT_LOSS": (*_REPORT, _BASE + "reports/ProfitAndLoss"),
    "BALANCE_SHEET": (*_REPORT, _BASE + "reports/BalanceSheet"),
    "TRIAL_BALANCE": (*_REPORT, _BASE + "reports/TrialBalance"),
    "CASH_FLOW": (*_REPORT[:4], *_REPORT[6:], _BASE + "reports/CashFlow"),
    "UPDATE": (*_WRITE, "--json", "UPDATE_BODY", _SANDBOX_BASE + "estimate"),
    "CREATE": (*_WRITE, "--json", "CREATE_BODY", _SANDBOX_BASE + "estimate"),
}
FORMS = tuple(TAILS)
READS = FORMS[:8]
WRITES = ("UPDATE", "CREATE")
REPORTS = {"PROFIT_LOSS": "ProfitAndLoss", "BALANCE_SHEET": "BalanceSheet",
           "TRIAL_BALANCE": "TrialBalance", "CASH_FLOW": "CashFlow"}
BODY_NAMES = {"UPDATE": "UPDATE_BODY", "CREATE": "CREATE_BODY"}
# The entities READ takes, in lower case as in the URL, and the queries take, as Intuit names
# them.
ENTITIES = ("customer", "vendor", "item", "account", "invoice", "estimate", "bill", "payment")
QUERY_ENTITIES = ("Customer", "Vendor", "Item", "Account", "Invoice", "Estimate", "Bill",
                  "Payment")

# The statements SKILL.md lists, byte for byte, and the entities each one's ENTITY or TXN takes:
# the fields that Intuit's references mark as filterable for them (read on 2026-10-15/16).
STATEMENTS = {
    "SELECT * FROM ENTITY STARTPOSITION POSITION MAXRESULTS 25": QUERY_ENTITIES,
    "SELECT COUNT(*) FROM ENTITY": QUERY_ENTITIES,
    "SELECT * FROM Customer WHERE DisplayName LIKE '%NAME%' ORDERBY DisplayName STARTPOSITION "
    "POSITION MAXRESULTS 25": (),
    "SELECT * FROM Vendor WHERE DisplayName LIKE '%NAME%' ORDERBY DisplayName STARTPOSITION "
    "POSITION MAXRESULTS 25": (),
    "SELECT * FROM Item WHERE Name LIKE '%NAME%' ORDERBY Name STARTPOSITION POSITION "
    "MAXRESULTS 25": (),
    "SELECT * FROM Account WHERE Name LIKE '%NAME%' ORDERBY Name STARTPOSITION POSITION "
    "MAXRESULTS 25": (),
    "SELECT * FROM Item WHERE Id IN (ITEM_IDS) STARTPOSITION 1 MAXRESULTS 10": (),
    "SELECT * FROM TXN WHERE TxnDate >= 'START' AND TxnDate <= 'END' ORDERBY TxnDate DESC "
    "STARTPOSITION POSITION MAXRESULTS 25": ("Invoice", "Estimate", "Bill", "Payment"),
    "SELECT * FROM TXN WHERE DocNumber = 'DOC_NUMBER' STARTPOSITION POSITION MAXRESULTS 25":
        ("Invoice", "Estimate", "Bill"),
    "SELECT * FROM TXN WHERE CustomerRef = 'CUSTOMER_ID' ORDERBY TxnDate DESC STARTPOSITION "
    "POSITION MAXRESULTS 25": ("Invoice", "Estimate", "Payment"),
    "SELECT * FROM Bill WHERE VendorRef = 'VENDOR_ID' ORDERBY TxnDate DESC STARTPOSITION "
    "POSITION MAXRESULTS 25": (),
    "SELECT * FROM TXN WHERE Balance > '0' ORDERBY DueDate STARTPOSITION POSITION "
    "MAXRESULTS 25": ("Invoice", "Bill"),
}
PAGE_SIZES = ("25", "5")
MAX_POSITION = 9999
MAX_NAME = 40
MAX_DOC_NUMBER = 21
MAX_ITEM_IDS = 10
MAX_REPORT_DAYS = 184

# The body lines SKILL.md shows, in order: seven edits, four creates and two line shapes.
_ID_SYNC = '{"Id":"ESTIMATE_ID","SyncToken":"SYNC_TOKEN","sparse":true'
_MEMO = ',"CustomerMemo":{"value":"TEXT"}'
_NOTE = ',"PrivateNote":"TEXT"'
_EXPIRY = ',"ExpirationDate":"DATE"'
UPDATE_LINES = tuple(
    _ID_SYNC + "".join(parts) + "}"
    for parts in ((_MEMO,), (_NOTE,), (_EXPIRY,), (_MEMO, _NOTE), (_MEMO, _EXPIRY),
                  (_NOTE, _EXPIRY), (_MEMO, _NOTE, _EXPIRY))
)
_CREATE_HEAD = '{"CustomerRef":{"value":"CUSTOMER_ID"},"TxnDate":"DATE"'
CREATE_LINES = tuple(
    _CREATE_HEAD + expiry + ',"Line":[LINES]' + memo + ',"PrivateNote":"NOTE"}'
    for memo in ("", _MEMO) for expiry in ("", _EXPIRY)
)
LINE_LINES = (
    '{"DetailType":"SalesItemLineDetail","Amount":AMOUNT,"SalesItemLineDetail":{"ItemRef":'
    '{"value":"ITEM_ID"},"Qty":QTY,"UnitPrice":PRICE}}',
    '{"DetailType":"SalesItemLineDetail","Amount":AMOUNT,"Description":"TEXT",'
    '"SalesItemLineDetail":{"ItemRef":{"value":"ITEM_ID"},"Qty":QTY,"UnitPrice":PRICE}}',
)
PLACEHOLDER_BODIES = {"UPDATE": UPDATE_LINES, "CREATE": CREATE_LINES}
MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_TEXT = 1000
MAX_BODY_TEXT = 3000
MAX_LINES = 10
MAX_AMOUNT = "100000.00"

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup, and the
# header's space needs quotes.
CONFIG_HOME = "~/.config/brane-quickbooks"
HELPER_COPY = CONFIG_HOME + "/qbo_session.py"
SANDBOX_FILE = CONFIG_HOME + "/sandbox-REALM.curl"
RUN_HELPER = "python3 " + HELPER_COPY
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 90 --max-filesize 700000 -K {SANDBOX_FILE} -H '{ACCEPT}' --url-query {MINOR} "
    f"https://{SANDBOX_HOST}/v3/company/REALM/companyinfo/REALM"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
HELPER_LINES = (
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    f"cp PLUGIN/tools/qbo_session.py {HELPER_COPY}",
    f"chmod 600 {HELPER_COPY}",
    f"{RUN_HELPER} credentials sandbox",
)
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        "python3 --version",
        "command -v secret-tool",
        ENV_LINE,
        *HELPER_LINES,
        f"{RUN_HELPER} connect sandbox",
        f"{RUN_HELPER} authorize sandbox",
        f"ls -ld {CONFIG_HOME} {SANDBOX_FILE}",
        f"{RUN_HELPER} status sandbox REALM",
        CHECK_LINE,
        f"{RUN_HELPER} refresh sandbox REALM",
        f"{RUN_HELPER} disconnect sandbox REALM",
        "security delete-generic-password -s brane-quickbooks -a sandbox-client",
        "secret-tool clear service brane-quickbooks account sandbox-client",
    }
)
# README.md's local install lines, which are not part of the skill's setup.
INSTALL_LINES = frozenset(
    {
        "export BRANESPACE_CORE=/absolute/path/to/branespace",
        "export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins",
        "export BRANESPACE_HOME=/absolute/path/to/existing-home",
        *(
            f'"$BRANESPACE_CORE/.venv/bin/branespace" plugins {verb} {PLUGIN_ID} '
            f'--home "$BRANESPACE_HOME"{roots}'
            for verb, roots in (
                ("install", ' --plugin-source-root "$BRANESPACE_PLUGINS"'),
                ("enable", ""),
                ("activate", ' --plugin-source-root "$BRANESPACE_PLUGINS"'),
            )
        ),
    }
)
# AGENTS.md's verification commands, its only fenced lines.
VERIFICATION_LINES = (
    'PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover'
    " -s tests -t .",
    '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
    "/usr/bin/python3 -B -m unittest tests.test_helper_session tests.test_setup.HelperPromiseTests",
)

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_languages(text: str) -> list[str]:
    """The language of every fenced block the fence parser recognises, "" when untagged."""
    return [lang for lang, _ in _FENCE.findall(text)]


def fence_markers(text: str) -> int:
    """Every line that opens or closes a fence, whether or not the parser recognises it."""
    return len(re.findall(r"^ *```", text, re.MULTILINE))


def without_fences(text: str) -> str:
    return _FENCE.sub("", text)


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path: Path) -> list[str]:
    """Every non-empty line of the sh blocks, without the indentation of a list item."""
    return [
        line.strip()
        for block in fenced_blocks(read_text(path), "sh")
        for line in block.splitlines()
        if line.strip()
    ]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def bullets(text: str) -> list[str]:
    """The top-level bullets of a list, each joined into one normalized line."""
    items: list[str] = []
    for line in text.splitlines():
        if line.startswith("- "):
            items.append(line[2:])
        elif line.startswith("  ") and items:
            items[-1] += " " + line.strip()
    return [normalized(item) for item in items]


def table_rows(text: str) -> list[str]:
    """Every line of a Markdown table."""
    return [line for line in text.splitlines() if line.startswith("|")]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def request(form: str, *, curl: str = "CURL", config: str = "CONFIG", body: str | None = None,
            **values: str) -> tuple[str, ...]:
    """A whole argument list for one form: each placeholder named in values (HOST, REALM,
    ENTITY, ID, STATEMENT, START, END, METHOD, RID) is replaced where it stands alone, as a URL
    segment or after a --url-query value's `=`; body replaces the body's placeholder."""
    head = (curl, *PREFIX[1:CONFIG_INDEX], config, *PREFIX[CONFIG_INDEX + 1 :])
    tail = []
    for argument in TAILS[form]:
        if argument.startswith("https://"):
            scheme, rest = argument.split("://", 1)
            argument = scheme + "://" + "/".join(values.get(part, part)
                                                 for part in rest.split("/"))
        elif "=" in argument and not argument.startswith("-"):
            name, value = argument.split("=", 1)
            argument = name + "=" + values.get(value, value)
        elif argument in BODY_NAMES.values() and body is not None:
            argument = body
        tail.append(argument)
    return (*head, *tail)


def real(form: str, *, env: str = "sandbox", body: str | None = None,
         **values: str) -> tuple[str, ...]:
    """A filled-in request for Alice's company in env, as the documents' examples show."""
    config = ALICE_SANDBOX if env == "sandbox" else ALICE_PRODUCTION
    values = {"HOST": HOSTS[env], "REALM": ALICE_REALM, **values}
    return request(form, curl="/usr/bin/curl", config=config, body=body, **values)


def query(statement: str, **values: str) -> tuple[str, ...]:
    """A filled-in QUERY request with the given statement."""
    return real("QUERY", STATEMENT=statement, **values)


def update_body(estimate: str = "177", sync: str = "2", **fields: object) -> str:
    """An UPDATE body in the documented key order, from keyword fields memo, note and expiry."""
    body: dict[str, object] = {"Id": estimate, "SyncToken": sync, "sparse": True}
    if "memo" in fields:
        body["CustomerMemo"] = {"value": fields.pop("memo")}
    if "note" in fields:
        body["PrivateNote"] = fields.pop("note")
    if "expiry" in fields:
        body["ExpirationDate"] = fields.pop("expiry")
    body.update(fields)
    return compact(body)


def line(item: str = "19", qty: str = "2", price: str = "125.00", amount: str = "250.00",
         description: str | None = None) -> str:
    """One create line, with numbers written exactly as given."""
    text = f'{{"DetailType":"SalesItemLineDetail","Amount":{amount},'
    if description is not None:
        text += '"Description":' + json.dumps(description) + ","
    return (text + f'"SalesItemLineDetail":{{"ItemRef":{{"value":"{item}"}},"Qty":{qty},'
            f'"UnitPrice":{price}}}}}')


def create_body(lines: list[str] | None = None, customer: str = "58", date: str = "2026-10-15",
                expiry: str | None = None, memo: str | None = None, rid: str = EXAMPLE_RID,
                note: str | None = None) -> str:
    """A CREATE body in the documented key order; the note follows the marker."""
    text = f'{{"CustomerRef":{{"value":"{customer}"}},"TxnDate":"{date}"'
    if expiry is not None:
        text += f',"ExpirationDate":"{expiry}"'
    text += ',"Line":[' + ",".join(lines if lines is not None else [line()]) + "]"
    if memo is not None:
        text += ',"CustomerMemo":{"value":' + json.dumps(memo) + "}"
    marker = f"[brane {rid}]" + ("" if note is None else " " + note)
    return text + ',"PrivateNote":' + json.dumps(marker) + "}"


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, hosts, schemes and body keys outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "-H", "--url-query", "--json", "--version",
    }
)
# Body keys the skill never sends, counted where a document names them as code.
FORBIDDEN_KEYS = frozenset(
    {"EmailStatus", "BillEmail", "TaxCodeRef", "TxnTaxDetail", "ProjectRef",
     "GlobalTaxCalculation", "sendTo"}
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# Routes the skill never uses: sending, PDFs, attachments, batches, change data capture, deletes
# and voids, and the detail and aging reports.
_ROUTE = re.compile(
    r"/(?:send|pdf|upload|download|attachable|batch|cdc)(?![\w-])"
    r"|operation=(?:delete|void)"
    r"|(?:GeneralLedger|TransactionList\w*|\w+Detail|AgedReceivables|AgedPayables"
    r"|JournalReport)(?![\w-])"
)
# Every Intuit host but the two API hosts, and other schemes.
_HOST = re.compile(r"(?<![\w.-])(?:[\w-]+\.)*intuit\.com\b")
_API_HOSTS = frozenset({SANDBOX_HOST, PRODUCTION_HOST})
_SCHEME = re.compile(
    r"(?<![\w.+-])(?:(?:file|ftp|gopher|dict|ldap|telnet|imaps?|smtps?|pop3s?)://"
    r"|data:|http://)"
)
_AT_FILE = re.compile(
    r"(?:-H|--header|--json|-d|--data[a-z-]*|-T|-F|-K|--config|--variable|--url-query)"
    r"\s+[A-Za-z_]*@"
)
_CODE_SPAN = re.compile(r'`"?([A-Za-z][A-Za-z0-9_.-]*)"?`')


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, hosts, schemes and body keys outside fences.

    `command -v` is a shell command the user runs in their own terminal, not a curl option.
    """
    prose = without_fences(text).replace("command -v", "command")
    counted: Counter = Counter()
    for option in _OPTION.findall(prose):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for match in _ROUTE.finditer(prose):
        counted[match.group(0)] += 1
    for match in _HOST.finditer(prose):
        if match.group(0) not in _API_HOSTS:
            counted[match.group(0)] += 1
    for match in _SCHEME.finditer(prose):
        counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(prose):
        counted["@file"] += 1
    for name in _CODE_SPAN.findall(prose):
        if name in FORBIDDEN_KEYS:
            counted["`" + name + "`"] += 1
    return counted
