from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from branespace.kernel.domain.computer.resources.artifact_acquisition_context import (
    ComputerArtifactAcquisitionContextUnavailable,
    seal_computer_artifact_acquisition_provider_context,
)
from branespace.plugin_api.contracts.computer.artifact_acquisition_v1 import (
    ComputerArtifactAcquisitionRequest,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_IMPORT_ROOT = PROJECT_ROOT / "plugins" / "provider.computer.local_macos"


def import_provider():
    sys.path.insert(0, str(PLUGIN_IMPORT_ROOT))
    from branespace_computer_local_macos import artifact_acquisition, runtime

    return artifact_acquisition, runtime


artifact_acquisition, runtime = import_provider()


class MacOSArtifactAcquisitionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory(dir="/private/tmp")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def control(self, *, maximum: int = 1024 * 1024, expired: bool = False):
        now = time.monotonic_ns()
        return seal_computer_artifact_acquisition_provider_context(
            operation_id=str(uuid4()),
            observed_monotonic_ns=now - 2 if expired else now,
            deadline_monotonic_ns=now - 1 if expired else now + 10_000_000_000,
            maximum_bytes=maximum,
        )

    def acquire(self, path: Path, *, maximum: int = 1024 * 1024):
        with self.control(maximum=maximum) as context:
            return artifact_acquisition.handle(
                ComputerArtifactAcquisitionRequest.from_payload(
                    {"schema_version": 1, "path": str(path)}
                ),
                context,
            )

    def assert_unavailable(self, response, reason: str) -> None:
        self.assertEqual(
            {"schema_version": 1, "outcome": "unavailable", "reason": reason},
            dict(response.payload),
        )

    def test_native_regular_file_snapshot_preserves_exact_bytes_and_digest(self) -> None:
        path = self.root / "nested" / "screenshot.bin"
        path.parent.mkdir()
        content = b"\x89PNG\r\n\x1a\nsynthetic-not-an-image-decoder-test"
        path.write_bytes(content)
        response = self.acquire(path)
        self.assertEqual("acquired", response.outcome)
        artifact = response.payload["artifact"]
        self.assertEqual("screenshot.bin", artifact["display_name"])
        self.assertEqual("image/png", artifact["media_type"])
        self.assertEqual(len(content), artifact["size_bytes"])
        self.assertEqual(content, base64.b64decode(artifact["data_base64"], validate=True))
        self.assertEqual("sha256:" + hashlib.sha256(content).hexdigest(), artifact["sha256"])
        self.assertNotIn(str(self.root), repr(dict(response.payload)))

    def test_actual_registration_links_separate_critical_acquisition_and_manifest_contract(
        self,
    ) -> None:
        from branespace.app.services.extensions.runtime.loading.registration import (
            RuntimeRegistrationContext,
        )

        registration = RuntimeRegistrationContext(plugin_id=runtime.PLUGIN_ID)
        runtime.register(registration)
        providers = {item.provider_id: item for item in registration.provider_descriptors}
        self.assertEqual(
            {runtime.PROVIDER_ID, runtime.ARTIFACT_ACQUISITION_PROVIDER_ID}, set(providers)
        )
        acquisition = providers[runtime.ARTIFACT_ACQUISITION_PROVIDER_ID]
        self.assertEqual("computer.artifact.acquire", acquisition.capability_name)
        self.assertEqual("critical", acquisition.risk_class.value)
        declarations = registration.computer_artifact_acquisitions
        self.assertEqual(1, len(declarations))
        self.assertEqual(runtime.PROVIDER_ID, declarations[0].provider_id)
        self.assertEqual(
            runtime.ARTIFACT_ACQUISITION_PROVIDER_ID, declarations[0].acquisition_provider_id
        )
        manifest = json.loads((PLUGIN_IMPORT_ROOT / "plugin.json").read_text())
        advertised = next(
            item
            for item in manifest["capabilities"]["provides"]
            if item["name"] == acquisition.capability_name
        )
        self.assertEqual("critical", advertised["risk_class"])
        self.assertEqual(
            [
                {
                    "steward_plugin_id": runtime.COMPUTER_ARTIFACT_ACQUISITION_STEWARD_PLUGIN_ID,
                    "contract_id": runtime.COMPUTER_ARTIFACT_ACQUISITION_CONTRACT_ID,
                    "contract_digest": runtime.COMPUTER_ARTIFACT_ACQUISITION_CONTRACT_DIGEST,
                }
            ],
            advertised["contract_references"],
        )
        self.assertIn(
            "branespace_computer_local_macos/artifact_acquisition.py", manifest["runtime_artifacts"]
        )

    def test_generic_media_metadata_uses_bytes_not_a_model_or_filename_allowlist(self) -> None:
        examples = (
            (b"\xff\xd8\xffsynthetic", "image/jpeg"),
            (b"GIF89asynthetic", "image/gif"),
            (b"RIFF\x10\x00\x00\x00WEBPsynthetic", "image/webp"),
            (b"%PDF-synthetic", "application/pdf"),
            ("Text Žluťoučký\n".encode(), "text/plain"),
            (b"", "text/plain"),
            (b"\x00\x01binary", "application/octet-stream"),
            (b"\xffunsupported", "application/octet-stream"),
        )
        for content, expected in examples:
            with self.subTest(expected=expected, content=content):
                path = self.root / "misleading.png"
                path.write_bytes(content)
                response = self.acquire(path)
                self.assertEqual(expected, response.payload["artifact"]["media_type"])
                self.assertEqual(
                    content, base64.b64decode(response.payload["artifact"]["data_base64"])
                )

    def test_native_decomposed_name_is_a_portable_label_without_changing_the_path(self) -> None:
        path = self.root / "  Cafe\u0301\\snapshot  "
        path.write_bytes(b"text")
        self.assertEqual("Café_snapshot", self.acquire(path).payload["artifact"]["display_name"])

    def test_absent_file_and_native_failures_never_release_path_or_partial_content(self) -> None:
        self.assert_unavailable(
            self.acquire(self.root / "missing-private-path"), "file_unavailable"
        )
        path = self.root / "read-failure"
        path.write_bytes(b"private synthetic content")
        with patch.object(
            artifact_acquisition.os, "read", side_effect=OSError("private native error")
        ):
            self.assert_unavailable(self.acquire(path), "file_unavailable")

    def test_rejects_directory_fifo_and_leaf_or_ancestor_symlinks(self) -> None:
        path = self.root / "ordinary"
        path.write_bytes(b"target must not be followed")
        self.assert_unavailable(self.acquire(self.root), "not_regular")
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        with patch.object(
            artifact_acquisition.os, "read", side_effect=AssertionError("read called")
        ):
            self.assert_unavailable(self.acquire(fifo), "not_regular")
        leaf = self.root / "leaf-link"
        leaf.symlink_to(path)
        self.assert_unavailable(self.acquire(leaf), "symlink_unsupported")
        ancestor = self.root / "ancestor-link"
        ancestor.symlink_to(self.root, target_is_directory=True)
        self.assert_unavailable(self.acquire(ancestor / "ordinary"), "symlink_unsupported")

    def test_oversize_file_is_rejected_before_read_and_exact_limit_is_accepted(self) -> None:
        path = self.root / "bounded"
        path.write_bytes(b"abcde")
        with patch.object(
            artifact_acquisition.os, "read", side_effect=AssertionError("read called")
        ):
            self.assert_unavailable(self.acquire(path, maximum=4), "too_large")
        self.assertEqual("acquired", self.acquire(path, maximum=5).outcome)

    def test_growth_during_read_does_not_release_a_truncated_snapshot(self) -> None:
        path = self.root / "growing"
        path.write_bytes(b"one")
        original_read = os.read
        mutated = False

        def read(descriptor: int, count: int) -> bytes:
            nonlocal mutated
            value = original_read(descriptor, count)
            if value and not mutated:
                mutated = True
                with path.open("ab") as stream:
                    stream.write(b"extra bytes beyond admitted maximum")
            return value

        with patch.object(artifact_acquisition.os, "read", side_effect=read):
            self.assert_unavailable(self.acquire(path, maximum=4), "too_large")

    def test_in_place_rewrite_and_leaf_replacement_reject_the_whole_snapshot(self) -> None:
        def scenario(replace: bool) -> None:
            path = self.root / "changing"
            path.write_bytes(b"before")
            original_read = os.read
            changed = False

            def read(descriptor: int, count: int) -> bytes:
                nonlocal changed
                value = original_read(descriptor, count)
                if value and not changed:
                    changed = True
                    if replace:
                        replacement = self.root / "replacement"
                        replacement.write_bytes(b"after!")
                        replacement.replace(path)
                    else:
                        path.write_bytes(b"after!")
                return value

            with patch.object(artifact_acquisition.os, "read", side_effect=read):
                self.assert_unavailable(self.acquire(path), "changed")

        for replace in (False, True):
            with self.subTest(replace=replace):
                scenario(replace)

    def test_ancestor_replacement_is_detected_even_while_original_file_remains_open(self) -> None:
        parent = self.root / "selected"
        parent.mkdir()
        path = parent / "image"
        path.write_bytes(b"original")
        original_read = os.read
        changed = False

        def read(descriptor: int, count: int) -> bytes:
            nonlocal changed
            value = original_read(descriptor, count)
            if value and not changed:
                changed = True
                parent.rename(self.root / "old-directory")
                parent.mkdir()
                path.write_bytes(b"replacement")
            return value

        with patch.object(artifact_acquisition.os, "read", side_effect=read):
            self.assert_unavailable(self.acquire(path), "changed")

    def test_leaf_replaced_by_symlink_between_inspection_and_open_is_not_followed(self) -> None:
        path = self.root / "selected"
        path.write_bytes(b"original")
        other = self.root / "unselected"
        other.write_bytes(b"do not read")
        original_open = artifact_acquisition._open_entry

        def open_entry(name: str, flags: int, parent: int) -> int:
            if name == "selected":
                path.unlink()
                path.symlink_to(other)
            return original_open(name, flags, parent)

        with patch.object(artifact_acquisition, "_open_entry", side_effect=open_entry):
            self.assert_unavailable(self.acquire(path), "symlink_unsupported")

    def test_leaf_replaced_by_fifo_before_open_is_nonblocking_and_never_read(self) -> None:
        path = self.root / "selected"
        path.write_bytes(b"original")
        original_open = artifact_acquisition._open_entry

        def open_entry(name: str, flags: int, parent: int) -> int:
            if name == "selected":
                path.unlink()
                os.mkfifo(path)
            return original_open(name, flags, parent)

        with (
            patch.object(artifact_acquisition, "_open_entry", side_effect=open_entry),
            patch.object(
                artifact_acquisition.os, "read", side_effect=AssertionError("read called")
            ),
        ):
            self.assert_unavailable(self.acquire(path), "not_regular")

    def test_cancelled_or_expired_context_opens_no_file(self) -> None:
        request = ComputerArtifactAcquisitionRequest.from_payload(
            {"schema_version": 1, "path": str(self.root / "private")}
        )
        for reason in ("cancelled", "deadline_exceeded"):
            with self.subTest(reason=reason):
                control = self.control(expired=reason == "deadline_exceeded")
                if reason == "cancelled":
                    control.request_cancellation()
                with (
                    control as context,
                    patch.object(
                        artifact_acquisition.os, "open", side_effect=AssertionError("open called")
                    ),
                ):
                    self.assert_unavailable(artifact_acquisition.handle(request, context), reason)

    def test_cancellation_and_deadline_during_read_release_no_partial_snapshot(self) -> None:
        path = self.root / "interrupted"
        path.write_bytes(b"content")
        request = ComputerArtifactAcquisitionRequest.from_payload(
            {"schema_version": 1, "path": str(path)}
        )

        def scenario(reason: str) -> None:
            control = self.control()
            original_read = os.read
            clock = time.monotonic_ns
            expired = False

            def read(descriptor: int, count: int) -> bytes:
                nonlocal expired
                value = original_read(descriptor, count)
                if reason == "cancelled":
                    control.request_cancellation()
                else:
                    expired = True
                return value

            with control as context:
                deadline = context.deadline_monotonic_ns
                with (
                    patch.object(artifact_acquisition.os, "read", side_effect=read),
                    patch.object(
                        artifact_acquisition.time,
                        "monotonic_ns",
                        side_effect=lambda: deadline if expired else clock(),
                    ),
                ):
                    self.assert_unavailable(artifact_acquisition.handle(request, context), reason)

        for reason in ("cancelled", "deadline_exceeded"):
            with self.subTest(reason=reason):
                scenario(reason)

    def test_every_open_descriptor_is_closed_on_success_and_read_failure(self) -> None:
        path = self.root / "nested" / "file"
        path.parent.mkdir()
        path.write_bytes(b"content")

        def scenario(fail: bool) -> None:
            original_open, original_close, original_read = os.open, os.close, os.read
            opened, closed = [], []

            def open_file(*args, **kwargs):
                descriptor = original_open(*args, **kwargs)
                opened.append(descriptor)
                return descriptor

            def close_file(descriptor):
                closed.append(descriptor)
                return original_close(descriptor)

            with (
                patch.object(artifact_acquisition.os, "open", side_effect=open_file),
                patch.object(artifact_acquisition.os, "close", side_effect=close_file),
                patch.object(
                    artifact_acquisition.os,
                    "read",
                    side_effect=OSError("fixed") if fail else original_read,
                ),
            ):
                response = self.acquire(path)
            self.assertEqual("unavailable" if fail else "acquired", response.outcome)
            self.assertEqual(opened, list(reversed(closed)))

        for fail in (False, True):
            with self.subTest(fail=fail):
                scenario(fail)

    def test_context_revocation_during_read_closes_every_descriptor_and_releases_nothing(
        self,
    ) -> None:
        path = self.root / "file"
        path.write_bytes(b"synthetic confidential content")
        request = ComputerArtifactAcquisitionRequest.from_payload(
            {"schema_version": 1, "path": str(path)}
        )
        control = self.control()
        original_read, original_open, original_close = os.read, os.open, os.close
        opened, closed = [], []

        def read(descriptor: int, count: int) -> bytes:
            content = original_read(descriptor, count)
            control.revoke()
            return content

        def open_file(*args, **kwargs):
            descriptor = original_open(*args, **kwargs)
            opened.append(descriptor)
            return descriptor

        def close_file(descriptor):
            closed.append(descriptor)
            return original_close(descriptor)

        with (
            control as context,
            patch.object(artifact_acquisition.os, "open", side_effect=open_file),
            patch.object(artifact_acquisition.os, "close", side_effect=close_file),
            patch.object(artifact_acquisition.os, "read", side_effect=read),
            self.assertRaises(ComputerArtifactAcquisitionContextUnavailable),
        ):
            artifact_acquisition.handle(request, context)
        self.assertEqual(opened, list(reversed(closed)))

    def test_exact_types_context_lifetime_and_native_host_gate_fail_closed(self) -> None:
        request = ComputerArtifactAcquisitionRequest.from_payload(
            {"schema_version": 1, "path": str(self.root / "file")}
        )
        control = self.control()
        with control as context:
            with self.assertRaises(TypeError):
                artifact_acquisition.handle(SimpleNamespace(path=request.path), context)
            with self.assertRaises(TypeError):
                artifact_acquisition.handle(request, SimpleNamespace(maximum_bytes=1024))
            with (
                patch.object(
                    artifact_acquisition,
                    "_require_supported_host",
                    side_effect=runtime.LocalMacOSProviderUnavailableError(
                        "local macOS provider is unavailable"
                    ),
                ),
                patch.object(
                    artifact_acquisition.os, "open", side_effect=AssertionError("open called")
                ),
                self.assertRaises(runtime.LocalMacOSProviderUnavailableError),
            ):
                artifact_acquisition.handle(request, context)
        with self.assertRaises(ComputerArtifactAcquisitionContextUnavailable):
            artifact_acquisition.handle(request, context)


if __name__ == "__main__":
    unittest.main()
