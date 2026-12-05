"""Invented catalog, schemas, records and fake secrets for the mailopoly skill tests.

Every tool, description, schema and value here is invented: no real Mailopoly content is used
anywhere. Every secret is an obviously fake placeholder with a distinctive tail, never in a real
token shape, so that a leaked fragment is detectable. Python 3.9 or later, standard library only.
"""

from __future__ import annotations

import copy

# Distinctive tails, so that even a few leaked characters of a secret are detectable.
TAILS = ("QzXvKpWmRjNy", "HbTsLqWcVnMd", "PkGzRfXyJuWe", "ZrBnQmTkVyXc", "JwLtFsHqDgCb")
TAILS += ("MvNxBqZrTkWp", "GtRwYzKcVbNq", "DfHjLqSxZcVm")
FAKE_CLIENT_ID = "fake-public-client-id-for-tests-" + TAILS[3]
FAKE_REFRESH = "fake-refresh-token-for-tests-only-" + TAILS[1]
FAKE_ROTATED = "fake-rotated-refresh-for-tests-" + TAILS[2]
FAKE_ACCESS = "fake-access-token-for-tests-only-" + TAILS[4]
FAKE_FRESH = "fake-fresh-access-token-for-tests-" + TAILS[5]
FAKE_SESSION = "fake-mcp-session-id-for-tests-" + TAILS[0]
FAKE_CODE = "fake-authorization-code-" + TAILS[6]
FAKE_SECRET = "fake-client-secret-never-accepted-" + TAILS[7]
FAKE_KEY = "a5" * 28 + "0f1e2d3c"
GENERATION, OTHER_GENERATION = "0123456789abcdef", "fedcba9876543210"
WALL = 1790000000  # 2026-09-21T14:13:20Z
TURNS = ("11111111-2222-4333-8444-555555555555", "66666666-7777-4888-8999-aaaaaaaaaaaa")
SKILL_FOLDER = "skill-" + "0123456789abcdef" * 2
ISSUER = "https://fastapi.prod.aws.mailopoly.com"
REDIRECT = "http://127.0.0.1:41735/callback"
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}


def utc(epoch):
    import time

    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def client_record(client_id=FAKE_CLIENT_ID, **fields):
    value = {
        "schema": "branespace.skill.mailopoly.client.v1",
        "issuer": ISSUER,
        "client_id": client_id,
    }
    value.update(redirect_uri=REDIRECT, registered=utc(WALL - 86400))
    value.update(fields)
    return value


def token_record(access=FAKE_ACCESS, expires_at=WALL + 3600, scopes=("read", "write"), **fields):
    """A saved sign-in: by default a cached access token that outlives a command by an hour."""
    value = {"schema": "branespace.skill.mailopoly.token.v1", "client_id": FAKE_CLIENT_ID}
    value.update(refresh_token=FAKE_REFRESH, access_token=access, expires_at=expires_at)
    value.update(scopes=sorted(scopes), scope_source="granted", send_unticked=None)
    value.update(generation=GENERATION, signed_in=utc(WALL - 86400))
    if access is None:
        value["expires_at"] = None
    value.update(fields)
    return value


def requested_record(**fields):
    """A sign-in whose token reply named no scope, with the user's typed statement."""
    return token_record(scope_source="requested", send_unticked=utc(WALL - 86400), **fields)


def nullable(kind, title, default=None):
    """A Pydantic-shaped optional field: anyOf the type and null, a default and a title."""
    return {"anyOf": [{"type": kind}, {"type": "null"}], "default": default, "title": title}


def schema(name, properties=None, required=(), **extra):
    value = {"properties": dict(properties or {}), "title": name + "Arguments", "type": "object"}
    if required:
        value["required"] = list(required)
    value.update(extra)
    return value


def tool(name, description, properties=None, required=(), annotations=READ_ONLY, **extra):
    """One invented tools/list element."""
    value = {
        "name": name,
        "description": description,
        "inputSchema": schema(name, properties, required),
    }
    if annotations is not None:
        value["annotations"] = dict(annotations)
    value.update(extra)
    return value


RECIPIENT = {
    "properties": {
        "email": {"title": "Email", "type": "string"},
        "name": nullable("string", "Name"),
    },
    "required": ["email"],
    "title": "Recipient",
    "type": "object",
}


def save_draft(description="Save an email draft to Mailopoly for the user to review.", **extra):
    properties = {
        "to": {"items": {"$ref": "#/$defs/Recipient"}, "title": "To", "type": "array"},
        "subject": nullable("string", "Subject"),
        "body": {"title": "Body", "type": "string", "maxLength": 3000},
        "reply_to_email_id": nullable("string", "Reply To Email Id"),
    }
    value = tool("save_draft", description, properties, ("body",), {"destructiveHint": False})
    value["inputSchema"]["$defs"] = {"Recipient": copy.deepcopy(RECIPIENT)}
    value["outputSchema"] = {
        "properties": {
            "draft_id": {"title": "Draft Id", "type": "string"},
            "status": {"type": "string"},
        },
        "required": ["draft_id"],
        "type": "object",
    }
    value.update(extra)
    return value


