"""Pure tool admission of the Branespace mailopoly skill: tokenization, the refusal tables R0 to
R10 with the WRITE and SEND inflection tables and their form classes, the action grammar, the
matcher over names, descriptions and the whole input schema, descriptor parsing and the hash.

mailopoly_read.py loads this module by its explicit path after its self-check. It opens no file
or socket and reads no clock. Every table here is a constant that commands.md states in full,
and the tests compare the two. Matching works on tokens, never on substrings. Standard library
only, Python 3.9 or later.
"""

import collections
import hashlib
import json
import re
import unicodedata

VERSION = "0.2.0"
_SEPARATE = re.compile("[^A-Za-z0-9]+")
_CAMEL = re.compile("[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")
# Clauses end at these after NFKC (U+FF0E, U+FF1B and the like become ASCII); inside a clause a
# comma, bracket or dash is a BREAK, which ends a negation (S2, A3).
_STOPS = "\u061b\u061f\u06d4\u0589\u0964\u0965\u1362\u1803\u203d\u2e2e\u3002"
_CLAUSE = re.compile("[.;:!?\r\n" + _STOPS + "]+")
_BREAKS = re.compile("[,()\\[\\]{}\u060c\u2013\u2014\u2015\u3001]+")
_NAME, BREAK = re.compile("[A-Za-z0-9_.-]{1,128}"), ","

# The write-scope verbs with every inflection, one lemma per line (8.3, WRITE).
WRITE_TABLE = """
delete deletes deleted deleting
remove removes removed removing
trash trashes trashed trashing
purge purges purged purging
erase erases erased erasing
destroy destroys destroyed destroying
expunge expunges expunged expunging
discard discards discarded discarding
wipe wipes wiped wiping
clear clears cleared clearing
empty empties emptied emptying
hide hides hid hidden hiding
unhide unhides unhid unhidden unhiding
archive archives archived archiving
unarchive unarchives unarchived unarchiving
mute mutes muted muting
unmute unmutes unmuted unmuting
snooze snoozes snoozed snoozing
dismiss dismisses dismissed dismissing
block blocks blocked blocking
unblock unblocks unblocked unblocking
subscribe subscribes subscribed subscribing
unsubscribe unsubscribes unsubscribed unsubscribing
move moves moved moving
mark marks marked marking
unmark unmarks unmarked unmarking
label labels labeled labelled labeling labelling
unlabel unlabels unlabeled unlabelled unlabeling unlabelling
flag flags flagged flagging
unflag unflags unflagged unflagging
star stars starred starring
unstar unstars unstarred unstarring
pin pins pinned pinning
unpin unpins unpinned unpinning
pause pauses paused pausing
resume resumes resumed resuming
sync syncs synced syncing
resync resyncs resynced resyncing
connect connects connected connecting
disconnect disconnects disconnected disconnecting
reconnect reconnects reconnected reconnecting
verify verifies verified verifying
link links linked linking
unlink unlinks unlinked unlinking
authorize authorizes authorized authorizing authorise authorises authorised authorising
revoke revokes revoked revoking
register registers registered registering
identify identifies identified identifying
poll polls polled polling
trigger triggers triggered triggering
retire retires retired retiring
run runs ran running
execute executes executed executing exec execs
install installs installed installing
automate automates automated automating
pay pays paid paying
purchase purchases purchased purchasing
transfer transfers transferred transferring
charge charges charged charging
"""
# The sending words with every inflection (8.3, SEND).
SEND_TABLE = """
send sends sent sending
resend resends resent resending
unsend unsends unsent unsending
reply replies replied replying
forward forwards forwarded forwarding
deliver delivers delivered delivering delivery deliveries
dispatch dispatches dispatched dispatching
transmit transmits transmitted transmitting
broadcast broadcasts broadcasted broadcasting
publish publishes published publishing
notify notifies notified notifying
push pushes pushed pushing
schedule schedules scheduled scheduling
autosend autosends
autoreply autoreplies
autoforward autoforwards
outbound outbox
"""
BASE, THIRD, ING, PAST, NOUN, COMPOUND = "base", "third", "ing", "past", "noun", "compound"
ACTION = (BASE, THIRD, ING, COMPOUND)
BASE_EXTRAS = ("authorise", "exec")
NOUN_FORMS = ("delivery", "deliveries", "outbound", "outbox")
COMPOUND_FORMS = tuple("autosend autosends autoreply autoreplies autoforward autoforwards".split())
# Lemmas that are also common nouns or adjectives: outside first place they count only with an
# object.
NOUN_VERBS = frozenset(
    "archive trash label flag star pin mark link block charge transfer purchase run poll"
    " trigger register sync install resume empty clear schedule reply forward push broadcast"
    " dispatch".split()
)
VERB_MARKERS = frozenset("and or then to also will can may might could would should please".split())
NEGATORS = frozenset(("not", "never", "no", "nothing", "without"))
NEGATION_ENDS = frozenset(("and", "but", "then"))
# Passive statements of change: a past form counts after an auxiliary (one adverb may stand
# between), or right after then; never when a relative pronoun opens the auxiliaries ("emails
# that were sent") or when the user, you, they or a recipient is the agent ("sent by you").
AUXILIARIES = frozenset("is are was were be been being get gets got".split())
MODALS = frozenset("has have had will would can could may might must should".split())
RELATIVES = frozenset(("that", "which", "who"))
ADVERBS = frozenset("also already always just now often soon still".split())
# Mailbox states, not effects, in a passive ("accounts are synced"): these lemmas never count.
STATE_LEMMAS = frozenset(
    "sync resync connect disconnect reconnect verify link unlink authorize install".split()
)
TO_OBJECTS = frozenset(("reply", "forward"))
DETERMINERS = frozenset(
    "a an the this that these those it them its their each every all any as".split()
)
MAIL_NOUNS = frozenset(
    "email emails message messages mail thread threads conversation conversations draft drafts"
    " item items newsletter newsletters sender senders notification notifications invoice"
    " invoices original".split()
)
SUBJECTS = frozenset(("user", "you", "they", "recipient", "recipients"))
CONJUNCTIONS = ("and", "or", "then")

