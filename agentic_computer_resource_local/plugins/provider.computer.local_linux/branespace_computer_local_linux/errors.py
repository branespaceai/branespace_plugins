from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .custody import _ProcessCustody


class LocalLinuxExecutionBusyError(RuntimeError):
    """Raised when the provider-private single execution slot is occupied."""


class LocalLinuxExecutionOutcomeUnknownError(RuntimeError):
    """A sanitized host result for post-dispatch or custody uncertainty."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__("local Linux execution outcome is unknown")


class _DefinitiveLaunchFailure(Exception):
    def __init__(self, evidence: Any | None = None) -> None:
        self.evidence = evidence
        super().__init__()


class _UncertainLaunchFailure(Exception):
    def __init__(self, custody: Any | None, evidence: Any | None = None) -> None:
        self.custody = custody
        self.evidence = evidence
        super().__init__()

    @property
    def process(self) -> subprocess.Popen[bytes] | None:
        return None if self.custody is None else self.custody.process


class _CustodyAdoptionFailure(Exception):
    def __init__(self, custody: _ProcessCustody) -> None:
        self.custody = custody
        super().__init__()