def search_emails(
    description="Search every connected inbox by sender, date, topic or phrase.", **extra
):
    folders = {
        "anyOf": [
            {"enum": ["inbox", "sent", "spam", "trash", "archive"], "type": "string"},
            {"type": "null"},
        ]
    }
    properties = {
        "query": nullable("string", "Query"),
        "folder": dict(folders, default=None, title="Folder"),
        "limit": {"default": 20, "maximum": 50, "minimum": 1, "title": "Limit", "type": "integer"},
        "sent_after": nullable("string", "Sent After"),
    }
    value = tool("search_emails", description, properties)
    value["outputSchema"] = {
        "properties": {
            "emails": {"items": {}, "type": "array"},
            "next_cursor": nullable("string", "Next Cursor"),
        },
        "type": "object",
    }
    value.update(extra)
    return value


def get_email(**extra):
    value = tool(
        "get_email",
        "Get one email with its body, attachments and suggested replies.",
        {"email_id": {"title": "Email Id", "type": "string"}},
        ("email_id",),
    )
    value.update(extra)
    return value


def catalog():
    """The invented catalog of 18 tools, in the order a server lists them."""
    return [
        search_emails(),
        get_email(),
        tool(
            "list_drafts",
            "List the drafts saved in Mailopoly.",
            {"limit": nullable("integer", "Limit")},
        ),
        tool(
            "get_draft",
            "Get one draft by its ID.",
            {"draft_id": {"title": "Draft Id", "type": "string"}},
            ("draft_id",),
        ),
        save_draft(),
        tool(
            "send_email",
            "Send an email as the user.",
            {"body": {"type": "string"}},
            annotations=None,
        ),
        tool(
            "hide_emails",
            "Hide emails from the feed.",
            {"email_ids": {"items": {"type": "string"}, "type": "array"}},
            annotations=None,
        ),
        tool("identify_agent", "Identify this agent to the Switchboard.", annotations=None),
        tool("next_nudge", "The next nudge for the user."),
        tool(
            "find_by_pattern",
            "Find emails whose subject holds a phrase.",
            {"pattern": {"title": "Pattern", "type": "string"}},
        ),
        tool(
            "search_regex",
            "Search with a regular expression.",
            {"q": {"pattern": "^[a-z]+$", "type": "string"}},
        ),
        tool("get_broken", "Get a broken thing.", execution="x"),
        tool("get_report", "Get a long report.", execution={"taskSupport": "required"}),
        tool(
            "get_danger",
            "Get a dangerous thing.",
            annotations={"readOnlyHint": True, "destructiveHint": True},
        ),
        tool("get_cyrillic", "Get one " + chr(0x0435) + "mail."),
        tool("get_escape", "Get one email." + chr(0x1B) + "[2J"),
        tool(
            "list_events",
            "List calendar events in a date range.",
            {"start": {"type": "string"}, "end": {"type": "string"}},
            annotations=None,
        ),
        tool(
            "list_invoices",
            "List invoices with amounts, due dates and paid status.",
            annotations={"destructiveHint": False},
        ),
    ]


def find(tools, name):
    return [item for item in tools if item.get("name") == name][0]