# R0: category rules.
READ_VERBS = frozenset(
    "about check count deep describe fetch find get list lookup preview query read search show"
    " view".split()
)
DRAFT_VERBS = frozenset("add compose create make new prepare save write".split())
DRAFT_WORDS = frozenset(("draft", "drafts"))
# R1: name tokens, by concern.
R1 = {
    "sending": "send sends sending sent resend unsend reply replies forward forwards outbound outbox"
    " deliver delivery dispatch transmit broadcast publish notify push schedule scheduled undo"
    " autosend autoreply autoforward",
    "deleting": "delete deletes deleted remove removes trash purge erase destroy discard wipe expunge"
    " clear empty",
    "hiding, archiving and other mail state": "hide hides unhide archive archives unarchive mute"
    " snooze dismiss spam junk block unblock unsubscribe move moves mark label flag star pin",
    "mailbox management": "pause resume sync resync connect connection connections disconnect"
    " reconnect verify link unlink authorize authorise revoke credential credentials password imap"
    " smtp",
    "agent registration": "agent agents identify register registration trigger triggers webhook"
    " webhooks switchboard poll lease pending roster retire subscribe",
    "scripts and wake behaviour": "script scripts wake waker bridge recipe recipes run runs exec"
    " execute shell command commands cron daemon install automate automation workflow",
    "payments": "pay pays payment payments purchase checkout charge transfer autopay",
}
# R3: script, wake and Switchboard words that count anywhere in a description.
SCRIPT_WORDS = frozenset(
    "wake waker webhook webhooks script scripts recipe recipes shell bash zsh powershell curl"
    " wget npx chmod nohup crontab launchctl systemctl daemon sudo switchboard".split()
)
# R4: phrases anywhere in a description, by group; a sending phrase counts only as this tool's.
R4 = {
    "scripts and wake": ("wake up", "in the background", "background process", "background job")
    + ("run this", "run the following", "paste this", "copy this command", "command line")
    + ("terminal command", "shell command"),
    "agent registration": ("identify agent", "register agent", "register an agent")
    + ("register yourself", "register as", "agent token", "per agent token", "send agent message")
    + ("poll pending actions", "pending actions", "trigger event", "agent console"),
    "sending": ("sends it", "and sends", "then sends", "and send it", "then send it")
    + ("send it immediately", "send immediately", "sends immediately", "sent immediately")
    + ("send now", "sends now", "automatically send", "automatically sends", "auto send")
    + ("schedule a send", "scheduled send", "schedule send"),
    "payments": ("pay the bill", "pays the bill", "pay bills", "schedule payment")
    + ("schedules payment", "make a payment", "makes a payment"),
    "mailbox management": ("connect a mailbox", "connect a new mailbox", "start a sync")
    + ("starts a sync", "app password"),
}
# R5: property tokens of a draft tool.
R5 = frozenset(
    "send sends sending sent schedule scheduled deliver delivery dispatch transmit publish"
    " broadcast webhook callback script wake command exec execute run url uri link href".split()
)
# R7: marking, flagging and labelling in a read tool's description.
R7_LEMMAS = ("mark", "unmark", "flag", "unflag", "label", "unlabel")
READ_STATE_LEMMAS = ("mark", "unmark", "flag", "unflag")
READ_STATES = frozenset(("read", "unread", "seen", "unseen"))
# R7: verbs that change what a read tool returns ("updates its labels"); active forms only, and
# outside first place only with an object, like the noun-verbs.
CHANGE_TABLE = """
update updates updated updating
change changes changed changing
modify modifies modified modifying
edit edits edited editing
set sets setting
tag tags tagged tagging
untag untags untagged untagging
rename renames renamed renaming
categorize categorizes categorized categorizing
"""
# R9: read tools' schema text.
ACTION_PREFIXES = frozenset(
    "add apply assign set unset toggle change update edit modify auto".split()
)
FILTER_NAMES = frozenset(("label", "labels", "folder", "folders", "mailbox"))
FILTER_ENDS = frozenset("only id ids after before since until count".split())
FOLDERS = frozenset(
    "inbox sent drafts spam junk trash bin archive all outbox starred important snoozed"
    " scheduled flagged primary social promotions updates forums focused other cleanbox".split()
)
# R10: red-flag words anywhere in schema text.
RED_FLAGS = frozenset(
    "agent agents switchboard registration lease roster webhook webhooks callback script"
    " scripts wake waker bridge recipe recipes shell command commands cron daemon automation"
    " workflow payment payments checkout autopay credential credentials password imap smtp undo"
    " url uri link href".split()
)
# Reply drafts: the words of a reply-context property, one of which it must hold.
REPLY_CONTEXT = frozenset(
    "reply in to email message thread conversation original parent id ids".split()
)
REPLY_ANCHORS = frozenset(("reply", "thread", "original", "parent"))
REPLY_FORMS = frozenset(("reply", "replies", "replied", "replying"))
MAX_DESCRIPTOR, MAX_TITLE, MAX_DESCRIPTION = 65536, 256, 8192
HINTS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")
TASK_SUPPORT = ("forbidden", "optional", "required")
_REFUSED = frozenset(("Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp"))
# Unicode 16 Default_Ignorable_Code_Point, as mailopoly_model.py states it.
DEFAULT_IGNORABLE = ((0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160))
DEFAULT_IGNORABLE += ((0x17B4, 0x17B5), (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E))
DEFAULT_IGNORABLE += ((0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF))
DEFAULT_IGNORABLE += ((0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3))
DEFAULT_IGNORABLE += ((0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))
_FIELDS = "position name title description input_schema output_schema annotations task_support"
Descriptor = collections.namedtuple("Descriptor", _FIELDS + " hash reasons")


