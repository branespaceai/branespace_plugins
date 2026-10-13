-- Advance exact relevance request version checks for CRM 0.5.0.
-- Run explicitly as the provisioning owner; installation never executes SQL.
-- Only the two verified function bodies change. Existing ownership, ACLs,
-- SECURITY mode, search_path, tables, projection recipes and data remain intact.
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
('branespace_crm_api.semantic_relevance_readiness(jsonb)', 'd611da11f34e86b38ca10e49367289911f2704aeb501634e526eb8a65122a420', 'd02c8a83a397edea0d5787b741ab91fba96abca43e4b18aac6eea4a6edaf6f78'),
            ('branespace_crm_private.semantic_query_preflight_receipt(jsonb)', '824dbabff4ac6d96eb8a0b83938f1f66be2ce00f73489ea446b9a80c1cf894e3', 'e950cf5fef0fbb4c26cd95b76906db518cc89d662ec6aa53055c816fecaa5282')
        ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then
            raise exception 'CRM contextual release requires the exact semantic baseline';
        end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then
            continue;
        end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'CRM contextual release found an incompatible validator';
        end if;
        execute pg_catalog.replace(
            pg_catalog.pg_get_functiondef(v_oid),
            pg_catalog.quote_literal('0.4.0'), pg_catalog.quote_literal('0.5.0')
        );
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        if pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex')
            <> v_entry.upgraded_digest then
            raise exception 'CRM contextual release validator verification failed';
        end if;
    end loop;
end;
$release_upgrade$;

commit;
