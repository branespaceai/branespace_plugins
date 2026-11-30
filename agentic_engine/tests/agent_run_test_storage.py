"""Open the requested Agent test home's configured storage for one operation."""

from pathlib import Path


def initialize_run_home(path: Path) -> Path:
    from branespace.app.runtime.storage.selection import initialize_selected_core

    # The direct HTTP test also examines this disposable SQLite file for private bytes.
    initialize_selected_core(path, engine="sqlite")
    return path


def run_storage(home: Path):
    from branespace.app.runtime.storage.selection import conversation_storage_scope

    return conversation_storage_scope(home)


def on_run_storage(operation, *, home: Path, **arguments):
    with run_storage(home) as provider:
        return operation(home=home, storage_provider=provider, **arguments)


def run_jobs(home: Path):
    with (
        run_storage(home) as provider,
        provider.session(readonly=True) as session,
        session.read_snapshot(),
    ):
        return session.runtime.read_jobs(limit=20)
