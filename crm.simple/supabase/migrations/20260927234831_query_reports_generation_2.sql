-- Explicit CRM 0.7.0 provisioning: canonical query reports and generation 2.
-- Generation 1, canonical records/history, uncertain work and all ACLs are retained.
-- No activation, query or write runs this migration or invokes a model.
begin;

-- Fence a stable canonical snapshot while installing its identity-only backfill.
lock table branespace_crm_private.authority_metadata,
    branespace_crm_private.domain_record_current,
    branespace_crm_private.domain_record_declarations,
    branespace_crm_private.domain_record_reference_declarations,
    branespace_crm_private.semantic_facet_declarations,
    branespace_crm_private.semantic_index_generations,
    branespace_crm_private.semantic_embedding_work in share row exclusive mode;

do $report_baseline$
declare
    v_metadata branespace_crm_private.authority_metadata%rowtype;
    v_declarations jsonb;
    v_references jsonb;
begin
    select * into strict v_metadata from branespace_crm_private.authority_metadata where singleton;
    if v_metadata.schema_version <> 1
       or v_metadata.contract_id <> 'domain.records.external_authority.v1'
       or v_metadata.contract_digest <> 'sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8'
       or v_metadata.plugin_id <> 'ai.branespace.crm.simple'
       or not (
           (v_metadata.plugin_version = '0.3.0'
            and v_metadata.authority_declaration_digest = 'sha256:dc5a5d8a7df4337e4d5cde6a1604f08c9a6f5bcbbf44480aaa734691ecb5f52a'
            and v_metadata.record_declaration_set_digest = 'sha256:0c97d9c042f91c42ff3478afb703948cdd8a92d1423d709625072ba3953249de')
           or (v_metadata.plugin_version = '0.7.0'
            and v_metadata.authority_declaration_digest = 'sha256:c3ddb3dd90f9d76dcb136b05cd4e0dbf8f4d9bc824cbe076c8a70d1eeb17ba27'
            and v_metadata.record_declaration_set_digest = 'sha256:58da11084b6cbf317af61d6594c4df8e1e661ae9a59fa1fbf1152821c2ad2a23')
       ) then
        raise exception 'CRM report authority baseline is incompatible';
    end if;
    select jsonb_agg(to_jsonb(declaration) order by declaration.record_type_id collate "C")
    into v_declarations from branespace_crm_private.domain_record_declarations as declaration
    where declaration.record_type_id <> 'crm.query_report.v1';
    select jsonb_agg(to_jsonb(reference) order by reference.source_record_type_id collate "C", reference.field_name collate "C")
    into v_references from branespace_crm_private.domain_record_reference_declarations as reference;
    if v_declarations is distinct from '[{"active":true,"declaration_digest":"sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de","record_schema_id":"crm.account.record.v1","record_type_id":"crm.account.v1"},{"active":true,"declaration_digest":"sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b","record_schema_id":"crm.activity.record.v1","record_type_id":"crm.activity.v1"},{"active":true,"declaration_digest":"sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100","record_schema_id":"crm.contact.record.v2","record_type_id":"crm.contact.v2"},{"active":true,"declaration_digest":"sha256:e9bddc9b444780b2d347b958b41f0232e0b4997f7ad4f2ed6c6e03ef7f6caf21","record_schema_id":"crm.contact_account_relationship.record.v1","record_type_id":"crm.contact_account_relationship.v1"},{"active":true,"declaration_digest":"sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512","record_schema_id":"crm.opportunity.record.v1","record_type_id":"crm.opportunity.v1"}]'::jsonb
       or v_references is distinct from '[{"field_name":"account_id","relation_type_id":"crm.activity.version.has_account","source_declaration_digest":"sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b","source_record_type_id":"crm.activity.v1","target_declaration_digest":"sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de","target_record_type_id":"crm.account.v1"},{"field_name":"contact_id","relation_type_id":"crm.activity.version.has_contact","source_declaration_digest":"sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b","source_record_type_id":"crm.activity.v1","target_declaration_digest":"sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100","target_record_type_id":"crm.contact.v2"},{"field_name":"opportunity_id","relation_type_id":"crm.activity.version.has_opportunity","source_declaration_digest":"sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b","source_record_type_id":"crm.activity.v1","target_declaration_digest":"sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512","target_record_type_id":"crm.opportunity.v1"},{"field_name":"primary_account_id","relation_type_id":"crm.contact.version.has_primary_account","source_declaration_digest":"sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100","source_record_type_id":"crm.contact.v2","target_declaration_digest":"sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de","target_record_type_id":"crm.account.v1"},{"field_name":"account_id","relation_type_id":"crm.contact_account_relationship.version.has_account","source_declaration_digest":"sha256:e9bddc9b444780b2d347b958b41f0232e0b4997f7ad4f2ed6c6e03ef7f6caf21","source_record_type_id":"crm.contact_account_relationship.v1","target_declaration_digest":"sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de","target_record_type_id":"crm.account.v1"},{"field_name":"contact_id","relation_type_id":"crm.contact_account_relationship.version.has_contact","source_declaration_digest":"sha256:e9bddc9b444780b2d347b958b41f0232e0b4997f7ad4f2ed6c6e03ef7f6caf21","source_record_type_id":"crm.contact_account_relationship.v1","target_declaration_digest":"sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100","target_record_type_id":"crm.contact.v2"},{"field_name":"account_id","relation_type_id":"crm.opportunity.version.has_account","source_declaration_digest":"sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512","source_record_type_id":"crm.opportunity.v1","target_declaration_digest":"sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de","target_record_type_id":"crm.account.v1"},{"field_name":"primary_contact_id","relation_type_id":"crm.opportunity.version.has_primary_contact","source_declaration_digest":"sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512","source_record_type_id":"crm.opportunity.v1","target_declaration_digest":"sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100","target_record_type_id":"crm.contact.v2"}]'::jsonb then
        raise exception 'CRM report declarations are incompatible';
    end if;
