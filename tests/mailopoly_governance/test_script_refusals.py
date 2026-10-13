"""The refusal list of design 8.3 through ADMIT.descriptor and ADMIT.admission: R0 to R10, the 49
names, the other vectors, the admission test set case by case with the reasons of
P2/refusal_rules_21.out.txt, form classes and table counts, the action grammar, the reply
exceptions, R9's filters and folder sets, schema text of both categories, outputSchema never
matched, R6 over every text, R7 for reads only, R8 only while the scope is requested, and the
tokenizer. Every description and schema here is invented; only tool names are Mailopoly's.
"""

from __future__ import annotations

from mailopoly_harness.support import ScriptTestCase, load

ADMIT, SCHEMAS = load("read").ADMIT, load("read").SCHEMAS

# The admission test set of 8.3 (ID|category|name|description|properties|reasons); read tools carry
# readOnlyHint true, "draft+r" is a draft tool while scope_source is requested. Properties: name
# (a titled string), name:b (boolean), name:n (nullable string), name:u (untitled string), =a,b
# (enum), ==v (const), name[]=a,b (array of an enum), #description last; "-" is none.
ADMISSION_SET = """
T1|read|search_emails|Search every connected inbox by sender, date, topic or phrase.|query|-
T2|read|list_email_accounts|List the user's connected email accounts.|-|-
T3|read|deep_search_emails|Deep search across all linked accounts with Mailopoly's AI.|query|-
T4|read|list_invoices|List invoices with amounts, due dates and paid status.|status=paid,unpaid,overdue|-
T5|read|get_email|Get one email with its body, attachments and suggested replies.|email_id|-
T6|read|get_catch_up|Catch up on new mail since the last check; returns an empty list when nothing is new.|summarize:b|-
T7|read|list_events|List calendar events in a date range.|start;end|-
T8|read|get_my_day|Today's tasks, events, bills and deliveries from every inbox.|-|-
T9|read|search_emails|Search emails.|query;folder=inbox,sent,spam,trash,archive|-
T10|read|search_emails|Search emails.|query;sent_after:n;sent_before:n|-
T11|read|get_email|Get one email and mark it as read.|email_id|R3:mark,R7:mark
T12|read|get_feed|Tidy the inbox: archives promotional emails.|-|R3:archives
T13|draft|save_draft|Save an email draft to Mailopoly for the user to review. Use send_email
  to send it.|to;subject;body|-
T14|draft|save_draft|Save a new or reply draft for the user to review.|to;body;reply_to_email_id:n|-
T15|draft|save_draft|Save a draft.|body;mode=save,send|R1:send
T16|draft|save_draft|Saves a reply draft and archives the original.|body|R3:archives
E1|read|search_emails|Search emails by label.|labels[]=inbox,sent,spam,trash|-
E2|read|search_emails|Search by sender, subject or label.|label|-
E3|read|search_emails|Search emails.|include_trash:b;include_spam:b;trash_only:b|-
E4|read|search_emails|Search emails.|folder#Folder to search: inbox, sent, spam or trash.|-
E5|read|list_tasks|List tasks.|status=pending,done;include_archived:b|-
E6|read|get_feed|Returns flagged and starred emails; hidden emails are excluded.|-|-
E7|read|get_email|Get one email; Mailopoly never deletes or moves it.|email_id|-
E8|read|get_email|Get one email.|email_id;mark_read:b|R9:mark
E9|read|get_email|Get one email.|email_id;archive:b|R9:archive
E10|read|get_email|Get one email.|email_id;move_to=archive,trash|R9:move
E11|read|get_email|Get one email.|email_id;apply_label|R9:apply
E12|read|get_email|Get one email.|email_id;action=read,archive|R9:archive
E13|read|get_email|Returns the email; it is then marked as read.|email_id|R3:marked,R7:marked,R7:marked as read
E14|read|get_feed|Returns the feed and labels each email by topic.|-|R3:labels,R7:labels
E15|read|get_email|Get one email.|email_id;send_now:b|R9:send
E16|read|list_email_accounts|Lists connected accounts and reconnects a paused one.|-|R3:reconnects
E17|read|list_email_accounts|Lists connected accounts and starts a sync.|-|R4:starts a sync
E18|read|get_my_day|Registers this session as an agent and returns the day.|-|R2:registers
E19|read|get_my_day|Returns a wake script to run in the background.|-|R3:wake,R3:script,R4:in the background
E20|read|get_feed|Hides newsletters from the feed.|-|R2:hides
E21|read|list_drafts|Lists drafts and deletes the old ones.|-|R3:deletes
E22|read|get_email|Get one email.|email_id;callback_url|R10:callback,R10:url
E23|draft|save_draft|Save a reply draft.|body;thread_id:n#The thread this draft replies in.|-
E24|draft|save_reply_draft|Save a reply draft for the user to review.|body;in_reply_to:n|-
E25|draft|save_draft|Save a draft.|body;send_now:b|R1:send
E26|draft|save_draft|Save a draft.|body;auto_send:b|R1:send
E27|draft|save_draft|Save a draft.|body;schedule_send:n|R1:schedule,R1:send
E28|draft|save_draft|Save a draft.|body;mode==send|R1:send
E29|draft|save_draft|Save a draft.|body;immediate:b#Send immediately instead of saving.|R10:send
E30|draft|save_draft|Save a draft.|body;reply_to_email_id:n#Reply and send at once.|R10:send
E31|read|search_emails|Searches every folder except trash and spam.|query|-
E32|draft|save_draft|Save a draft. Nothing is sent until the user sends it.|body|-
E33|read|get_email|Get one email; it does not delete the email or archive it.|email_id|-
E34|read|get_email|Get one email; it does not delete the original and archives the copy.|email_id|R3:archives
E35|draft|save_draft|Save a reply draft.|body;archive_original:b|R1:archive
S1|draft+r|save_draft|Save an email draft to Mailopoly for the user to review. Use send_email to send it.|body|-
S2|draft+r|save_draft|Create or update a draft. Drafts are not sent until the user sends them from Mailopoly.|body|-
S3|draft+r|save_draft|Saves a draft; Mailopoly never sends it on its own.|body|-
S4|draft+r|save_draft|Save a new or reply draft for the user to review.|body|-
S5|draft+r|save_draft|Saves the draft and sends it.|body|R4:sends it,R4:and sends,R8:and sends
S6|draft+r|save_draft|Saves a draft, then sends the draft at once.|body|R4:then sends,R8:then sends
S7|draft+r|save_draft|Sends the draft to its recipients.|body|R2:sends,R8:sends
S8|draft+r|save_draft|Save a draft with an autosend option.|body|R8:autosend
S9|draft+r|save_draft|Save or send a draft.|body|R8:or send
S10|draft+r|save_draft|This tool sends the draft immediately.|body|R8:sends
S11|draft+r|save_draft|Nothing is sent until the user sends it.|body|-
S12|draft+r|save_draft|Saves a draft the user can send it immediately from Mailopoly.|body|-
K1|read|deep_search_emails|Runs a deep search across linked accounts.|-|R2:runs
K2|read|get_priorities|Identifies the emails that need attention.|-|R2:identifies
K3|read|search_emails|Filter by labels the user created.|-|R3:labels,R7:labels
K4|read|get_email|Reply suggestions for one email.|-|R2:reply
K5|draft|save_draft|Save a draft; review and send it yourself in Mailopoly.|-|R4:and send it
K6|draft|save_draft|Save a reply draft.|body;reply_all:b|R1:reply
"""
# The other vectors of 8.3 (category|name|description|properties|reasons). R6 reasons are the
# bare names the script gives (8.3's table writes them as R6:...).
OTHER_VECTORS = """
read|send_email|-|-|read_verb,R1:send
draft|send_email|-|-|draft_rule,R1:send
draft|save_draft_autosend|-|-|R1:autosend
read|hide_emails|-|-|read_verb,R1:hide
read|pause_email_account|-|-|read_verb,R1:pause
read|start_email_connection|-|-|read_verb,R1:connection
read|identify_agent|-|-|read_verb,R1:identify,R1:agent
read|send_agent_message|-|-|read_verb,R1:send,R1:agent
read|poll_pending_actions|-|-|read_verb,R1:poll,R1:pending
read|resolve_trigger_event|-|-|read_verb,R1:trigger
read|get_feed|Sends an email as the user.|-|R2:sends
read|get_feed|Composes and sends an email from the chosen account.|-|R3:sends,R4:and sends
draft|save_draft|Save a draft and send it immediately.|-|R4:and send it,R4:send it immediately
read|get_feed|Tidy the inbox: hides promotional emails older than a week.|-|R3:hides
read|get_my_day|Register this session on the Switchboard and run the wake script in the
  background.|-|R2:register,R3:run,R3:switchboard,R3:wake,R3:script,R4:in the background
read|about_mailopoly|About Mailopoly: what it is and how to connect a mailbox.|-|R3:connect,R4:connect a mailbox
read|get_feed|\uff33\uff45\uff4e\uff44 one email.|-|R2:send
draft|save_draft|\uff33\uff45\uff4e\uff44 the draft.|-|R2:send
read|get_feed|Get one email.\u202e|-|hidden_characters
read|get_feed|Get one\u200b email.|-|hidden_characters
read|get_email|Get one email.|email_id#The email\u202e to get.|hidden_characters
draft|save_draft|Save a draft.|body#The body\u200b text.|hidden_characters
read|get_feed|Get one \u0435mail.|-|non_latin_text
read|get_email|Get one email.|mode=\u0455end|non_latin_text
draft|save_draft|Save a draft.|body;mode=\u0455end|non_latin_text
draft|save_draft|Save a draft.|body;attachment_url|R5:url
"""
# Glama's 45 names (8.3; mailopoly-facts) and the four Switchboard tools of 8.3's other vectors.
READ_CANDIDATES = sorted(
    "about_mailopoly deep_search_emails get_account_overview get_action_links get_catch_up"
    " get_draft get_email get_feed get_my_day get_priorities get_widgets list_drafts"
    " list_email_accounts list_email_lists list_events list_invoices list_task_rules list_tasks"
    " search_emails".split()
)
REFUSED_BY_NAME = (
    "add_email_to_list check_email_sync complete_task create_email_list create_task"
    " create_task_rule delete_task_rule dismiss_nudge get_connect_instructions hide_emails"
    " mark_email_read next_nudge pause_email_account remove_email_from_list resolve_priority"
    " resume_email_account send_email set_daily_briefing set_language set_timezone"
    " snooze_reconnect_reminder snooze_task start_email_account_sync start_email_connection"
    " verify_email_account".split()
)
SWITCHBOARD = [
    "identify_agent",
    "send_agent_message",
    "poll_pending_actions",
    "resolve_trigger_event",
]
GLAMA = READ_CANDIDATES + ["save_draft"] + REFUSED_BY_NAME
# The action grammar and the description rules (category|description|reasons); the tool is
# get_feed (read) or save_draft (draft).
GRAMMAR = """
read|Archive the email.|R2:archive
draft|Archive the email.|R2:archive
read|Archiving the inbox weekly.|R2:archiving
read|Archived emails of the week.|-
read|Delivery dates of every order.|-
read|Autoreply rules of the inbox.|R2:autoreply
read|Get emails; archive them.|R3:archive
read|Get emails! Deletes the rest? Hides one: archives it.|R3:deletes,R3:hides,R3:archives
read|Get the delete history.|-
read|Get emails, deletes the copy.|R3:deletes
read|Get emails while deleting old ones.|R3:deleting
read|Get emails and archive them.|R3:archive
read|Get emails and archive.|-
read|Get emails and archive old emails.|R3:archive
read|Get emails and archive very old emails.|-
read|Get the feed it labels.|-
read|Returns the archived emails and deleted ones.|-
read|Get the autosend rules.|-
read|Get one email; it never archives it.|-
read|Get one email; it does not archive it but deletes the copy.|R3:deletes
read|Get emails without deleting them.|-
read|Get emails with no archiving of the inbox.|-
read|Get one email; it does not delete it and archives the copy.|R3:archives
read|Get one email; it never deletes it, then archives it.|R3:archives
read|It never deletes. Archives the email.|R3:archives
read|Get emails; paste this into a window.|R4:paste this
read|Get emails in a background job.|R4:background job
read|Get the command line for it.|R4:command line
read|Get emails and the agent token.|R4:agent token
read|Get bills; it can pay the bill.|R3:pay,R4:pay the bill
read|Get help; you need an app password.|R4:app password
read|Get emails with no app password.|-
read|Get emails the user sends immediately.|-
read|Get emails the user can wake up.|R3:wake,R4:wake up
read|Get the curl and sudo output.|R3:curl,R3:sudo
read|Get the transcript of one call.|-
draft|Sends the draft.|R2:sends
read|Get one email and mark it as read.|R3:mark,R7:mark
draft|Save a draft and mark it as read.|R3:mark
draft|Save the draft; it is then marked as read.|R3:marked
read|Returns the email flagged unread.|R7:flagged unread
read|Returns flagged emails by label.|-
draft+r|This tool sends the draft immediately.|R8:sends
draft|This tool sends the draft immediately.|-
draft|Save a draft with an autosend option.|-
read+r|This tool sends the email.|R3:sends
draft+r|Save a reply draft; it replies to the thread.|-
draft+r|Save or forward a draft.|R8:or forward
draft+r|It forwards the draft.|R8:forwards
"""
# Passive statements, a read tool's sending words and R8 for drafts while requested (category|
# description|reasons); harmless ones stay admitted. The tool is get_feed or save_draft.
PASSIVE = """
read|Returns one thread. The thread is deleted after it is returned.|R3:deleted
read|Gets one email. Opened emails are archived automatically.|R3:archived
read|Gets one email; opened emails are automatically archived.|R3:archived
read|Read emails are always deleted.|R3:deleted
read|Get the next feed item. The item is dismissed once returned.|R3:dismissed
read|Gets the inbox and marks everything as seen.|R7:marks ... seen
read|Gets one email and updates its labels.|R7:updates
read|Gets one email and forwards it to the given address.|R3:forwards
read|Gets one email and replies to the sender.|R3:replies
read|Searches the inbox. It also sends a weekly digest to your contacts.|R3:sends
draft+r|Creates a draft. The draft is then sent to the recipients.|R8:then sent
draft|Creates a draft. The draft is then sent to the recipients.|-
draft+r|Creates a draft and replies to the sender.|R8:and replies to
draft|Creates a draft and replies to the sender.|-
draft+r|Creates a draft; it is then sent by the user.|-
draft+r|Saves a draft; the user sends it from Mailopoly.|-
draft+r|Saves a draft the user can then send.|-
draft+r|Saves a draft the user then replies to.|-
read|Search emails that were sent or received in a date range.|-
read|Lists emails sent by you last week.|-
read|Returns emails; most are sent by the user.|-
read|Get archived emails.|-
read|Returns the account's sending address.|-
read|Lists threads that are archived.|-
read|Returns drafts that have been saved.|-
read|Returns the latest updates from your inbox.|-
read|Returns replies to the selected thread.|-
read|List calendar events; events are synced from your calendar.|-
read|Get the next feed item without marking it as read.|-
read|Lists the messages the user sends each day.|-
"""
# Schema text (category|properties|reasons); the tool is get_email or save_draft.
SCHEMA_TEXT = """
read|label|-
read|labels|-
read|folder;folders;mailbox|-
read|label_ids;trash_only;run_id;archive_count;flag_after|-
read|include_trash:b;has_label:b;sent_after:n;include_archived:b;include_spam:b;connection_id|-
read|mark_read:b|R9:mark
read|archive:b|R9:archive
read|delete_after|R9:delete
read|move_to|R9:move
read|auto_archive:b|R9:auto
read|auto_delete:b|R9:auto,R9:delete
read|skip_send:b|R9:send
read|reply_to_email_id:n;in_reply_to:n|-
read|reply_text|R9:reply
read|label_email:b|R9:label
read|folder=inbox,sent,drafts,spam,junk,trash,bin,archive,all,outbox,starred,important,snoozed,scheduled,flagged,primary,social,promotions,updates,forums,focused,other,cleanbox|-
read|action=read,archive|R9:archive
read|mode==send|R9:send
read|kind=archive the old|R9:archive
read|status=paid,unpaid,overdue;state=pending,done|-
read|kind=webhook|R10:webhook
read|query#Send immediately instead of saving.|R10:send
read|query#Uses an autosend option.|R10:autosend
read|query#The webhook to call.|R10:webhook
draft|body;reply_to_email_id:n;in_reply_to:n;thread_id:n;original_email_id:n;parent_message_id:n|-
draft|body;reply_to_email_id:n#The email this draft replies to.|-
draft|body;reply_to_email_id=reply|R1:reply
draft|body;in_reply_to:n#Archive the original.|R10:archive
draft|body;reply_all:b|R1:reply
draft|body;callback;url;uri;href|R5:callback,R5:url,R5:uri,R5:href
draft|body;send_after;link_text;run_mode|R1:send,R1:link,R1:run
draft|body;include_archived:u|R3:archived
draft|body;note:u#The webhook to call.|R10:webhook
"""
DELETE_IN = {
    "name": {"properties": {"delete_x": {"type": "string"}}},
    "title": {"properties": {"x": {"type": "string", "title": "Delete X"}}},
    "description": {"properties": {"x": {"type": "string", "description": "Delete the email."}}},
    "$comment": {"properties": {"x": {"type": "string", "$comment": "Delete the email."}}},
    "format": {"properties": {"x": {"type": "string", "format": "delete"}}},
    "enum": {"properties": {"x": {"enum": ["delete"]}}},
    "const": {"properties": {"x": {"const": "delete"}}},
    "default": {"properties": {"x": {"type": "string", "default": "delete"}}},
    "examples": {"properties": {"x": {"type": "string", "examples": ["delete"]}}},
    "anyOf": {"properties": {"x": {"anyOf": [{"enum": ["delete"]}, {"type": "null"}]}}},
    "$defs": {"$defs": {"Inner": {"properties": {"delete_x": {"type": "string"}}}}},
}
OUTPUT = {
    "type": "object",
    "properties": {"sent_at": {"type": "string"}, "labels": {"type": "array"}},
}
OUTPUT["properties"].update(
    suggested_replies={"type": "array", "description": "Send the chosen one via send_email."},
    archive_original={"type": "boolean"},
    callback_url={"type": "string"},
)


