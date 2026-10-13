"""Field lists, fixed requests, bounded projections and coverage of the Branespace asana skill.

asana_rest.py loads this module by explicit path after its prefix checks; it is never run alone or
imported through the import path. Stdlib only, Python 3.9+. A projection raises ValueError,
KeyError or TypeError on a reply it refuses; a cut text adds its field name to the "cut" list.
"""

import hashlib
import json
import math
import re

PAGE_SIZE, MAX_ENTRIES, MAX_SHORT, MAX_OFFSET, MAX_RETRY_AFTER = 25, 100, 64, 8192, 86400
MAX_NAME, MAX_PROJECT_NOTES, MAX_TASK_NOTES, MAX_STORY_TEXT = 500, 8000, 20000, 10000
MAX_FIELD_VALUE, MAX_FILE_NAME, TEXT_PREVIEW_BYTES = 1500, 255, 16000
TEXT_EXTENSIONS = ("txt", "md", "csv", "json", "log")

# The kick-start's field lists, without email or html_*; project rows drop notes; attachments add size.
USER_FIELDS = "gid,resource_type,name"
WORKSPACE_FIELDS = "gid,resource_type,name,is_organization"
PROJECT_LIST_FIELDS = "gid,resource_type,name,archived,modified_at,workspace.gid,workspace.name"
PROJECT_LIST_FIELDS += ",default_view"
PROJECT_FIELDS = PROJECT_LIST_FIELDS + ",notes"
PROJECT_ACCESS_FIELDS = "gid,resource_type,name,archived,workspace.gid"
SECTION_FIELDS = "gid,resource_type,name,project.gid,project.name"
TASK_LIST_FIELDS = "gid,resource_type,name,completed,due_on,due_at,modified_at,resource_subtype"
TASK_LIST_FIELDS += ",workspace.gid,workspace.name,assignee.gid,assignee.name,parent.gid"
TASK_LIST_FIELDS += ",parent.name,memberships.project.gid,memberships.project.name"
TASK_LIST_FIELDS += ",memberships.section.gid,memberships.section.name"
TASK_FIELDS = TASK_LIST_FIELDS + ",notes,start_on,start_at,num_subtasks,custom_fields.gid"
TASK_FIELDS += ",custom_fields.name,custom_fields.resource_subtype,custom_fields.display_value"
STORY_FIELDS = "gid,resource_type,resource_subtype,text,created_at,created_by.gid"
STORY_FIELDS += ",created_by.name,target.gid,target.resource_type"
ATTACHMENT_FIELDS = "gid,resource_type,name,resource_subtype,host,created_at,size,parent.gid"
ATTACHMENT_FIELDS += ",parent.resource_type"
DOWNLOAD_FIELDS = ATTACHMENT_FIELDS + ",download_url"
FIELD_LISTS = (USER_FIELDS, WORKSPACE_FIELDS, PROJECT_LIST_FIELDS, PROJECT_FIELDS)
FIELD_LISTS += (PROJECT_ACCESS_FIELDS, SECTION_FIELDS, TASK_LIST_FIELDS, TASK_FIELDS)
FIELD_LISTS += (STORY_FIELDS, ATTACHMENT_FIELDS, DOWNLOAD_FIELDS)
# The task fields a stamp covers (the kick-start's evidence keys, model.py:103-106).
EVIDENCE = ("gid", "name", "notes", "completed", "due_on", "due_at", "start_on", "start_at")
EVIDENCE += ("modified_at", "resource_subtype", "workspace", "parent", "assignee", "memberships")
EVIDENCE += ("custom_fields",)

