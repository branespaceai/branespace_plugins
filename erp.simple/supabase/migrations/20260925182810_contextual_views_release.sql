-- Advance exact relevance request version checks for ERP 0.3.0.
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
('branespace_erp_api.semantic_relevance_readiness(jsonb)', 'f763198649010dbcff7757e0ae5e08f1aea6ff0ac535885f74fb022fc7043d0d', '3e41cad9897f2dd8412b8e59bfbf9d768f44a68c4c20b62f9c07d4657f4fcb8e'),
            ('branespace_erp_private.semantic_query_preflight_receipt(jsonb)', '9ff0857ab38f5772f0cf96421d0e70603eb71a192551b9f7c69e1568fff56898', 'c2caed6b6c63af2dd428923dac1ced552143741105c0c019031f591956f2cef0')
        ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then
            raise exception 'ERP contextual release requires the exact semantic baseline';
        end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then
            continue;
        end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'ERP contextual release found an incompatible validator';
        end if;
        execute pg_catalog.replace(
            pg_catalog.pg_get_functiondef(v_oid),
            pg_catalog.quote_literal('0.2.0'), pg_catalog.quote_literal('0.3.0')
        );
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        if pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(v_source, 'UTF8')), 'hex')
            <> v_entry.upgraded_digest then
            raise exception 'ERP contextual release validator verification failed';
        end if;
    end loop;
end;
$release_upgrade$;

commit;