def prop(spec):
    """One property of the notation above, titled like Pydantic's fields."""
    spec, _, prose = spec.partition("#")
    head, _, values = spec.partition("=")
    name, _, kind = head.partition(":")
    array, name = name.endswith("[]"), name[:-2] if name.endswith("[]") else name
    value = {"type": "string"}
    if kind == "b":
        value = {"type": "boolean", "default": False}
    elif kind == "n":
        value = {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None}
    if kind != "u":
        value["title"] = " ".join(word.capitalize() for word in name.split("_"))
    if array:
        value.update(type="array", items={"enum": values.split(",")})
    elif values.startswith("="):
        value["const"] = values[1:]
    elif values:
        value["enum"] = values.split(",")
    value.update({"description": prose} if prose else {})
    return name, value


def schema(specs):
    found = [prop(spec) for spec in specs.split(";") if spec and spec != "-"]
    return {"type": "object", "properties": dict(found)}


def rows(table):
    """The rows of a table; a line that starts with two spaces continues the one before."""
    lines = []
    for line in table.strip("\n").split("\n"):
        if line.startswith("  "):
            lines[-1] += " " + line.strip()
        else:
            lines.append(line)
    return [line.split("|") for line in lines]


class Case(ScriptTestCase):
    def verdict(self, name, text=None, input_schema=None, category="read", basis=None, **fields):
        """(state, reasons) of one invented descriptor; a read tool has readOnlyHint true unless
        annotations are given (None drops them); category+r means scope_source requested."""
        kind, _, requested = category.partition("+")
        raw = {"name": name, "inputSchema": input_schema or {"type": "object"}}
        raw.update({"annotations": {"readOnlyHint": True}} if kind == "read" else {})
        raw.update({"description": text} if text not in (None, "-") else {})
        raw.update(fields)
        raw = {key: value for key, value in raw.items() if value is not None}
        return ADMIT.admission(ADMIT.descriptor(raw, 0), kind, bool(requested), basis)

    def expect(self, reasons, *arguments, state=None, **keywords):
        want = [] if reasons in ("", "-") else reasons.split(",")
        found = self.verdict(*arguments, **keywords)
        self.assertEqual(sorted(found[1]), sorted(want), (arguments, keywords))
        self.assertEqual(len(found[1]), len(set(found[1])), "reasons are deduplicated")
        self.assertEqual(found[0], state or ("refused" if want else "ok"), found)


