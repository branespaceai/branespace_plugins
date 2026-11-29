"""In-process IMAP and SMTP fakes over socket pairs; nothing leaves this process.

The real imaplib and smtplib clients talk to these scripted servers. FakeTLS
replaces only the TLS wrap, recording the host name it was asked to verify;
tests of tls_context() check the real verifying context separately.
"""

from __future__ import annotations

import base64
import re
import socket
import threading
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime
from unittest import mock

from email_channel import mail_api
from tests.doubles import ACCOUNT, PASSWORD

_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
_QUOTED = re.compile(rb'"((?:\\.|[^"\\])*)"')


def imap_date(moment: datetime) -> str:
    moment = moment.astimezone(UTC)
    return f"{moment.day:2d}-{_MONTHS[moment.month - 1]}-{moment.year} {moment:%H:%M:%S} +0000"


class FakeTLS:
    """Stands in for the verifying context; the socket stays plain inside the test."""

    def __init__(self):
        self.hosts = []

    def wrap_socket(self, sock, server_hostname=None):
        self.hosts.append(server_hostname)
        return sock


class Network:
    """tcp_connect for tests: (host, port) to a fake server, over a socket pair."""

    def __init__(self, servers):
        self.servers = dict(servers)
        self.connections = []

    def __call__(self, host, port, timeout):
        self.connections.append((host, port))
        server = self.servers.get((host, port))
        if server is None:
            raise ConnectionRefusedError("no fake server")
        client, remote = socket.socketpair()
        client.settimeout(timeout)
        threading.Thread(target=server.serve, args=(remote,), daemon=True).start()
        return client


@contextmanager
def wired(*servers):
    """Route mail_api to the given fakes; yields (network, tls)."""
    network, tls = Network({server.address: server for server in servers}), FakeTLS()
    with ExitStack() as stack:
        stack.enter_context(mock.patch.object(mail_api, "tcp_connect", network))
        stack.enter_context(mock.patch.object(mail_api, "tls_context", lambda: tls))
        yield network, tls


class _Stream:
    def __init__(self, sock):
        self.sock, self.buffer = sock, b""

    def line(self):
        while b"\r\n" not in self.buffer:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError
            self.buffer += chunk
        line, _, self.buffer = self.buffer.partition(b"\r\n")
        return line

    def send(self, data):
        self.sock.sendall(data)


def header_fields(raw: bytes, names) -> bytes:
    """The named header fields in their original order, with the closing blank line."""
    head = raw.partition(b"\r\n\r\n")[0].split(b"\r\n")
    fields, wanted = [], {name.lower().encode() for name in names}
    for line in head:
        if line[:1] in (b" ", b"\t") and fields:
            fields[-1].append(line)
        else:
            fields.append([line])
    kept = [b"\r\n".join(field) for field in fields if field[0].split(b":")[0].lower() in wanted]
    return b"".join(field + b"\r\n" for field in kept) + b"\r\n"


