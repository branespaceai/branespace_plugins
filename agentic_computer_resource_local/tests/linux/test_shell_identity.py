from __future__ import annotations

import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace_computer_local_linux import shell


def node(inode, mode, *, size=4096):
    return SimpleNamespace(
        st_dev=1,
        st_ino=inode,
        st_mode=mode,
        st_nlink=2,
        st_uid=0,
        st_gid=0,
        st_size=size,
        st_mtime_ns=100,
        st_ctime_ns=100,
    )


class LinuxShellIdentityTests(unittest.TestCase):
    def setUp(self):
        self.content = b"fixed shell bytes"
        self.nodes = {
            "/": node(1, 0o040755),
            "/bin": node(2, 0o120777, size=7),
            "/usr": node(3, 0o040755),
            "/usr/bin": node(4, 0o040755),
            "/usr/bin/sh": node(5, 0o120777, size=4),
            "/usr/bin/dash": node(6, 0o100755, size=len(self.content)),
        }
        self.targets = {"/bin": "usr/bin", "/usr/bin/sh": "dash"}

    def observe(self, *, nodes=None, targets=None, content=None, after=None, fstat_after=None):
        nodes = self.nodes if nodes is None else nodes
        targets = self.targets if targets is None else targets
        content = self.content if content is None else content
        opened = False

        def lstat(path):
            return (after if opened and after is not None else nodes)[path]

        def open_file(path, flags):
            nonlocal opened
            self.assertEqual(path, "/usr/bin/dash")
            self.assertTrue(flags & shell.os.O_NOFOLLOW)
            opened = True
            return 123

        leaf = nodes["/usr/bin/dash"]
        with (
            patch.object(shell.os, "lstat", side_effect=lstat),
            patch.object(shell.os, "readlink", side_effect=targets.__getitem__),
            patch.object(shell.os, "open", side_effect=open_file),
            patch.object(shell.os, "fstat", side_effect=[leaf, fstat_after or leaf]),
            patch.object(shell.os, "read", side_effect=[content, b""]),
            patch.object(shell.os, "close") as close,
        ):
            try:
                return shell.observe_shell()
            finally:
                close.assert_called_once_with(123)

    def test_unrelated_directory_changes_preserve_the_shell_revision(self):
        before = self.observe()
        for path in ("/", "/usr", "/usr/bin"):
            changed = copy.deepcopy(self.nodes)
            changed[path].st_nlink += 1
            changed[path].st_size += 4096
            changed[path].st_mtime_ns += 1
            changed[path].st_ctime_ns += 1
            with self.subTest(path=path):
                self.assertEqual(self.observe(nodes=changed), before)

    def test_directory_replacement_or_permission_change_rotates_revision(self):
        before = self.observe()
        for field, value in (("st_dev", 2), ("st_ino", 10), ("st_mode", 0o040751)):
            changed = copy.deepcopy(self.nodes)
            setattr(changed["/usr/bin"], field, value)
            with self.subTest(field=field):
                self.assertNotEqual(self.observe(nodes=changed), before)

    def test_unsafe_directory_is_rejected_before_reading_the_executable(self):
        for field, value in (("st_uid", 1000), ("st_gid", 1000), ("st_mode", 0o040775)):
            changed = copy.deepcopy(self.nodes)
            setattr(changed["/usr/bin"], field, value)
            with (
                self.subTest(field=field),
                patch.object(shell.os, "lstat", side_effect=changed.__getitem__),
                patch.object(shell.os, "readlink", side_effect=self.targets.__getitem__),
                patch.object(shell.os, "open") as open_file,
                self.assertRaises(shell.LinuxShellUnavailable),
            ):
                shell.observe_shell()
            open_file.assert_not_called()

    def test_symlink_replacement_metadata_and_target_rotate_revision(self):
        before = self.observe()
        for field in ("st_dev", "st_ino", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"):
            changed = copy.deepcopy(self.nodes)
            setattr(changed["/usr/bin/sh"], field, getattr(changed["/usr/bin/sh"], field) + 1)
            with self.subTest(field=field):
                self.assertNotEqual(self.observe(nodes=changed), before)
        # A different link text resolving to the same executable is still drift.
        self.assertNotEqual(self.observe(targets={**self.targets, "/usr/bin/sh": "./dash"}), before)

    def test_executable_identity_metadata_and_bytes_rotate_revision(self):
        before = self.observe()
        for field in ("st_dev", "st_ino", "st_nlink", "st_mtime_ns", "st_ctime_ns"):
            changed = copy.deepcopy(self.nodes)
            setattr(changed["/usr/bin/dash"], field, getattr(changed["/usr/bin/dash"], field) + 1)
            with self.subTest(field=field):
                self.assertNotEqual(self.observe(nodes=changed), before)
        self.assertNotEqual(self.observe(content=b"other shell bytes"), before)

    def test_directory_churn_during_observation_still_fails_closed(self):
        changed = copy.deepcopy(self.nodes)
        changed["/usr/bin"].st_mtime_ns += 1
        changed["/usr/bin"].st_ctime_ns += 1
        with self.assertRaises(shell.LinuxShellUnavailable):
            self.observe(after=changed)

    def test_executable_change_during_read_fails_closed(self):
        changed = copy.deepcopy(self.nodes["/usr/bin/dash"])
        changed.st_ctime_ns += 1
        with self.assertRaises(shell.LinuxShellUnavailable):
            self.observe(fstat_after=changed)


if __name__ == "__main__":
    unittest.main()