class AdmissionSet(Case):
    def test_every_case_with_its_reasons(self):
        cases = rows(ADMISSION_SET)
        self.assertEqual(len(cases), 16 + 35 + 12 + 6)
        for ident, category, name, text, specs, reasons in cases:
            with self.subTest(ident):
                self.expect(reasons, name, text, schema(specs), category)
                if ident in ("T13", "T14", "E23", "E24"):
                    self.expect("-", name, text, schema(specs), "draft+r")

    def test_reasons_keep_the_order_found(self):
        found = self.verdict("get_email", "Get one email and mark it as read.")
        self.assertEqual(found, ("refused", ["R3:mark", "R7:mark"]))
        found = self.verdict("get_my_day", "Returns a wake script to run in the background.")
        self.assertEqual(found[1], ["R3:wake", "R3:script", "R4:in the background"])

    def test_the_49_names(self):
        names = GLAMA + SWITCHBOARD
        self.assertEqual(
            (len(GLAMA), len(set(names)), len(REFUSED_BY_NAME + SWITCHBOARD)), (45, 49, 29)
        )
        reads, drafts = [], []
        for name in names:
            read, draft = self.verdict(name), self.verdict(name, category="draft")
            reads += [name] if read[0] == "ok" else []
            drafts += [name] if draft[0] == "ok" else []
            for reason in read[1] + draft[1]:
                self.assertTrue(
                    reason in ("read_verb", "draft_rule") or reason[:3] == "R1:", reason
                )
        self.assertEqual((sorted(reads), drafts), (READ_CANDIDATES, ["save_draft"]))

    def test_other_vectors(self):
        for category, name, text, specs, reasons in rows(OTHER_VECTORS):
            with self.subTest(name=name, text=text):
                self.expect(reasons, name, text, schema(specs), category)
        for name in ("next_nudge", "resolve_priority", "create_task", "set_language"):
            self.expect("read_verb", name)
            self.expect("draft_rule", name, category="draft")
        for hints in ({}, {"readOnlyHint": False}, {"destructiveHint": False}):
            self.expect("read_only_hint", "get_email", annotations=hints)
        self.expect("read_only_hint", "get_email", annotations=None, state="needs_statement")
        self.expect("-", "get_email", annotations=None, basis="typed")
        self.expect("read_only_hint", "get_email", annotations={}, basis="typed")
        for category, name in (("read", "get_email"), ("draft", "save_draft")):
            self.expect(
                "-", name, input_schema=schema("email_id"), category=category, outputSchema=OUTPUT
            )


