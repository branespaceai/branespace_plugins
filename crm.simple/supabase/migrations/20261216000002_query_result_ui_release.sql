-- Match the semantic request validators to the Simple CRM 0.7.5 package.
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
            ('branespace_crm_api.semantic_relevance_readiness(jsonb)', '07bdf6bc688bfc996094a59c512ab930b16643e6331527aa0113890e15611764', '5d7034a0a302446035db2f56e802c91312bffc6dfe4c719ee29cc1f6ce89436a'),
            ('branespace_crm_private.semantic_query_preflight_receipt(jsonb)', '817c77e3130655fbc2e2dc2a6cf360523fa1e42cd12b56c08a6af1d57abfb112', '49673e4b900b989f77954f9382ef0703b24713994699a173463209a9334ea943')
        ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then
            raise exception 'CRM 0.7.5 release requires the exact semantic baseline';
        end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then
            continue;
        end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'CRM 0.7.5 release found an incompatible validator';
        end if;
        execute pg_catalog.replace(
            pg_catalog.pg_get_functiondef(v_oid),
            pg_catalog.quote_literal('0.7.4'), pg_catalog.quote_literal('0.7.5')
        );
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        if pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex')
            <> v_entry.upgraded_digest then
            raise exception 'CRM 0.7.5 release validator verification failed';
        end if;
    end loop;
end;
$release_upgrade$;

commit;
