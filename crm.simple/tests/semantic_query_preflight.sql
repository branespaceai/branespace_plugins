-- Current contract regression: run after all repository migrations, including query_result_record_names.
-- Real-Postgres regression for the no-model-egress-before-query-preflight boundary.
-- Run only against the disposable local Supabase stack.

begin;

do $fixture$
declare
    v_request jsonb := $request$
{"authority_scope":{"authority":{"authority_id":"ai.branespace.crm.simple/supabase","binding_digest":"sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc","kind":"external_provider","mode_id":"supabase"},"caller":{"plugin_id":"ai.branespace.shell.spatial","purpose_id":"spatial.conversation.relevance.v1"},"connection":{"binding_digest":"sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd","kind":"bound"},"contract":{"contract_digest":"sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323","contract_id":"relevance.query.v1"},"corpus_id":"crm.simple.supabase.records.v1","destination":{"destination_id":"ai.branespace.crm.simple.supabase_relevance","egress_class":"user_owned_remote"},"disclosure":{"class":"query_content","material_class":"conversation.completed_content","modality":"text"},"privacy_scope_digest":"sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff","provider":{"manifest_digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","plugin_id":"ai.branespace.crm.simple","plugin_version":"0.7.3","provider_class":"cloud_api","provider_id":"ai.branespace.crm.simple.supabase_relevance","runtime_artifact_digest":"sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"},"query_mode":"authority_query","route_kind":"authority_local_provider","schema_version":1,"settings":{"kind":"revision","revision":"settings-revision-7"},"source":{"manifest_digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","plugin_id":"ai.branespace.crm.simple","plugin_version":"0.7.3","runtime":{"artifact_digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","kind":"artifact"}},"tenant_scope_digest":"sha256:1111111111111111111111111111111111111111111111111111111111111111"},"caller":{"plugin_id":"ai.branespace.shell.spatial","purpose_id":"spatial.conversation.relevance.v1"},"deadline_unix_ms":9007199254740991,"focus":{"authority_id":"ai.branespace.core.conversations/local","completed_content_digest":"sha256:2222222222222222222222222222222222222222222222222222222222222222","completed_content_revision":9,"conversation_brane_id":"00000000-0000-4000-8000-000000000003","conversation_version_brane_id":"00000000-0000-4000-8000-000000000004"},"max_results":4,"operation_id":"00000000-0000-4000-8000-000000000002","operation_seal":{"authority_scope_digest":"sha256:4f9bb61933d09096f6cde523ab44627847127524e7b262ec52f4761c228a45df","authority_scope_schema_id":"relevance.query.authority_scope.v1","caller_plugin_id":"ai.branespace.shell.spatial","capability_name":"relevance.query","deadline_unix_ms":9007199254740991,"operation_id":"00000000-0000-4000-8000-000000000002","operation_nonce":"00000000-0000-4000-8000-000000000005","request_digest":"sha256:75b51786a8c92486ea2040c24e1f3ef0f152e55e327af82f4b5c8f7ffcb78441","risk_class":"high","route_digest":"sha256:d88657ff996896c178d00a65d5e104be89fbb1ea6e3d93cc15951ceffddd241f","schema_version":1},"query":{"items":[{"content_brane_id":"00000000-0000-4000-8000-00000000000a","content_version_brane_id":"00000000-0000-4000-8000-00000000000b","text":"Acme renewal risk"}],"material_class":"conversation.completed_content","modality":"text","mode":"authority_query"},"route":{"authority_binding_digest":"sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc","authority_id":"ai.branespace.crm.simple/supabase","authority_kind":"external_provider","authority_mode_id":"supabase","authority_scope_digest":"sha256:4f9bb61933d09096f6cde523ab44627847127524e7b262ec52f4761c228a45df","authority_scope_schema_id":"relevance.query.authority_scope.v1","connection":{"binding_digest":"sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd","kind":"bound"},"contract_digest":"sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323","contract_id":"relevance.query.v1","corpus_id":"crm.simple.supabase.records.v1","corpus_revision":1,"destination":{"destination_id":"ai.branespace.crm.simple.supabase_relevance","egress_class":"user_owned_remote"},"privacy_scope_digest":"sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff","provider_class":"cloud_api","provider_id":"ai.branespace.crm.simple.supabase_relevance","provider_manifest_digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","provider_plugin_id":"ai.branespace.crm.simple","provider_plugin_version":"0.7.3","provider_runtime_artifact_digest":"sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee","query_mode":"authority_query","query_space":{"kind":"provider_private"},"ranking":{"algorithm_digest":"sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665","algorithm_id":"crm.semantic.pgvector_hnsw_cosine.v1","index_generation":3,"ranking_space_digest":"sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5","ranking_space_id":"crm.semantic.gte_small_cosine.v1","rerank_rule_digest":"sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd"},"route_digest":"sha256:d88657ff996896c178d00a65d5e104be89fbb1ea6e3d93cc15951ceffddd241f","route_kind":"authority_local_provider","settings":{"kind":"revision","revision":"settings-revision-7"},"source_manifest_digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","source_plugin_id":"ai.branespace.crm.simple","source_plugin_version":"0.7.3","source_runtime":{"artifact_digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","kind":"artifact"},"tenant_scope_digest":"sha256:1111111111111111111111111111111111111111111111111111111111111111"},"schema_id":"relevance.query.request.v1","schema_version":1,"target_classes":[{"brane_type_id":"crm.account","facet_declaration_digest":"sha256:844074702d2f465cc2f954b738943770117fa9f522ea2e1bc0f2ebafb1bdbb62","facet_id":"crm.account.name.text.v1","source_plugin_id":"ai.branespace.crm.simple","version_brane_type_id":"crm.account.version"}]}
$request$::jsonb;
    v_receipt jsonb;
    v_response jsonb;
    v_bad jsonb;
    v_digest text;
    v_code_point integer;
    v_zero_embedding jsonb := to_jsonb(array_fill(0.0::double precision, array[384]));