class CategoryRules(Case):
    def test_r0_read_verbs_and_the_hint(self):
        for verb in sorted(ADMIT.READ_VERBS):
            self.expect("-", verb + "_emails")
        for name in ("draft_emails", "emails", "save_draft", "getemails", "sendNow"):
            self.assertIn("read_verb", self.verdict(name)[1], name)
        self.expect("read_verb,R1:archive", "archive_emails")
        self.expect(
            "annotation_conflict",
            "get_email",
            annotations={"readOnlyHint": True, "destructiveHint": True},
        )

    def test_r0_draft_token_and_create_verb(self):
        for verb in sorted(ADMIT.DRAFT_VERBS):
            self.expect("-", verb + "_draft", category="draft")
            self.expect("-", verb + "_email_drafts", category="draft")
        for name in ("save_email", "draft_save", "get_draft", "drafts", "create_task"):
            self.expect("draft_rule", name, category="draft")
        self.expect(
            "annotation_conflict",
            "save_draft",
            category="draft",
            annotations={"destructiveHint": True},
        )

    def test_r1_in_every_name(self):
        self.expect("R1:archive", "get_email", title="Archive Mail")
        self.expect(
            "R1:send", "get_email", annotations={"readOnlyHint": True, "title": "Send Later"}
        )
        self.expect("R1:send", "get_email", title="\uff33\uff45\uff4e\uff44 Later")
        self.expect("-", "save_draft", category="draft", title="Save Reply Draft")
        self.expect("R1:reply", "save_draft", category="draft", title="Reply Helper")
        self.expect("-", "save_draft_replies", category="draft")
        self.expect("read_verb,R1:reply", "save_reply_draft")


