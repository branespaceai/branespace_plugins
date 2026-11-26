-- Match the semantic request validators to the Simple CRM 0.7.3 package.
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
            ('branespace_crm_api.semantic_relevance_readiness(jsonb)', '9ac7d3a7822fd424dc9a5aed783b5d6e1a2f295a412a98d279187158a0d00b6b', '3d88c4d80ba2a54ead6e6a675a3d3b9323729f3df30a52a633cdd878fabce78c'),
            ('branespace_crm_private.semantic_query_preflight_receipt(jsonb)', '979aadd89d0f5b031e4e511ffa25a84634e6e0acf5a7946a176a82c53710d0a9', '0d951067fd2f144081817d71b5a5e8b9ed8b784774aab0a1d36647bce0a4997e')
        ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then
            raise exception 'CRM 0.7.3 release requires the exact semantic baseline';
        end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then
            continue;
        end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'CRM 0.7.3 release found an incompatible validator';
        end if;
        execute pg_catalog.replace(
            pg_catalog.pg_get_functiondef(v_oid),
            pg_catalog.quote_literal('0.7.2'), pg_catalog.quote_literal('0.7.3')
        );
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        if pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex')
            <> v_entry.upgraded_digest then
            raise exception 'CRM 0.7.3 release validator verification failed';
        end if;
    end loop;
end;
$release_upgrade$;

commit;