# The kick-start's GET routes without /sections/ID and /stories/ID; its query keys plus two filters.
_ID = "[A-Za-z0-9_-]{1,128}"
_GID = re.compile(_ID)
ROUTES = ("/users/me", "/workspaces", "/workspaces/ID/projects", "/projects/ID")
ROUTES += ("/projects/ID/(sections|tasks)", "/tasks/ID", "/tasks/ID/(subtasks|stories)")
ROUTES += ("/attachments", "/attachments/ID")
_ROUTES = tuple(re.compile(route.replace("ID", _ID)) for route in ROUTES)
QUERY_KEYS = ("opt_fields", "limit", "archived", "completed_since", "parent", "resource_subtype")
QUERY_KEYS += ("sort_ascending", "offset")
FIXED_QUERY = {"limit": "25", "archived": "false", "completed_since": "now"}
FIXED_QUERY.update(resource_subtype="comment_added", sort_ascending="false")
# Per listing: path (ID is the target), fields, and the key of its parent's header.
LISTINGS = {"workspaces": ("/workspaces", WORKSPACE_FIELDS, None)}
LISTINGS["projects"] = ("/workspaces/ID/projects", PROJECT_LIST_FIELDS, "workspace")
LISTINGS["sections"] = ("/projects/ID/sections", SECTION_FIELDS, "project")
LISTINGS["tasks"] = ("/projects/ID/tasks", TASK_LIST_FIELDS, "project")
LISTINGS["subtasks"] = ("/tasks/ID/subtasks", TASK_LIST_FIELDS, "task")
LISTINGS["stories"] = ("/tasks/ID/stories", STORY_FIELDS, "task")
LISTINGS["attachments"] = ("/attachments", ATTACHMENT_FIELDS, "task")
WITHHOLDING = ("workspaces", "projects", "subtasks")
# The signed continuation: offset, digests, filter, target, command, kind, order, page, ...
NEXT_KEYS = ("a", "d", "f", "g", "k", "n", "o", "p", "t", "v", "y")
_DIGEST = re.compile("[0-9a-f]{12}")

_WINDOW = " At most 25 per page, pages 1 to 10 only; pages are not a consistent snapshot."
COVERAGE = {
    "workspaces": "One window of the workspaces this credential can see.WINDOW Workspaces outside"
    " the policy are only counted in withheld. Absence is not deletion.",
    "projects": "One window of non-archived projects in one workspace.WINDOW Asana warns that this"
    " listing may time out for large domains. Projects outside the policy are only counted in"
    " withheld. Absence is not deletion.",
    "project": "One project as Asana reports it now.",
    "sections": "One window of the project's sections, in Asana's order.WINDOW",
    "tasks": "One window of the project's tasks, in Asana's order.WINDOW A task can be in several"
    " projects; filters apply only to these rows; absence is not deletion.",
    "task": "One task as Asana reports it now. Its custom fields can come from projects inherited"
    " through parent tasks, outside the allowlist; other memberships are only counted.",
    "subtasks": "One level only, no recursion.WINDOW Subtasks without a direct membership in an"
    " allowed project are only counted in withheld.",
    "stories": "One window of the task's comments and activity, oldest first.WINDOW A story is a"
    " comment or activity by Asana's subtype, never by its text.",
    "attachments": "One window of the task's attachments, metadata only.WINDOW No download"
    " address is printed.",
    "attachment-text": "The first 16,000 bytes of one native text attachment, as UTF-8 with"
    " replacement characters; task and attachment were read again and had not changed.",
}
COVERAGE = {key: value.replace("WINDOW", _WINDOW) for key, value in COVERAGE.items()}
NEWEST = " These are the newest among the stories Asana ordered; on a very large activity"
NEWEST += " feed Asana may truncate the feed before ordering, so the true newest stories can be"
NEWEST += " missing."
COMMENTS_ONLY = " Comments only: any other story refuses the whole reply."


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


def digest(value):
    """SHA-256 of canonical JSON: sorted keys, no spaces, ASCII escapes."""
    canonical = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def is_gid(value):
    """An opaque Asana id: 1 to 128 letters, digits, underscores or hyphens (the kick-start's)."""
    return isinstance(value, str) and _GID.fullmatch(value) is not None


def query_ok(path, query):
    """Whether a GET path and its ordered query belong to the fixed set."""
    order = [QUERY_KEYS.index(key) if key in QUERY_KEYS else -1 for key, _ in query]
    ok = order[:1] == [0] and order == sorted(set(order))
    ok = ok and any(route.fullmatch(path) for route in _ROUTES)
    for key, value in query:
        if key == "opt_fields":
            ok = ok and value in FIELD_LISTS
        elif key in FIXED_QUERY:
            ok = ok and value == FIXED_QUERY[key]
        else:
            ok = ok and (is_gid(value) if key == "parent" else isinstance(value, str))
    return ok


