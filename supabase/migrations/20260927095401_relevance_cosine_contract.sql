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
            ('branespace_erp_api.semantic_relevance_readiness(jsonb)', 'f2f6de51d315e726fff73a2dabdfe07308ef143d36801068c65b144a3d7ae2c6', 'e942d94f6e28d96e3be3555accb95b1cbfddf88b51db9ba3aad9e59710ef6ef9'),
            ('branespace_erp_private.semantic_query_preflight_receipt(jsonb)', 'dffcd125d61972a70c72a919c573195bb263a72f0844c5840e0fd601aa8c0432', '9400b0c7d3c832269a228e3a8a08825c41cdfa089e0e8e1983bc8430bb8bfbec'),
            ('branespace_erp_api.query_semantic_relevance(jsonb,jsonb,jsonb)', 'd95c4f55c2fbc9a28824e9f6dac4bd5a428f6d7779a9104fb37736a9e80e3147', '73705c47975f6a446cd81c417ef489e8bc6d0e45ba24d786740a2e6af440886a')
        ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then
            raise exception 'ERP cosine contract requires the exact semantic baseline';
        end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then
            continue;
        end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'ERP cosine contract found an incompatible function';
        end if;
        v_definition := pg_catalog.replace(
            pg_catalog.pg_get_functiondef(v_oid),
            pg_catalog.quote_literal('sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078'),
            pg_catalog.quote_literal('sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323')
        );
        if v_entry.signature = 'branespace_erp_api.query_semantic_relevance(jsonb,jsonb,jsonb)' then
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
            raise exception 'ERP cosine contract function verification failed';
        end if;
    end loop;
end;
$cosine_contract$;

commit;