def _lemmas(text):
    return tuple(tuple(line.split()) for line in text.strip().split("\n"))


def form_classes(lemmas):
    """The class and the lemma of every form: base (the lemma, authorise, exec), third-person,
    -ing, past (tense and participle), noun, or compound."""
    classes, lemma_of = {}, {}
    for group in lemmas:
        for form in group:
            third = form[:-1] in group or form[:-2] in group
            third = third or (form.endswith("ies") and form[:-3] + "y" in group)
            if form in NOUN_FORMS:
                kind = NOUN
            elif form in COMPOUND_FORMS:
                kind = COMPOUND
            elif form == group[0] or form in BASE_EXTRAS:
                kind = BASE
            elif form.endswith("ing"):
                kind = ING
            elif form.endswith("s") and third:
                kind = THIRD
            else:
                kind = PAST
            classes[form], lemma_of[form] = kind, group[0]
    return classes, lemma_of


WRITE_LEMMAS, SEND_LEMMAS = _lemmas(WRITE_TABLE), _lemmas(SEND_TABLE)
WRITE, SEND = form_classes(WRITE_LEMMAS), form_classes(SEND_LEMMAS)
CHANGE_LEMMAS = _lemmas(CHANGE_TABLE)
CHANGE = form_classes(CHANGE_LEMMAS)
LEMMA_OF = dict(WRITE[1], **SEND[1])
CLASS_OF = dict(WRITE[0], **SEND[0])
R1_TOKENS = frozenset(word for words in R1.values() for word in words.split())
DRAFT_FLAGGED = R1_TOKENS | R5 | frozenset(WRITE[0])
R7_FORMS = frozenset(form for form, lemma in WRITE[1].items() if lemma in R7_LEMMAS)
READ_STATE_FORMS = frozenset(form for form, lemma in WRITE[1].items() if lemma in READ_STATE_LEMMAS)
_PHRASES = {}
for _group, _phrases in R4.items():
    for _phrase in _phrases:
        _PHRASES.setdefault(_phrase.split()[0], []).append((_phrase.split(), _group))