begin
    update branespace_crm_private.semantic_index_generations
    set state = 'ready',
        indexed_through_revision = 1,
        worker_last_seen_at = clock_timestamp(),
        updated_at = clock_timestamp()
    where generation = 3;

    if ('é' collate "C") ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$'
       or ('ä' collate "C") ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$'
       or (('sha256:' || repeat('é', 64)) collate "C") ~ '^sha256:[0-9a-f]{64}$'
       or ('12ä' collate "C") ~ '^[0-9]+$'
       or ('00000000-0000-4000-8000-00000000000é' collate "C")
           ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$'
    then
        raise exception 'CRM request grammar is not ASCII-deterministic';
    end if;

    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(
            jsonb_build_object('value', U&'\0008\0009\000A\000C\000D\0001\007F\00E9\+01F600'),
            false
        ),
        'utf8'
    ), 'sha256'), 'hex');
    if v_digest <> 'sha256:5debe67c741989fa1279a3cbf1434db7a811d65c1004a85add1a78a1d8ae4446' then
        raise exception 'CRM canonical JSON differs from the Core fixed vector';
    end if;
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(
            jsonb_build_object('value', U&'\0008\0009\000A\000C\000D\0001\007F\00E9\+01F600'),
            true
        ),
        'utf8'
    ), 'sha256'), 'hex');
    if v_digest <> 'sha256:f5c7dc65233e660ac7a01deefbab50c6530589753a5a69a231280d1ec8b29c1d' then
        raise exception 'CRM ASCII canonical JSON differs from the Core fixed vector';
    end if;

    v_receipt := branespace_crm_api.preflight_semantic_relevance(v_request);
    if v_receipt is distinct from jsonb_build_object(
        'schema_id', 'crm.semantic.query.preflight.receipt.v1',
        'schema_version', 1,
        'accepted', true,
        'operation_id', '00000000-0000-4000-8000-000000000002',
        'request_digest', 'sha256:75b51786a8c92486ea2040c24e1f3ef0f152e55e327af82f4b5c8f7ffcb78441',
        'operation_route_digest', 'sha256:d88657ff996896c178d00a65d5e104be89fbb1ea6e3d93cc15951ceffddd241f',
        'authority_scope_digest', 'sha256:4f9bb61933d09096f6cde523ab44627847127524e7b262ec52f4761c228a45df',
        'deadline_unix_ms', 9007199254740991,
        'corpus_revision', 1,
        'server_request_digest', 'sha256:c935e8ddaee860b8cc8739a07b1c3d3180c0772eb0f5b886f3a8ccd0a2f09d7b',
        'preflight_receipt_digest', 'sha256:e0712f25848d5daf15d4b159e4d2eb08097ae3fb04f8a86040d6fd4fbfeabd53'
    ) then
        raise exception 'CRM semantic query preflight receipt is not Core-compatible';
    end if;
    if v_receipt ?| array['query', 'focus', 'target_classes', 'material', 'embedding', 'vector'] then
        raise exception 'CRM semantic query preflight receipt contains material';
    end if;

    v_response := branespace_crm_api.query_semantic_relevance(
        v_request,
        v_receipt,
        v_zero_embedding
    );
    if v_response ->> 'schema_id' <> 'relevance.query.response.v1'
       or v_response ->> 'operation_id' <> v_request ->> 'operation_id'
       or v_response ->> 'route_digest' <> v_request -> 'route' ->> 'route_digest'
    then
        raise exception 'CRM semantic query final response is invalid';
    end if;

    begin
        perform branespace_crm_api.query_semantic_relevance(
            v_request,
            jsonb_set(v_receipt, '{server_request_digest}', to_jsonb(
                'sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff'::text
            )),
            v_zero_embedding
        );
        raise exception 'CRM final query accepted a mismatched preflight receipt';
    exception when sqlstate '22023' then
        null;
    end;

    v_bad := jsonb_set(v_request, '{operation_seal,unexpected}', 'true'::jsonb);
    begin
        perform branespace_crm_api.preflight_semantic_relevance(v_bad);
        raise exception 'CRM preflight accepted an open operation seal';
    exception when sqlstate '22023' then
        null;
    end;

    v_bad := jsonb_set(v_request, '{authority_scope,unexpected}', 'true'::jsonb);
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(v_bad -> 'authority_scope', true), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{route,authority_scope_digest}', to_jsonb(v_digest));
    v_bad := jsonb_set(v_bad, '{operation_seal,authority_scope_digest}', to_jsonb(v_digest));
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.route_digest.v1',
            'route', (v_bad -> 'route') - 'route_digest'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{route,route_digest}', to_jsonb(v_digest));
    v_bad := jsonb_set(v_bad, '{operation_seal,route_digest}', to_jsonb(v_digest));
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_digest));
    begin
        perform branespace_crm_api.preflight_semantic_relevance(v_bad);
        raise exception 'CRM preflight accepted an open authority scope';
    exception when sqlstate '22023' then
        null;
    end;

    v_bad := jsonb_set(v_request, '{route,unexpected}', 'true'::jsonb);
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.route_digest.v1',
            'route', (v_bad -> 'route') - 'route_digest'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{route,route_digest}', to_jsonb(v_digest));
    v_bad := jsonb_set(v_bad, '{operation_seal,route_digest}', to_jsonb(v_digest));
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_digest));
    begin
        perform branespace_crm_api.preflight_semantic_relevance(v_bad);
        raise exception 'CRM preflight accepted an open route';
    exception when sqlstate '22023' then
        null;
    end;

    v_bad := jsonb_set(v_request, '{target_classes,0,unexpected}', 'true'::jsonb);
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_digest));
    begin
        perform branespace_crm_api.preflight_semantic_relevance(v_bad);
        raise exception 'CRM preflight accepted an open target class';
    exception when sqlstate '22023' then
        null;
    end;

    foreach v_code_point in array array[9, 10, 28, 160, 12288]
    loop
        v_bad := jsonb_set(
            v_request,
            '{query,items,0,content_brane_id}',
            to_jsonb(chr(v_code_point) || 'invalid')
        );
        v_digest := 'sha256:' || encode(extensions.digest(convert_to(
            branespace_crm_private.canonical_json(jsonb_build_object(
                'digest_protocol', 'relevance.query.request_digest.v1',
                'request', v_bad - 'operation_seal'
            ), false), 'utf8'
        ), 'sha256'), 'hex');
        v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_digest));
        begin
            perform branespace_crm_api.preflight_semantic_relevance(v_bad);
            raise exception 'CRM preflight accepted Python-strip boundary U+%', to_hex(v_code_point);
        exception when sqlstate '22023' then
            null;
        end;
    end loop;

    v_bad := jsonb_set(
        v_request,
        '{focus,authority_id}',
        to_jsonb(repeat('a', 256) || '/local')
    );
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_digest));
    begin
        perform branespace_crm_api.preflight_semantic_relevance(v_bad);
        raise exception 'CRM preflight accepted an oversized focus authority coordinate';
    exception when sqlstate '22023' then
        null;
    end;

    v_bad := jsonb_set(v_request, '{deadline_unix_ms}', '1'::jsonb);
    v_bad := jsonb_set(v_bad, '{operation_seal,deadline_unix_ms}', '1'::jsonb);
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_digest));
    begin
        perform branespace_crm_api.preflight_semantic_relevance(v_bad);
        raise exception 'CRM preflight accepted an expired sealed request';
    exception when sqlstate '57014' then
        null;
    end;

    v_bad := jsonb_set(v_request, '{route,corpus_revision}', '2'::jsonb);
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.route_digest.v1',
            'route', (v_bad -> 'route') - 'route_digest'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{route,route_digest}', to_jsonb(v_digest));
    v_bad := jsonb_set(v_bad, '{operation_seal,route_digest}', to_jsonb(v_digest));
    v_digest := 'sha256:' || encode(extensions.digest(convert_to(
        branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', v_bad - 'operation_seal'
        ), false), 'utf8'
    ), 'sha256'), 'hex');
    v_bad := jsonb_set(v_bad, '{operation_seal,request_digest}', to_jsonb(v_digest));
    begin
        perform branespace_crm_api.preflight_semantic_relevance(v_bad);
        raise exception 'CRM preflight accepted a stale corpus revision';
    exception when sqlstate '55000' then
        null;
    end;

    if not has_function_privilege(
        'service_role',
        'branespace_crm_api.preflight_semantic_relevance(jsonb)',
        'execute'
    ) or not has_function_privilege(
        'service_role',
        'branespace_crm_api.query_semantic_relevance(jsonb,jsonb,jsonb)',
        'execute'
    ) or has_function_privilege(
        'service_role',
        'branespace_crm_private.semantic_query_preflight_receipt(jsonb)',
        'execute'
    ) or to_regprocedure(
        'branespace_crm_api.query_semantic_relevance(jsonb,jsonb)'
    ) is not null then
        raise exception 'CRM semantic query RPC privilege or retired-signature fence is invalid';
    end if;
end
$fixture$;

rollback;
