-- Explicit R&D provisioning of typed reports and exact historical references.
-- No old report importer: provision a fresh authority when v1 reports exist.
-- Prior generations and their uncertain work retain their original identities.
begin;

lock table branespace_crm_private.authority_metadata,
    branespace_crm_private.domain_record_current,
    branespace_crm_private.domain_record_versions,
    branespace_crm_private.domain_record_declarations,
    branespace_crm_private.semantic_facet_declarations,
    branespace_crm_private.semantic_index_generations,
    branespace_crm_private.semantic_embedding_work in share row exclusive mode;

do $typed_report_baseline$
declare v_metadata branespace_crm_private.authority_metadata%rowtype;
begin
    select * into strict v_metadata from branespace_crm_private.authority_metadata where singleton;
    if v_metadata.schema_version <> 1 or v_metadata.plugin_id <> 'ai.branespace.crm.simple'
       or v_metadata.plugin_version <> '0.7.0'
       or v_metadata.contract_id <> 'domain.records.external_authority.v1'
       or v_metadata.contract_digest <> 'sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8'
       or not ((v_metadata.authority_declaration_digest = 'sha256:2b41f973cc899fbba567dc2c46faa73cc78ff23e48e9b3cc0bea813868031517'
           and v_metadata.record_declaration_set_digest = 'sha256:9f0baa741e35ccbd3524e428a6d385d3867068fcc070be5d5272142a88063b95')
         or (v_metadata.authority_declaration_digest = 'sha256:c3ddb3dd90f9d76dcb136b05cd4e0dbf8f4d9bc824cbe076c8a70d1eeb17ba27'
           and v_metadata.record_declaration_set_digest = 'sha256:58da11084b6cbf317af61d6594c4df8e1e661ae9a59fa1fbf1152821c2ad2a23')) then
        raise exception 'CRM typed report authority baseline is incompatible';
    end if;
    if exists (select 1 from branespace_crm_private.domain_record_versions
               where record_type_id = 'crm.query_report.v1') then
        raise exception 'CRM typed reports require a fresh authority; legacy report import is unsupported';
    end if;
    if not exists (select 1 from branespace_crm_private.semantic_index_generations
        where generation = 2 and generation_digest = 'sha256:34c203206fa9d575ee92b2d7ead25745f4c5b27a56815ced87d4f183751fcafb') then
        raise exception 'CRM typed report generation baseline is incompatible';
    end if;
end
$typed_report_baseline$;

insert into branespace_crm_private.domain_record_declarations
    (record_type_id, declaration_digest, record_schema_id, active)
values ('crm.query_report.v2', 'sha256:1b482cf9284f3e7f44363f6d6d5bea25705fb85a8121b0e878f9e9451f0c709d', 'crm.query_report.record.v2', true)
on conflict (record_type_id, declaration_digest) do nothing;
update branespace_crm_private.domain_record_declarations set active = false
where record_type_id = 'crm.query_report.v1';

create table if not exists branespace_crm_private.query_report_contact_versions (
    report_version_brane_id uuid not null
        references branespace_crm_private.domain_record_versions(version_brane_id),
    row_ordinal integer not null check (row_ordinal between 1 and 50),
    contact_version_brane_id uuid not null,
    contact_record_id uuid not null,
    contact_record_type_id text not null check (contact_record_type_id = 'crm.contact.v2'),
    contact_declaration_digest text not null check (contact_declaration_digest = 'sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100'),
    contact_revision bigint not null check (contact_revision between 1 and 9007199254740991),
    primary key (report_version_brane_id, row_ordinal),
    foreign key (contact_version_brane_id, contact_record_id, contact_record_type_id,
                 contact_declaration_digest, contact_revision)
        references branespace_crm_private.domain_record_versions
            (version_brane_id, record_id, record_type_id, declaration_digest, revision)
);
alter table branespace_crm_private.query_report_contact_versions enable row level security;
alter table branespace_crm_private.query_report_contact_versions force row level security;
revoke all on branespace_crm_private.query_report_contact_versions from public, anon, authenticated;
revoke all on branespace_crm_private.query_report_contact_versions from service_role;
grant select, insert on branespace_crm_private.query_report_contact_versions to service_role;

create or replace function branespace_crm_private.capture_report_contact_versions()
returns trigger language plpgsql security invoker set search_path = pg_catalog
as $function$
declare
    v_row record;
    v_record_id uuid;
    v_revision bigint;
    v_version uuid;