def retry_after(value):
    """Retry-After as whole seconds from 1 to 86,400, rounded up; anything else is None."""
    if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6})?", value) or float(value) <= 0:
        return None
    seconds = math.ceil(float(value))
    return seconds if seconds <= MAX_RETRY_AFTER else None


def counts(workspaces, projects):
    """The policy counts and the project scope: all projects when the project list is empty."""
    scope = "listed" if projects else "all"
    return {"workspaces": len(workspaces), "projects": len(projects)}, scope


def offset_digest(offset):
    """The first 12 hex of the SHA-256 of an Asana offset, kept to detect a repeated offset."""
    return hashlib.sha256(offset.encode("utf-8", "surrogatepass")).hexdigest()[:12]


def fresh_state(command, target, options, policy):
    state = dict.fromkeys(NEXT_KEYS)
    state.update(v=1, k=command, p=1, d=[], y=policy, g=target)
    state.update(f=options.get("filter"), n=options.get("kind"), o=options.get("order"))
    return state


def state_ok(state, command, page_number):
    """Whether a decoded continuation has exactly the shape its command issues."""
    if not isinstance(state, dict) or sorted(state) != list(NEXT_KEYS) or state["v"] != 1:
        return False
    ok = state["k"] == command and type(state["p"]) is int and state["p"] == page_number
    ok = ok and type(state["t"]) is int and isinstance(state["a"], str) and bool(state["a"])
    ok = ok and isinstance(state["d"], list) and len(state["d"]) == state["p"] - 2
    ok = ok and all(isinstance(item, str) and _DIGEST.fullmatch(item) for item in state["d"])
    ok = ok and (state["g"] is None if command == "workspaces" else is_gid(state["g"]))
    ok = ok and state["f"] in ((None, "incomplete") if command == "tasks" else (None,))
    ok = ok and state["n"] in ((None, "comments") if command == "stories" else (None,))
    return ok and state["o"] in ((None, "newest") if command == "stories" else (None,))


def listing_query(command, state, offset):
    """The ordered query of one page: fields, the page size, the fixed filters, then the offset."""
    query = [("opt_fields", LISTINGS[command][1]), ("limit", str(PAGE_SIZE))]
    if command == "projects":
        query.append(("archived", "false"))
    if state["f"]:
        query.append(("completed_since", "now"))
    if command == "attachments":
        query.append(("parent", state["g"]))
    if state["n"]:
        query.append(("resource_subtype", "comment_added"))
    if state["o"]:
        query.append(("sort_ascending", "false"))
    return query + ([("offset", offset)] if offset else [])


def text(owner, key, value, maximum):
    """Set owner[key] to a string or None; a longer string is cut and the cut is listed."""
    if value is not None and not isinstance(value, str):
        raise ValueError(key)
    if value is not None and len(value) > maximum:
        value = value[:maximum]
        owner.setdefault("cut", []).append(key)
    owner[key] = value
    return owner


def short(value):
    """A short string such as a date, a subtype or a host, never cut, or None."""
    if value is not None and (not isinstance(value, str) or len(value) > MAX_SHORT):
        raise ValueError("short")
    return value


def _kind(raw, kind):
    if not isinstance(raw, dict) or raw.get("resource_type") != kind:
        raise ValueError("resource_type")
    return ref(raw, True)


def ref(raw, required=False):
    """A related object as gid and name, or None."""
    if raw is None and not required:
        return None
    if not isinstance(raw, dict):
        raise ValueError("reference")
    if not is_gid(raw["gid"]):
        raise ValueError("gid")
    return text({"gid": raw["gid"]}, "name", raw.get("name"), MAX_NAME)


def _entries(value):
    ok = isinstance(value, list) and len(value) <= MAX_ENTRIES
    if not ok or not all(isinstance(item, dict) for item in value):
        raise ValueError("entries")
    return value


def single(value):
    """The data object of a single-object reply."""
    if not isinstance(value["data"], dict):
        raise ValueError("data")
    return value["data"]