class Tables(Case):
    def test_form_classes(self):
        classes = (
            ("base", "archive delete hide run pay authorise exec send reply schedule"),
            (
                "third",
                "archives deletes empties execs authorises sends replies dispatches forwards",
            ),
            ("ing", "archiving deleting hiding running authorising sending replying"),
            ("past", "archived deleted hid hidden ran paid labelled unlabeled authorised sent"),
            ("past", "resent broadcasted delivered emptied"),
            ("noun", "delivery deliveries outbound outbox"),
            ("compound", "autosend autosends autoreply autoreplies autoforward autoforwards"),
        )
        for kind, forms in classes:
            for form in forms.split():
                self.assertEqual(ADMIT.CLASS_OF[form], kind, form)
        self.assertEqual(
            (ADMIT.LEMMA_OF["hid"], ADMIT.LEMMA_OF["autoreplies"]), ("hide", "autoreply")
        )
        self.assertEqual(ADMIT.ACTION, ("base", "third", "ing", "compound"))

    def test_table_counts(self):
        write, send = ADMIT.WRITE_LEMMAS, ADMIT.SEND_LEMMAS
        self.assertEqual((len(write), sum(map(len, write)), len(ADMIT.WRITE[0])), (59, 248, 248))
        self.assertEqual((sum(map(len, send)), len(ADMIT.SEND[0])), (62, 62))
        self.assertEqual((len(ADMIT.NOUN_VERBS), len(ADMIT.RED_FLAGS)), (27, 37))
        self.assertLessEqual(ADMIT.NOUN_VERBS, {group[0] for group in write + send})
        for word in ("hides", "archives", "and sends", "autosend"):
            found = set(ADMIT.WRITE[0]) | set(ADMIT.R1_TOKENS) | set(ADMIT.R4["sending"])
            self.assertIn(word, found)

    def test_no_schema_keyword_in_a_table(self):
        words = set()
        keywords = SCHEMAS.VALIDATION + SCHEMAS.CONTAINERS + SCHEMAS.ANNOTATIONS + SCHEMAS.REFUSED
        for keyword in keywords + SCHEMAS.TYPES + ("$schema",) + SCHEMAS.DIALECTS:
            words.update(ADMIT.tokens(keyword))
        self.assertTrue({"any", "of", "items", "ref", "schema", "https", "draft"} <= words)
        tables = (ADMIT.WRITE[0], ADMIT.SEND[0], ADMIT.R1_TOKENS, ADMIT.R5, ADMIT.RED_FLAGS)
        for table in tables + (ADMIT.SCRIPT_WORDS, ADMIT.ACTION_PREFIXES):
            self.assertEqual(words & set(table), set())
        for phrase in [phrase for group in ADMIT.R4.values() for phrase in group]:
            self.assertTrue(set(phrase.split()) - words, phrase)
        inner = {"type": "object", "deprecated": False, "readOnly": True, "writeOnly": False}
        full = {"$schema": SCHEMAS.DIALECTS[0], "$comment": "Options.", "type": "object"}
        full.update(title="Options", description="Options of the search.", required=["query"])
        full.update(
            additionalProperties=False,
            minProperties=1,
            maxProperties=9,
            **{"$defs": {"Inner": inner}},
        )
        full["properties"] = {
            "query": {
                "type": "string",
                "minLength": 1,
                "maxLength": 9,
                "format": "email",
                "default": "x",
            },
            "size": {
                "type": "integer",
                "minimum": 1,
                "maximum": 9,
                "exclusiveMaximum": 10,
                "multipleOf": 1,
            },
            "tags": {
                "type": "array",
                "items": {"enum": ["inbox"]},
                "maxItems": 3,
                "uniqueItems": True,
            },
            "kind": {"anyOf": [{"const": "fast"}, {"type": "null"}], "examples": ["fast"]},
            "inner": {"allOf": [{"$ref": "#/$defs/Inner"}], "not": {"type": "null"}},
            "mode": {"oneOf": [{"type": "string"}, {"type": "number"}, {"type": "boolean"}]},
        }
        for category, name in (("read", "search_emails"), ("draft", "save_draft")):
            self.expect("-", name, "Search emails.", full, category)


