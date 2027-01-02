"""Disposable PostgreSQL/pgvector rehearsal; touches only its random container."""

import hashlib
import json
import os
import secrets
import subprocess
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def main():
    name = "brane-crm-history-" + secrets.token_hex(6)
    password = secrets.token_urlsafe(32)
    environment = dict(
        os.environ,
        POSTGRES_USER="brane_test",
        POSTGRES_PASSWORD=password,
        POSTGRES_DB="brane_test",
        PGPASSWORD=password,
    )
    created = False

    def sql(source, expected=None, *, user="postgres"):
        result = subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                name,
                "psql",
                "-X",
                "-q",
                "-A",
                "-t",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                user,
                "-d",
                "brane_test",
            ],
            input="\\set VERBOSITY verbose\n" + source,
            text=True,
            capture_output=True,
            env=environment,
            timeout=40,
        )
        if expected:
            assert result.returncode and expected in result.stderr, result.stderr
            return ""
        if result.returncode:
            raise RuntimeError(result.stderr.replace(password, "<redacted>"))
        return result.stdout.strip()

    try:
        start = subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--pull=never",
                "--network=none",
                "--name",
                name,
                "--cpus=2",
                "--memory=768m",
                "-e",
                "POSTGRES_USER",
                "-e",
                "POSTGRES_PASSWORD",
                "-e",
                "POSTGRES_DB",
                "pgvector/pgvector:0.8.7-pg17",
            ],
            env=environment,
            text=True,
            capture_output=True,
            timeout=30,
        )
        if start.returncode:
            raise RuntimeError("Disposable PostgreSQL container did not start.")
        created = True
        deadline = time.monotonic() + 35
        while subprocess.run(
            [
                "docker",
                "exec",
                "-e",
                "PGPASSWORD",
                name,
                "psql",
                "-h",
                "127.0.0.1",
                "-X",
                "-q",
                "-U",
                "brane_test",
                "-d",
                "brane_test",
                "-c",
                "select 1",
            ],
            capture_output=True,
            env=environment,
            timeout=5,
        ).returncode:
            if time.monotonic() > deadline:
                raise RuntimeError("Disposable database readiness timed out.")
            time.sleep(0.25)
        sql(
            "create role postgres login nosuperuser bypassrls; "
            "alter database brane_test owner to postgres; "
            "create schema extensions authorization postgres; "
            "create extension pgcrypto with schema extensions; "
            "create extension vector with schema extensions; "
            "create role anon; create role authenticated; create role service_role bypassrls; "
            "grant anon, authenticated, service_role to postgres;",
            user="brane_test",
        )
        assert sql("show is_superuser") == "off"
        history = None
        for path in sorted((ROOT / "supabase/migrations").glob("*.sql")):
            print("Applying " + path.name, flush=True)
            source = path.read_text()
            if path.name.endswith(
                (
                    "_relevance_cosine_contract.sql",
                    "_query_reports_generation_2.sql",
                    "_typed_report_history_generation_3.sql",
                )
            ):
                # Each call starts a new session. Load pgvector before recreating
                # the function with its existing hnsw.ef_search setting.
                source = "select '[1]'::extensions.vector;\n" + source
            sql(source)
            if path.name.endswith("_typed_report_history_generation_3.sql"):
                history = source
                sql(history)
        assert history is not None
        records = json.loads(
            sql(
                "select jsonb_object_agg(record_type_id,declaration_digest) from "
                "branespace_crm_private.domain_record_declarations where active"
            )
        )
        metadata = json.loads(
            sql(
                "select to_jsonb(metadata) from branespace_crm_private.authority_metadata metadata where singleton"
            )
        )
        record_set = metadata["record_declaration_set_digest"]
        authority = metadata["authority_declaration_digest"]
        print("Schema generation and idempotent reapply passed.", flush=True)

        def encode(value):
            return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

        def quoted(value):
            return "'" + value.replace("'", "''") + "'"

        def command(
            record_type,
            operation,
            document=None,
            record_id=None,
            revision=None,
            expected=None,
            action=None,
        ):
            request = {
                "schema_version": 1,
                "operation": operation,
                "record_type_id": record_type,
                "declaration_digest": records[record_type],
                "action_id": action or str(uuid4()),
            }
            if document is not None:
                request["document_json"] = encode(document)
            if record_id:
                request.update(record_id=record_id, expected_revision=revision)
            request["request_digest"] = (
                "sha256:" + hashlib.sha256(encode(request).encode()).hexdigest()
            )
            response = sql(
                "set role service_role; select branespace_crm_api.apply_record_command("
                + quoted(authority)
                + ","
                + quoted(record_set)
                + ","
                + quoted(encode(request))
                + "::jsonb);",
                expected,
            )
            return json.loads(response) if response else None

        contact = {"schema_version": 2, "full_name": "Historical Name", "lifecycle_stage": "lead"}
        first = command("crm.contact.v2", "create", contact)["record"]
        record_id = first["record_id"]
        row = {
            "record_id": record_id,
            "revision": 1,
            "full_name": "Historical Name",
            "lifecycle_stage": "lead",
        }
        report = {
            "schema_version": 2,
            "title": "History rehearsal",
            "query_description": "Original name",
            "source_record_type": "crm.contact.v2",
            "query": {"conditions": [], "order_by": []},
            "row_projection": "crm.contact.summary.v1",
            "source_corpus_revision": 2,
            "selected_fields": ["full_name", "lifecycle_stage", "job_title"],
            "scanned": 1,
            "matched_in_window": 1,
            "returned_count": 1,
            "offset": 0,
            "limit": 50,
            "order_scope": "scanned_window",
            "scan_complete": True,
            "complete": True,
            "has_more": False,
            "rows": [row],
            "semantic_summary": "One captured contact.",
        }
        action = str(uuid4())
        saved = command("crm.query_report.v2", "create", report, action=action)
        replay = command("crm.query_report.v2", "create", report, action=action)
        assert replay["record"]["record_id"] == saved["record"]["record_id"]
        command("crm.contact.v2", "replace", contact | {"full_name": "New Name"}, record_id, 1)
        command("crm.contact.v2", "tombstone", record_id=record_id, revision=2)
        snapshot = json.loads(
            sql(
                "select to_json(document) from branespace_crm_private.domain_record_versions where version_brane_id="
                + quoted(saved["record"]["version_brane_id"])
            )
        )
        assert snapshot["rows"] == [row] and "query_json" not in snapshot
        assert (
            sql("select count(*) from branespace_crm_private.query_report_contact_versions") == "1"
        )
        sql(
            "delete from branespace_crm_private.domain_record_versions where version_brane_id="
            + quoted(first["version_brane_id"]),
            "23503",
        )
        command(
            "crm.query_report.v2",
            "create",
            report | {"rows": [row | {"revision": 999}]},
            expected="23503",
        )
        command(
            "crm.query_report.v2",
            "create",
            report | {"rows": [row | {"revision": 1.5}]},
            expected="22023",
        )
        command(
            "crm.query_report.v2",
            "create",
            report | {"rows": [row | {"record_id": str(uuid4())}]},
            expected="23503",
        )
        account = command(
            "crm.account.v1", "create", {"schema_version": 1, "name": "Unrelated type"}
        )["record"]
        command(
            "crm.query_report.v2",
            "create",
            report | {"rows": [row | {"record_id": account["record_id"]}]},
            expected="23503",
        )
        command(
            "crm.query_report.v2",
            "create",
            report
            | {"rows": [row, row], "returned_count": 2, "scanned": 2, "matched_in_window": 2},
        )
        command(
            "crm.query_report.v2",
            "create",
            report | {"rows": [], "returned_count": 0, "scanned": 0, "matched_in_window": 0},
        )
        assert (
            sql("select count(*) from branespace_crm_private.query_report_contact_versions") == "3"
        )
        assert (
            sql(
                "select count(*) from branespace_crm_private.domain_record_current where "
                "record_type_id='crm.query_report.v2'"
            )
            == "3"
        )
        assert (
            sql(
                "select relrowsecurity and relforcerowsecurity from pg_class where "
                "oid='branespace_crm_private.query_report_contact_versions'::regclass"
            )
            == "t"
        )
        sql(
            "set role anon; select * from branespace_crm_private.query_report_contact_versions",
            "42501",
        )
        sql(
            "set role authenticated; select * from branespace_crm_private.query_report_contact_versions",
            "42501",
        )
        assert (
            sql(
                "select prorettype='trigger'::regtype and not prosecdef from pg_proc where "
                "oid='branespace_crm_private.capture_report_contact_versions()'::regprocedure"
            )
            == "t"
        )
        # Later releases deliberately changed the validator bodies.
        sql(history, "CRM report function baseline is incompatible")
        assert (
            sql("select count(*) from branespace_crm_private.query_report_contact_versions") == "3"
        )
        print(
            "RPC create/replay/replace/tombstone, exact history, native FK refusal, "
            "invalid-reference rollback, repeated captures, empty capture and role boundaries "
            "passed.",
            flush=True,
        )
    finally:
        if created:
            result = subprocess.run(
                ["docker", "rm", "--force", "--volumes", name],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode:
                raise RuntimeError("Disposable CRM database cleanup failed.")
            print("Disposable CRM database removed.", flush=True)


if __name__ == "__main__":
    main()