def page(value):
    """Return (rows, offset or None) of a page of at most 25; next_page.uri is never read."""
    rows, more = value["data"], value["next_page"]
    ok = isinstance(rows, list) and len(rows) <= PAGE_SIZE
    if not ok or not all(isinstance(row, dict) for row in rows):
        raise ValueError("data")
    if more is None:
        return rows, None
    offset = more["offset"] if isinstance(more, dict) else None
    if not isinstance(offset, str) or not 1 <= len(offset) <= MAX_OFFSET:
        raise ValueError("offset")
    if any(ord(character) < 32 or ord(character) == 127 for character in offset):
        raise ValueError("offset")
    return rows, offset


def user(raw):
    return _kind(raw, "user")


def workspace(raw):
    row = _kind(raw, "workspace")
    row["organization"] = raw.get("is_organization") is True
    return row


def project(raw, notes=False):
    row = _kind(raw, "project")
    if type(raw["archived"]) is not bool:
        raise ValueError("archived")
    row.update(archived=raw["archived"], workspace=ref(raw["workspace"], True))
    row.update(modified_at=short(raw.get("modified_at")), view=short(raw.get("default_view")))
    return text(row, "notes", raw.get("notes"), MAX_PROJECT_NOTES) if notes else row


def section(raw, project_gid):
    row = _kind(raw, "section")
    if ref(raw["project"], True)["gid"] != project_gid:
        raise ValueError("a section of another project")
    return row


def _custom_field(raw):
    entry = ref(raw, True)
    entry["type"] = short(raw.get("resource_subtype"))
    return text(entry, "value", raw.get("display_value"), MAX_FIELD_VALUE)


def task(raw, allowed, full=False):
    """A task: direct memberships in allowed projects in full, others only counted (an empty
    allowed set allows all); a full task adds notes, custom fields and the stamp."""
    row = _kind(raw, "task")
    if type(raw["completed"]) is not bool:
        raise ValueError("completed")
    row.update(completed=raw["completed"], workspace=ref(raw["workspace"], True))
    row.update(subtype=short(raw.get("resource_subtype")), due_on=short(raw.get("due_on")))
    row.update(modified_at=short(raw.get("modified_at")), due_at=short(raw.get("due_at")))
    row.update(assignee=ref(raw.get("assignee")), parent=ref(raw.get("parent")))
    shown, outside = [], 0
    for item in _entries(raw["memberships"]):
        entry = {"project": ref(item["project"], True), "section": ref(item.get("section"))}
        if allowed and entry["project"]["gid"] not in allowed:
            outside += 1
        else:
            shown.append(entry)
    row.update(memberships=shown, memberships_outside=outside)
    if not full:
        return row
    subtasks = raw.get("num_subtasks")
    bad = subtasks is not None and (type(subtasks) is not int or subtasks < 0)
    if bad or not isinstance(raw["notes"], str) or not row["modified_at"]:
        raise ValueError("a full task without notes")
    text(row, "notes", raw["notes"], MAX_TASK_NOTES)
    row.update(start_on=short(raw.get("start_on")), start_at=short(raw.get("start_at")))
    row["num_subtasks"] = subtasks
    fields = _entries(raw.get("custom_fields", []))
    row["custom_fields"] = [_custom_field(field) for field in fields]
    row["stamp"] = digest({key: raw.get(key) for key in EVIDENCE})
    return row


def task_allowed(row, workspaces, projects):
    """The kick-start's rule: an allowed workspace and, for a project allowlist, one direct
    membership in it; inherited membership is never inferred."""
    return row["workspace"]["gid"] in workspaces and (not projects or bool(row["memberships"]))


def head(row):
    """The gid and name of a parent object, with its cut list when the name was cut."""
    cut = {"cut": ["name"]} if "name" in row.get("cut", ()) else {}
    return dict(gid=row["gid"], name=row["name"], **cut)


def _target(raw, task_gid):
    if not isinstance(raw, dict) or (raw.get("resource_type"), raw.get("gid")) != (
        "task",
        task_gid,
    ):
        raise ValueError("another task")