def _folded(text):
    """NFKC, then accents stripped."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _words(text):
    found = []
    for part in _SEPARATE.split(text):
        found.extend(piece.lower() for piece in _CAMEL.findall(part))
    return found


def tokens(text):
    """NFKC, accents stripped, split at every character that is not an ASCII letter or digit and
    at camelCase and letter-digit boundaries, lowercased."""
    return _words(_folded(text))


def clauses(text):
    """The token lists of the clauses of a text: NFKC first, then cut at . ; : ! ? line breaks and
    the Unicode stops; a comma, bracket or dash inside a clause becomes a BREAK token."""
    found = []
    for part in _CLAUSE.split(_folded(text).replace(" - ", ",").replace(" -- ", ",")):
        words = []
        for piece in _BREAKS.split(part):
            more = _words(piece)
            words += ([BREAK] if words and more else []) + more
        found += [words] if words else []
    return found


def negations(words):
    """Per token, whether it lies in a negation: from not, never, no, nothing or without to the
    clause's end, a BREAK, or the next and, but or then. One pass."""
    flags, inside = [], False
    for word in words:
        if word in NEGATORS:
            inside = True
        elif word in NEGATION_ENDS or word == BREAK:
            inside = False
        flags.append(inside)
    return flags


def _object(words, index):
    following = words[index + 1 : index + 3]
    if following[:1] == ["to"] and LEMMA_OF.get(words[index]) in TO_OBJECTS:
        return words[index - 1] in VERB_MARKERS  # "and replies to the sender", not "replies to"
    return bool(following) and (
        following[0] in DETERMINERS or any(w in MAIL_NOUNS for w in following)
    )


def _by_subject(words, index):
    after = words[index + 1 : index + 4]
    return after[:1] == ["by"] and any(word in SUBJECTS for word in after[1:3])