class FakeIMAP:
    """One IMAP4rev1 folder. ``fail`` maps a command to "bye", "close", "no" or "silent"."""

    address = ("imap.example.net", 993)

    def __init__(self, *, mailbox="INBOX", uidvalidity=7, uidnext=40, capabilities="IMAP4rev1"):
        self.mailbox, self.uidvalidity, self.uidnext = mailbox, uidvalidity, uidnext
        self.capabilities = capabilities
        self.messages = []  # (uid, INTERNALDATE text, raw)
        self.commands = []
        self.fail = {}
        self.uid_after_literal = False
        self.ignore_partial = False  # A misbehaving server that sends more than asked.
        self.extra_fetch = b""
        self.change_validity = False
        self.guard = threading.Lock()

    def deliver(self, raw: bytes, received: datetime) -> int:
        with self.guard:
            uid, self.uidnext = self.uidnext, self.uidnext + 1
            self.messages.append((uid, imap_date(received), raw))
            return uid

    def verbs(self):
        with self.guard:
            return [command for command, _ in self.commands]

    def serve(self, sock):
        stream = _Stream(sock)
        try:
            stream.send(b"* OK Fake IMAP ready\r\n")
            while True:
                line = stream.line()
                tag, _, rest = line.partition(b" ")
                verb, _, args = rest.partition(b" ")
                verb = verb.upper()
                if verb == b"UID":
                    sub, _, args = args.partition(b" ")
                    verb = b"UID " + sub.upper()
                name = verb.decode()
                with self.guard:
                    self.commands.append((name, args))
                    outcome = self.fail.get(name)
                if outcome == "close":
                    return
                if outcome == "silent":
                    stream.line()  # Never answers.
                if outcome == "bye":
                    stream.send(b"* BYE going away\r\n")
                    return
                if outcome == "no":
                    stream.send(tag + b" NO refused\r\n")
                    continue
                if not self.handle(stream, tag, name, args):
                    return
        except EOFError, OSError:
            pass
        finally:
            sock.close()

    def handle(self, stream, tag, name, args):
        ok = tag + b" OK done\r\n"
        if name == "CAPABILITY":
            stream.send(f"* CAPABILITY {self.capabilities}\r\n".encode() + ok)
        elif name == "LOGIN":
            user, password = [
                re.sub(rb"\\(.)", rb"\1", value) for value in _QUOTED.findall(args)
            ] or [b"", b""]
            accepted = (user.decode(), password.decode()) == (ACCOUNT, PASSWORD)
            stream.send(ok if accepted else tag + b" NO [AUTHENTICATIONFAILED] Invalid\r\n")
        elif name == "EXAMINE":
            if args != b'"' + self.mailbox.encode() + b'"':
                stream.send(tag + b" NO no such folder\r\n")
                return True
            with self.guard:
                exists, uidnext = len(self.messages), self.uidnext
            stream.send(
                b"* FLAGS (\\Seen \\Answered)\r\n"
                + f"* {exists} EXISTS\r\n* 0 RECENT\r\n".encode()
                + f"* OK [UIDVALIDITY {self.uidvalidity}] UIDs valid\r\n".encode()
                + f"* OK [UIDNEXT {uidnext}] Predicted next UID\r\n".encode()
                + tag
                + b" OK [READ-ONLY] EXAMINE completed\r\n"
            )
        elif name == "NOOP":
            with self.guard:
                exists = len(self.messages)
                validity = self.uidvalidity + (1 if self.change_validity else 0)
            notice = f"* {exists} EXISTS\r\n".encode()
            if self.change_validity:
                notice += f"* OK [UIDVALIDITY {validity}] changed\r\n".encode()
            stream.send(notice + ok)
        elif name == "UID SEARCH":
            low = int(re.fullmatch(rb"UID ([0-9]+):\*", args)[1])
            with self.guard:
                uids = [uid for uid, _, _ in self.messages]
            top = max(uids, default=None)
            found = [] if top is None else [u for u in uids if u >= low] if low <= top else [top]
            stream.send(("* SEARCH " + " ".join(map(str, found))).rstrip().encode() + b"\r\n" + ok)
        elif name == "UID FETCH":
            uid = int(args.split(b" ")[0])
            limit = int(re.search(rb"<0\.([0-9]+)>", args)[1])
            with self.guard:
                found = [(i, m) for i, m in enumerate(self.messages, 1) if m[0] == uid]
            out = self.extra_fetch
            for sequence, (uid, received, raw) in found:
                body = raw if self.ignore_partial else raw[:limit]
                head = f'* {sequence} FETCH (INTERNALDATE "{received}" RFC822.SIZE {len(raw)} '
                if self.uid_after_literal:
                    tail = f" UID {uid})\r\n"
                else:
                    head += f"UID {uid} "
                    tail = ")\r\n"
                out += head.encode() + f"BODY[]<0> {{{len(body)}}}\r\n".encode() + body
                out += tail.encode()
            stream.send(out + ok)
        elif name == "FETCH":
            low, high = (int(value) for value in args.split(b" ")[0].split(b":"))
            names = re.search(rb"HEADER\.FIELDS \(([^)]*)\)", args)[1].decode().split()
            limit = int(re.search(rb"<0\.([0-9]+)>", args)[1])
            with self.guard:
                listed = list(enumerate(self.messages, 1))[low - 1 : high]
            out = b""
            for sequence, (uid, received, raw) in listed:
                fields = header_fields(raw, names)[:limit]
                out += (
                    f'* {sequence} FETCH (UID {uid} INTERNALDATE "{received}" '
                    f"BODY[HEADER.FIELDS ({' '.join(names)})]<0> {{{len(fields)}}}\r\n"
                ).encode()
                out += fields + b")\r\n"
            stream.send(out + ok)
        elif name == "LOGOUT":
            stream.send(b"* BYE logging out\r\n" + ok)
            return False
        else:
            stream.send(tag + b" BAD not supported by this fake\r\n")
        return True


