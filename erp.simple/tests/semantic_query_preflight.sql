-- Current contract regression: run after all repository migrations, including relevance_cosine_contract.
-- Run only against a disposable local Simple ERP Supabase database.

begin;

update branespace_erp_private.semantic_index_generations
set state = 'indexing',
    worker_last_seen_at = clock_timestamp(),
    updated_at = clock_timestamp()
where generation = 1;

do $test$
declare
    v_request jsonb := $request${"authority_scope":{"authority":{"authority_id":"ai.branespace.erp.simple/supabase","binding_digest":"sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc","kind":"external_provider","mode_id":"supabase"},"caller":{"plugin_id":"ai.branespace.shell.spatial","purpose_id":"spatial.conversation.relevance.v1"},"connection":{"binding_digest":"sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd","kind":"bound"},"contract":{"contract_digest":"sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323","contract_id":"relevance.query.v1"},"corpus_id":"erp.simple.supabase.records.v1","destination":{"destination_id":"ai.branespace.erp.simple.supabase_relevance","egress_class":"user_owned_remote"},"disclosure":{"class":"query_content","material_class":"conversation.completed_content","modality":"text"},"privacy_scope_digest":"sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff","provider":{"manifest_digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","plugin_id":"ai.branespace.erp.simple","plugin_version":"0.4.0","provider_class":"cloud_api","provider_id":"ai.branespace.erp.simple.supabase_relevance","runtime_artifact_digest":"sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"},"query_mode":"authority_query","route_kind":"authority_local_provider","schema_version":1,"settings":{"kind":"revision","revision":"settings-revision-7"},"source":{"manifest_digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","plugin_id":"ai.branespace.erp.simple","plugin_version":"0.4.0","runtime":{"artifact_digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","kind":"artifact"}},"tenant_scope_digest":"sha256:1111111111111111111111111111111111111111111111111111111111111111"},"caller":{"plugin_id":"ai.branespace.shell.spatial","purpose_id":"spatial.conversation.relevance.v1"},"deadline_unix_ms":9007199254740991,"focus":{"authority_id":"ai.branespace.core.conversations/local","completed_content_digest":"sha256:2222222222222222222222222222222222222222222222222222222222222222","completed_content_revision":9,"conversation_brane_id":"00000000-0000-4000-8000-000000000003","conversation_version_brane_id":"00000000-0000-4000-8000-000000000004"},"max_results":4,"operation_id":"00000000-0000-4000-8000-000000000002","operation_seal":{"authority_scope_digest":"sha256:be362f08ef8f11cdb08a0d7e0354101a70abf7a23c89e6d3282bf753c543088a","authority_scope_schema_id":"relevance.query.authority_scope.v1","caller_plugin_id":"ai.branespace.shell.spatial","capability_name":"relevance.query","deadline_unix_ms":9007199254740991,"operation_id":"00000000-0000-4000-8000-000000000002","operation_nonce":"00000000-0000-4000-8000-000000000005","request_digest":"sha256:40b7b3e7648707b36775143034539a2fb084cc3176b2c4220e3fd7fbe5fca04c","risk_class":"high","route_digest":"sha256:f2e65d2f46a778823b6061fc2a120a05ac1e5267bf23e2e1d3d8a26cf095630d","schema_version":1},"query":{"items":[{"content_brane_id":"00000000-0000-4000-8000-00000000000a","content_version_brane_id":"00000000-0000-4000-8000-00000000000b","text":"Acme renewal risk"}],"material_class":"conversation.completed_content","modality":"text","mode":"authority_query"},"route":{"authority_binding_digest":"sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc","authority_id":"ai.branespace.erp.simple/supabase","authority_kind":"external_provider","authority_mode_id":"supabase","authority_scope_digest":"sha256:be362f08ef8f11cdb08a0d7e0354101a70abf7a23c89e6d3282bf753c543088a","authority_scope_schema_id":"relevance.query.authority_scope.v1","connection":{"binding_digest":"sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd","kind":"bound"},"contract_digest":"sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323","contract_id":"relevance.query.v1","corpus_id":"erp.simple.supabase.records.v1","corpus_revision":1,"destination":{"destination_id":"ai.branespace.erp.simple.supabase_relevance","egress_class":"user_owned_remote"},"privacy_scope_digest":"sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff","provider_class":"cloud_api","provider_id":"ai.branespace.erp.simple.supabase_relevance","provider_manifest_digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","provider_plugin_id":"ai.branespace.erp.simple","provider_plugin_version":"0.4.0","provider_runtime_artifact_digest":"sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee","query_mode":"authority_query","query_space":{"kind":"provider_private"},"ranking":{"algorithm_digest":"sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665","algorithm_id":"erp.semantic.pgvector_hnsw_cosine.v1","index_generation":1,"ranking_space_digest":"sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5","ranking_space_id":"erp.semantic.gte_small_cosine.v1","rerank_rule_digest":"sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd"},"route_digest":"sha256:f2e65d2f46a778823b6061fc2a120a05ac1e5267bf23e2e1d3d8a26cf095630d","route_kind":"authority_local_provider","settings":{"kind":"revision","revision":"settings-revision-7"},"source_manifest_digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","source_plugin_id":"ai.branespace.erp.simple","source_plugin_version":"0.4.0","source_runtime":{"artifact_digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","kind":"artifact"},"tenant_scope_digest":"sha256:1111111111111111111111111111111111111111111111111111111111111111"},"schema_id":"relevance.query.request.v1","schema_version":1,"target_classes":[{"brane_type_id":"erp.business_partner","facet_declaration_digest":"sha256:600c560f997858252f93df72461b5bf59b2ec68055fbc6bef9d5b5ff5ee7e187","facet_id":"erp.business_partner.name.text.v1","source_plugin_id":"ai.branespace.erp.simple","version_brane_type_id":"erp.business_partner.version"}]}$request$::jsonb;
    v_bad jsonb;
    v_receipt jsonb;
    v_response jsonb;
    v_vector jsonb := to_jsonb(array_fill(0.0::numeric, array[384]));
    v_route_digest text;
    v_request_digest text;
    v_count integer;
    v_digest text;
    v_unicode_vector jsonb := jsonb_build_object(
        'z', E'line\n\t"\\',
        'é', 'snow ☃',
        U&'\E000', 'private',
        '😀', 'astral'
    );