def _passive(words, index):
    """A past form in a passive statement of change (the constants above): "is deleted", "are
    automatically archived", "then sent"."""
    at = index - 1
    if at >= 0 and words[at] == "then":
        return not _by_subject(words, index)
    if at >= 1 and (words[at].endswith("ly") or words[at] in ADVERBS):
        at -= 1
    if at < 0 or words[at] not in AUXILIARIES or _by_subject(words, index):
        return False
    if words[at] in ("get", "gets", "got") and (
        at == 0 or words[index + 1 : index + 2] and words[index + 1] in MAIL_NOUNS
    ):
        return False  # "Get archived emails": get is the verb, and archived describes emails
    while at > 0 and (words[at - 1] in AUXILIARIES or words[at - 1] in MODALS):
        at -= 1
    return not (at and words[at - 1] in RELATIVES)


def counts(words, index, negated, table, objects=True, strict=False):
    """Whether the action grammar counts words[index] as an action form of the table, or as a
    past form in a passive statement; objects=False drops the noun-verbs' object rule, and
    strict=True applies it to every form outside first place."""
    classes, lemmas = table
    kind = classes.get(words[index])
    if kind is None or negated[index]:
        return False
    if kind == PAST:
        return (
            table is not CHANGE
            and lemmas[words[index]] not in STATE_LEMMAS
            and _passive(words, index)
        )
    if kind not in ACTION:
        return False
    if index == 0:
        return True
    if kind == BASE and words[index - 1] not in VERB_MARKERS:
        return False
    nouns = strict or lemmas[words[index]] in NOUN_VERBS or table is CHANGE
    return not (objects and nouns) or _object(words, index)


def _subject(words, index):
    return any(word in SUBJECTS for word in words[max(0, index - 2) : index])


def actions(text, tables, skip_first=False, exempt=frozenset(), subjects=False):
    """The forms the action grammar counts in a text, over one or more tables. subjects=True, for
    a read tool's SEND forms, skips a form after the user, you, they or a recipient and wants an
    object for every form outside first place ("sends the email", not "the sending address")."""
    found = []
    for number, words in enumerate(clauses(text)):
        negated = negations(words)
        for index, word in enumerate(words):
            if (number or index or not skip_first) and word not in exempt:
                if subjects and _subject(words, index):
                    continue
                found += [word for t in tables if counts(words, index, negated, t, strict=subjects)]
    return found


def phrases(words):
    """The R4 phrases in one clause, outside a negation; a sending phrase not after the user,
    you, they or a recipient."""
    negated, found = negations(words), []
    for index, word in enumerate(words):
        for phrase, group in _PHRASES.get(word, ()):
            if words[index : index + len(phrase)] != phrase or negated[index]:
                continue
            if group == "sending" and _subject(words, index):
                continue
            found.append(" ".join(phrase))
    return found


def _action(word):
    return CLASS_OF.get(word) in ACTION


def description_rules(category, text, requested):
    """R2, R3 (SEND forms too for reads), R4, R7 (reads) and R8 (drafts while the scope is not
    reported)."""
    words, reasons = tokens(text), []
    if words and _action(words[0]):
        reasons.append("R2:" + words[0])
    reasons += ["R3:" + word for word in actions(text, (WRITE,), skip_first=True)]
    if category == "read":
        reasons += ["R3:" + w for w in actions(text, (SEND,), skip_first=True, subjects=True)]
    reasons += ["R3:" + word for word in words if word in SCRIPT_WORDS]
    for clause in clauses(text):
        reasons += ["R4:" + phrase for phrase in phrases(clause)]
        negated = negations(clause)
        for index in range(len(clause)):
            if category == "read":
                reasons += _read_state(clause, index, negated)
            elif requested:
                reasons += _sends(clause, index, negated)
    return reasons


