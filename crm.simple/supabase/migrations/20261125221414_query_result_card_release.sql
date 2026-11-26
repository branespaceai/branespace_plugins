-- Match the semantic request validators to the Simple CRM 0.7.1 package.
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
            ('branespace_crm_api.semantic_relevance_readiness(jsonb)', '4ae677c7098375dccd6f9e41031db30ae049a6669cd4168bdc4bf1fd346e65c3', '1b133aaec87bdb092e3240c6c1315b206d23a3573f3967e89a4e4d3bc2026a1a'),
            ('branespace_crm_private.semantic_query_preflight_receipt(jsonb)', '4b6523b99bf42a9b68510407370885f9f8ca5ae22e9afa9e2d07ee0cc50c5eb0', '46e818c70a075b415a155ffe4e596e67d31286c6eecc49afd25ec187c3757f84')
        ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then
            raise exception 'CRM 0.7.1 release requires the exact semantic baseline';
        end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then
            continue;
        end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'CRM 0.7.1 release found an incompatible validator';
        end if;
        execute pg_catalog.replace(
            pg_catalog.pg_get_functiondef(v_oid),
            pg_catalog.quote_literal('0.7.0'), pg_catalog.quote_literal('0.7.1')
        );
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        if pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex')
            <> v_entry.upgraded_digest then
            raise exception 'CRM 0.7.1 release validator verification failed';
        end if;
    end loop;
end;
$release_upgrade$;

commit;
