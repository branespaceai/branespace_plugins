"""Standard-library RS256 signing for Google's service-account JWT assertion.

RSASSA-PKCS1-v1_5 with SHA-256 (RFC 8017, sections 8.2.1 and 9.2) over a
two-prime RSA key from an unencrypted PKCS#8 PEM (RFC 5208 / RFC 5958 v1, in
RFC 7468's strict textual encoding): the "private_key" of a Google
service-account JSON key.

Safeguards:
- a strict, minimal DER reader: definite minimal lengths, minimal positive
  INTEGERs, exact structure, no trailing bytes and canonical base64;
- key consistency: e = 65537, a 2048- to 4096-bit modulus, p * q = n, CRT values
  and d consistent with e, and a sign/verify self-test when the key loads;
- base blinding (m * r^e) and exponent blinding (dP + k(p - 1)) on every
  signature, against timing correlation with the message or exponent bits;
- verify-after-sign (s^e mod n == m) before any byte leaves this module, against
  the Bellcore CRT fault attack.

CPython's pow() is not constant-time; blinding is the mitigation. Every error
is a fixed content-free code, and no representation shows key material.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import math
import re
import secrets
from dataclasses import dataclass

MIN_BITS = 2048
MAX_BITS = 4096
PUBLIC_EXPONENT = 65537
MAX_PEM_CHARS = 8192  # A 4096-bit PKCS#8 PEM is about 3.3 KB.
BLINDING_BITS = 64
_RSA_ENCRYPTION = bytes.fromhex("2a864886f70d010101")  # 1.2.840.113549.1.1.1
# The DER DigestInfo prefix for SHA-256 (RFC 8017, section 9.2, note 1).
_SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")
_BEGIN = "-----BEGIN PRIVATE KEY-----"
_END = "-----END PRIVATE KEY-----"
_B64_LINE = re.compile(r"[A-Za-z0-9+/]{1,64}={0,2}")
_PROBE = b"branespace pairwise consistency"


class KeyRejected(ValueError):
    """Content-free: the value is not an acceptable RSA signing key."""


class SigningFault(RuntimeError):
    """The computed signature failed its own verification; nothing was emitted."""


@dataclass(frozen=True, repr=False, eq=False)
class PrivateKey:
    n: int
    e: int
    p: int
    q: int
    dp: int
    dq: int
    qinv: int

    @property
    def size(self) -> int:
        return (self.n.bit_length() + 7) // 8

    def __repr__(self) -> str:
        return "<redacted RSA private key>"

    def __reduce_ex__(self, protocol):
        raise TypeError("private_key_not_serializable")


def _pem_body(text: object) -> bytes:
    if type(text) is not str or not 0 < len(text) <= MAX_PEM_CHARS:
        raise KeyRejected("pem")
    lines = text.split("\n")
    if lines[-1] == "":  # One optional final newline.
        lines.pop()
    if len(lines) < 3 or lines[0] != _BEGIN or lines[-1] != _END:
        raise KeyRejected("pem")
    body = lines[1:-1]
    # RFC 7468 strict: every line but the last is exactly 64 characters.
    if any(len(line) != 64 for line in body[:-1]) or not 0 < len(body[-1]) <= 64:
        raise KeyRejected("pem")
    if any(_B64_LINE.fullmatch(line) is None for line in body):
        raise KeyRejected("pem")
    joined = "".join(body)
    if "=" in joined.rstrip("="):
        raise KeyRejected("pem")
    try:
        der = base64.b64decode(joined, validate=True)
    except binascii.Error, ValueError:
        raise KeyRejected("pem") from None
    # Canonical only: non-zero unused bits in the final quantum are refused.
    if base64.b64encode(der).decode("ascii") != joined:
        raise KeyRejected("pem")
    return der


def _tlv(data: bytes, pos: int, tag: int) -> tuple[bytes, int]:
    """(contents, next position) of one DER element with the expected tag."""
    if pos + 2 > len(data) or data[pos] != tag:
        raise KeyRejected("der")
    first = data[pos + 1]
    pos += 2
    if first < 0x80:
        length = first
    else:
        count = first & 0x7F
        # 0x80 (indefinite) and more than two length bytes are refused.
        if not 1 <= count <= 2 or pos + count > len(data):
            raise KeyRejected("der")
        raw = data[pos : pos + count]
        pos += count
        length = int.from_bytes(raw, "big")
        if raw[0] == 0 or length < 0x80:  # A non-minimal length encoding.
            raise KeyRejected("der")
    end = pos + length
    if end > len(data):
        raise KeyRejected("der")
    return data[pos:end], end


def _integer(data: bytes, pos: int, *, max_bytes: int) -> tuple[int, int]:
    body, pos = _tlv(data, pos, 0x02)
    if not 0 < len(body) <= max_bytes or body[0] & 0x80:  # Empty, oversized or negative.
        raise KeyRejected("der")
    if len(body) > 1 and body[0] == 0 and not body[1] & 0x80:  # Non-minimal.
        raise KeyRejected("der")
    return int.from_bytes(body, "big"), pos


def _sequence(data: bytes) -> bytes:
    contents, end = _tlv(data, 0, 0x30)
    if end != len(data):
        raise KeyRejected("der")
    return contents


def parse_der(der: bytes) -> PrivateKey:
    """An RSA key from unencrypted PKCS#8 v1 DER, or KeyRejected."""
    if type(der) is not bytes:
        raise KeyRejected("der")
    limit = MAX_BITS // 8 + 1
    info = _sequence(der)
    version, pos = _integer(info, 0, max_bytes=1)
    if version != 0:  # v2 (OneAsymmetricKey with a public key) is not expected.
        raise KeyRejected("der")
    algorithm, pos = _tlv(info, pos, 0x30)
    oid, apos = _tlv(algorithm, 0, 0x06)
    if oid != _RSA_ENCRYPTION:  # EC, DSA, Ed25519, RSASSA-PSS and the rest.
        raise KeyRejected("key_type")
    params, apos = _tlv(algorithm, apos, 0x05)
    if params or apos != len(algorithm):
        raise KeyRejected("der")
    octets, pos = _tlv(info, pos, 0x04)
    if pos != len(info):  # Attributes [0] or trailing data.
        raise KeyRejected("der")
    rsa = _sequence(octets)
    values = []
    pos = 0
    for _ in range(9):
        value, pos = _integer(rsa, pos, max_bytes=limit)
        values.append(value)
    if pos != len(rsa):
        raise KeyRejected("der")
    version, n, e, d, p, q, dp, dq, qinv = values
    if version != 0:  # Multi-prime (version 1) is refused.
        raise KeyRejected("der")
    return _checked(n, e, d, p, q, dp, dq, qinv)