def story(raw, task_gid):
    """A comment or activity by Asana's story subtype; the text is never parsed to classify."""
    row = {"gid": _kind(raw, "story")["gid"], "subtype": short(raw.get("resource_subtype"))}
    _target(raw["target"], task_gid)
    row["kind"] = "comment" if row["subtype"] == "comment_added" else "activity"
    text(row, "text", raw.get("text"), MAX_STORY_TEXT)
    row.update(created_at=short(raw.get("created_at")), author=ref(raw.get("created_by")))
    return row


def attachment(raw, task_gid):
    """Return (row, stamp) of an attachment of this task; no download address is kept."""
    _kind(raw, "attachment")
    _target(raw["parent"], task_gid)
    name, size = raw.get("name"), raw.get("size")
    if not isinstance(name, str) or (size is not None and (type(size) is not int or size < 0)):
        raise ValueError("attachment")
    host = short(raw.get("resource_subtype") or raw.get("host"))
    row = text({"gid": raw["gid"]}, "name", name, MAX_FILE_NAME)
    row.update(host=host, created_at=short(raw.get("created_at")), size=size)
    stem, dot, extension = name.rpartition(".")
    readable = bool(dot and stem) and extension.lower() in TEXT_EXTENSIONS
    row["text_readable"] = host == "asana" and bool(row["created_at"]) and readable
    return row, digest([row["gid"], task_gid, name, host, row["created_at"]])


def rows(command, state, workspaces, projects, space, raw_rows):
    """Return (rows, withheld) of one page; an integrity fault refuses the whole page. workspaces
    is None only for the setup listing without a policy."""
    shown, withheld, target = [], 0, state["g"]
    for raw in raw_rows:
        hidden = False
        if command == "workspaces":
            row = workspace(raw)
            hidden = workspaces is not None and row["gid"] not in workspaces
        elif command == "projects":
            row = project(raw)
            if row["workspace"]["gid"] != target:
                raise ValueError("a project of another workspace")
            hidden = bool(projects) and row["gid"] not in projects
        elif command == "sections":
            row = section(raw, target)
        elif command == "stories":
            row = story(raw, target)
            if state["n"] and row["kind"] != "comment":
                raise ValueError("an activity story under --kind=comments")
        elif command == "attachments":
            row = attachment(raw, target)[0]
        else:
            row = task(raw, projects)
            listed = any(item["project"]["gid"] == target for item in row["memberships"])
            if command == "tasks" and (row["workspace"]["gid"] != space or not listed):
                raise ValueError("a task row without the listed project")
            if command == "subtasks" and (row["parent"] or {}).get("gid") != target:
                raise ValueError("a subtask of another parent")
            hidden = command == "subtasks" and not task_allowed(row, workspaces, projects)
        if command in ("workspaces", "projects"):
            row["allowed"] = workspaces is not None
        withheld += hidden
        if not hidden:
            shown.append(row)
    return shown, withheld


def listing_data(command, state, header, pages):
    """Return (data, coverage) of a listing from its pages of (rows, withheld)."""
    data = {} if header is None else {LISTINGS[command][2]: header}
    if command == "tasks":
        data["filter"] = state["f"]
    if command == "stories":
        data.update(kind=state["n"], order=state["o"])
    data["rows"] = [row for page_rows, _ in pages for row in page_rows]
    if command in WITHHOLDING:
        data["withheld"] = sum(held for _, held in pages)
    data.update(page=state["p"], pages_fetched=len(pages))
    coverage = COVERAGE[command] + (COMMENTS_ONLY if state["n"] else "")
    newest = coverage.replace("oldest first", "newest first") + NEWEST
    return data, newest if state["o"] else coverage


def fit(envelope, owners, budget, size):
    """Cut texts and drop items from the end, owner by owner, until size(envelope) fits."""
    data = envelope["data"]
    for owner, key in owners:
        items = owner[key]
        if size(envelope) <= budget or not items:
            continue
        envelope["truncated"], omitted = True, data.setdefault("omitted", {})
        low, high = 0, len(items)
        while low < high:
            middle = (low + high + 1) // 2
            owner[key], omitted[key] = items[:middle], len(items) - middle
            low, high = (middle, high) if size(envelope) <= budget else (low, middle - 1)
        owner[key], omitted[key] = items[:low], len(items) - low
    return envelope