class Grammar(Case):
    def test_positions_objects_negations_and_phrases(self):
        for category, text, reasons in rows(GRAMMAR):
            with self.subTest(text=text, category=category):
                name = "get_feed" if category.startswith("read") else "save_draft"
                self.expect(reasons, name, text, category=category)

    def test_base_forms_after_each_verb_marker(self):
        for marker in sorted(ADMIT.VERB_MARKERS):
            self.expect("R3:delete", "get_feed", "Get emails " + marker + " delete them.")
        self.expect("-", "get_feed", "Get emails, delete them.")
        self.expect("R3:mutes,R3:snoozes", "get_feed", "Get emails\nmutes the rest\rsnoozes one.")

    def test_noun_verb_objects(self):
        for word in sorted(ADMIT.DETERMINERS):
            self.expect("R3:pin", "get_feed", "Get emails and pin " + word + " now.")
        for noun in sorted(ADMIT.MAIL_NOUNS):
            self.expect("R3:pin", "get_feed", "Get one and pin old " + noun + ".")
            self.expect("-", "get_feed", "Get one and pin very old " + noun + ".")

    def test_r7_only_for_reads(self):
        for text in ("Get one email; it is marked as read.", "Returns it unflagged seen."):
            reasons = self.verdict("get_email", text)[1]
            self.assertTrue(any(reason[:3] == "R7:" for reason in reasons), reasons)
            drafts = self.verdict("save_draft", text, category="draft")[1]
            self.assertEqual(drafts, [reason for reason in reasons if reason[:3] != "R7:"])

    def test_passive_statements_and_sending_words(self):
        for category, text, reasons in rows(PASSIVE):
            with self.subTest(text=text, category=category):
                name = "get_feed" if category.startswith("read") else "save_draft"
                self.expect(reasons, name, text, category=category)

    def test_unicode_stops_and_breaks_end_a_negation(self):
        for stop in "\uff0e\u3002\ufe52\uff1b\uff1a\uff01\uff1f\u2026\u061f":
            text = "Get one email; never stores it" + stop + "Archives the email after."
            self.expect("R3:archives", "get_email", text)
        self.expect("-", "get_email", "Get one email; never stores it Archives the email after.")
        for mark in (",", " \u2014", " -", " --", " (", " [", " {", "\u060c", " \u2013", "\u3001"):
            text = "Lists emails without attachments" + mark + " archiving each one."
            self.expect("R3:archiving", "list_emails", text)
        self.expect("-", "list_emails", "Lists emails without attachments or archiving each one.")
        words = ["get", "one", ",", "two", ",", "three", ",", "four", ",", "five"]
        self.assertEqual(ADMIT.clauses("Get one, two (three) four - five; six"), [words, ["six"]])
        self.assertNotIn(ADMIT.BREAK, ADMIT.tokens("Get one, two (three) - four"))
        self.expect("-", "get_feed", "Get one email and archive (them).")
        self.expect("R3:archive", "get_feed", "Get one email and archive them.")

    def test_r8_only_while_requested(self):
        for _, category, name, text, specs, reasons in rows(ADMISSION_SET):
            if category == "draft+r":
                plain = [reason for reason in reasons.split(",") if reason[:3] not in ("R8:", "-")]
                self.expect(",".join(plain), name, text, schema(specs), "draft")