begin
    if new.record_type_id <> 'crm.query_report.v2' then return new; end if;
    if new.declaration_digest <> 'sha256:1b482cf9284f3e7f44363f6d6d5bea25705fb85a8121b0e878f9e9451f0c709d'
       or new.document -> 'schema_version' is distinct from '2'::jsonb
       or new.document ->> 'row_projection' is distinct from 'crm.contact.summary.v1'
       or jsonb_typeof(new.document -> 'query') is distinct from 'object'
       or new.document ? 'query_json'
       or jsonb_typeof(new.document -> 'rows') is distinct from 'array' then
        raise exception using errcode = '22023', message = 'CRM typed report is invalid';
    end if;
    if jsonb_array_length(new.document -> 'rows') > 50 then
        raise exception using errcode = '22023', message = 'CRM report capture bound exceeded';
    end if;
    for v_row in select value, ordinality from jsonb_array_elements(new.document -> 'rows') with ordinality
    loop
        if jsonb_typeof(v_row.value -> 'record_id') is distinct from 'string'
           or jsonb_typeof(v_row.value -> 'revision') is distinct from 'number'
           or (v_row.value ->> 'revision' collate "C") !~ '^[1-9][0-9]{0,15}$' then
            raise exception using errcode = '22023', message = 'CRM report capture is invalid';
        end if;
        begin
            v_record_id := (v_row.value ->> 'record_id')::uuid;
            v_revision := (v_row.value ->> 'revision')::bigint;
        exception when invalid_text_representation or numeric_value_out_of_range then
            raise exception using errcode = '22023', message = 'CRM report capture is invalid';
        end;
        if v_record_id::text is distinct from v_row.value ->> 'record_id'
           or v_revision not between 1 and 9007199254740991 then
            raise exception using errcode = '22023', message = 'CRM report capture is invalid';
        end if;
        select version_brane_id into v_version
        from branespace_crm_private.domain_record_versions
        where record_id = v_record_id and revision = v_revision
          and record_type_id = 'crm.contact.v2' and declaration_digest = 'sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100';
        if not found then
            raise exception using errcode = '23503', message = 'CRM report source version is unavailable';
        end if;
        insert into branespace_crm_private.query_report_contact_versions values
            (new.version_brane_id, v_row.ordinality, v_version, v_record_id,
             'crm.contact.v2', 'sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100', v_revision);
    end loop;
    return new;
end
$function$;
revoke all on function branespace_crm_private.capture_report_contact_versions()
    from public, anon, authenticated;
grant execute on function branespace_crm_private.capture_report_contact_versions() to service_role;
create or replace trigger capture_report_contact_versions
after insert on branespace_crm_private.domain_record_versions
for each row execute function branespace_crm_private.capture_report_contact_versions();

do $report_functions$
declare
    v_entry record;
    v_replace record;
    v_oid oid;
    v_source text;
    v_digest text;
    v_definition text;
