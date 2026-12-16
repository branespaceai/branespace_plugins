-- Match the semantic request validators to the Simple ERP 0.4.1 package.
begin;

do $release_upgrade$
declare
    v_entry record;
    v_oid oid;
    v_source text;
    v_digest text;
begin
    for v_entry in
        select * from (values
            ('branespace_erp_api.semantic_relevance_readiness(jsonb)', 'e942d94f6e28d96e3be3555accb95b1cbfddf88b51db9ba3aad9e59710ef6ef9', '6c2c580c6af88705eef850c5861a43e1b552ca74feadfc1c96112b503a65a358'),
            ('branespace_erp_private.semantic_query_preflight_receipt(jsonb)', '9400b0c7d3c832269a228e3a8a08825c41cdfa089e0e8e1983bc8430bb8bfbec', '009f36c1576e4bb908da74439e85c7dcbd0ef0dd65ba5b586be19764262e83e1')
        ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then
            raise exception 'ERP 0.4.1 release requires the exact semantic baseline';
        end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then
            continue;
        end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'ERP 0.4.1 release found an incompatible validator';
        end if;
        execute pg_catalog.replace(
            pg_catalog.pg_get_functiondef(v_oid),
            pg_catalog.quote_literal('0.4.0'), pg_catalog.quote_literal('0.4.1')
        );
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        if pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex')
            <> v_entry.upgraded_digest then
            raise exception 'ERP 0.4.1 release validator verification failed';
        end if;
    end loop;
end;
$release_upgrade$;

commit;