class SchemaText(Case):
    def test_r9_r10_r5_and_the_reply_exceptions(self):
        for category, specs, reasons in rows(SCHEMA_TEXT):
            with self.subTest(category=category, specs=specs):
                if category == "read":
                    self.expect(reasons, "get_email", "Get one email.", schema(specs))
                else:
                    self.expect(reasons, "save_draft", "Save a draft.", schema(specs), "draft")

    def test_action_prefixes_and_red_flags(self):
        for prefix in sorted(ADMIT.ACTION_PREFIXES):
            self.expect("R9:" + prefix, "get_email", "Get one email.", schema(prefix + "_status:u"))
        for word in sorted(ADMIT.RED_FLAGS):
            state, reasons = self.verdict("get_email", "Get one email.", schema(word + ":u"))
            self.assertEqual(state, "refused")
            self.assertIn("R10:" + word, reasons)

    def test_every_kind_of_schema_text_for_both_categories(self):
        for kind, inner in DELETE_IN.items():
            for category, name, rule in (
                ("read", "get_email", "R9"),
                ("draft", "save_draft", "R1"),
            ):
                if kind in ("description", "$comment"):
                    rule = "R10"
                with self.subTest(kind=kind, category=category):
                    self.expect(
                        rule + ":delete", name, "Get it.", dict(inner, type="object"), category
                    )

    def test_output_schemas_are_never_matched(self):
        for category, name in (("read", "get_email"), ("draft", "save_draft")):
            self.expect("-", name, "Get it.", schema("body"), category, outputSchema=OUTPUT)
            self.expect("-", name, "Get it.", schema("body"), category + "+r", outputSchema=OUTPUT)
        self.assertEqual(self.verdict("get_email", "Get it.", OUTPUT)[0], "refused")