begin
    if ('é' collate "C") ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$'
       or ('ä' collate "C") ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$'
       or not (
           ('a' collate "C") ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$'
       )
    then
        raise exception 'Core ASCII identifier regex compatibility drifted';
    end if;
    select count(*) into v_count
    from pg_catalog.pg_proc as procedure
    join pg_catalog.pg_namespace as namespace on namespace.oid = procedure.pronamespace
    where namespace.nspname = 'branespace_erp_api'
      and procedure.proname = 'query_semantic_relevance'
      and pg_catalog.pg_get_function_identity_arguments(procedure.oid) =
          'p_request jsonb, p_query_embedding jsonb';
    if v_count <> 0 then
        raise exception 'unsafe two-argument query overload remains';
    end if;
    select count(*) into v_count
    from pg_catalog.pg_proc as procedure
    join pg_catalog.pg_namespace as namespace on namespace.oid = procedure.pronamespace
    where namespace.nspname = 'branespace_erp_api'
      and procedure.proname = 'query_semantic_relevance'
      and pg_catalog.pg_get_function_identity_arguments(procedure.oid) =
          'p_request jsonb, p_query_embedding jsonb, p_preflight_receipt jsonb';
    if v_count <> 1 then
        raise exception 'exact three-argument query overload is missing';
    end if;

    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_erp_private.canonical_query_json(v_unicode_vector, false), 'utf8'
    ), 'sha256'), 'hex');
    if v_digest <> 'sha256:93fd0f9aa3d2868242c133cb71238ad66f45ec57eda5ca3ac978382ade915f4d' then
        raise exception 'Core canonical JSON compatibility drifted';
    end if;
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_erp_private.canonical_query_json(v_unicode_vector, true), 'utf8'
    ), 'sha256'), 'hex');
    if v_digest <> 'sha256:ef1a4881c26e399b2fe0532c93c93ad03223d9c2eaefdad02d1134eb3f84b8b1' then
        raise exception 'authority-scope canonical JSON compatibility drifted';
    end if;
    if branespace_erp_private.is_core_unpadded_string(E'\tbrane', 255)
       or branespace_erp_private.is_core_unpadded_string(E'brane\n', 255)
       or branespace_erp_private.is_core_unpadded_string(chr(160) || 'brane', 255)
       or branespace_erp_private.is_core_unpadded_string(chr(28) || 'brane', 255)
       or branespace_erp_private.is_core_unpadded_string('brane' || chr(12288), 255)
       or not branespace_erp_private.is_core_unpadded_string('br' || chr(160) || 'ane', 255)
    then
        raise exception 'Core unpadded-string compatibility drifted';
    end if;

    v_receipt := branespace_erp_api.preflight_semantic_relevance(v_request);
    if v_receipt ->> 'request_digest'
           <> 'sha256:40b7b3e7648707b36775143034539a2fb084cc3176b2c4220e3fd7fbe5fca04c'
       or v_receipt ->> 'operation_route_digest'
           <> 'sha256:f2e65d2f46a778823b6061fc2a120a05ac1e5267bf23e2e1d3d8a26cf095630d'
       or v_receipt ->> 'authority_scope_digest'
           <> 'sha256:be362f08ef8f11cdb08a0d7e0354101a70abf7a23c89e6d3282bf753c543088a'
       or v_receipt ->> 'server_request_digest'
           <> 'sha256:5c104c4caa5a19a56cbd0d561a2976e22f30fb8d97c75141a7ceb45bd84f65ee'
       or v_receipt ->> 'preflight_receipt_digest'
           <> 'sha256:a51933a6133058ae2f35e91a87cb4c1c7da20a3d9e109441856ce34e044b8a0d'
    then
        raise exception 'preflight receipt does not match Core vectors';
    end if;

    v_response := branespace_erp_api.query_semantic_relevance(
        v_request, v_vector, v_receipt
    );
    if v_response ->> 'operation_id' <> v_request ->> 'operation_id' then
        raise exception 'valid preflight did not reach the final query';
    end if;

    update branespace_erp_private.semantic_index_generations
    set state = 'unavailable', updated_at = clock_timestamp()
    where generation = 1;
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_request);
        raise exception 'unavailable generation received a preflight receipt';
    exception when sqlstate '55000' then
        null;
    end;
    update branespace_erp_private.semantic_index_generations
    set state = 'indexing',
        worker_last_seen_at = clock_timestamp() - interval '6 minutes',
        updated_at = clock_timestamp()
    where generation = 1;
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_request);
        raise exception 'stale worker received a preflight receipt';
    exception when sqlstate '55000' then
        null;
    end;
    update branespace_erp_private.semantic_index_generations
    set worker_last_seen_at = clock_timestamp(), updated_at = clock_timestamp()
    where generation = 1;

    begin
        perform branespace_erp_api.query_semantic_relevance(
            v_request,
            v_vector,
            v_receipt || jsonb_build_object('corpus_revision', 2)
        );
        raise exception 'mismatched receipt was accepted';
    exception when sqlstate '22023' then
        null;
    end;

    v_bad := jsonb_set(v_request, '{deadline_unix_ms}', '1'::jsonb);
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'expired request was accepted';
    exception when sqlstate '57014' then
        null;
    end;
    v_bad := jsonb_set(v_request, '{operation_seal,capability_name}', '"wrong"'::jsonb);
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'malformed seal was accepted';
    exception when sqlstate '22023' then
        null;
    end;
    v_bad := jsonb_set(v_request, '{authority_scope,extra}', 'true'::jsonb);
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'malformed authority scope was accepted';
    exception when sqlstate '22023' then
        null;
    end;
    v_bad := jsonb_set(v_request, '{route,provider_id}', '"wrong"'::jsonb);
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'malformed route was accepted';
    exception when sqlstate '22023' then
        null;
    end;
    v_bad := jsonb_set(
        v_request,
        '{target_classes,0,facet_id}',
        '"erp.unknown.text.v1"'::jsonb
    );
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'malformed target was accepted';
    exception when sqlstate '22023' then
        null;
    end;
    v_bad := jsonb_set(
        v_request,
        '{query,items,0,content_brane_id}',
        to_jsonb(E'\tbrane'::text)
    );
    v_request_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_erp_private.canonical_query_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_request_digest));
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'Core-padded brane id was accepted';
    exception when sqlstate '22023' then
        null;
    end;
    v_bad := jsonb_set(
        v_request,
        '{focus,authority_id}',
        to_jsonb(repeat('a', 256) || '/local')
    );
    v_request_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_erp_private.canonical_query_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_request_digest));
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'overlong focus authority coordinate was accepted';
    exception when sqlstate '22023' then
        null;
    end;
    v_bad := jsonb_set(v_request, '{route,corpus_revision}', '"1"'::jsonb);
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'string corpus revision was accepted';
    exception when sqlstate '22023' then
        null;
    end;

    v_bad := jsonb_set(v_request, '{route,corpus_revision}', '2'::jsonb);
    v_route_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_erp_private.canonical_query_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.route_digest.v1',
            'route', (v_bad -> 'route') - 'route_digest'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{route,route_digest}', to_jsonb(v_route_digest));
    v_bad := jsonb_set(v_bad, '{operation_seal,route_digest}', to_jsonb(v_route_digest));
    v_request_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_erp_private.canonical_query_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_request_digest));
    begin
        perform branespace_erp_api.preflight_semantic_relevance(v_bad);
        raise exception 'stale corpus request was accepted';
    exception when sqlstate '55000' then
        null;
    end;
end
$test$;

rollback;