begin
    for v_entry in select * from (values
        ('branespace_crm_private.assert_fence(text,text)', 'a2621ef1c667582aaf38dd4e8937f66cdd199e34b502cfad8c7662af0f201013', '35bf89f4f390ee732bfa8ff2e69e072b1afac4c1f44b6e8d102b02f58b8c7eb7'),
        ('branespace_crm_private.enqueue_semantic_record()', '4b0fe60ba1c42c25507a8050484db2cdba00022db0fb9377e305fb4678a9591b', '09c1dbfdb22adb1cb8b5fb99649c4b58976196964e0a85eb378baeb308a6c896'),
        ('branespace_crm_api.claim_semantic_work(uuid,integer)', '6395179d70c935ec1654343a2f9d6b0900585727d245878796c9dca97134338f', '6f38299062b8d5471b156e365a00a2d0ddeb70529fb6a7b292a02ebe7d8e0a5f'),
        ('branespace_crm_api.semantic_relevance_readiness(jsonb)', '29ba0bb4bec67a04389e0b1cf9ae62750d61f754a74ae73016afa59fa7f113b4', '4ae677c7098375dccd6f9e41031db30ae049a6669cd4168bdc4bf1fd346e65c3'),
        ('branespace_crm_private.semantic_query_preflight_receipt(jsonb)', 'a5577d233937266b1547d69e4fa8db43f7992339dcd4a18f1e770c712f12c32f', '4b6523b99bf42a9b68510407370885f9f8ca5ae22e9afa9e2d07ee0cc50c5eb0'),
        ('branespace_crm_api.query_semantic_relevance(jsonb,jsonb,jsonb)', 'e2d8a63ab943e59d7ecce2aa5c0980c9428a373ca31483197e571ac6f7b30515', 'b979cd593e0941526b2a5f98c0300e53a1901dedfc147b4edede60d3e7b1478c')
    ) as expected(signature, baseline_digest, upgraded_digest)
    loop
        v_oid := pg_catalog.to_regprocedure(v_entry.signature);
        if v_oid is null then raise exception 'CRM report function baseline is missing'; end if;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        v_digest := encode(sha256(convert_to(v_source, 'UTF8')), 'hex');
        if v_digest = v_entry.upgraded_digest then continue; end if;
        if v_digest <> v_entry.baseline_digest then
            raise exception 'CRM report function baseline is incompatible';
        end if;
        v_definition := pg_catalog.pg_get_functiondef(v_oid);
        for v_replace in select * from (values
            ('sha256:c3ddb3dd90f9d76dcb136b05cd4e0dbf8f4d9bc824cbe076c8a70d1eeb17ba27', 'sha256:2b41f973cc899fbba567dc2c46faa73cc78ff23e48e9b3cc0bea813868031517'),
            ('sha256:58da11084b6cbf317af61d6594c4df8e1e661ae9a59fa1fbf1152821c2ad2a23', 'sha256:9f0baa741e35ccbd3524e428a6d385d3867068fcc070be5d5272142a88063b95'),
            ('generation = 2', 'generation = 3'),
            ('''index_generation'', 2', '''index_generation'', 3')
        ) as replacements(before, after)
        loop
            v_definition := pg_catalog.replace(v_definition, v_replace.before, v_replace.after);
        end loop;
        execute v_definition;
        select prosrc into strict v_source from pg_catalog.pg_proc where oid = v_oid;
        if encode(sha256(convert_to(v_source, 'UTF8')), 'hex') <> v_entry.upgraded_digest then
            raise exception 'CRM report function upgrade verification failed';
        end if;
    end loop;
end
$report_functions$;

-- Preserve the old facet identity; bind the new declaration to its own facet.
update branespace_crm_private.semantic_facet_declarations set active = false
where facet_id = 'crm.query_report.summary.text.v1';
insert into branespace_crm_private.semantic_facet_declarations (
    facet_id, facet_declaration_digest, record_type_id, record_declaration_digest,
    stable_brane_type, version_brane_type, has_version_relation_type,
    material_selector, representation_recipe_id, presentable_source_relation_type, active
) values (
    'crm.query_report.summary.text.v2', 'sha256:579631f0898bef517f40cee39a5fbd2d52d8cd8afa03845a8ba382e903c3f43b', 'crm.query_report.v2', 'sha256:1b482cf9284f3e7f44363f6d6d5bea25705fb85a8121b0e878f9e9451f0c709d',
    'crm.query_report', 'crm.query_report.version', 'crm.query_report.has_version',
    '/semantic_summary', 'semantic.text.field_utf8_nfkc.v1', 'crm.query_report.has_version', true
) on conflict (facet_id) do nothing;

with new_generation as (
    insert into branespace_crm_private.semantic_index_generations (
        generation, schema_version, generation_digest, state, corpus_id, model_id, dimensions,
        representation_recipe_id, representation_recipe_digest, algorithm_id, algorithm_digest,
        ranking_space_id, ranking_space_digest, rerank_rule_digest, score_semantics_id,
        score_semantics_digest, backfill_revision, indexed_through_revision, created_at, updated_at
    ) select
        3, prior.schema_version, 'sha256:9cfd40cb965f6bfb4d90869beb23964652b5cd9e8dcfee236774287adf113f6e', 'indexing', prior.corpus_id,
        prior.model_id, prior.dimensions, prior.representation_recipe_id,
        prior.representation_recipe_digest, prior.algorithm_id, prior.algorithm_digest,
        prior.ranking_space_id, prior.ranking_space_digest, prior.rerank_rule_digest,
        prior.score_semantics_id, prior.score_semantics_digest, metadata.corpus_revision,
        0, clock_timestamp(), clock_timestamp()
    from branespace_crm_private.semantic_index_generations as prior
    cross join branespace_crm_private.authority_metadata as metadata
    where prior.generation = 2 and metadata.singleton
    on conflict (generation) do nothing
    returning generation, backfill_revision
)
insert into branespace_crm_private.semantic_embedding_work (
    job_id, generation, record_id, record_type_id, record_declaration_digest,
    record_revision, version_brane_id, facet_id, source_corpus_revision,
    state, available_at, created_at
) select gen_random_uuid(), generation.generation, current_record.record_id,
    current_record.record_type_id, current_record.declaration_digest, current_record.revision,
    current_record.current_version_brane_id, facet.facet_id, generation.backfill_revision,
    'pending', clock_timestamp(), clock_timestamp()
from new_generation as generation
cross join branespace_crm_private.domain_record_current as current_record
join branespace_crm_private.semantic_facet_declarations as facet
  on facet.record_type_id = current_record.record_type_id
 and facet.record_declaration_digest = current_record.declaration_digest and facet.active
where current_record.lifecycle_state = 'active'
on conflict (generation, record_id, version_brane_id, facet_id, source_corpus_revision) do nothing;


do $report_generation$
declare
    v_generation branespace_crm_private.semantic_index_generations%rowtype;
    v_facet_count integer;
    v_facet_bundle_digest text;
begin
    select * into strict v_generation
    from branespace_crm_private.semantic_index_generations
    where generation = 3;
    select count(*) into v_facet_count
    from branespace_crm_private.semantic_facet_declarations where active;
    select encode(extensions.digest(convert_to(string_agg(concat_ws(
        '|',
        facet.facet_id,
        facet.facet_declaration_digest,
        facet.record_type_id,
        facet.record_declaration_digest,
        facet.stable_brane_type,
        facet.version_brane_type,
        facet.has_version_relation_type,
        facet.material_selector,
        facet.representation_recipe_id,
        facet.presentable_source_relation_type,
        facet.active::text
    ), E'\n' order by facet.facet_id collate "C"), 'utf8'), 'sha256'), 'hex')
    into v_facet_bundle_digest
    from branespace_crm_private.semantic_facet_declarations as facet where facet.active;
    if v_facet_count <> 23
       or v_facet_bundle_digest <> '1921720ad3d3d64c520e7f57867f9a843a77dd4dab31b25c394fd9db66ead97c'
       or v_generation.schema_version <> 1
       or v_generation.generation_digest <> 'sha256:9cfd40cb965f6bfb4d90869beb23964652b5cd9e8dcfee236774287adf113f6e'
       or v_generation.corpus_id <> 'crm.simple.supabase.records.v1'
       or v_generation.model_id <> 'gte-small'
       or v_generation.dimensions <> 384
       or v_generation.representation_recipe_id <> 'semantic.text.field_utf8_nfkc.v1'
       or v_generation.representation_recipe_digest <> 'sha256:ac517f2202a686f19c6b797a7282f828fdf9dc31fe62b2c64ba83f3cdb77d06b'
       or v_generation.algorithm_id <> 'crm.semantic.pgvector_hnsw_cosine.v1'
       or v_generation.algorithm_digest <> 'sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665'
       or v_generation.ranking_space_id <> 'crm.semantic.gte_small_cosine.v1'
       or v_generation.ranking_space_digest <> 'sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5'
       or v_generation.rerank_rule_digest <> 'sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd'
       or v_generation.score_semantics_id <> 'crm.semantic.cosine_similarity.v1'
       or v_generation.score_semantics_digest <> 'sha256:0eadd103b2621832b373abea5f4e39a9336121e6ea514f225b138a0dfe3ee3b5'
    then
        raise exception using
            errcode = '55000',
            message = 'CRM semantic relevance generation is incompatible';
    end if;
end
$report_generation$;

do $typed_report_declarations$
declare v_declarations jsonb;
begin
    select jsonb_agg(to_jsonb(declaration) order by declaration.record_type_id collate "C")
    into v_declarations from branespace_crm_private.domain_record_declarations declaration where active;
    if v_declarations is distinct from '[{"record_type_id":"crm.account.v1","declaration_digest":"sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de","record_schema_id":"crm.account.record.v1","active":true},{"record_type_id":"crm.activity.v1","declaration_digest":"sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b","record_schema_id":"crm.activity.record.v1","active":true},{"record_type_id":"crm.contact.v2","declaration_digest":"sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100","record_schema_id":"crm.contact.record.v2","active":true},{"record_type_id":"crm.contact_account_relationship.v1","declaration_digest":"sha256:e9bddc9b444780b2d347b958b41f0232e0b4997f7ad4f2ed6c6e03ef7f6caf21","record_schema_id":"crm.contact_account_relationship.record.v1","active":true},{"record_type_id":"crm.opportunity.v1","declaration_digest":"sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512","record_schema_id":"crm.opportunity.record.v1","active":true},{"record_type_id":"crm.query_report.v2","declaration_digest":"sha256:1b482cf9284f3e7f44363f6d6d5bea25705fb85a8121b0e878f9e9451f0c709d","record_schema_id":"crm.query_report.record.v2","active":true}]'::jsonb then
        raise exception 'CRM typed report declarations are incompatible';
    end if;
end
$typed_report_declarations$;
update branespace_crm_private.authority_metadata
set authority_declaration_digest = 'sha256:2b41f973cc899fbba567dc2c46faa73cc78ff23e48e9b3cc0bea813868031517', record_declaration_set_digest = 'sha256:9f0baa741e35ccbd3524e428a6d385d3867068fcc070be5d5272142a88063b95'
where singleton;
select branespace_crm_private.advance_semantic_checkpoint(3);
commit;
