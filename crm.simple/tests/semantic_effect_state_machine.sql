-- Run only against a disposable database after both repository migrations.
begin;

do $test$
declare
    v_declaration_digest text;
    v_job_id uuid;
    v_stale_job_id uuid;
    v_claim jsonb;
    v_result jsonb;
    v_receipt_digest text;
    v_vector jsonb := to_jsonb(array_fill(0.25::double precision, array[384]));
    v_other_vector jsonb := to_jsonb(array_fill(0.5::double precision, array[384]));
    v_lease uuid := '22222222-2222-4222-8222-222222222222';
    v_other_lease uuid := '22222222-2222-4222-8222-222222222223';
    v_operation uuid := '33333333-3333-4333-8333-333333333333';
    v_other_operation uuid := '33333333-3333-4333-8333-333333333334';
begin
    select declaration.declaration_digest into strict v_declaration_digest
    from branespace_crm_private.domain_record_declarations as declaration
    where declaration.record_type_id = 'crm.account.v1';

    insert into branespace_crm_private.domain_record_versions (
        version_brane_id, record_id, record_type_id, declaration_digest, revision,
        content_digest, lifecycle_state, document_json, document, action_id,
        changed_sequence, changed_at
    ) values (
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa0',
        'crm.account.v1',
        v_declaration_digest,
        1,
        'sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        'active',
        '{"name":"Durable effect"}',
        '{"name":"Durable effect"}'::jsonb,
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2',
        1,
        clock_timestamp()
    );
    insert into branespace_crm_private.domain_record_current (
        record_id, record_type_id, declaration_digest, revision,
        current_version_brane_id, content_digest, lifecycle_state, document_json,
        document, created_sequence, created_at, changed_sequence, changed_at
    ) values (
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa0',
        'crm.account.v1',
        v_declaration_digest,
        1,
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
        'sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        'active',
        '{"name":"Durable effect"}',
        '{"name":"Durable effect"}'::jsonb,
        1,
        clock_timestamp(),
        1,
        clock_timestamp()
    );
    delete from branespace_crm_private.semantic_embedding_work
    where record_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa0'
      and facet_id <> 'crm.account.name.text.v1';

    v_claim := branespace_crm_api.claim_semantic_work(v_lease, 1);
    v_job_id := (v_claim #>> '{jobs,0,job_id}')::uuid;
    if v_job_id is null or jsonb_array_length(v_claim -> 'jobs') <> 1 then
        raise exception 'expected one claimed effect job';
    end if;

    v_result := branespace_crm_api.begin_semantic_effect(jsonb_build_object(
        'schema_version', 1,
        'job_id', v_job_id::text,
        'lease_token', v_lease::text,
        'operation_id', v_operation::text
    ));
    if v_result is distinct from jsonb_build_object(
        'schema_version', 1,
        'accepted', true,
        'replayed', false,
        'state', 'effect_unresolved'
    ) then
        raise exception 'unexpected first begin receipt: %', v_result;
    end if;
    v_result := branespace_crm_api.begin_semantic_effect(jsonb_build_object(
        'schema_version', 1,
        'job_id', v_job_id::text,
        'lease_token', v_lease::text,
        'operation_id', v_operation::text
    ));
    if v_result -> 'replayed' is distinct from 'true'::jsonb then
        raise exception 'exact begin replay was not acknowledged';
    end if;
    if not exists (
        select 1
        from branespace_crm_private.semantic_embedding_work as work
        where work.job_id = v_job_id
          and work.state = 'effect_unresolved'
          and work.lease_token = v_lease
          and work.lease_expires_at is null
          and work.operation_id = v_operation
          and work.effect_started_at is not null
          and work.last_failure_code = 'embedding_outcome_unknown'
    ) then
        raise exception 'effect custody was not durably fenced';
    end if;
    if not exists (
        select 1
        from branespace_crm_private.semantic_index_generations as generation
        where generation.generation = 1
          and generation.state = 'degraded'
          and generation.last_failure_code = 'embedding_outcome_unknown'
    ) then
        raise exception 'unresolved effect did not degrade the checkpoint';
    end if;

    begin
        perform branespace_crm_api.begin_semantic_effect(jsonb_build_object(
            'schema_version', 1,
            'job_id', v_job_id::text,
            'lease_token', v_lease::text,
            'operation_id', v_other_operation::text
        ));
        raise exception 'mismatched operation unexpectedly began';
    exception when sqlstate '55000' then
        null;
    end;
    begin
        perform branespace_crm_api.fail_semantic_work(jsonb_build_object(
            'schema_version', 1,
            'job_id', v_job_id::text,
            'lease_token', v_lease::text,
            'failure_code', 'pre_dispatch_failed'
        ));
        raise exception 'unresolved effect unexpectedly became retryable';
    exception when sqlstate '55000' then
        null;
    end;

    update branespace_crm_private.authority_metadata
    set corpus_revision = 2,
        latest_source_sequence = 2
    where singleton;
    insert into branespace_crm_private.domain_record_versions (
        version_brane_id, record_id, record_type_id, declaration_digest, revision,
        content_digest, lifecycle_state, document_json, document, action_id,
        changed_sequence, changed_at
    ) values (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1',
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb0',
        'crm.account.v1',
        v_declaration_digest,
        1,
        'sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',
        'active',
        '{"name":"Later write"}',
        '{"name":"Later write"}'::jsonb,
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2',
        2,
        clock_timestamp()
    );
    insert into branespace_crm_private.domain_record_current (
        record_id, record_type_id, declaration_digest, revision,
        current_version_brane_id, content_digest, lifecycle_state, document_json,
        document, created_sequence, created_at, changed_sequence, changed_at
    ) values (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb0',
        'crm.account.v1',
        v_declaration_digest,
        1,
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1',
        'sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',
        'active',
        '{"name":"Later write"}',
        '{"name":"Later write"}'::jsonb,
        2,
        clock_timestamp(),
        2,
        clock_timestamp()
    );
    if (select generation.state
        from branespace_crm_private.semantic_index_generations as generation
        where generation.generation = 1) <> 'degraded'
    then
        raise exception 'a later enqueue erased degraded state';
    end if;
    delete from branespace_crm_private.semantic_embedding_work
    where record_id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb0';

    v_claim := branespace_crm_api.claim_semantic_work(v_other_lease, 32);
    if jsonb_array_length(v_claim -> 'jobs') <> 0 then
        raise exception 'effect_unresolved job was reclaimed after lease expiry';
    end if;

    v_result := branespace_crm_api.mark_semantic_effect_unresolved(jsonb_build_object(
        'schema_version', 1,
        'job_id', v_job_id::text,
        'lease_token', v_lease::text,
        'operation_id', v_operation::text
    ));
    if v_result ->> 'state' <> 'effect_unresolved' then
        raise exception 'unresolved marker did not preserve state';
    end if;

    v_result := branespace_crm_api.complete_semantic_work(jsonb_build_object(
        'schema_version', 1,
        'job_id', v_job_id::text,
        'lease_token', v_lease::text,
        'operation_id', v_operation::text,
        'outcome', 'embedded',
        'material_digest',
            'sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc',
        'embedding', v_vector
    ));
    if v_result -> 'replayed' is distinct from 'false'::jsonb
       or v_result ->> 'state' <> 'completed'
    then
        raise exception 'unexpected first completion receipt: %', v_result;
    end if;
    select work.completion_receipt_digest into strict v_receipt_digest
    from branespace_crm_private.semantic_embedding_work as work
    where work.job_id = v_job_id
      and work.state = 'completed'
      and work.lease_token = v_lease
      and work.operation_id = v_operation;
    if v_receipt_digest !~ '^sha256:[0-9a-f]{64}$' then
        raise exception 'completion receipt digest was not persisted';
    end if;
    if (select count(*)
        from branespace_crm_private.semantic_embeddings as embedding
        where embedding.record_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa0') <> 1
    then
        raise exception 'current embedded completion did not publish one vector';
    end if;

    v_result := branespace_crm_api.complete_semantic_work(jsonb_build_object(
        'schema_version', 1,
        'job_id', v_job_id::text,
        'lease_token', v_lease::text,
        'operation_id', v_operation::text,
        'outcome', 'embedded',
        'material_digest',
            'sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc',
        'embedding', v_vector
    ));
    if v_result -> 'replayed' is distinct from 'true'::jsonb then
        raise exception 'exact completion replay was not acknowledged';
    end if;
    begin
        perform branespace_crm_api.complete_semantic_work(jsonb_build_object(
            'schema_version', 1,
            'job_id', v_job_id::text,
            'lease_token', v_lease::text,
            'operation_id', v_operation::text,
            'outcome', 'embedded',
            'material_digest',
                'sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd',
            'embedding', v_other_vector
        ));
        raise exception 'conflicting completion replay was accepted';
    exception when sqlstate '55000' then
        null;
    end;
    v_result := branespace_crm_api.mark_semantic_effect_unresolved(jsonb_build_object(
        'schema_version', 1,
        'job_id', v_job_id::text,
        'lease_token', v_lease::text,
        'operation_id', v_operation::text
    ));
    if v_result ->> 'state' <> 'completed'
       or (select work.state
           from branespace_crm_private.semantic_embedding_work as work
           where work.job_id = v_job_id) <> 'completed'
    then
        raise exception 'completed state lost to unresolved marker';
    end if;

    update branespace_crm_private.authority_metadata
    set corpus_revision = 3,
        latest_source_sequence = 3
    where singleton;
    insert into branespace_crm_private.domain_record_versions (
        version_brane_id, record_id, record_type_id, declaration_digest, revision,
        content_digest, lifecycle_state, document_json, document, action_id,
        changed_sequence, changed_at
    ) values (
        'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee1',
        'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee0',
        'crm.account.v1',
        v_declaration_digest,
        1,
        'sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee',
        'active',
        '{"name":"Stale effect"}',
        '{"name":"Stale effect"}'::jsonb,
        'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee2',
        3,
        clock_timestamp()
    );
    insert into branespace_crm_private.domain_record_current (
        record_id, record_type_id, declaration_digest, revision,
        current_version_brane_id, content_digest, lifecycle_state, document_json,
        document, created_sequence, created_at, changed_sequence, changed_at
    ) values (
        'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee0',
        'crm.account.v1',
        v_declaration_digest,
        1,
        'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee1',
        'sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee',
        'active',
        '{"name":"Stale effect"}',
        '{"name":"Stale effect"}'::jsonb,
        3,
        clock_timestamp(),
        3,
        clock_timestamp()
    );
    delete from branespace_crm_private.semantic_embedding_work
    where record_id = 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee0'
      and facet_id <> 'crm.account.name.text.v1';
    v_claim := branespace_crm_api.claim_semantic_work(v_other_lease, 1);
    v_stale_job_id := (v_claim #>> '{jobs,0,job_id}')::uuid;
    perform branespace_crm_api.begin_semantic_effect(jsonb_build_object(
        'schema_version', 1,
        'job_id', v_stale_job_id::text,
        'lease_token', v_other_lease::text,
        'operation_id', v_other_operation::text
    ));

    insert into branespace_crm_private.domain_record_versions (
        version_brane_id, record_id, record_type_id, declaration_digest, revision,
        content_digest, lifecycle_state, document_json, document, action_id,
        changed_sequence, changed_at
    ) values (
        'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee3',
        'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee0',
        'crm.account.v1',
        v_declaration_digest,
        2,
        'sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff',
        'active',
        '{"name":"Current version"}',
        '{"name":"Current version"}'::jsonb,
        'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee4',
        4,
        clock_timestamp()
    );
    update branespace_crm_private.authority_metadata
    set corpus_revision = 4,
        latest_source_sequence = 4
    where singleton;
    update branespace_crm_private.domain_record_current
    set revision = 2,
        current_version_brane_id = 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee3',
        content_digest =
            'sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff',
        document_json = '{"name":"Current version"}',
        document = '{"name":"Current version"}'::jsonb,
        changed_sequence = 4,
        changed_at = clock_timestamp()
    where record_id = 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee0';
    delete from branespace_crm_private.semantic_embedding_work
    where record_id = 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee0'
      and job_id <> v_stale_job_id;

    perform branespace_crm_api.complete_semantic_work(jsonb_build_object(
        'schema_version', 1,
        'job_id', v_stale_job_id::text,
        'lease_token', v_other_lease::text,
        'operation_id', v_other_operation::text,
        'outcome', 'embedded',
        'material_digest',
            'sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee',
        'embedding', v_vector
    ));
    if exists (
        select 1
        from branespace_crm_private.semantic_embeddings as embedding
        where embedding.record_id = 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee0'
          and embedding.version_brane_id = 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee1'
    ) then
        raise exception 'stale completion published an obsolete vector';
    end if;
end
$test$;

do $security$
declare
    v_role text;
    v_function text;
begin
    if not exists (
        select 1
        from pg_class as relation
        where relation.oid = 'branespace_crm_private.semantic_embedding_work'::regclass
          and relation.relrowsecurity
          and relation.relforcerowsecurity
    ) then
        raise exception 'semantic work table is not FORCE RLS';
    end if;
    if has_table_privilege(
        'service_role',
        'branespace_crm_private.semantic_embedding_work',
        'select,insert,update,delete'
    ) then
        raise exception 'service_role unexpectedly has direct semantic work table authority';
    end if;
    if exists (
        select 1
        from pg_attribute as attribute
        where attribute.attrelid =
            'branespace_crm_private.semantic_embedding_work'::regclass
          and attribute.attnum > 0
          and not attribute.attisdropped
          and attribute.attname in ('material_text', 'material_digest', 'embedding')
    ) then
        raise exception 'semantic work queue contains material or vector columns';
    end if;
    foreach v_function in array array[
        'branespace_crm_api.begin_semantic_effect(jsonb)',
        'branespace_crm_api.complete_semantic_work(jsonb)',
        'branespace_crm_api.mark_semantic_effect_unresolved(jsonb)',
        'branespace_crm_api.fail_semantic_work(jsonb)'
    ] loop
        if not has_function_privilege('service_role', v_function, 'execute') then
            raise exception 'service_role lacks expected function privilege: %', v_function;
        end if;
        if not exists (
            select 1
            from pg_proc as procedure
            where procedure.oid = v_function::regprocedure
              and procedure.prosecdef
              and procedure.proowner = 'postgres'::regrole
        ) then
            raise exception 'semantic API function has unsafe ownership: %', v_function;
        end if;
        foreach v_role in array array['public', 'anon', 'authenticated'] loop
            if has_function_privilege(v_role, v_function, 'execute') then
                raise exception 'unexpected function privilege for %: %', v_role, v_function;
            end if;
        end loop;
    end loop;
end
$security$;

rollback;
