"""The stdlib RS256 signer: strict parsing, consistency, blinding and the fault check."""

from __future__ import annotations

import base64
import math
import os
import pickle
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from googlechat_channel import rs256
from googlechat_channel.rs256 import KeyRejected, SigningFault
from tests.doubles import KEY_2048, KEY_2048_OTHER, KEY_3072, KEY_4096

KEYS = {"2048": KEY_2048, "2048-other": KEY_2048_OTHER, "3072": KEY_3072, "4096": KEY_4096}
OPENSSL = next(
    (
        path
        for path in ("/usr/bin/openssl", shutil.which("openssl"))
        if path and os.access(path, os.X_OK)
    ),
    None,
)
MESSAGES = [b"", b"a", b"eyJhbGciOiJSUzI1NiJ9.eyJpc3MiOiJ4In0", bytes(range(256)) * 17]
OIDS = {
    "ec": "2a8648ce3d0201",
    "dsa": "2a8648ce380401",
    "ed25519": "2b6570",
    "rsassa-pss": "2a864886f70d01010a",
}


def length(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(raw)]) + raw


def tlv(tag: int, body: bytes, *, raw_length: bytes | None = None) -> bytes:
    return bytes([tag]) + (length(len(body)) if raw_length is None else raw_length) + body


def integer(value: int) -> bytes:
    return tlv(0x02, value.to_bytes((value.bit_length() + 8) // 8, "big"))


def algorithm(oid_hex: str = "2a864886f70d010101", params: bytes = b"\x05\x00") -> bytes:
    return tlv(0x30, tlv(0x06, bytes.fromhex(oid_hex)) + params)


def pkcs8(values, *, version=None, algo=None, extra_info=b"", extra_rsa=b"", encoded=None):
    fields = encoded if encoded is not None else [integer(v) for v in values]
    rsa = tlv(0x30, b"".join(fields) + extra_rsa)
    head = integer(0) if version is None else version
    return tlv(0x30, head + (algo or algorithm()) + tlv(0x04, rsa) + extra_info)


def components(pem: str) -> list[int]:
    info = rs256._sequence(rs256._pem_body(pem))
    _, pos = rs256._integer(info, 0, max_bytes=1)
    _, pos = rs256._tlv(info, pos, 0x30)
    octets, _ = rs256._tlv(info, pos, 0x04)
    rsa = rs256._sequence(octets)
    values, pos = [], 0
    for _ in range(9):
        value, pos = rs256._integer(rsa, pos, max_bytes=2000)
        values.append(value)
    return values


def to_pem(der: bytes, label: str = "PRIVATE KEY") -> str:
    body = base64.b64encode(der).decode("ascii")
    lines = [body[i : i + 64] for i in range(0, len(body), 64)]
    return "\n".join([f"-----BEGIN {label}-----", *lines, f"-----END {label}-----"]) + "\n"


def reason(test, value, loader=rs256.parse_der) -> str:
    with test.assertRaises(KeyRejected) as caught:
        loader(value)
    return str(caught.exception)


def public(pem: str) -> tuple[int, int]:
    key = rs256.load_pem(pem)
    return key.n, key.e


@unittest.skipIf(OPENSSL is None, "no openssl executable on this computer")
class OpenSSLCrossCheckTests(unittest.TestCase):
    """Signatures byte-identical to the system OpenSSL (LibreSSL on macOS, OpenSSL 3 on Linux)."""

    def openssl(self, *args, cwd):
        return subprocess.run([OPENSSL, *args], cwd=cwd, capture_output=True, check=True)

    def test_signatures_match_openssl_and_openssl_verifies_ours(self):
        rng = random.Random(2026)
        with tempfile.TemporaryDirectory() as folder:
            where = Path(folder)
            for name, pem in KEYS.items():
                (where / "key.pem").write_text(pem)
                self.openssl("pkey", "-in", "key.pem", "-pubout", "-out", "pub.pem", cwd=where)
                key = rs256.load_pem(pem)
                for message in [*MESSAGES, rng.randbytes(rng.randrange(1, 4096))]:
                    (where / "message").write_bytes(message)
                    self.openssl(
                        "dgst", "-sha256", "-sign", "key.pem", "-out", "sig", "message", cwd=where
                    )
                    with self.subTest(key=name, size=len(message)):
                        ours = rs256.sign(key, message)
                        self.assertEqual(ours, (where / "sig").read_bytes())
                        (where / "ours").write_bytes(ours)
                        done = subprocess.run(
                            [OPENSSL, "dgst", "-sha256", "-verify", "pub.pem", "-signature"]
                            + ["ours", "message"],
                            cwd=where,
                            capture_output=True,
                        )
                        self.assertEqual(done.returncode, 0)

    def test_a_freshly_generated_openssl_key_signs_identically(self):
        with tempfile.TemporaryDirectory() as folder:
            where = Path(folder)
            generate = ("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048")
            self.openssl(*generate, "-out", "k.pem", cwd=where)
            key = rs256.load_pem((where / "k.pem").read_text())
            (where / "message").write_bytes(b"header.claims")
            self.openssl("dgst", "-sha256", "-sign", "k.pem", "-out", "sig", "message", cwd=where)
            self.assertEqual(rs256.sign(key, b"header.claims"), (where / "sig").read_bytes())


class KeyTests(unittest.TestCase):
    def test_accepted_sizes_sign_and_verify(self):
        for name, pem in KEYS.items():
            with self.subTest(key=name):
                key = rs256.load_pem(pem)
                signature = rs256.sign(key, b"payload")
                self.assertEqual(len(signature), key.size)
                self.assertTrue(rs256.verify(key.n, key.e, b"payload", signature))
                self.assertFalse(rs256.verify(key.n, key.e, b"payloaD", signature))
                tampered = signature[:-1] + bytes([signature[-1] ^ 1])
                self.assertFalse(rs256.verify(key.n, key.e, b"payload", tampered))
                self.assertFalse(rs256.verify(key.n, key.e, b"payload", signature[1:]))
        n, e = public(KEY_2048_OTHER)
        signature = rs256.sign(rs256.load_pem(KEY_2048), b"payload")
        self.assertFalse(rs256.verify(n, e, b"payload", signature))

    def test_nothing_shows_key_material(self):
        key = rs256.load_pem(KEY_2048)
        self.assertEqual(repr(key), "<redacted RSA private key>")
        self.assertNotIn(str(key.p), repr(key) + str(key))
        with self.assertRaises(TypeError):
            pickle.dumps(key)

    def test_other_algorithms_are_refused_by_oid(self):
        values = components(KEY_2048)
        for name, oid in OIDS.items():
            with self.subTest(name=name):
                der = pkcs8(values, algo=algorithm(oid))
                self.assertEqual(reason(self, to_pem(der), rs256.load_pem), "key_type")

    def test_other_pem_labels_are_refused(self):
        der = rs256._pem_body(KEY_2048)
        for label in ("RSA PRIVATE KEY", "ENCRYPTED PRIVATE KEY", "PUBLIC KEY"):
            with self.subTest(label=label):
                self.assertEqual(reason(self, to_pem(der, label), rs256.load_pem), "pem")

    def test_sizes_and_exponent(self):
        version, n, e, d, p, q, dp, dq, qinv = components(KEY_2048)
        small = (1 << 1023) | 1
        self.assertEqual(reason(self, pkcs8([0, small, e, d, p, q, dp, dq, qinv])), "size")
        just_under = (1 << 2046) | 1
        self.assertEqual(reason(self, pkcs8([0, just_under, e, d, p, q, dp, dq, qinv])), "size")
        # Larger than 4096 bits: refused from the INTEGER length, before any arithmetic.
        for bits in (5120, 8192):
            huge = (1 << (bits - 1)) | 1
            with self.subTest(bits=bits):
                self.assertEqual(reason(self, pkcs8([0, huge, e, d, p, q, dp, dq, qinv])), "der")
        self.assertEqual(reason(self, pkcs8([0, n, 3, d, p, q, dp, dq, qinv])), "exponent")
        self.assertEqual(version, 0)


class PemTests(unittest.TestCase):
    def test_strict_textual_encoding(self):
        text = KEY_2048
        lines = text.rstrip("\n").split("\n")
        body = "".join(lines[1:-1])
        rewrapped = "\n".join(
            [lines[0], *[body[i : i + 76] for i in range(0, len(body), 76)], lines[-1]]
        )
        cases = {
            "crlf": text.replace("\n", "\r\n"),
            "leading space": " " + text,
            "two final newlines": text + "\n",
            "text after end": text + "garbage\n",
            "text before begin": "x\n" + text,
            "76 columns": rewrapped,
            "no end": "\n".join(lines[:-1]),
            "empty": "",
            "bytes": text.encode(),
            "bad character": text.replace("A", "*", 1),
            "inner padding": text.replace(lines[2], lines[2][:-1] + "=", 1),
            "oversized": lines[0] + "\n" + ("A" * 64 + "\n") * 130 + lines[-1],
            "header": text.replace("\n", "\nProc-Type: 4,ENCRYPTED\n", 1),
            "not text": None,
        }
        for name, value in cases.items():
            with self.subTest(name):
                self.assertEqual(reason(self, value, rs256.load_pem), "pem")
        self.assertIsInstance(rs256.load_pem(text.rstrip("\n")), rs256.PrivateKey)

    def test_non_canonical_base64_is_refused(self):
        der = rs256._pem_body(KEY_2048)
        # A body whose final quantum is partial, so an unused bit can be set.
        trimmed = der + b"\x00" * ((3 - len(der) % 3) % 3 + 1)
        body = base64.b64encode(trimmed).decode()
        tail = body.rstrip("=")
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        noncanon = tail[:-1] + alphabet[alphabet.index(tail[-1]) | 1] + body[len(tail) :]
        self.assertNotEqual(noncanon, body)
        self.assertEqual(base64.b64decode(noncanon), base64.b64decode(body))  # Decoders accept it.
        lines = [noncanon[i : i + 64] for i in range(0, len(noncanon), 64)]
        pem = "\n".join(["-----BEGIN PRIVATE KEY-----", *lines, "-----END PRIVATE KEY-----"])
        self.assertEqual(reason(self, pem, rs256.load_pem), "pem")


class DerTests(unittest.TestCase):
    def setUp(self):
        self.raw = rs256._pem_body(KEY_2048_OTHER)
        self.values = components(KEY_2048_OTHER)

    def test_reencoding_is_identical(self):
        self.assertEqual(pkcs8(self.values), self.raw)

    def test_malformed_structures(self):
        v = self.values
        n_body = v[1].to_bytes(257, "big")
        oid = tlv(0x06, rs256._RSA_ENCRYPTION)
        rest = [integer(value) for value in v[2:]]
        cases = {
            "trailing byte": self.raw + b"\x00",
            "truncated": self.raw[:-1],
            "indefinite outer length": b"\x30\x80" + self.raw[4:] + b"\x00\x00",
            "three length bytes": b"\x30\x83\x00" + self.raw[2:],
            "length with leading zero": pkcs8(
                v, version=tlv(0x02, b"\x00", raw_length=b"\x82\x00\x01")
            ),
            "three-byte integer length": pkcs8(
                v, encoded=[integer(0), tlv(0x02, n_body, raw_length=b"\x83\x00\x01\x01"), *rest]
            ),
            "long form for short length": pkcs8(
                v, version=tlv(0x02, b"\x00", raw_length=b"\x81\x01")
            ),
            "negative modulus": pkcs8(
                v, encoded=[integer(0), tlv(0x02, v[1].to_bytes(256, "big")), *rest]
            ),
            "non-minimal integer": pkcs8(
                v,
                encoded=[
                    integer(0),
                    integer(v[1]),
                    tlv(0x02, b"\x00\x01\x00\x01"),
                    *[integer(value) for value in v[3:]],
                ],
            ),
            "empty integer": pkcs8(v, encoded=[tlv(0x02, b""), *[integer(x) for x in v[1:]]]),
            "pkcs8 version 1": pkcs8(v, version=integer(1)),
            "rsa multi-prime version": pkcs8(v, encoded=[integer(1), *[integer(x) for x in v[1:]]]),
            "attributes": pkcs8(v, extra_info=tlv(0xA0, b"")),
            "public key field": pkcs8(v, version=integer(1), extra_info=tlv(0x81, b"\x00")),
            "absent NULL": pkcs8(v, algo=tlv(0x30, oid)),
            "non-empty NULL": pkcs8(v, algo=tlv(0x30, oid + b"\x05\x01\x00")),
            "extra algorithm field": pkcs8(v, algo=tlv(0x30, oid + b"\x05\x00\x05\x00")),
            "extra rsa field": pkcs8(v, extra_rsa=integer(1)),
            "missing rsa field": pkcs8(v[:-1]),
            "octet string as bit string": self.raw.replace(b"\x04\x82", b"\x03\x82", 1),
            "length beyond data": self.raw[:2]
            + (int.from_bytes(self.raw[2:4], "big") + 1).to_bytes(2, "big")
            + self.raw[4:],
            "empty": b"",
            "sequence only": b"\x30\x00",
            "not bytes": bytearray(self.raw),
        }
        for name, value in cases.items():
            with self.subTest(name):
                self.assertIn(reason(self, value), {"der", "inconsistent"})

    def test_inconsistent_crt_values(self):
        version, n, e, d, p, q, dp, dq, qinv = self.values
        cases = {
            "dp": [version, n, e, d, p, q, dp + 2, dq, qinv],
            "dq": [version, n, e, d, p, q, dp, dq ^ 4, qinv],
            "qinv": [version, n, e, d, p, q, dp, dq, qinv + 1],
            "d": [version, n, e, d ^ 2, p, q, dp, dq, qinv],
            "swapped primes": [version, n, e, d, q, p, dq, dp, qinv],
            "p equals q": [version, p * p, e, d, p, p, dp, dp, qinv],
            "n not p*q": [version, n + 2, e, d, p, q, dp, dq, qinv],
            "unreduced dp": [version, n, e, d, p, q, dp + (p - 1), dq, qinv],
            "composite factor": [version, n * 3, e, d, p * 3, q, dp, dq, qinv],
        }
        for name, values in cases.items():
            with self.subTest(name):
                self.assertIn(reason(self, pkcs8(values)), {"inconsistent", "size", "der"})

    def test_mutation_fuzz_accepts_nothing_and_raises_nothing_else(self):
        rng = random.Random(1729)
        accepted = other = 0
        for i in range(20_000):
            data = bytearray(self.raw)
            at = rng.randrange(len(data))
            kind = i % 4
            if kind == 0:
                data[at] ^= 1 << rng.randrange(8)
            elif kind == 1:
                data[at] = rng.randrange(256)
            elif kind == 2:
                del data[at : at + rng.randrange(1, 8)]
            else:
                data[at:at] = rng.randbytes(rng.randrange(1, 8))
            if bytes(data) == self.raw:
                continue
            try:
                rs256.parse_der(bytes(data))
                accepted += 1
            except KeyRejected:
                pass
            except Exception:
                other += 1
        self.assertEqual((accepted, other), (0, 0))


class BlindingAndFaultTests(unittest.TestCase):
    def setUp(self):
        self.key = rs256.load_pem(KEY_2048)

    def faulty_crt(self, key, c, dp, dq):
        s1 = pow(c, dp, key.p) ^ 1  # A single flipped bit in the p half.
        s2 = pow(c, dq, key.q)
        return s2 + ((key.qinv * (s1 - s2)) % key.p) * key.q

    def test_every_signature_blinds_the_base_and_the_exponents(self):
        seen = []
        real = rs256._crt

        def recording(key, c, dp, dq):
            seen.append((c, dp, dq))
            return real(key, c, dp, dq)

        m = rs256._encode(b"message", self.key.size)
        with mock.patch.object(rs256, "_crt", recording):
            first = rs256.sign(self.key, b"message")
            second = rs256.sign(self.key, b"message")
        self.assertEqual(first, second)  # PKCS#1 v1.5 is deterministic; blinding is invisible.
        (c1, dp1, dq1), (c2, dp2, dq2) = seen
        self.assertNotIn(m, (c1, c2))
        self.assertNotEqual(c1, c2)
        self.assertNotIn(self.key.dp, (dp1, dp2))
        self.assertNotIn(self.key.dq, (dq1, dq2))
        self.assertEqual((dp1 - self.key.dp) % (self.key.p - 1), 0)
        self.assertEqual((dq2 - self.key.dq) % (self.key.q - 1), 0)

    def test_an_injected_fault_raises_instead_of_emitting(self):
        with mock.patch.object(rs256, "_crt", self.faulty_crt), self.assertRaises(SigningFault):
            rs256.sign(self.key, b"message")

    def test_why_the_check_matters(self):
        # Without the check one faulty signature factors n (Boneh, DeMillo and Lipton, 1997).
        m = rs256._encode(b"message", self.key.size)
        faulty = self.faulty_crt(self.key, m, self.key.dp, self.key.dq)
        factor = math.gcd((pow(faulty, self.key.e, self.key.n) - m) % self.key.n, self.key.n)
        self.assertEqual({factor, self.key.n // factor}, {self.key.p, self.key.q})

    def test_no_false_faults(self):
        for i in range(200):
            rs256.sign(self.key, i.to_bytes(4, "big"))

    def test_a_key_whose_signing_faults_never_loads(self):
        with (
            mock.patch.object(rs256, "_crt", self.faulty_crt),
            self.assertRaises(KeyRejected) as caught,
        ):
            rs256.load_pem(KEY_2048)
        self.assertEqual(str(caught.exception), "inconsistent")
        self.assertIsNone(caught.exception.__context__)

    def test_inputs_are_typed(self):
        for key, message in ((self.key, "text"), (object(), b"bytes")):
            with self.subTest(key=type(key).__name__), self.assertRaises(TypeError):
                rs256.sign(key, message)


if __name__ == "__main__":
    unittest.main()