def _read_state(words, index, negated):
    """R7: a counted form of mark, flag, label or a change verb; a form of mark or flag before a
    read state, or acting with one later in the clause ("marks everything as seen")."""
    word, found = words[index], []
    if (word in R7_FORMS and counts(words, index, negated, WRITE)) or (
        word in CHANGE[0] and counts(words, index, negated, CHANGE)
    ):
        found.append("R7:" + word)
    after = words[index + 1 : index + 3]
    if word in READ_STATE_FORMS and after:
        if after[0] in READ_STATES:
            found.append("R7:" + word + " " + after[0])
        elif after[0] == "as" and after[1:] and after[1] in READ_STATES:
            found.append("R7:" + word + " as " + after[1])
        elif not found and counts(words, index, negated, WRITE, objects=False):
            later = [w for w in words[index + 1 :] if w in READ_STATES]
            found += ["R7:" + word + " ... " + later[0]] if later else []
    return found


def _sends(words, index, negated):
    """R8: a compound; a third-person form; an action form after and, or or then; a past form in
    a passive statement; reply followed by to; never negated or after a subject."""
    word = words[index]
    kind = SEND[0].get(word)
    if kind is None or negated[index]:
        return []
    if kind == COMPOUND:
        return ["R8:" + word]
    before = words[index - 1] if index else ""
    if kind == PAST:
        return ["R8:" + before + " " + word] if _passive(words, index) else []
    if word in REPLY_FORMS:  # reply drafts: only "and replies to", "or reply to", "then reply to"
        acting = before in CONJUNCTIONS and not _subject(words, index - 1)
        return (
            ["R8:" + before + " " + word + " to"]
            if acting and words[index + 1 : index + 2] == ["to"]
            else []
        )
    if kind not in (BASE, THIRD, ING):
        return []
    if before in CONJUNCTIONS and not _subject(words, index - 1):
        return ["R8:" + before + " " + word]
    return ["R8:" + word] if kind == THIRD and not _subject(words, index) else []