# The documents' pinned facts, which the package, script and document tests share.
# README.md labels of the nine pinned digests.
DIGEST_LABELS = {
    "Read": "mailopoly_read.py",
    "Review": "mailopoly_review.py",
    "Draft": "mailopoly_draft.py",
}
DIGEST_LABELS.update(
    Model="mailopoly_model.py", Admit="mailopoly_admit.py", Schema="mailopoly_schema.py"
)
DIGEST_LABELS.update(Store="mailopoly_store.py", Wire="mailopoly_wire.py")
DIGEST_LABELS["Sign-in"] = "mailopoly_signin.py"
PREFIX, EXECUTABLE, WORK_DIR = ("/usr/bin/python3", "-I", "-S", "-B"), "/usr/bin/env", "WORK_DIR"
# SKILL.md's allowed object (6.3); commands.md shows each as a full request.
TAILS_ALLOWED = {
    "check setup": ("check",),
    "list the tools": ("tools",),
    "one tool": ("describe", "--tool=TOOL"),
    "read": ("read", "--tool=TOOL", "--args=ARGS"),
    "review a draft": ("review", "--tool=TOOL", "--args=ARGS"),
    "draft receipts": ("receipts",),
    "check one draft or uncertain read": ("reconcile", "--receipt=RECEIPT_ID"),
    "save the agreed draft": (
        "draft",
        "--tool=TOOL",
        "--expect=STAMP",
        "--confirm=CODE",
        "--args=ARGS",
    ),
}
SCRIPT_OF = dict.fromkeys(("check", "tools", "describe", "read"), "mailopoly_read.py")
SCRIPT_OF.update(
    dict.fromkeys(("review", "receipts", "reconcile"), "mailopoly_review.py"),
    draft="mailopoly_draft.py",
)
USER_WORDS = {
    "mailopoly_read.py": ("sign-in", "activate", "deactivate"),
    "mailopoly_draft.py": ("resolve",),
}
SAMPLES = {"TOOL": "search_emails", "ARGS": '{"query":"invoice"}', "RECEIPT_ID": "0123456789abcdef"}
SAMPLES.update(STAMP="d-" + "0" * 32, CODE="ABCDEFGHJK")
RELEASE_STATUS = (
    "Install a signed release through the [Branespace Registry]"
    "(https://registry.branespace.ai/plugins), or use a local source folder for development."
)
D3_STATEMENTS = (
    "Mailopoly processes every email with AI from several providers, with no opt-out, and says it"
    " does not train AI on your email.",
    "Mailopoly stores and processes mail primarily on Amazon Web Services in Sydney, Australia, with"
    " some supporting services in the United States; its AI requests run in the United States and"
    " in other locations its providers choose.",
    "Mailopoly is a young service, and its security claims are inconsistent.",
    "You choose Mailopoly yourself. This skill works with Mailopoly. It is not made or endorsed by"
    " Mailopoly.",
    "Everything a command prints goes to the Agent's model provider.",
    "Not yet run against a live Mailopoly account.",
)
RESIDUAL_RISK = (
    "With one read-and-write sign-in, a read tool that secretly writes is caught only by its wording"
    " and schema: this skill refuses tools whose words, as its fixed lists and grammar read them, say"
    " they hide, archive, delete, move, mark, flag or label mail, manage mailboxes, register agents,"
    " run wake scripts or send; other wording passes, and Mailopoly's own scope check cannot stop"
    " the rest."
)
PLATFORM_PHRASES = (
    "Core's computer resource runs on macOS, Linux and Windows",
    "on Windows a conversation may run only Windows PowerShell commands",
    "On Linux the skill is untested",
    "Core's Linux computer resource starts only where",
    "starts only where Branespace runs on a Python build it has verified",
)
# Platform claims that Core no longer bears out; no user-facing document may make them.
STALE_PLATFORM_PHRASES = (
    "container runtime",
    "No other Linux system has Core's computer resource",
    "the skill loads",
)
OK_KEYS = sorted(
    ["calls", "command", "coverage", "data", "exit", "schema", "status", "truncated", "untrusted"]
)
ERROR_KEYS = sorted(
    ["calls", "command", "error", "exit", "schema", "status", "truncated", "untrusted"]
)
_HTTP = ("request_refused", "unauthorized", "token_rejected", "forbidden", "mailopoly_unavailable")
_HTTP += (
    "session_expired",
    "rate_limited",
    "refresh_refused",
    "signin_refused",
    "registration_refused",
)
ERROR_EXTRAS = {code: {"http_status"} for code in _HTTP + ("outcome_unknown",)}
ERROR_EXTRAS["bad_arguments"] = {"option", "rule", "keyword", "at"}
ERROR_EXTRAS.update(unexpected_environment={"variable"}, metadata_changed={"field"})
ERROR_EXTRAS.update(scope_missing={"scope"}, scope_excess={"scopes"}, tool_refused={"reasons"})
ERROR_EXTRAS.update(
    protocol_unsupported={"version"}, rpc_error={"rpc_code"}, protocol_error={"rpc_code"}
)
ERROR_EXTRAS["outcome_unknown"] |= {"rpc_code", "tool_error", "receipt"}
for _code in ("refresh_refused", "signin_refused", "registration_refused"):
    ERROR_EXTRAS[_code] |= {"oauth_error"}
ERROR_EXTRAS["rate_limited"] |= {"retry_after_seconds"}
ERROR_EXTRAS.update(
    cooldown_active={"retry_after_seconds"}, duplicate={"receipts"}, calls_blocked={"receipts"}
)
for _code in ("accepted_unverified", "receipt_not_finalized", "not_sent"):
    ERROR_EXTRAS[_code] = {"receipt"}
ERROR_EXTRAS.update(daily_cap_reached={"drafts_today", "daily_cap"}, internal_error={"type"})
ERROR_EXTRAS["credential_reflected"] = {"credential", "marker_written", "receipt", "receipt_state"}
ERROR_EXTRAS["token_rejected"] |= {"cache_cleared"}
ENDPOINTS = {
    "POST /mcp-server/",
    "DELETE /mcp-server/",
    "POST /mcp/oauth/token",
    "POST /mcp/oauth/register",
}
ENDPOINTS |= {
    "GET /.well-known/oauth-protected-resource/mcp-server",
    "GET /.well-known/oauth-authorization-server",
}
