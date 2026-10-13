-- Advance the exact relevance contract and declare existing pgvector cosine scores.
-- Run explicitly as the provisioning owner after all previous migrations.
-- Verified bodies only: preserve ownership, ACLs, SECURITY mode, search_path,
-- source data, vector recipes, generations, and exact request/seal validation.
begin;

do $cosine_contract$
declare
    v_entry record;
    v_oid oid;
    v_source text;
    v_digest text;
    v_definition text;
begin
    for v_entry in
        select * from (values
            ('branespace_crm_api.semantic_relevance_readiness(jsonb)', '62309f9c931b7b1503a82a82acc26f8a1779496a1c6b5be65177f2a16530666c', '469f4b6700f791d8d93d4cc718c38a3a365deb2fd3d943c03eb3aafce3e6ff52'),
            ('branespace_crm_private.semantic_query_preflight_receipt(jsonb)', '51a9c8c96dee393aaa2214a047d5047f4d1f193b96a91f53d946008d2b9c777d', '0c10f897dc7d4da6886bedacd5f7cb43e98c90a6c9a8afa7947ff8fd57ee6f91'),
            ('branespace_crm_api.query_semantic_relevance(jsonb,jsonb,jsonb)', 'a8cea2740db4384400d6b92852ee9bf0d1a4a55b72a3adf0c2dd6b75884d922b', '1620609840eb9f3e5fa22f88e19eaa65a658e96def578f2e2e0821dadb4a8268')
        ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then
            raise exception 'CRM cosine contract requires the exact semantic baseline';
        end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then
            continue;
        end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'CRM cosine contract found an incompatible function';
        end if;
        v_definition := pg_catalog.replace(
            pg_catalog.pg_get_functiondef(v_oid),
            pg_catalog.quote_literal('sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078'),
            pg_catalog.quote_literal('sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323')
        );
        if v_entry.signature = 'branespace_crm_api.query_semantic_relevance(jsonb,jsonb,jsonb)' then
            v_definition := pg_catalog.replace(
                v_definition,
                $score$'score', jsonb_build_object($score$,
                $score$'score', jsonb_build_object('metric', 'cosine_similarity',$score$
            );
        end if;
        execute v_definition;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        if pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex')
            <> v_entry.upgraded_digest then
            raise exception 'CRM cosine contract function verification failed';
        end if;
    end loop;
end;
$cosine_contract$;

commit;