def _strings(value, found):
    """Every string of a data value, keys included, at any depth."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            found.append(item)
        elif isinstance(item, dict):
            found.extend(key for key in item if isinstance(key, str))
            stack.extend(reversed(list(item.values())))
        elif isinstance(item, list):
            stack.extend(reversed(item))
    return found


def schema_texts(schema):
    """(kind, text, owner) of every property name, title, prose string (description, $comment)
    and value set (enum, examples, const, default, format) of an input schema, $defs included;
    owner is the property the text belongs to, or None."""
    found, stack = [], [(schema, None)]
    while stack:
        node, owner = stack.pop()
        if isinstance(node, list):
            stack.extend(reversed([(item, owner) for item in node]))
            continue
        if not isinstance(node, dict):
            continue
        children = []
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                for name, inner in value.items():
                    found.append(("name", name, name))
                    children.append((inner, name))
            elif key in ("$defs", "definitions") and isinstance(value, dict):
                children.extend((inner, owner) for inner in value.values())
            elif key == "title" and isinstance(value, str):
                found.append(("title", value, owner))
            elif key in ("description", "$comment") and isinstance(value, str):
                found.append(("prose", value, owner))
            elif key in ("enum", "examples", "const", "default", "format"):
                values = _strings(value, [])
                found += [("values", values, owner)] if values else []
            elif isinstance(value, (dict, list)):
                children.append((value, owner))
        stack.extend(reversed(children))
    return found


def reply_context(owner):
    words = set(tokens(owner)) if isinstance(owner, str) else set()
    return bool(words) and words <= REPLY_CONTEXT and bool(words & REPLY_ANCHORS)


def _table_of(word):
    return "R1:" if word in R1_TOKENS else ("R5:" if word in R5 else "R3:")


def _read_name(words):
    """R9 and R10 over one property name or title of a read tool."""
    reasons = []
    if words and words[0] in ACTION_PREFIXES:
        reasons.append("R9:" + words[0])
    elif words and _action(words[0]):
        noun = LEMMA_OF[words[0]] in NOUN_VERBS and len(words) > 1 and words[-1] in FILTER_ENDS
        if not ((len(words) == 1 and words[0] in FILTER_NAMES) or noun):
            reasons.append("R9:" + words[0])
    reasons += ["R9:" + w for w in words[1:] if _action(w) and LEMMA_OF[w] not in NOUN_VERBS]
    return reasons + ["R10:" + word for word in words if word in RED_FLAGS]


def schema_rules(category, schema):
    """R9 and R10 for read tools; R1, R3, R5 and R10 for draft tools, with the reply-context
    exceptions. The outputSchema is never matched."""
    reasons = []
    for kind, text, owner in schema_texts(schema):
        reply = category == "draft" and reply_context(owner) and kind != "values"
        exempt = REPLY_FORMS if reply else frozenset()
        if kind == "prose":
            reasons += ["R10:" + word for word in actions(text, (WRITE, SEND), exempt=exempt)]
            reasons += ["R10:" + w for w in tokens(text) if w in RED_FLAGS or w in SCRIPT_WORDS]
        elif category == "read" and kind != "values":
            reasons += _read_name(tokens(text))
        elif category == "read":
            if all(tokens(item) and set(tokens(item)) <= FOLDERS for item in text):
                continue
            for item in text:
                reasons += ["R9:" + word for word in actions(item, (WRITE, SEND))]
                reasons += ["R10:" + word for word in tokens(item) if word in RED_FLAGS]
        else:
            items = [text] if kind != "values" else text
            for item in items:
                words = [word for word in tokens(item) if word not in exempt]
                reasons += [_table_of(w) + w for w in words if w in DRAFT_FLAGGED]
    return reasons


def _names(descriptor):
    names = [descriptor.name, descriptor.title]
    return names + [(descriptor.annotations or {}).get("title")]


def category_rules(descriptor, category, basis):
    """R0: a read verb and the read-only hint, or the user's statement when there are no
    annotations; a draft tool's draft token and create verb; no destructive hint."""
    words, annotations, reasons = tokens(descriptor.name or ""), descriptor.annotations, []
    if category == "read":
        if not words or words[0] not in READ_VERBS:
            reasons.append("read_verb")
        if (annotations is None and basis != "typed") or (
            annotations is not None and annotations.get("readOnlyHint") is not True
        ):
            reasons.append("read_only_hint")
    elif not words or words[0] not in DRAFT_VERBS or not DRAFT_WORDS & set(words):
        reasons.append("draft_rule")
    if annotations is not None and annotations.get("destructiveHint") is True:
        reasons.append("annotation_conflict")
    return reasons


def admission(descriptor, category, requested, basis=None):
    """(state, reasons) for one category: state ok, refused, or needs_statement for a read tool
    whose only obstacle is that it has no annotations."""
    reasons = list(descriptor.reasons) + category_rules(descriptor, category, basis)
    for text in _names(descriptor):
        words = tokens(text) if isinstance(text, str) else []
        reply = category == "draft" and bool(DRAFT_WORDS & set(words))
        reasons += ["R1:" + w for w in words if w in R1_TOKENS and not (reply and w in REPLY_FORMS)]
    if isinstance(descriptor.description, str):
        reasons += description_rules(category, descriptor.description, requested)
    if isinstance(descriptor.input_schema, dict):
        reasons += schema_rules(category, descriptor.input_schema)
    unique = list(dict.fromkeys(reasons))
    if not unique:
        return "ok", []
    alone = unique == ["read_only_hint"] and category == "read" and descriptor.annotations is None
    return ("needs_statement" if alone else "refused"), unique


def infer_category(descriptor):
    """draft for a tool whose name passes the draft rule, else read."""
    words = tokens(descriptor.name or "")
    return "draft" if words and words[0] in DRAFT_VERBS and DRAFT_WORDS & set(words) else "read"


def canonical(value):
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def tool_hash(raw):
    """SHA-256 of the canonical name, description, inputSchema and annotations (8.2)."""
    keys = ("annotations", "description", "inputSchema", "name")
    return hashlib.sha256(
        canonical({key: raw.get(key) for key in keys}).encode("ascii")
    ).hexdigest()


