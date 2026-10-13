"""Content-free native execution failures."""


class WindowsExecutionOutcomeUnknown(RuntimeError):
    """The one native attempt has no safely reportable terminal observation."""

    def __init__(self):
        super().__init__("local Windows execution outcome is unknown")


class WindowsLaunchFailed(RuntimeError):
    """CreateProcessW definitively rejected the requested process creation."""


class WindowsLaunchStopped(RuntimeError):
    """A final control sample stopped preparation before CreateProcessW."""

    def __init__(self, outcome):
        if outcome not in ("cancelled", "deadline_exceeded"):
            raise ValueError("invalid Windows launch control outcome")
        self.outcome = outcome
        super().__init__(outcome)


class WindowsNativeUnavailable(RuntimeError):
    """A required native primitive or its bounded observation is unavailable."""

    def __init__(self):
        super().__init__("local Windows execution primitive is unavailable")