end
$report_baseline$;

do $original_generation$
declare
    v_generation branespace_crm_private.semantic_index_generations%rowtype;
    v_facet_count integer;
    v_facet_bundle_digest text;
begin
    select * into strict v_generation
    from branespace_crm_private.semantic_index_generations
    where generation = 1;
    select count(*) into v_facet_count
    from branespace_crm_private.semantic_facet_declarations where record_type_id <> 'crm.query_report.v1';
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
    from branespace_crm_private.semantic_facet_declarations as facet where facet.record_type_id <> 'crm.query_report.v1';
    if v_facet_count <> 22
       or v_facet_bundle_digest <> 'a3cd20c1e2546ace475def3b191a1d59c3329d8294bd0ef35aed76eb11da59de'
       or v_generation.schema_version <> 1
       or v_generation.generation_digest <> 'sha256:408a39b68eefa55933aa307ab7fe34cbaaf9fc0494f5c601ae5c0314cbe32487'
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
$original_generation$;

-- Replace only exact known bodies; pg_get_functiondef preserves security mode,
-- function attributes and search_path. CREATE OR REPLACE retains owner and ACLs.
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
        ('branespace_crm_private.assert_fence(text,text)', '186b61bf922f059aa8ec3a198242c9acb0217bc9b7383c323534b514d1d6adc9', 'a2621ef1c667582aaf38dd4e8937f66cdd199e34b502cfad8c7662af0f201013'),
        ('branespace_crm_private.enqueue_semantic_record()', 'bac1fb4ba4dc702d6b6e73b3225602cec56580e085f7176f408fb5147f69046d', '4b0fe60ba1c42c25507a8050484db2cdba00022db0fb9377e305fb4678a9591b'),
        ('branespace_crm_api.claim_semantic_work(uuid,integer)', 'ebbab51af068a0269cbbe33b06c59b9cfa4e2363699270dec29d7a3b123b86e9', '6395179d70c935ec1654343a2f9d6b0900585727d245878796c9dca97134338f'),
        ('branespace_crm_api.semantic_relevance_readiness(jsonb)', '469f4b6700f791d8d93d4cc718c38a3a365deb2fd3d943c03eb3aafce3e6ff52', '29ba0bb4bec67a04389e0b1cf9ae62750d61f754a74ae73016afa59fa7f113b4'),
        ('branespace_crm_private.semantic_query_preflight_receipt(jsonb)', '0c10f897dc7d4da6886bedacd5f7cb43e98c90a6c9a8afa7947ff8fd57ee6f91', 'a5577d233937266b1547d69e4fa8db43f7992339dcd4a18f1e770c712f12c32f'),
        ('branespace_crm_api.query_semantic_relevance(jsonb,jsonb,jsonb)', '1620609840eb9f3e5fa22f88e19eaa65a658e96def578f2e2e0821dadb4a8268', 'e2d8a63ab943e59d7ecce2aa5c0980c9428a373ca31483197e571ac6f7b30515')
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
            ('sha256:dc5a5d8a7df4337e4d5cde6a1604f08c9a6f5bcbbf44480aaa734691ecb5f52a', 'sha256:c3ddb3dd90f9d76dcb136b05cd4e0dbf8f4d9bc824cbe076c8a70d1eeb17ba27'),
            ('sha256:0c97d9c042f91c42ff3478afb703948cdd8a92d1423d709625072ba3953249de', 'sha256:58da11084b6cbf317af61d6594c4df8e1e661ae9a59fa1fbf1152821c2ad2a23'),
            ('''0.3.0''', '''0.7.0'''),
            ('''0.6.0''', '''0.7.0'''),
            ('generation = 1', 'generation = 2'),
            ('''index_generation'', 1', '''index_generation'', 2')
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

insert into branespace_crm_private.domain_record_declarations
    (record_type_id, declaration_digest, record_schema_id, active)
values ('crm.query_report.v1', 'sha256:fbead59173a4770e9cd7510ed8b282f2ecd37f9757d148bc754316178d24cf89', 'crm.query_report.record.v1', true)
on conflict (record_type_id, declaration_digest) do nothing;

insert into branespace_crm_private.semantic_facet_declarations (
    facet_id, facet_declaration_digest, record_type_id, record_declaration_digest,
    stable_brane_type, version_brane_type, has_version_relation_type,
    material_selector, representation_recipe_id, presentable_source_relation_type, active
) values (
    'crm.query_report.summary.text.v1', 'sha256:ab614bd655e23df51097db5215222e12a48755f16a1987752d5670c782eedd0e',
    'crm.query_report.v1', 'sha256:fbead59173a4770e9cd7510ed8b282f2ecd37f9757d148bc754316178d24cf89',
    'crm.query_report', 'crm.query_report.version', 'crm.query_report.has_version',
    '/semantic_summary', 'semantic.text.field_utf8_nfkc.v1', 'crm.query_report.has_version', true
) on conflict (facet_id) do nothing;

-- The generation row is the one-time backfill fence. Reapplying this migration
-- must neither reset checkpoints nor requeue an already-indexed corpus.
with new_generation as (
    insert into branespace_crm_private.semantic_index_generations (
        generation, schema_version, generation_digest, state, corpus_id, model_id, dimensions,
        representation_recipe_id, representation_recipe_digest, algorithm_id, algorithm_digest,
        ranking_space_id, ranking_space_digest, rerank_rule_digest, score_semantics_id,
        score_semantics_digest, backfill_revision, indexed_through_revision, created_at, updated_at
    ) select
        2, prior.schema_version, 'sha256:34c203206fa9d575ee92b2d7ead25745f4c5b27a56815ced87d4f183751fcafb', 'indexing', prior.corpus_id,
        prior.model_id, prior.dimensions, prior.representation_recipe_id,
        prior.representation_recipe_digest, prior.algorithm_id, prior.algorithm_digest,
        prior.ranking_space_id, prior.ranking_space_digest, prior.rerank_rule_digest,
        prior.score_semantics_id, prior.score_semantics_digest, metadata.corpus_revision,
        0, clock_timestamp(), clock_timestamp()
    from branespace_crm_private.semantic_index_generations as prior
    cross join branespace_crm_private.authority_metadata as metadata
    where prior.generation = 1 and metadata.singleton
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

do $report_declaration$
begin
    if (select count(*) from branespace_crm_private.domain_record_declarations) <> 6
       or not exists (select 1 from branespace_crm_private.domain_record_declarations
           where record_type_id = 'crm.query_report.v1'
             and declaration_digest = 'sha256:fbead59173a4770e9cd7510ed8b282f2ecd37f9757d148bc754316178d24cf89'
             and record_schema_id = 'crm.query_report.record.v1' and active) then
        raise exception 'CRM report declaration is incompatible';
    end if;
end
$report_declaration$;

do $report_generation$
declare
    v_generation branespace_crm_private.semantic_index_generations%rowtype;
    v_facet_count integer;
    v_facet_bundle_digest text;
begin
    select * into strict v_generation
    from branespace_crm_private.semantic_index_generations
    where generation = 2;
    select count(*) into v_facet_count
    from branespace_crm_private.semantic_facet_declarations;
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
    from branespace_crm_private.semantic_facet_declarations as facet;
    if v_facet_count <> 23
       or v_facet_bundle_digest <> '36915b373928c208bae1073e8514910bc261cdf8012136d2da92e0c711183ee5'
       or v_generation.schema_version <> 1
       or v_generation.generation_digest <> 'sha256:34c203206fa9d575ee92b2d7ead25745f4c5b27a56815ced87d4f183751fcafb'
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

update branespace_crm_private.authority_metadata
set plugin_version = '0.7.0', authority_declaration_digest = 'sha256:c3ddb3dd90f9d76dcb136b05cd4e0dbf8f4d9bc824cbe076c8a70d1eeb17ba27',
    record_declaration_set_digest = 'sha256:58da11084b6cbf317af61d6594c4df8e1e661ae9a59fa1fbf1152821c2ad2a23'
where singleton;

-- No pending work means the empty authority is already current. Nonempty
-- authorities remain indexing until the separately scheduled worker completes.
select branespace_crm_private.advance_semantic_checkpoint(2);

commit;