class FakeSMTP:
    """One submission server. ``replies`` overrides MAIL, RCPT, DATA and END (after the dot).

    An END of "close" drops the connection after the data instead of answering.
    """

    def __init__(self, *, port=465, starttls=False, offer_starttls=True, replies=None):
        self.address = ("smtp.example.net", port)
        self.starttls, self.offer_starttls = starttls, offer_starttls
        self.replies = {"MAIL": "250 OK", "RCPT": "250 OK", "DATA": "354 Go", "END": "250 Queued"}
        self.replies.update(replies or {})
        self.sessions = []
        self.guard = threading.Lock()

    def serve(self, sock):
        stream = _Stream(sock)
        session = {"ehlo": [], "tls": not self.starttls, "auth": None, "mail": [], "rcpt": []}
        with self.guard:
            self.sessions.append(session)
        try:
            stream.send(b"220 smtp.example.net ESMTP fake\r\n")
            while True:
                line = stream.line().decode("ascii")
                verb = line.split(" ")[0].upper()
                if verb == "EHLO":
                    session["ehlo"].append(line[5:])
                    lines = ["smtp.example.net"]
                    if self.starttls and self.offer_starttls and not session["tls"]:
                        lines.append("STARTTLS")
                    if session["tls"]:
                        lines.append("AUTH PLAIN")
                    lines.append("8BITMIME")
                    stream.send(
                        "".join(
                            f"250{'-' if i < len(lines) - 1 else ' '}{text}\r\n"
                            for i, text in enumerate(lines)
                        ).encode()
                    )
                elif verb == "STARTTLS":
                    session["tls"] = True
                    stream.send(b"220 Ready to start TLS\r\n")
                elif verb == "AUTH":
                    decoded = base64.b64decode(line.split(" ")[2]).split(b"\0")
                    session["auth"] = (decoded[1].decode(), decoded[2].decode() == PASSWORD)
                    accepted = session["auth"] == (ACCOUNT, True)
                    stream.send(b"235 OK\r\n" if accepted else b"535 Rejected\r\n")
                elif verb == "MAIL":
                    session["mail"].append(line)
                    stream.send(self.replies["MAIL"].encode() + b"\r\n")
                elif verb == "RCPT":
                    session["rcpt"].append(line)
                    stream.send(self.replies["RCPT"].encode() + b"\r\n")
                elif verb == "DATA":
                    stream.send(self.replies["DATA"].encode() + b"\r\n")
                    if not self.replies["DATA"].startswith("354"):
                        continue
                    data = []
                    while (part := stream.line()) != b".":
                        data.append(part[1:] if part.startswith(b"..") else part)
                    session["data"] = b"\r\n".join(data) + b"\r\n"
                    if self.replies["END"] == "close":
                        return
                    stream.send(self.replies["END"].encode() + b"\r\n")
                elif verb == "QUIT":
                    session["quit"] = True
                    stream.send(b"221 Bye\r\n")
                    return
                else:
                    stream.send(b"502 Not supported\r\n")
        except EOFError, OSError:
            pass
        finally:
            sock.close()