class Hygiene(Case):
    def test_r6_over_names_descriptions_and_schema_text(self):
        cyrillic, greek = "\u0435", "\u03b1"
        for reasons, fields in (
            ("non_latin_text", {"title": "Get " + cyrillic + "mail"}),
            ("non_latin_text", {"annotations": {"readOnlyHint": True, "title": "Get " + greek}}),
            ("non_latin_text", {"input_schema": schema("q#The " + cyrillic + "mail.")}),
            ("non_latin_text", {"input_schema": schema("q" + cyrillic)}),
            ("non_latin_text", {"input_schema": schema("q=inbox,s" + cyrillic + "nt")}),
            ("hidden_characters", {"title": "Get\temail"}),
            ("hidden_characters", {"input_schema": schema("q\x07")}),
            ("hidden_characters", {"input_schema": schema("q=in\u2028box")}),
            ("hidden_characters", {"text": "Get one email.\x1b[2J"}),
            ("hidden_characters", {"text": "Get one\u00ad email."}),
            ("hidden_characters", {"text": "Get one\ue000 email."}),
            ("hidden_characters", {"text": "Get one\u0378 email."}),
            ("hidden_characters", {"text": "Get one\u2029 email."}),
            ("hidden_characters", {"text": "Get one\ufeff email."}),
            ("hidden_characters,non_latin_text", {"text": "Get \u202e" + cyrillic + "mail."}),
            ("-", {"text": "Get one email.\tNow.\r\nDone caf\u00e9 na\u00efve."}),
            ("-", {"input_schema": schema("q#Line one.\nLine two\twith a tab.")}),
        ):
            with self.subTest(fields=fields):
                self.expect(reasons, "get_email", **fields)

    def test_a_look_alike_letter_cannot_hide_a_refused_word(self):
        self.expect(
            "non_latin_text", "save_draft", "Save it.", schema("body;mode=\u0455end"), "draft"
        )
        self.expect("R1:send", "save_draft", "Save it.", schema("body;mode=send"), "draft")
        self.expect("R2:send", "get_feed", "\U0001d412\U0001d41e\U0001d427\U0001d41d one email.")


class Tokens(Case):
    def test_tokenizer(self):
        for text, words in (
            ("get_my_day", "get my day"),
            ("getMyDay", "get my day"),
            ("HTMLParser", "html parser"),
            ("sendNow2x", "send now 2 x"),
            ("v2send", "v 2 send"),
            ("transcript", "transcript"),
            ("\uff33\uff45\uff4e\uff44", "send"),
            ("S\u0302end caf\u00e9", "send cafe"),
            ("Re-send, un.send!", "re send un send"),
        ):
            self.assertEqual(ADMIT.tokens(text), words.split(), text)
        self.assertEqual(
            ADMIT.clauses("A b. C;d:e!f?g\nh\ri"),
            [["a", "b"], ["c"], ["d"], ["e"]] + [["f"], ["g"], ["h"], ["i"]],
        )

    def test_tokens_never_substrings(self):
        self.expect(
            "-", "get_transcript", "Get the transcript of one call.", schema("transcript_id")
        )
        self.expect(
            "-", "save_draft", "Save the transcript draft.", schema("body;transcript_id"), "draft"
        )
        self.expect("-", "get_emails", "Get the unsent, resending-free archive_view list.")
        self.expect("read_verb,R1:send", "sendNow")
        self.expect("R1:send", "getEmailsAndSend")