def _checked(n, e, d, p, q, dp, dq, qinv) -> PrivateKey:
    bits = n.bit_length()
    if not MIN_BITS <= bits <= MAX_BITS or n % 2 == 0:
        raise KeyRejected("size")
    if e != PUBLIC_EXPONENT:
        raise KeyRejected("exponent")
    if (
        p == q
        or not 1 < p < n
        or not 1 < q < n
        or p * q != n
        or abs(p.bit_length() - q.bit_length()) > 1
        or not 0 < d < n
        or not 0 < dp < p - 1
        or not 0 < dq < q - 1
        or not 0 < qinv < p
        or dp != d % (p - 1)
        or dq != d % (q - 1)
        or (e * dp) % (p - 1) != 1
        or (e * dq) % (q - 1) != 1
        or (qinv * q) % p != 1
        or (e * d) % ((p - 1) * (q - 1) // math.gcd(p - 1, q - 1)) != 1
    ):
        raise KeyRejected("inconsistent")
    key = PrivateKey(n, e, p, q, dp, dq, qinv)
    # The self-test catches a composite factor and any residual mismatch.
    try:
        probe = sign(key, _PROBE)
    except SigningFault:
        probe = None  # Refused below, outside the handler.
    if probe is None or not verify(key.n, key.e, _PROBE, probe):
        raise KeyRejected("inconsistent")
    return key


def load_pem(text: object) -> PrivateKey:
    return parse_der(_pem_body(text))


def _encode(message: bytes, size: int) -> int:
    digest = _SHA256_PREFIX + hashlib.sha256(message).digest()
    padded = b"\x00\x01" + b"\xff" * (size - len(digest) - 3) + b"\x00" + digest
    return int.from_bytes(padded, "big")


def _crt(key: PrivateKey, c: int, dp: int, dq: int) -> int:
    """Garner recombination; a separate function so tests can inject faults."""
    s1 = pow(c, dp, key.p)
    s2 = pow(c, dq, key.q)
    h = (key.qinv * (s1 - s2)) % key.p
    return s2 + h * key.q


def _random_unit(n: int) -> int:
    while True:
        r = secrets.randbelow(n - 3) + 2
        if math.gcd(r, n) == 1:
            return r


def sign(key: PrivateKey, message: bytes) -> bytes:
    """RSASSA-PKCS1-v1_5-SIGN with SHA-256; raises SigningFault instead of leaking."""
    if type(key) is not PrivateKey or type(message) is not bytes:
        raise TypeError("rs256_input_invalid")
    m = _encode(message, key.size)
    r = _random_unit(key.n)
    c = (m * pow(r, key.e, key.n)) % key.n
    dp = key.dp + secrets.randbits(BLINDING_BITS) * (key.p - 1)
    dq = key.dq + secrets.randbits(BLINDING_BITS) * (key.q - 1)
    s = (_crt(key, c, dp, dq) * pow(r, -1, key.n)) % key.n
    # A wrong CRT half would let anyone factor n from s, so it never leaves.
    if s >= key.n or pow(s, key.e, key.n) != m:
        raise SigningFault("signing_fault")
    return s.to_bytes(key.size, "big")


def verify(n: int, e: int, message: bytes, signature: bytes) -> bool:
    """Complete-encoding comparison, as channel.teams bot_auth.verify_rs256 does."""
    size = (n.bit_length() + 7) // 8
    if len(signature) != size:
        return False
    value = int.from_bytes(signature, "big")
    if value >= n:
        return False
    return hmac.compare_digest(
        pow(value, e, n).to_bytes(size, "big"), _encode(message, size).to_bytes(size, "big")
    )
