from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
from pathlib import Path

MEMORY_PLUGIN_ID = "ai.branespace.memory.local_vector"


def main() -> int:
    payload = json.load(sys.stdin)
    if type(payload) is not dict or set(payload) != {
        "app_home",
        "source_root",
        "job_id",
        "target_call_log",
    }:
        raise AssertionError("restart probe input is invalid")
    app_home = Path(payload["app_home"]).resolve(strict=True)
    source_root = Path(payload["source_root"]).expanduser()
    if not source_root.is_absolute() or not source_root.is_dir():
        raise AssertionError("restart probe source root is invalid")
    target_call_log = Path(payload["target_call_log"]).resolve(strict=True)
    job_id = payload["job_id"]
    if type(job_id) is not str or not job_id:
        raise AssertionError("restart probe Job identity is invalid")

    from branespace.app.services.memory_revectorizations.driver import (
        _MemoryRevectorizationDriver,
    )
    from branespace.app.services.memory_revectorizations.queries import (
        get_memory_revectorization_status,
    )
    from branespace.app.services.plugin_runtime import (
        load_and_mount_plugin_runtime,
    )
    from branespace.data_layer.sqlite.plugins.migrations import plugin_database_path

    mounted = load_and_mount_plugin_runtime(
        home=app_home,
        plugin_source_roots=(source_root,),
    )
    try:
        asyncio.run(mounted.start())
        recovery = _MemoryRevectorizationDriver(
            app_home=app_home,
            plugin_source_roots=(source_root,),
            mounted_runtime=mounted,
        ).recover_startup()
    finally:
        asyncio.run(mounted.stop())

    status = get_memory_revectorization_status(
        app_home=app_home,
        job_id=job_id,
    )
    private_path = plugin_database_path(app_home, plugin_id=MEMORY_PLUGIN_ID)
    with sqlite3.connect(
        f"{private_path.resolve(strict=True).as_uri()}?mode=ro",
        uri=True,
    ) as connection:
        action = connection.execute(
            """
            SELECT state, target_generation_pin
            FROM memory_revectorizations
            WHERE core_job_id = ?
            """.strip(),
            (job_id,),
        ).fetchone()
        if action is None:
            raise AssertionError("restart probe could not read the private action")
        generation_states = [
            row[0]
            for row in connection.execute(
                """
                SELECT state
                FROM memory_generations
                WHERE memory_scope_id = (
                    SELECT memory_scope_id
                    FROM memory_revectorizations
                    WHERE core_job_id = ?
                )
                ORDER BY state
                """.strip(),
                (job_id,),
            ).fetchall()
        ]
        target_vector_count = connection.execute(
            "SELECT COUNT(*) FROM memory_vectors WHERE generation_pin = ?",
            (action[1],),
        ).fetchone()[0]

    target_calls = [
        json.loads(line)
        for line in target_call_log.read_text(encoding="utf-8").splitlines()
    ]
    batch_sizes = [len(call["texts"]) for call in target_calls]
    print(
        json.dumps(
            {
                "action_state": action[0],
                "authorization_state": status.authorization_state,
                "candidate_count": recovery.candidate_count,
                "generation_states": generation_states,
                "job_state": status.job_state,
                "recovery_state": recovery.state.value,
                "target_call_batch_sizes": batch_sizes,
                "target_vector_count": target_vector_count,
                "terminal_count": recovery.terminal_count,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