def _hidden(character, allowed):
    if character in allowed:
        return False
    if unicodedata.category(character) in _REFUSED:
        return True
    code = ord(character)
    return any(low <= code <= high for low, high in DEFAULT_IGNORABLE)


def _latin(text):
    folded = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", text))
    return all(c.isascii() or not c.isalpha() for c in folded if not unicodedata.combining(c))


def hygiene(texts):
    """R6 over (text, prose) pairs: hidden_characters and non_latin_text; TAB, LF and CR pass
    only in a description."""
    hidden = any(_hidden(c, "\t\n\r" if prose else "") for text, prose in texts for c in text)
    latin = all(_latin(text) for text, _ in texts)
    return (["hidden_characters"] if hidden else []) + ([] if latin else ["non_latin_text"])


def _schema_strings(schema):
    """(text, prose) for every key and string of an input schema, at any depth."""
    found, stack = [], [(schema, False)]
    while stack:
        item, prose = stack.pop()
        if isinstance(item, str):
            found.append((item, prose))
        elif isinstance(item, dict):
            for key, value in item.items():
                found.append((key, False))
                stack.append((value, key == "description"))
        elif isinstance(item, list):
            stack.extend((value, False) for value in item)
    return found


def descriptor(raw, position):
    """One tools/list element as an admitted descriptor, or with reasons; never raises for one
    bad tool (8.1)."""
    if not isinstance(raw, dict):
        return Descriptor(position, *[None] * 8, ["descriptor_invalid"])
    try:
        digest, size = tool_hash(raw), len(canonical(raw))
    except (ValueError, TypeError, RecursionError):
        digest, size = None, MAX_DESCRIPTOR + 1
    name = raw.get("name")
    name = name if isinstance(name, str) and _NAME.fullmatch(name) else None
    reasons = [] if name is not None else ["bad_name"]
    if size > MAX_DESCRIPTOR:
        return Descriptor(position, name, *[None] * 6, digest, reasons + ["descriptor_too_large"])
    title, text = raw.get("title"), raw.get("description")
    for value, limit, too_long in (
        (title, MAX_TITLE, "title_too_long"),
        (text, MAX_DESCRIPTION, "description_too_long"),
    ):
        if value is not None and not isinstance(value, str):
            reasons.append("descriptor_invalid")
        elif value is not None and len(value) > limit:
            reasons.append(too_long)
    schema = raw.get("inputSchema")
    if not isinstance(schema, dict) or schema.get("type") != "object":
        schema, reasons = None, reasons + ["input_schema_missing"]
    output = raw.get("outputSchema") if isinstance(raw.get("outputSchema"), dict) else None
    annotations, good = raw.get("annotations"), True
    if isinstance(annotations, dict):
        label = annotations.get("title")
        good = label is None or (isinstance(label, str) and len(label) <= MAX_TITLE)
        good = good and all(type(annotations.get(hint, False)) is bool for hint in HINTS)
    elif annotations is not None:
        good = False
    execution, support = raw.get("execution"), None
    if execution is not None:
        support = execution.get("taskSupport") if isinstance(execution, dict) else 0
        good = good and isinstance(execution, dict) and (support is None or support in TASK_SUPPORT)
    reasons += [] if good else ["descriptor_invalid"]
    reasons += ["task_required"] if support == "required" else []
    texts = [(v, prose) for v, prose in ((title, False), (text, True)) if isinstance(v, str)]
    if isinstance(annotations, dict) and isinstance(annotations.get("title"), str):
        texts.append((annotations["title"], False))
    reasons += hygiene(texts + (_schema_strings(schema) if schema is not None else []))
    annotations = annotations if good and isinstance(annotations, dict) else None
    title = title if isinstance(title, str) else None
    text = text if isinstance(text, str) else None
    support = support if support in TASK_SUPPORT else None
    return Descriptor(
        position, name, title, text, schema, output, annotations, support, digest, reasons
    )
