-- Authority-local semantic relevance for the Simple CRM Supabase mode.
--
-- Canonical CRM writes remain owned by the baseline authority migration. This
-- additive migration creates only rebuildable projection state: exact facet
-- declarations, an identity-only durable work queue, immutable generation
-- coordinates, gte-small vectors, and bounded worker/query RPCs. Edge Functions
-- are deployed and scheduled separately; configuring or activating the plugin
-- never provisions or calls this schema.

begin;

create extension if not exists vector with schema extensions;

do $baseline_fence$
declare
    v_metadata branespace_crm_private.authority_metadata%rowtype;
begin
    select * into strict v_metadata
    from branespace_crm_private.authority_metadata
    where singleton;
    if v_metadata.schema_version <> 1
       or v_metadata.contract_id <> 'domain.records.external_authority.v1'
       or v_metadata.contract_digest <> 'sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8'
       or v_metadata.plugin_id <> 'ai.branespace.crm.simple'
       or v_metadata.plugin_version <> '0.3.0'
       or v_metadata.authority_declaration_digest <> 'sha256:dc5a5d8a7df4337e4d5cde6a1604f08c9a6f5bcbbf44480aaa734691ecb5f52a'
       or v_metadata.record_declaration_set_digest <> 'sha256:0c97d9c042f91c42ff3478afb703948cdd8a92d1423d709625072ba3953249de'
    then
        raise exception using
            errcode = '55000',
            message = 'CRM semantic relevance baseline is incompatible';
    end if;
end
$baseline_fence$;

create table if not exists branespace_crm_private.semantic_facet_declarations (
    facet_id text primary key,
    facet_declaration_digest text not null unique
        check ((facet_declaration_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    record_type_id text not null,
    record_declaration_digest text not null,
    stable_brane_type text not null,
    version_brane_type text not null,
    has_version_relation_type text not null,
    material_selector text not null check ((material_selector collate "C") ~ '^/[a-z_]+$'),
    representation_recipe_id text not null,
    presentable_source_relation_type text not null,
    active boolean not null default true,
    foreign key (record_type_id, record_declaration_digest)
        references branespace_crm_private.domain_record_declarations
            (record_type_id, declaration_digest)
);

create table if not exists branespace_crm_private.semantic_index_generations (
    generation integer primary key check (generation between 1 and 2147483647),
    schema_version integer not null check (schema_version = 1),
    generation_digest text not null unique
        check ((generation_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    state text not null check (state in ('indexing', 'ready', 'degraded', 'unavailable')),
    corpus_id text not null,
    model_id text not null,
    dimensions integer not null check (dimensions = 384),
    representation_recipe_id text not null,
    representation_recipe_digest text not null
        check ((representation_recipe_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    algorithm_id text not null,
    algorithm_digest text not null check ((algorithm_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    ranking_space_id text not null,
    ranking_space_digest text not null
        check ((ranking_space_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    rerank_rule_digest text not null check ((rerank_rule_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    score_semantics_id text not null,
    score_semantics_digest text not null
        check ((score_semantics_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    backfill_revision bigint not null
        check (backfill_revision between 1 and 9007199254740991),
    indexed_through_revision bigint not null
        check (indexed_through_revision between 0 and 9007199254740991),
    worker_last_seen_at timestamptz,
    last_failure_code text,
    created_at timestamptz not null,
    updated_at timestamptz not null
);

create table if not exists branespace_crm_private.semantic_embedding_work (
    job_id uuid primary key,
    generation integer not null
        references branespace_crm_private.semantic_index_generations (generation),
    record_id uuid not null,
    record_type_id text not null,
    record_declaration_digest text not null,
    record_revision bigint not null check (record_revision between 1 and 9007199254740991),
    version_brane_id uuid not null,
    facet_id text not null
        references branespace_crm_private.semantic_facet_declarations (facet_id),
    source_corpus_revision bigint not null
        check (source_corpus_revision between 1 and 9007199254740991),
    state text not null check (
        state in ('pending', 'leased', 'effect_unresolved', 'completed', 'failed')
    ),
    available_at timestamptz not null,
    lease_token uuid,
    lease_expires_at timestamptz,
    operation_id uuid unique,
    effect_started_at timestamptz,
    completion_receipt_digest text
        check ((completion_receipt_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    attempts integer not null default 0 check (attempts between 0 and 8),
    last_failure_code text,
    completed_at timestamptz,
    created_at timestamptz not null,
    unique (
        generation,
        record_id,
        version_brane_id,
        facet_id,
        source_corpus_revision
    ),
    foreign key (
        version_brane_id,
        record_id,
        record_type_id,
        record_declaration_digest,
        record_revision
    ) references branespace_crm_private.domain_record_versions (
        version_brane_id,
        record_id,
        record_type_id,
        declaration_digest,
        revision
    ),
    check (
        (
            state in ('pending', 'failed')
            and lease_token is null
            and lease_expires_at is null
            and operation_id is null
            and effect_started_at is null
            and completion_receipt_digest is null
        )
        or (
            state = 'leased'
            and lease_token is not null
            and lease_expires_at is not null
            and operation_id is null
            and effect_started_at is null
            and completion_receipt_digest is null
        )
        or (
            state = 'effect_unresolved'
            and lease_token is not null
            and lease_expires_at is null
            and operation_id is not null
            and effect_started_at is not null
            and completion_receipt_digest is null
        )
        or (
            state = 'completed'
            and lease_token is not null
            and lease_expires_at is null
            and completion_receipt_digest is not null
            and (
                (
                    operation_id is null
                    and effect_started_at is null
                )
                or (
                    operation_id is not null
                    and effect_started_at is not null
                )
            )
        )
    ),
    check ((state = 'completed') = (completed_at is not null))
);

create index if not exists semantic_embedding_work_claim_order
    on branespace_crm_private.semantic_embedding_work
        (state, available_at, source_corpus_revision, job_id);

create table if not exists branespace_crm_private.semantic_embeddings (
    generation integer not null
        references branespace_crm_private.semantic_index_generations (generation),
    record_id uuid not null,
    record_type_id text not null,
    record_declaration_digest text not null,
    record_revision bigint not null check (record_revision between 1 and 9007199254740991),
    version_brane_id uuid not null,
    facet_id text not null
        references branespace_crm_private.semantic_facet_declarations (facet_id),
    material_digest text not null check ((material_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    source_corpus_revision bigint not null
        check (source_corpus_revision between 1 and 9007199254740991),
    embedding extensions.vector(384) not null,
    created_at timestamptz not null,
    primary key (generation, record_id, version_brane_id, facet_id),
    foreign key (
        version_brane_id,
        record_id,
        record_type_id,
        record_declaration_digest,
        record_revision
    ) references branespace_crm_private.domain_record_versions (
        version_brane_id,
        record_id,
        record_type_id,
        declaration_digest,
        revision
    )
);

create index if not exists semantic_embeddings_hnsw_cosine_v1
    on branespace_crm_private.semantic_embeddings
    using hnsw (embedding extensions.vector_cosine_ops)
    with (m = 16, ef_construction = 64);

insert into branespace_crm_private.semantic_facet_declarations (
    facet_id,
    facet_declaration_digest,
    record_type_id,
    record_declaration_digest,
    stable_brane_type,
    version_brane_type,
    has_version_relation_type,
    material_selector,
    representation_recipe_id,
    presentable_source_relation_type,
    active
) values
    ('crm.account.name.text.v1', 'sha256:844074702d2f465cc2f954b738943770117fa9f522ea2e1bc0f2ebafb1bdbb62', 'crm.account.v1', 'sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de', 'crm.account', 'crm.account.version', 'crm.account.has_version', '/name', 'semantic.text.field_utf8_nfkc.v1', 'crm.account.has_version', true),
    ('crm.account.industry.text.v1', 'sha256:7a055d353ddfa8ece9442b99606c646129c5df47ce61b652954ee3cba6a42bce', 'crm.account.v1', 'sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de', 'crm.account', 'crm.account.version', 'crm.account.has_version', '/industry', 'semantic.text.field_utf8_nfkc.v1', 'crm.account.has_version', true),
    ('crm.account.lifecycle_stage.text.v1', 'sha256:fbc8f94a2653b3d94d1f5877b01ac8238e7e911ecb1bf2364ec318e22c0ce27c', 'crm.account.v1', 'sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de', 'crm.account', 'crm.account.version', 'crm.account.has_version', '/lifecycle_stage', 'semantic.text.field_utf8_nfkc.v1', 'crm.account.has_version', true),
    ('crm.account.billing_city.text.v1', 'sha256:37ff779fad5c2bf31c4bdd7db1000f887288c030620876b021b39b0430e8fe11', 'crm.account.v1', 'sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de', 'crm.account', 'crm.account.version', 'crm.account.has_version', '/billing_city', 'semantic.text.field_utf8_nfkc.v1', 'crm.account.has_version', true),
    ('crm.account.billing_country.text.v1', 'sha256:0e8122a258f99c761ad39d4e23040e338e0d3cc78243fbde10c53a06f3120f37', 'crm.account.v1', 'sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de', 'crm.account', 'crm.account.version', 'crm.account.has_version', '/billing_country', 'semantic.text.field_utf8_nfkc.v1', 'crm.account.has_version', true),
    ('crm.account.notes.text.v1', 'sha256:4240d20b4801abd82dedb61943eeeb5d37fb00f7e0ace119ce4451f773da154c', 'crm.account.v1', 'sha256:71ae44d5de7c1f841ea3a18b02834cc3db547ebee675546ccb91fa230cd841de', 'crm.account', 'crm.account.version', 'crm.account.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'crm.account.has_version', true),
    ('crm.contact.full_name.text.v1', 'sha256:ee7562e720effa7980f1e67c6d84f98f1ab6f2afb65b50bdb0cf723855a004e9', 'crm.contact.v2', 'sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100', 'crm.contact', 'crm.contact.version', 'crm.contact.has_version', '/full_name', 'semantic.text.field_utf8_nfkc.v1', 'crm.contact.has_version', true),
    ('crm.contact.job_title.text.v1', 'sha256:08f8bcd60503f9dbe5a76918b4205f3f07671a739eefb918c6dc1aabf742968f', 'crm.contact.v2', 'sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100', 'crm.contact', 'crm.contact.version', 'crm.contact.has_version', '/job_title', 'semantic.text.field_utf8_nfkc.v1', 'crm.contact.has_version', true),
    ('crm.contact.lifecycle_stage.text.v1', 'sha256:d631bc175655e479dbd5cbf4f417a6e67f7f5713cd9825ed1871ab43d1c12271', 'crm.contact.v2', 'sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100', 'crm.contact', 'crm.contact.version', 'crm.contact.has_version', '/lifecycle_stage', 'semantic.text.field_utf8_nfkc.v1', 'crm.contact.has_version', true),
    ('crm.contact.notes.text.v1', 'sha256:9fe3c32534c34d4ab95e0a3c51cadb65749f35f28461167a1f2357919da2586c', 'crm.contact.v2', 'sha256:a2e2d16e9a877ed0f977714a5794237b480a91cadea179f17806d4bb06574100', 'crm.contact', 'crm.contact.version', 'crm.contact.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'crm.contact.has_version', true),
    ('crm.contact_account_relationship.relationship_name.text.v1', 'sha256:f001ddaf0cb6678a294f81922a0600f0c23e49ea4e5e6f43878fb52fd4395088', 'crm.contact_account_relationship.v1', 'sha256:e9bddc9b444780b2d347b958b41f0232e0b4997f7ad4f2ed6c6e03ef7f6caf21', 'crm.contact_account_relationship', 'crm.contact_account_relationship.version', 'crm.contact_account_relationship.has_version', '/relationship_name', 'semantic.text.field_utf8_nfkc.v1', 'crm.contact_account_relationship.has_version', true),
    ('crm.contact_account_relationship.role.text.v1', 'sha256:efad8396996ac6712727e7cb11f12a51494fabfa4d0d94bceda8cc6f5d70b522', 'crm.contact_account_relationship.v1', 'sha256:e9bddc9b444780b2d347b958b41f0232e0b4997f7ad4f2ed6c6e03ef7f6caf21', 'crm.contact_account_relationship', 'crm.contact_account_relationship.version', 'crm.contact_account_relationship.has_version', '/role', 'semantic.text.field_utf8_nfkc.v1', 'crm.contact_account_relationship.has_version', true),
    ('crm.contact_account_relationship.relationship_status.text.v1', 'sha256:40339576316be51c6979fa64c4a40b1c1265e86031202a79f2d8e15358df467b', 'crm.contact_account_relationship.v1', 'sha256:e9bddc9b444780b2d347b958b41f0232e0b4997f7ad4f2ed6c6e03ef7f6caf21', 'crm.contact_account_relationship', 'crm.contact_account_relationship.version', 'crm.contact_account_relationship.has_version', '/relationship_status', 'semantic.text.field_utf8_nfkc.v1', 'crm.contact_account_relationship.has_version', true),
    ('crm.contact_account_relationship.notes.text.v1', 'sha256:e8c30c02d906d017e0080ebe8d1711122254fe904f272087d23ad68fe3743721', 'crm.contact_account_relationship.v1', 'sha256:e9bddc9b444780b2d347b958b41f0232e0b4997f7ad4f2ed6c6e03ef7f6caf21', 'crm.contact_account_relationship', 'crm.contact_account_relationship.version', 'crm.contact_account_relationship.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'crm.contact_account_relationship.has_version', true),
    ('crm.opportunity.name.text.v1', 'sha256:45c2958ac9b2b353500a1ec156f355e4973ad41d697e547eb490d4942cfa4bd3', 'crm.opportunity.v1', 'sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512', 'crm.opportunity', 'crm.opportunity.version', 'crm.opportunity.has_version', '/name', 'semantic.text.field_utf8_nfkc.v1', 'crm.opportunity.has_version', true),
    ('crm.opportunity.stage.text.v1', 'sha256:639495ca80d774a954fe0acc8aa0f64d4c1ceeda77ac2278f2d7c50a9f7c94df', 'crm.opportunity.v1', 'sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512', 'crm.opportunity', 'crm.opportunity.version', 'crm.opportunity.has_version', '/stage', 'semantic.text.field_utf8_nfkc.v1', 'crm.opportunity.has_version', true),
    ('crm.opportunity.next_step.text.v1', 'sha256:e48e1f4e291037f56c92234e03be5ff07bff2d24b1229637eb16bc496ab1ebb9', 'crm.opportunity.v1', 'sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512', 'crm.opportunity', 'crm.opportunity.version', 'crm.opportunity.has_version', '/next_step', 'semantic.text.field_utf8_nfkc.v1', 'crm.opportunity.has_version', true),
    ('crm.opportunity.notes.text.v1', 'sha256:db79b0ae5af022df381e3e109356c814e1deb1abc6d80ed661afe67f41ed12e9', 'crm.opportunity.v1', 'sha256:ddfbc93583ca11b86887b4f09ba7bfdfad0dc0f1b19be9782af2a09bddf09512', 'crm.opportunity', 'crm.opportunity.version', 'crm.opportunity.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'crm.opportunity.has_version', true),
    ('crm.activity.subject.text.v1', 'sha256:86c9eacf6645eea3bf3815a47805647b79358aa80c5f87abb93ec9bcfc2bfa95', 'crm.activity.v1', 'sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b', 'crm.activity', 'crm.activity.version', 'crm.activity.has_version', '/subject', 'semantic.text.field_utf8_nfkc.v1', 'crm.activity.has_version', true),
    ('crm.activity.activity_type.text.v1', 'sha256:e4ca031d206af4552cbf3673973c9eb8f4102e273eb281aebd03a85327b8f8ef', 'crm.activity.v1', 'sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b', 'crm.activity', 'crm.activity.version', 'crm.activity.has_version', '/activity_type', 'semantic.text.field_utf8_nfkc.v1', 'crm.activity.has_version', true),
    ('crm.activity.status.text.v1', 'sha256:9a3612c24dcbb5c277a47010c2df34a731a5bd427bb8200a5b909d85b2881a34', 'crm.activity.v1', 'sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b', 'crm.activity', 'crm.activity.version', 'crm.activity.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'crm.activity.has_version', true),
    ('crm.activity.details.text.v1', 'sha256:16ef779460e808ced26571a6a85465744d0af0f8f90e84dd3dec64a1020a207e', 'crm.activity.v1', 'sha256:bb6f729afc4e04002486be0d956d2f21febc9ba97a849c52edd7ad051ad2530b', 'crm.activity', 'crm.activity.version', 'crm.activity.has_version', '/details', 'semantic.text.field_utf8_nfkc.v1', 'crm.activity.has_version', true)
on conflict (facet_id) do nothing;

insert into branespace_crm_private.semantic_index_generations (
    generation,
    schema_version,
    generation_digest,
    state,
    corpus_id,
    model_id,
    dimensions,
    representation_recipe_id,
    representation_recipe_digest,
    algorithm_id,
    algorithm_digest,
    ranking_space_id,
    ranking_space_digest,
    rerank_rule_digest,
    score_semantics_id,
    score_semantics_digest,
    backfill_revision,
    indexed_through_revision,
    created_at,
    updated_at
)
select
    1,
    1,
    'sha256:408a39b68eefa55933aa307ab7fe34cbaaf9fc0494f5c601ae5c0314cbe32487',
    'indexing',
    'crm.simple.supabase.records.v1',
    'gte-small',
    384,
    'semantic.text.field_utf8_nfkc.v1',
    'sha256:ac517f2202a686f19c6b797a7282f828fdf9dc31fe62b2c64ba83f3cdb77d06b',
    'crm.semantic.pgvector_hnsw_cosine.v1',
    'sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665',
    'crm.semantic.gte_small_cosine.v1',
    'sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5',
    'sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd',
    'crm.semantic.cosine_similarity.v1',
    'sha256:0eadd103b2621832b373abea5f4e39a9336121e6ea514f225b138a0dfe3ee3b5',
    metadata.corpus_revision,
    0,
    clock_timestamp(),
    clock_timestamp()
from branespace_crm_private.authority_metadata as metadata
where metadata.singleton
on conflict (generation) do nothing;

do $semantic_fence$
declare
    v_generation branespace_crm_private.semantic_index_generations%rowtype;
    v_facet_count integer;
    v_facet_bundle_digest text;
begin
    select * into strict v_generation
    from branespace_crm_private.semantic_index_generations
    where generation = 1;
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
$semantic_fence$;

create or replace function branespace_crm_private.enqueue_semantic_record()
returns trigger
language plpgsql
volatile
security definer
set search_path = pg_catalog
as $function$
declare
    v_corpus_revision bigint;
begin
    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_crm_private.authority_metadata as metadata
    where metadata.singleton;
    insert into branespace_crm_private.semantic_embedding_work (
        job_id,
        generation,
        record_id,
        record_type_id,
        record_declaration_digest,
        record_revision,
        version_brane_id,
        facet_id,
        source_corpus_revision,
        state,
        available_at,
        created_at
    )
    select
        pg_catalog.gen_random_uuid(),
        generation.generation,
        new.record_id,
        new.record_type_id,
        new.declaration_digest,
        new.revision,
        new.current_version_brane_id,
        facet.facet_id,
        v_corpus_revision,
        'pending',
        clock_timestamp(),
        clock_timestamp()
    from branespace_crm_private.semantic_index_generations as generation
    join branespace_crm_private.semantic_facet_declarations as facet
      on facet.record_type_id = new.record_type_id
     and facet.record_declaration_digest = new.declaration_digest
     and facet.active
    where generation.generation = 1
    on conflict (
        generation,
        record_id,
        version_brane_id,
        facet_id,
        source_corpus_revision
    ) do nothing;
    update branespace_crm_private.semantic_index_generations as generation
    set state = case
            when generation.state in ('unavailable', 'degraded') then generation.state
            else 'indexing'
        end,
        updated_at = clock_timestamp()
    where generation.generation = 1
      and generation.indexed_through_revision < v_corpus_revision;
    return new;
end
$function$;

drop trigger if exists domain_record_current_semantic_enqueue
    on branespace_crm_private.domain_record_current;
create trigger domain_record_current_semantic_enqueue
after insert or update of current_version_brane_id, lifecycle_state
on branespace_crm_private.domain_record_current
for each row execute function branespace_crm_private.enqueue_semantic_record();

insert into branespace_crm_private.semantic_embedding_work (
    job_id,
    generation,
    record_id,
    record_type_id,
    record_declaration_digest,
    record_revision,
    version_brane_id,
    facet_id,
    source_corpus_revision,
    state,
    available_at,
    created_at
)
select
    pg_catalog.gen_random_uuid(),
    1,
    current_record.record_id,
    current_record.record_type_id,
    current_record.declaration_digest,
    current_record.revision,
    current_record.current_version_brane_id,
    facet.facet_id,
    metadata.corpus_revision,
    'pending',
    clock_timestamp(),
    clock_timestamp()
from branespace_crm_private.domain_record_current as current_record
join branespace_crm_private.semantic_facet_declarations as facet
  on facet.record_type_id = current_record.record_type_id
 and facet.record_declaration_digest = current_record.declaration_digest
 and facet.active
cross join branespace_crm_private.authority_metadata as metadata
where current_record.lifecycle_state = 'active'
  and metadata.singleton
on conflict (
    generation,
    record_id,
    version_brane_id,
    facet_id,
    source_corpus_revision
) do nothing;

update branespace_crm_private.semantic_index_generations as generation
set state = 'ready',
    indexed_through_revision = generation.backfill_revision,
    updated_at = clock_timestamp()
where generation.generation = 1
  and not exists (
      select 1
      from branespace_crm_private.semantic_embedding_work as work
      where work.generation = generation.generation
        and work.state <> 'completed'
  );

create or replace function branespace_crm_private.advance_semantic_checkpoint(
    p_generation integer
) returns void
language plpgsql
volatile
security invoker
set search_path = pg_catalog
as $function$
declare
    v_corpus_revision bigint;
    v_pending_revision bigint;
    v_terminal_failure boolean;
    v_effect_unresolved boolean;
begin
    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_crm_private.authority_metadata as metadata
    where metadata.singleton;
    select min(work.source_corpus_revision),
           coalesce(bool_or(work.state = 'failed' and work.attempts >= 8), false),
           coalesce(bool_or(work.state = 'effect_unresolved'), false)
    into v_pending_revision, v_terminal_failure, v_effect_unresolved
    from branespace_crm_private.semantic_embedding_work as work
    where work.generation = p_generation
      and work.state <> 'completed';
    update branespace_crm_private.semantic_index_generations as generation
    set indexed_through_revision = case
            when v_pending_revision is null then v_corpus_revision
            when generation.indexed_through_revision = 0
                 and generation.backfill_revision >= v_pending_revision then 0
            else greatest(
                generation.indexed_through_revision,
                least(v_corpus_revision, v_pending_revision - 1)
            )
        end,
        state = case
            when v_effect_unresolved then 'degraded'
            when v_terminal_failure then 'degraded'
            when v_pending_revision is null then 'ready'
            else 'indexing'
        end,
        last_failure_code = case
            when v_effect_unresolved then 'embedding_outcome_unknown'
            when v_terminal_failure then 'embedding_retry_exhausted'
        end,
        updated_at = clock_timestamp()
    where generation.generation = p_generation;
end
$function$;

create or replace function branespace_crm_api.claim_semantic_work(
    p_lease_token uuid,
    p_limit integer
) returns jsonb
language plpgsql
volatile
security definer
set search_path = pg_catalog
as $function$
declare
    v_jobs jsonb;
begin
    if p_lease_token is null or p_limit is null or p_limit not between 1 and 32 then
        raise exception using errcode = '22023', message = 'CRM semantic work claim is invalid';
    end if;
    update branespace_crm_private.semantic_index_generations as generation
    set worker_last_seen_at = clock_timestamp(),
        updated_at = clock_timestamp()
    where generation.generation = 1;
    with candidates as (
        select work.job_id
        from branespace_crm_private.semantic_embedding_work as work
        where work.generation = 1
          and work.attempts < 8
          and (
              (work.state in ('pending', 'failed') and work.available_at <= clock_timestamp())
              or
              (work.state = 'leased' and work.lease_expires_at <= clock_timestamp())
          )
        order by work.source_corpus_revision, work.created_at, work.job_id
        for update skip locked
        limit p_limit
    ), leased as (
        update branespace_crm_private.semantic_embedding_work as work
        set state = 'leased',
            lease_token = p_lease_token,
            lease_expires_at = clock_timestamp() + interval '120 seconds',
            operation_id = null,
            effect_started_at = null,
            completion_receipt_digest = null,
            completed_at = null,
            attempts = work.attempts + 1,
            last_failure_code = null
        from candidates
        where work.job_id = candidates.job_id
        returning work.*
    )
    select coalesce(
        jsonb_agg(
            jsonb_build_object(
                'job_id', leased.job_id::text,
                'generation', leased.generation,
                'record_id', leased.record_id::text,
                'record_type_id', leased.record_type_id,
                'record_declaration_digest', leased.record_declaration_digest,
                'record_revision', leased.record_revision,
                'version_brane_id', leased.version_brane_id::text,
                'facet_id', leased.facet_id,
                'source_corpus_revision', leased.source_corpus_revision,
                'is_current', current_record.record_id is not null
                    and current_record.lifecycle_state = 'active'
                    and current_record.current_version_brane_id = leased.version_brane_id,
                'material_text', case
                    when current_record.lifecycle_state = 'active'
                     and current_record.current_version_brane_id = leased.version_brane_id
                     and jsonb_typeof(
                         current_record.document -> substring(facet.material_selector from 2)
                     ) = 'string'
                    then current_record.document ->> substring(facet.material_selector from 2)
                end
            ) order by leased.source_corpus_revision, leased.job_id
        ),
        '[]'::jsonb
    ) into v_jobs
    from leased
    join branespace_crm_private.semantic_facet_declarations as facet
      on facet.facet_id = leased.facet_id
    left join branespace_crm_private.domain_record_current as current_record
      on current_record.record_id = leased.record_id
     and current_record.record_type_id = leased.record_type_id
     and current_record.declaration_digest = leased.record_declaration_digest;
    return jsonb_build_object(
        'schema_version', 1,
        'lease_token', p_lease_token::text,
        'jobs', v_jobs
    );
end
$function$;

create or replace function branespace_crm_api.begin_semantic_effect(
    p_request jsonb
) returns jsonb
language plpgsql
volatile
security definer
set search_path = pg_catalog
as $function$
declare
    v_job_id uuid;
    v_lease_token uuid;
    v_operation_id uuid;
    v_work branespace_crm_private.semantic_embedding_work%rowtype;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_crm_private.has_exact_keys(
           p_request,
           array['schema_version', 'job_id', 'lease_token', 'operation_id']
       ), false)
       or p_request -> 'schema_version' is distinct from '1'::jsonb
    then
        raise exception using errcode = '22023', message = 'CRM semantic effect start is invalid';
    end if;
    begin
        v_job_id := (p_request ->> 'job_id')::uuid;
        v_lease_token := (p_request ->> 'lease_token')::uuid;
        v_operation_id := (p_request ->> 'operation_id')::uuid;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'CRM semantic effect start is invalid';
    end;
    if v_job_id is null
       or v_lease_token is null
       or v_operation_id is null
       or v_job_id::text is distinct from p_request ->> 'job_id'
       or v_lease_token::text is distinct from p_request ->> 'lease_token'
       or v_operation_id::text is distinct from p_request ->> 'operation_id'
    then
        raise exception using errcode = '22023', message = 'CRM semantic effect start is invalid';
    end if;

    select * into strict v_work
    from branespace_crm_private.semantic_embedding_work as work
    where work.job_id = v_job_id
    for update;

    if v_work.state = 'effect_unresolved'
       and v_work.lease_token = v_lease_token
       and v_work.operation_id = v_operation_id
    then
        return jsonb_build_object(
            'schema_version', 1,
            'accepted', true,
            'replayed', true,
            'state', 'effect_unresolved'
        );
    end if;
    if v_work.state <> 'leased'
       or v_work.lease_token is distinct from v_lease_token
       or v_work.lease_expires_at <= clock_timestamp()
       or v_work.operation_id is not null
       or v_work.effect_started_at is not null
       or v_work.completion_receipt_digest is not null
    then
        raise exception using errcode = '55000', message = 'CRM semantic lease is unavailable';
    end if;
    update branespace_crm_private.semantic_embedding_work as work
    set state = 'effect_unresolved',
        lease_expires_at = null,
        operation_id = v_operation_id,
        effect_started_at = clock_timestamp(),
        last_failure_code = 'embedding_outcome_unknown'
    where work.job_id = v_work.job_id;
    perform branespace_crm_private.advance_semantic_checkpoint(v_work.generation);
    return jsonb_build_object(
        'schema_version', 1,
        'accepted', true,
        'replayed', false,
        'state', 'effect_unresolved'
    );
exception when no_data_found or unique_violation then
    raise exception using errcode = '55000', message = 'CRM semantic lease is unavailable';
end
$function$;

create or replace function branespace_crm_api.complete_semantic_work(
    p_request jsonb
) returns jsonb
language plpgsql
volatile
security definer
set search_path = pg_catalog
as $function$
declare
    v_job_id uuid;
    v_lease_token uuid;
    v_operation_id uuid;
    v_outcome text;
    v_material_digest text;
    v_embedding extensions.vector(384);
    v_completion_receipt_digest text;
    v_work branespace_crm_private.semantic_embedding_work%rowtype;
    v_current branespace_crm_private.domain_record_current%rowtype;
    v_current_matches boolean;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_crm_private.has_exact_keys(
           p_request,
           array[
               'schema_version', 'job_id', 'lease_token', 'operation_id', 'outcome',
               'material_digest', 'embedding'
           ]
       ), false)
       or p_request -> 'schema_version' is distinct from '1'::jsonb
    then
        raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
    end if;
    begin
        v_job_id := (p_request ->> 'job_id')::uuid;
        v_lease_token := (p_request ->> 'lease_token')::uuid;
        if p_request -> 'operation_id' is distinct from 'null'::jsonb then
            v_operation_id := (p_request ->> 'operation_id')::uuid;
        end if;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
    end;
    if v_job_id is null
       or v_lease_token is null
       or v_job_id::text is distinct from p_request ->> 'job_id'
       or v_lease_token::text is distinct from p_request ->> 'lease_token'
       or (
           v_operation_id is not null
           and v_operation_id::text is distinct from p_request ->> 'operation_id'
       )
    then
        raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
    end if;
    v_outcome := p_request ->> 'outcome';
    if v_outcome is null or v_outcome not in ('embedded', 'skipped') then
        raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
    end if;
    if v_outcome = 'embedded' then
        if v_operation_id is null
           or jsonb_typeof(p_request -> 'operation_id') is distinct from 'string'
        then
            raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
        end if;
        v_material_digest := p_request ->> 'material_digest';
        if not coalesce((v_material_digest collate "C") ~ '^sha256:[0-9a-f]{64}$', false)
           or jsonb_typeof(p_request -> 'embedding') is distinct from 'array'
        then
            raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
        end if;
        if jsonb_array_length(p_request -> 'embedding') <> 384 then
            raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
        end if;
        begin
            v_embedding := (p_request -> 'embedding')::text::extensions.vector(384);
        exception when invalid_text_representation or data_exception then
            raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
        end;
    elsif p_request -> 'operation_id' is distinct from 'null'::jsonb
       or p_request -> 'material_digest' <> 'null'::jsonb
       or p_request -> 'embedding' <> 'null'::jsonb
    then
        raise exception using errcode = '22023', message = 'CRM semantic completion is invalid';
    end if;

    v_completion_receipt_digest := 'sha256:' || encode(extensions.digest(
        convert_to(concat_ws(
            E'\n',
            'semantic.embedding.completion.v1',
            v_job_id::text,
            v_lease_token::text,
            coalesce(v_operation_id::text, ''),
            v_outcome,
            coalesce(v_material_digest, ''),
            coalesce(v_embedding::text, '')
        ), 'utf8'),
        'sha256'
    ), 'hex');

    select * into strict v_work
    from branespace_crm_private.semantic_embedding_work as work
    where work.job_id = v_job_id
    for update;

    if v_work.state = 'completed' then
        if v_work.lease_token = v_lease_token
           and v_work.operation_id is not distinct from v_operation_id
           and v_work.completion_receipt_digest = v_completion_receipt_digest
        then
            return jsonb_build_object(
                'schema_version', 1,
                'accepted', true,
                'replayed', true,
                'state', 'completed'
            );
        end if;
        raise exception using errcode = '55000', message = 'CRM semantic completion receipt conflicts';
    end if;

    if v_outcome = 'embedded' then
        if v_work.state <> 'effect_unresolved'
           or v_work.lease_token is distinct from v_lease_token
           or v_work.operation_id is distinct from v_operation_id
        then
            raise exception using errcode = '55000', message = 'CRM semantic effect custody is unavailable';
        end if;
    elsif v_work.state <> 'leased'
       or v_work.lease_token is distinct from v_lease_token
       or v_work.lease_expires_at <= clock_timestamp()
       or v_work.operation_id is not null
    then
        raise exception using errcode = '55000', message = 'CRM semantic lease is unavailable';
    end if;

    select * into v_current
    from branespace_crm_private.domain_record_current as current_record
    where current_record.record_id = v_work.record_id
      and current_record.record_type_id = v_work.record_type_id
      and current_record.declaration_digest = v_work.record_declaration_digest;
    v_current_matches := found
        and v_current.current_version_brane_id = v_work.version_brane_id;
    if v_current_matches then
        delete from branespace_crm_private.semantic_embeddings as embedding
        where embedding.generation = v_work.generation
          and embedding.record_id = v_work.record_id
          and embedding.facet_id = v_work.facet_id;
    else
        delete from branespace_crm_private.semantic_embeddings as embedding
        where embedding.generation = v_work.generation
          and embedding.record_id = v_work.record_id
          and embedding.version_brane_id = v_work.version_brane_id
          and embedding.facet_id = v_work.facet_id;
    end if;
    if v_outcome = 'embedded'
       and v_current_matches
       and v_current.lifecycle_state = 'active'
    then
        insert into branespace_crm_private.semantic_embeddings (
            generation,
            record_id,
            record_type_id,
            record_declaration_digest,
            record_revision,
            version_brane_id,
            facet_id,
            material_digest,
            source_corpus_revision,
            embedding,
            created_at
        ) values (
            v_work.generation,
            v_work.record_id,
            v_work.record_type_id,
            v_work.record_declaration_digest,
            v_work.record_revision,
            v_work.version_brane_id,
            v_work.facet_id,
            v_material_digest,
            v_work.source_corpus_revision,
            v_embedding,
            clock_timestamp()
        ) on conflict (generation, record_id, version_brane_id, facet_id)
        do update set
            material_digest = excluded.material_digest,
            source_corpus_revision = excluded.source_corpus_revision,
            embedding = excluded.embedding,
            created_at = excluded.created_at;
    end if;
    update branespace_crm_private.semantic_embedding_work as work
    set state = 'completed',
        lease_expires_at = null,
        operation_id = v_operation_id,
        completion_receipt_digest = v_completion_receipt_digest,
        last_failure_code = null,
        completed_at = clock_timestamp()
    where work.job_id = v_work.job_id;
    perform branespace_crm_private.advance_semantic_checkpoint(v_work.generation);
    return jsonb_build_object(
        'schema_version', 1,
        'accepted', true,
        'replayed', false,
        'state', 'completed'
    );
exception when no_data_found then
    raise exception using errcode = '55000', message = 'CRM semantic lease is unavailable';
end
$function$;

create or replace function branespace_crm_api.mark_semantic_effect_unresolved(
    p_request jsonb
) returns jsonb
language plpgsql
volatile
security definer
set search_path = pg_catalog
as $function$
declare
    v_job_id uuid;
    v_lease_token uuid;
    v_operation_id uuid;
    v_work branespace_crm_private.semantic_embedding_work%rowtype;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_crm_private.has_exact_keys(
           p_request,
           array['schema_version', 'job_id', 'lease_token', 'operation_id']
       ), false)
       or p_request -> 'schema_version' is distinct from '1'::jsonb
    then
        raise exception using errcode = '22023', message = 'CRM semantic unresolved effect is invalid';
    end if;
    begin
        v_job_id := (p_request ->> 'job_id')::uuid;
        v_lease_token := (p_request ->> 'lease_token')::uuid;
        v_operation_id := (p_request ->> 'operation_id')::uuid;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'CRM semantic unresolved effect is invalid';
    end;
    if v_job_id is null
       or v_lease_token is null
       or v_operation_id is null
       or v_job_id::text is distinct from p_request ->> 'job_id'
       or v_lease_token::text is distinct from p_request ->> 'lease_token'
       or v_operation_id::text is distinct from p_request ->> 'operation_id'
    then
        raise exception using errcode = '22023', message = 'CRM semantic unresolved effect is invalid';
    end if;

    select * into strict v_work
    from branespace_crm_private.semantic_embedding_work as work
    where work.job_id = v_job_id
    for update;

    if v_work.state not in ('effect_unresolved', 'completed')
       or v_work.lease_token is distinct from v_lease_token
       or v_work.operation_id is distinct from v_operation_id
    then
        raise exception using errcode = '55000', message = 'CRM semantic effect custody is unavailable';
    end if;

    if v_work.state = 'effect_unresolved' then
        update branespace_crm_private.semantic_embedding_work as work
        set last_failure_code = 'embedding_outcome_unknown'
        where work.job_id = v_work.job_id;
        perform branespace_crm_private.advance_semantic_checkpoint(v_work.generation);
    end if;
    return jsonb_build_object(
        'schema_version', 1,
        'accepted', true,
        'replayed', true,
        'state', v_work.state
    );
exception when no_data_found then
    raise exception using errcode = '55000', message = 'CRM semantic effect custody is unavailable';
end
$function$;

create or replace function branespace_crm_api.fail_semantic_work(
    p_request jsonb
) returns jsonb
language plpgsql
volatile
security definer
set search_path = pg_catalog
as $function$
declare
    v_job_id uuid;
    v_lease_token uuid;
    v_failure_code text;
    v_work branespace_crm_private.semantic_embedding_work%rowtype;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_crm_private.has_exact_keys(
           p_request,
           array['schema_version', 'job_id', 'lease_token', 'failure_code']
       ), false)
       or p_request -> 'schema_version' is distinct from '1'::jsonb
    then
        raise exception using errcode = '22023', message = 'CRM semantic failure is invalid';
    end if;
    begin
        v_job_id := (p_request ->> 'job_id')::uuid;
        v_lease_token := (p_request ->> 'lease_token')::uuid;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'CRM semantic failure is invalid';
    end;
    if v_job_id is null
       or v_lease_token is null
       or v_job_id::text is distinct from p_request ->> 'job_id'
       or v_lease_token::text is distinct from p_request ->> 'lease_token'
    then
        raise exception using errcode = '22023', message = 'CRM semantic failure is invalid';
    end if;
    v_failure_code := p_request ->> 'failure_code';
    if v_failure_code is null
       or v_failure_code not in ('pre_dispatch_failed', 'material_invalid', 'completion_failed')
    then
        raise exception using errcode = '22023', message = 'CRM semantic failure is invalid';
    end if;
    select * into strict v_work
    from branespace_crm_private.semantic_embedding_work as work
    where work.job_id = v_job_id
      and work.state = 'leased'
      and work.lease_token = v_lease_token
    for update;
    update branespace_crm_private.semantic_embedding_work as work
    set state = case when work.attempts >= 8 then 'failed' else 'pending' end,
        available_at = clock_timestamp()
            + make_interval(secs => least(300, (2 ^ greatest(0, work.attempts - 1))::integer)),
        lease_token = null,
        lease_expires_at = null,
        operation_id = null,
        effect_started_at = null,
        completion_receipt_digest = null,
        last_failure_code = v_failure_code
    where work.job_id = v_work.job_id;
    perform branespace_crm_private.advance_semantic_checkpoint(v_work.generation);
    return jsonb_build_object('schema_version', 1, 'accepted', true);
exception when no_data_found then
    raise exception using errcode = '55000', message = 'CRM semantic lease is unavailable';
end
$function$;

create or replace function branespace_crm_private.canonical_decimal(p_value double precision)
returns text
language sql
immutable
strict
security invoker
set search_path = pg_catalog
as $function$
    select case
        when abs(p_value) < 0.0000000000005 then '0'
        else trim(trailing '.' from trim(trailing '0' from to_char(
            round(p_value::numeric, 12),
            'FM999999999999990.000000000000'
        )))
    end
$function$;

create or replace function branespace_crm_private.canonical_json_string(
    p_value text,
    p_ascii_only boolean
) returns text
language plpgsql
immutable
strict
security invoker
set search_path = pg_catalog
as $function$
declare
    v_output text := '"';
    v_index integer;
    v_character text;
    v_code_point integer;
    v_adjusted integer;
begin
    for v_index in 1..char_length(p_value) loop
        v_character := substring(p_value from v_index for 1);
        v_code_point := ascii(v_character);
        if v_character = '"' then
            v_output := v_output || chr(92) || '"';
        elsif v_character = chr(92) then
            v_output := v_output || chr(92) || chr(92);
        elsif v_code_point <= 31 then
            if p_ascii_only and v_code_point in (8, 9, 10, 12, 13) then
                v_output := v_output || chr(92) || case v_code_point
                    when 8 then 'b'
                    when 9 then 't'
                    when 10 then 'n'
                    when 12 then 'f'
                    when 13 then 'r'
                end;
            else
                v_output := v_output
                    || chr(92) || 'u00' || lpad(to_hex(v_code_point), 2, '0');
            end if;
        elsif p_ascii_only and v_code_point >= 127 then
            if v_code_point <= 65535 then
                v_output := v_output || chr(92) || 'u' || lpad(to_hex(v_code_point), 4, '0');
            else
                v_adjusted := v_code_point - 65536;
                v_output := v_output
                    || chr(92) || 'u' || to_hex(55296 + (v_adjusted >> 10))
                    || chr(92) || 'u' || to_hex(56320 + (v_adjusted & 1023));
            end if;
        else
            v_output := v_output || v_character;
        end if;
    end loop;
    return v_output || '"';
end
$function$;

create or replace function branespace_crm_private.canonical_json(
    p_value jsonb,
    p_ascii_only boolean
) returns text
language plpgsql
immutable
strict
security invoker
set search_path = pg_catalog
as $function$
declare
    v_type text := jsonb_typeof(p_value);
    v_content text;
begin
    if v_type = 'null' then
        return 'null';
    elsif v_type = 'boolean' then
        return p_value::text;
    elsif v_type = 'number' then
        if (p_value::text collate "C") !~ '^-?(0|[1-9][0-9]*)$' then
            raise exception using errcode = '22023', message = 'CRM canonical JSON number is invalid';
        end if;
        return p_value::text;
    elsif v_type = 'string' then
        return branespace_crm_private.canonical_json_string(
            p_value #>> '{}',
            p_ascii_only
        );
    elsif v_type = 'array' then
        select coalesce(string_agg(
            branespace_crm_private.canonical_json(item.value, p_ascii_only),
            ',' order by item.ordinality
        ), '')
        into v_content
        from jsonb_array_elements(p_value) with ordinality as item(value, ordinality);
        return '[' || v_content || ']';
    elsif v_type = 'object' then
        select coalesce(string_agg(
            branespace_crm_private.canonical_json_string(entry.key, p_ascii_only)
            || ':'
            || branespace_crm_private.canonical_json(entry.value, p_ascii_only),
            ',' order by entry.key collate "C"
        ), '')
        into v_content
        from jsonb_each(p_value) as entry(key, value);
        return '{' || v_content || '}';
    end if;
    raise exception using errcode = '22023', message = 'CRM canonical JSON value is invalid';
end
$function$;

create or replace function branespace_crm_private.is_python_unpadded(p_value text)
returns boolean
language plpgsql
immutable
strict
security invoker
set search_path = pg_catalog
as $function$
declare
    v_first integer;
    v_last integer;
    v_python_whitespace integer[] := array[
        9, 10, 11, 12, 13, 28, 29, 30, 31, 32, 133, 160, 5760,
        8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202,
        8232, 8233, 8239, 8287, 12288
    ];
begin
    if p_value = '' then
        return false;
    end if;
    v_first := ascii(substring(p_value from 1 for 1));
    v_last := ascii(substring(p_value from char_length(p_value) for 1));
    return not (v_first = any(v_python_whitespace))
       and not (v_last = any(v_python_whitespace));
end
$function$;

create or replace function branespace_crm_api.semantic_relevance_readiness(
    p_request jsonb
) returns jsonb
language plpgsql
stable
security definer
set search_path = pg_catalog
as $function$
declare
    v_scope jsonb;
    v_authority jsonb;
    v_source jsonb;
    v_provider jsonb;
    v_generation branespace_crm_private.semantic_index_generations%rowtype;
    v_corpus_revision bigint;
    v_deadline_unix_ms bigint;
    v_scope_digest text;
    v_state text;
    v_coverage text;
    v_freshness text;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_crm_private.has_exact_keys(
           p_request,
           array[
               'schema_id', 'schema_version', 'operation_id', 'operation_nonce',
               'operation_route_digest', 'authority_scope', 'authority_scope_digest',
               'deadline_unix_ms'
           ]
       ), false)
       or p_request ->> 'schema_id'
           is distinct from 'relevance.query.authority_local.readiness.request.v1'
       or p_request -> 'schema_version' is distinct from '1'::jsonb
       or not coalesce(
           (p_request ->> 'operation_id') collate "C"
               ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
           false
       )
       or not coalesce(
           (p_request ->> 'operation_nonce') collate "C"
               ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
           false
       )
       or p_request ->> 'operation_nonce' = p_request ->> 'operation_id'
       or not coalesce(
           ((p_request ->> 'operation_route_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or not coalesce(
           ((p_request ->> 'authority_scope_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or not coalesce(
           ((p_request ->> 'deadline_unix_ms') collate "C") ~ '^[0-9]+$', false
       )
       or jsonb_typeof(p_request -> 'authority_scope') is distinct from 'object'
    then
        raise exception using errcode = '22023', message = 'CRM relevance readiness is invalid';
    end if;
    begin
        perform (p_request ->> 'operation_id')::uuid;
        perform (p_request ->> 'operation_nonce')::uuid;
        v_deadline_unix_ms := (p_request ->> 'deadline_unix_ms')::bigint;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using errcode = '22023', message = 'CRM relevance readiness is invalid';
    end;
    if v_deadline_unix_ms not between 1 and 9007199254740991
       or v_deadline_unix_ms <= floor(extract(epoch from clock_timestamp()) * 1000)::bigint
    then
        raise exception using errcode = '57014', message = 'CRM relevance readiness expired';
    end if;

    v_scope := p_request -> 'authority_scope';
    if not coalesce(branespace_crm_private.has_exact_keys(
        v_scope,
        array[
            'schema_version', 'caller', 'authority', 'source', 'settings', 'connection',
            'provider', 'contract', 'corpus_id', 'privacy_scope_digest',
            'tenant_scope_digest', 'route_kind', 'query_mode', 'disclosure', 'destination'
        ]
    ), false)
       or v_scope -> 'schema_version' is distinct from '1'::jsonb
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'caller', array['plugin_id', 'purpose_id']
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'authority', array['kind', 'mode_id', 'authority_id', 'binding_digest']
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'source', array['plugin_id', 'plugin_version', 'manifest_digest', 'runtime']
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'source' -> 'runtime', array['kind', 'artifact_digest']
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'settings', array['kind', 'revision']
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'connection', array['kind', 'binding_digest']
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'provider',
           array[
               'provider_id', 'plugin_id', 'provider_class', 'plugin_version',
               'manifest_digest', 'runtime_artifact_digest'
           ]
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'contract', array['contract_id', 'contract_digest']
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'disclosure', array['class', 'modality', 'material_class']
       ), false)
       or not coalesce(branespace_crm_private.has_exact_keys(
           v_scope -> 'destination', array['destination_id', 'egress_class']
       ), false)
       or nullif(v_scope -> 'caller' ->> 'plugin_id', '') is null
       or nullif(v_scope -> 'caller' ->> 'purpose_id', '') is null
    then
        raise exception using errcode = '22023', message = 'CRM relevance readiness scope is invalid';
    end if;
    v_authority := v_scope -> 'authority';
    v_source := v_scope -> 'source';
    v_provider := v_scope -> 'provider';
    if v_authority ->> 'kind' is distinct from 'external_provider'
       or v_authority ->> 'mode_id' is distinct from 'supabase'
       or v_authority ->> 'authority_id' is distinct from 'ai.branespace.crm.simple/supabase'
       or not coalesce(
           ((v_authority ->> 'binding_digest') collate "C") ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or v_source ->> 'plugin_id' is distinct from 'ai.branespace.crm.simple'
       or v_source ->> 'plugin_version' is distinct from '0.4.0'
       or not coalesce(
           ((v_source ->> 'manifest_digest') collate "C") ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or v_source -> 'runtime' ->> 'kind' is distinct from 'artifact'
       or not coalesce(
           ((v_source -> 'runtime' ->> 'artifact_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or v_scope -> 'settings' ->> 'kind' is distinct from 'revision'
       or nullif(v_scope -> 'settings' ->> 'revision', '') is null
       or v_scope -> 'connection' ->> 'kind' is distinct from 'bound'
       or not coalesce(
           ((v_scope -> 'connection' ->> 'binding_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or v_provider ->> 'provider_id'
           is distinct from 'ai.branespace.crm.simple.supabase_relevance'
       or v_provider ->> 'plugin_id' is distinct from 'ai.branespace.crm.simple'
       or v_provider ->> 'provider_class' is distinct from 'cloud_api'
       or v_provider ->> 'plugin_version' is distinct from '0.4.0'
       or (v_provider ->> 'manifest_digest')
           is distinct from (v_source ->> 'manifest_digest')
       or not coalesce(
           ((v_provider ->> 'runtime_artifact_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or v_scope -> 'contract' ->> 'contract_id' is distinct from 'relevance.query.v1'
       or v_scope -> 'contract' ->> 'contract_digest'
           is distinct from 'sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078'
       or v_scope ->> 'corpus_id' is distinct from 'crm.simple.supabase.records.v1'
       or not coalesce(
           ((v_scope ->> 'privacy_scope_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or not coalesce(
           ((v_scope ->> 'tenant_scope_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_scope ->> 'route_kind' is distinct from 'authority_local_provider'
       or v_scope ->> 'query_mode' is distinct from 'authority_query'
       or v_scope -> 'disclosure' is distinct from jsonb_build_object(
           'class', 'query_content',
           'modality', 'text',
           'material_class', 'conversation.completed_content'
       )
       or v_scope -> 'destination' is distinct from jsonb_build_object(
           'destination_id', 'ai.branespace.crm.simple.supabase_relevance',
           'egress_class', 'user_owned_remote'
       )
    then
        raise exception using errcode = '22023', message = 'CRM relevance readiness scope is invalid';
    end if;
    v_scope_digest := 'sha256:' || encode(extensions.digest(
        convert_to(
            branespace_crm_private.canonical_json(v_scope, true),
            'utf8'
        ),
        'sha256'
    ), 'hex');
    if p_request ->> 'authority_scope_digest' is distinct from v_scope_digest then
        raise exception using errcode = '22023', message = 'CRM relevance readiness scope digest is invalid';
    end if;

    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_crm_private.authority_metadata as metadata
    where metadata.singleton;
    select * into strict v_generation
    from branespace_crm_private.semantic_index_generations as generation
    where generation.generation = 1;
    if v_generation.worker_last_seen_at is null
       or v_generation.worker_last_seen_at < current_timestamp - interval '5 minutes'
    then
        v_state := 'unavailable';
        v_coverage := 'partial';
        v_freshness := 'indeterminate';
    elsif v_generation.state = 'unavailable' then
        v_state := 'unavailable';
        v_coverage := 'partial';
        v_freshness := 'indeterminate';
    elsif v_generation.state = 'ready'
          and v_generation.indexed_through_revision = v_corpus_revision
    then
        v_state := 'ready';
        v_coverage := 'complete';
        v_freshness := 'current';
    elsif v_generation.indexed_through_revision < v_corpus_revision then
        v_state := case
            when v_generation.state = 'indexing' then 'indexing'
            else 'degraded'
        end;
        v_coverage := 'lagging';
        v_freshness := 'stale';
    else
        v_state := 'degraded';
        v_coverage := 'partial';
        v_freshness := 'indeterminate';
    end if;
    return jsonb_build_object(
        'schema_id', 'relevance.query.authority_local.readiness.response.v1',
        'schema_version', 1,
        'operation_id', p_request ->> 'operation_id',
        'operation_route_digest', p_request ->> 'operation_route_digest',
        'authority_scope_digest', p_request ->> 'authority_scope_digest',
        'authority_id', 'ai.branespace.crm.simple/supabase',
        'corpus_id', v_generation.corpus_id,
        'provider_id', 'ai.branespace.crm.simple.supabase_relevance',
        'provider_runtime_artifact_digest', v_provider ->> 'runtime_artifact_digest',
        'state', v_state,
        'coverage', v_coverage,
        'freshness', v_freshness,
        'corpus_revision', v_corpus_revision,
        'indexed_through_revision', v_generation.indexed_through_revision,
        'generation_digest', v_generation.generation_digest,
        'ranking', jsonb_build_object(
            'algorithm_id', v_generation.algorithm_id,
            'algorithm_digest', v_generation.algorithm_digest,
            'index_generation', v_generation.generation,
            'ranking_space_id', v_generation.ranking_space_id,
            'ranking_space_digest', v_generation.ranking_space_digest,
            'rerank_rule_digest', v_generation.rerank_rule_digest
        )
    );
end
$function$;

create or replace function branespace_crm_private.semantic_query_preflight_receipt(
    p_request jsonb
) returns jsonb
language plpgsql
stable
security invoker
set search_path = pg_catalog
as $function$
declare
    v_caller jsonb;
    v_scope jsonb;
    v_focus jsonb;
    v_query jsonb;
    v_item jsonb;
    v_route jsonb;
    v_seal jsonb;
    v_expected_scope jsonb;
    v_readiness jsonb;
    v_deadline_unix_ms bigint;
    v_max_results integer;
    v_requested_revision bigint;
    v_query_item_count integer;
    v_distinct_query_item_count integer;
    v_query_material_bytes bigint := 0;
    v_target_count integer;
    v_distinct_target_count integer;
    v_request_digest text;
    v_route_digest text;
    v_scope_digest text;
    v_server_request_digest text;
    v_preflight_receipt_digest text;
    v_receipt jsonb;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_crm_private.has_exact_keys(
           p_request,
           array[
               'schema_id', 'schema_version', 'operation_id', 'operation_seal',
               'caller', 'authority_scope', 'focus', 'query', 'target_classes',
               'max_results', 'route', 'deadline_unix_ms'
           ]
       ), false)
       or p_request ->> 'schema_id' is distinct from 'relevance.query.request.v1'
       or jsonb_typeof(p_request -> 'schema_version') is distinct from 'number'
       or p_request ->> 'schema_version' is distinct from '1'
       or not coalesce(
           (p_request ->> 'operation_id') collate "C"
               ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
           false
       )
       or jsonb_typeof(p_request -> 'operation_seal') is distinct from 'object'
       or jsonb_typeof(p_request -> 'caller') is distinct from 'object'
       or jsonb_typeof(p_request -> 'authority_scope') is distinct from 'object'
       or jsonb_typeof(p_request -> 'focus') is distinct from 'object'
       or jsonb_typeof(p_request -> 'query') is distinct from 'object'
       or jsonb_typeof(p_request -> 'target_classes') is distinct from 'array'
       or jsonb_typeof(p_request -> 'max_results') is distinct from 'number'
       or jsonb_typeof(p_request -> 'route') is distinct from 'object'
       or jsonb_typeof(p_request -> 'deadline_unix_ms') is distinct from 'number'
       or not coalesce(
           ((p_request ->> 'max_results') collate "C") ~ '^[1-9][0-9]*$', false
       )
       or not coalesce(
           ((p_request ->> 'deadline_unix_ms') collate "C") ~ '^[1-9][0-9]*$', false
       )
    then
        raise exception using errcode = '22023', message = 'CRM semantic query preflight is invalid';
    end if;
    begin
        perform (p_request ->> 'operation_id')::uuid;
        v_max_results := (p_request ->> 'max_results')::integer;
        v_deadline_unix_ms := (p_request ->> 'deadline_unix_ms')::bigint;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using errcode = '22023', message = 'CRM semantic query preflight is invalid';
    end;
    if v_max_results not between 1 and 256
       or v_deadline_unix_ms not between 1 and 9007199254740991
       or v_deadline_unix_ms <= floor(extract(epoch from clock_timestamp()) * 1000)::bigint
    then
        raise exception using errcode = '57014', message = 'CRM semantic query preflight expired or invalid';
    end if;

    v_caller := p_request -> 'caller';
    if not coalesce(branespace_crm_private.has_exact_keys(
           v_caller, array['plugin_id', 'purpose_id']
       ), false)
       or jsonb_typeof(v_caller -> 'plugin_id') is distinct from 'string'
       or jsonb_typeof(v_caller -> 'purpose_id') is distinct from 'string'
       or not coalesce(
           (v_caller ->> 'plugin_id') collate "C"
               ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$', false
       )
       or not coalesce(
           (v_caller ->> 'purpose_id') collate "C"
               ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$', false
       )
       or octet_length(v_caller ->> 'plugin_id') > 255
       or octet_length(v_caller ->> 'purpose_id') > 255
    then
        raise exception using errcode = '22023', message = 'CRM semantic query caller is invalid';
    end if;

    v_focus := p_request -> 'focus';
    if not coalesce(branespace_crm_private.has_exact_keys(
           v_focus,
           array[
               'authority_id', 'conversation_brane_id', 'conversation_version_brane_id',
               'completed_content_revision', 'completed_content_digest'
           ]
       ), false)
       or jsonb_typeof(v_focus -> 'authority_id') is distinct from 'string'
       or not coalesce(
           (v_focus ->> 'authority_id') collate "C"
               ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*/[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$',
           false
       )
       or octet_length(split_part(v_focus ->> 'authority_id', '/', 1)) > 255
       or octet_length(split_part(v_focus ->> 'authority_id', '/', 2)) > 255
       or jsonb_typeof(v_focus -> 'conversation_brane_id') is distinct from 'string'
       or nullif(v_focus ->> 'conversation_brane_id', '') is null
       or octet_length(v_focus ->> 'conversation_brane_id') > 255
       or not branespace_crm_private.is_python_unpadded(
           v_focus ->> 'conversation_brane_id'
       )
       or jsonb_typeof(v_focus -> 'conversation_version_brane_id') is distinct from 'string'
       or nullif(v_focus ->> 'conversation_version_brane_id', '') is null
       or octet_length(v_focus ->> 'conversation_version_brane_id') > 255
       or not branespace_crm_private.is_python_unpadded(
           v_focus ->> 'conversation_version_brane_id'
       )
       or jsonb_typeof(v_focus -> 'completed_content_revision') is distinct from 'number'
       or not coalesce(
           ((v_focus ->> 'completed_content_revision') collate "C")
               ~ '^(0|[1-9][0-9]*)$', false
       )
       or (v_focus ->> 'completed_content_revision')::numeric > 9007199254740991
       or not coalesce(
           ((v_focus ->> 'completed_content_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
    then
        raise exception using errcode = '22023', message = 'CRM semantic query focus is invalid';
    end if;

    v_query := p_request -> 'query';
    if not coalesce(branespace_crm_private.has_exact_keys(
           v_query, array['mode', 'modality', 'material_class', 'items']
       ), false)
       or v_query ->> 'mode' is distinct from 'authority_query'
       or v_query ->> 'modality' is distinct from 'text'
       or v_query ->> 'material_class'
           is distinct from 'conversation.completed_content'
       or jsonb_typeof(v_query -> 'items') is distinct from 'array'
       or jsonb_array_length(v_query -> 'items') not between 1 and 16
    then
        raise exception using errcode = '22023', message = 'CRM semantic query material is invalid';
    end if;
    v_query_item_count := jsonb_array_length(v_query -> 'items');
    for v_item in select item.value from jsonb_array_elements(v_query -> 'items') as item(value)
    loop
        if jsonb_typeof(v_item) is distinct from 'object'
           or not coalesce(branespace_crm_private.has_exact_keys(
               v_item, array['content_brane_id', 'content_version_brane_id', 'text']
           ), false)
           or jsonb_typeof(v_item -> 'content_brane_id') is distinct from 'string'
           or nullif(v_item ->> 'content_brane_id', '') is null
           or octet_length(v_item ->> 'content_brane_id') > 255
           or not branespace_crm_private.is_python_unpadded(
               v_item ->> 'content_brane_id'
           )
           or jsonb_typeof(v_item -> 'content_version_brane_id') is distinct from 'string'
           or nullif(v_item ->> 'content_version_brane_id', '') is null
           or octet_length(v_item ->> 'content_version_brane_id') > 255
           or not branespace_crm_private.is_python_unpadded(
               v_item ->> 'content_version_brane_id'
           )
           or jsonb_typeof(v_item -> 'text') is distinct from 'string'
           or nullif(v_item ->> 'text', '') is null
           or char_length(v_item ->> 'text') > 32768
        then
            raise exception using errcode = '22023', message = 'CRM semantic query item is invalid';
        end if;
        v_query_material_bytes := v_query_material_bytes + octet_length(v_item ->> 'text');
    end loop;
    select count(distinct item.value ->> 'content_version_brane_id')
    into v_distinct_query_item_count
    from jsonb_array_elements(v_query -> 'items') as item(value);
    if v_distinct_query_item_count <> v_query_item_count or v_query_material_bytes > 65536 then
        raise exception using errcode = '22023', message = 'CRM semantic query items are invalid';
    end if;

    v_route := p_request -> 'route';
    if not coalesce(branespace_crm_private.has_exact_keys(
           v_route,
           array[
               'route_kind', 'source_plugin_id', 'source_plugin_version',
               'source_manifest_digest', 'source_runtime', 'authority_kind',
               'authority_mode_id', 'authority_id', 'authority_binding_digest',
               'settings', 'connection', 'query_mode', 'query_space', 'provider_id',
               'provider_plugin_id', 'provider_class', 'provider_plugin_version',
               'provider_manifest_digest', 'provider_runtime_artifact_digest',
               'contract_id', 'contract_digest', 'privacy_scope_digest',
               'tenant_scope_digest', 'authority_scope_schema_id',
               'authority_scope_digest', 'corpus_id', 'corpus_revision', 'destination',
               'ranking', 'route_digest'
           ]
       ), false)
       or v_route ->> 'route_kind' is distinct from 'authority_local_provider'
       or v_route ->> 'source_plugin_id' is distinct from 'ai.branespace.crm.simple'
       or v_route ->> 'source_plugin_version' is distinct from '0.4.0'
       or not coalesce(
           ((v_route ->> 'source_manifest_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_route -> 'source_runtime' is distinct from jsonb_build_object(
           'kind', 'artifact',
           'artifact_digest', v_route -> 'source_runtime' -> 'artifact_digest'
       )
       or not coalesce(
           ((v_route -> 'source_runtime' ->> 'artifact_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or v_route ->> 'authority_kind' is distinct from 'external_provider'
       or v_route ->> 'authority_mode_id' is distinct from 'supabase'
       or v_route ->> 'authority_id' is distinct from 'ai.branespace.crm.simple/supabase'
       or not coalesce(
           ((v_route ->> 'authority_binding_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_route -> 'settings' is distinct from jsonb_build_object(
           'kind', 'revision', 'revision', v_route -> 'settings' -> 'revision'
       )
       or jsonb_typeof(v_route -> 'settings' -> 'revision') is distinct from 'string'
       or nullif(v_route -> 'settings' ->> 'revision', '') is null
       or octet_length(v_route -> 'settings' ->> 'revision') > 255
       or not branespace_crm_private.is_python_unpadded(
           v_route -> 'settings' ->> 'revision'
       )
       or v_route -> 'connection' is distinct from jsonb_build_object(
           'kind', 'bound', 'binding_digest', v_route -> 'connection' -> 'binding_digest'
       )
       or not coalesce(
           ((v_route -> 'connection' ->> 'binding_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_route ->> 'query_mode' is distinct from 'authority_query'
       or v_route -> 'query_space' is distinct from jsonb_build_object(
           'kind', 'provider_private'
       )
       or v_route ->> 'provider_id'
           is distinct from 'ai.branespace.crm.simple.supabase_relevance'
       or v_route ->> 'provider_plugin_id' is distinct from 'ai.branespace.crm.simple'
       or v_route ->> 'provider_class' is distinct from 'cloud_api'
       or v_route ->> 'provider_plugin_version' is distinct from '0.4.0'
       or v_route ->> 'provider_manifest_digest'
           is distinct from v_route ->> 'source_manifest_digest'
       or not coalesce(
           ((v_route ->> 'provider_runtime_artifact_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or v_route ->> 'contract_id' is distinct from 'relevance.query.v1'
       or v_route ->> 'contract_digest'
           is distinct from 'sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078'
       or not coalesce(
           ((v_route ->> 'privacy_scope_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or not coalesce(
           ((v_route ->> 'tenant_scope_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_route ->> 'authority_scope_schema_id'
           is distinct from 'relevance.query.authority_scope.v1'
       or not coalesce(
           ((v_route ->> 'authority_scope_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_route ->> 'corpus_id' is distinct from 'crm.simple.supabase.records.v1'
       or jsonb_typeof(v_route -> 'corpus_revision') is distinct from 'number'
       or not coalesce(
           ((v_route ->> 'corpus_revision') collate "C") ~ '^[1-9][0-9]*$', false
       )
       or v_route -> 'destination' is distinct from jsonb_build_object(
           'destination_id', 'ai.branespace.crm.simple.supabase_relevance',
           'egress_class', 'user_owned_remote'
       )
       or v_route -> 'ranking' is distinct from jsonb_build_object(
           'algorithm_id', 'crm.semantic.pgvector_hnsw_cosine.v1',
           'algorithm_digest', 'sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665',
           'index_generation', 1,
           'ranking_space_id', 'crm.semantic.gte_small_cosine.v1',
           'ranking_space_digest', 'sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5',
           'rerank_rule_digest', 'sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd'
       )
       or not coalesce(
           ((v_route ->> 'route_digest') collate "C") ~ '^sha256:[0-9a-f]{64}$',
           false
       )
    then
        raise exception using errcode = '22023', message = 'CRM semantic query route is invalid';
    end if;
    begin
        v_requested_revision := (v_route ->> 'corpus_revision')::bigint;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using errcode = '22023', message = 'CRM semantic query route is invalid';
    end;
    if v_requested_revision not between 1 and 9007199254740991 then
        raise exception using errcode = '22023', message = 'CRM semantic query route is invalid';
    end if;

    v_scope := p_request -> 'authority_scope';
    v_expected_scope := jsonb_build_object(
        'schema_version', 1,
        'caller', v_caller,
        'authority', jsonb_build_object(
            'kind', v_route -> 'authority_kind',
            'mode_id', v_route -> 'authority_mode_id',
            'authority_id', v_route -> 'authority_id',
            'binding_digest', v_route -> 'authority_binding_digest'
        ),
        'source', jsonb_build_object(
            'plugin_id', v_route -> 'source_plugin_id',
            'plugin_version', v_route -> 'source_plugin_version',
            'manifest_digest', v_route -> 'source_manifest_digest',
            'runtime', v_route -> 'source_runtime'
        ),
        'settings', v_route -> 'settings',
        'connection', v_route -> 'connection',
        'provider', jsonb_build_object(
            'provider_id', v_route -> 'provider_id',
            'plugin_id', v_route -> 'provider_plugin_id',
            'provider_class', v_route -> 'provider_class',
            'plugin_version', v_route -> 'provider_plugin_version',
            'manifest_digest', v_route -> 'provider_manifest_digest',
            'runtime_artifact_digest', v_route -> 'provider_runtime_artifact_digest'
        ),
        'contract', jsonb_build_object(
            'contract_id', v_route -> 'contract_id',
            'contract_digest', v_route -> 'contract_digest'
        ),
        'corpus_id', v_route -> 'corpus_id',
        'privacy_scope_digest', v_route -> 'privacy_scope_digest',
        'tenant_scope_digest', v_route -> 'tenant_scope_digest',
        'route_kind', v_route -> 'route_kind',
        'query_mode', v_route -> 'query_mode',
        'disclosure', jsonb_build_object(
            'class', 'query_content',
            'modality', v_query -> 'modality',
            'material_class', v_query -> 'material_class'
        ),
        'destination', v_route -> 'destination'
    );
    if v_scope is distinct from v_expected_scope then
        raise exception using errcode = '22023', message = 'CRM semantic query scope is invalid';
    end if;
    v_scope_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_crm_private.canonical_json(v_scope, true), 'utf8'),
        'sha256'
    ), 'hex');
    if v_route ->> 'authority_scope_digest' is distinct from v_scope_digest then
        raise exception using errcode = '22023', message = 'CRM semantic query scope digest is invalid';
    end if;

    v_route_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.route_digest.v1',
            'route', v_route - 'route_digest'
        ), false), 'utf8'),
        'sha256'
    ), 'hex');
    if v_route ->> 'route_digest' is distinct from v_route_digest then
        raise exception using errcode = '22023', message = 'CRM semantic query route digest is invalid';
    end if;

    v_seal := p_request -> 'operation_seal';
    v_request_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', p_request - 'operation_seal'
        ), false), 'utf8'),
        'sha256'
    ), 'hex');
    if not coalesce(branespace_crm_private.has_exact_keys(
           v_seal,
           array[
               'schema_version', 'operation_nonce', 'operation_id', 'caller_plugin_id',
               'capability_name', 'risk_class', 'deadline_unix_ms', 'request_digest',
               'authority_scope_schema_id', 'authority_scope_digest', 'route_digest'
           ]
       ), false)
       or jsonb_typeof(v_seal -> 'schema_version') is distinct from 'number'
       or v_seal ->> 'schema_version' is distinct from '1'
       or not coalesce(
           (v_seal ->> 'operation_nonce') collate "C"
               ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
           false
       )
       or v_seal ->> 'operation_nonce' = p_request ->> 'operation_id'
       or v_seal ->> 'operation_id' is distinct from p_request ->> 'operation_id'
       or v_seal ->> 'caller_plugin_id' is distinct from v_caller ->> 'plugin_id'
       or v_seal ->> 'capability_name' is distinct from 'relevance.query'
       or v_seal ->> 'risk_class' is distinct from 'high'
       or jsonb_typeof(v_seal -> 'deadline_unix_ms') is distinct from 'number'
       or v_seal ->> 'deadline_unix_ms' is distinct from v_deadline_unix_ms::text
       or v_seal ->> 'request_digest' is distinct from v_request_digest
       or v_seal ->> 'authority_scope_schema_id'
           is distinct from 'relevance.query.authority_scope.v1'
       or v_seal ->> 'authority_scope_digest' is distinct from v_scope_digest
       or v_seal ->> 'route_digest' is distinct from v_route_digest
    then
        raise exception using errcode = '22023', message = 'CRM semantic query seal is invalid';
    end if;

    select count(*), count(distinct item.value ->> 'facet_id')
    into v_target_count, v_distinct_target_count
    from jsonb_array_elements(p_request -> 'target_classes') as item(value)
    join branespace_crm_private.semantic_facet_declarations as facet
      on jsonb_typeof(item.value) = 'object'
     and coalesce(branespace_crm_private.has_exact_keys(
         item.value,
         array[
             'source_plugin_id', 'brane_type_id', 'version_brane_type_id',
             'facet_id', 'facet_declaration_digest'
         ]
     ), false)
     and item.value ->> 'source_plugin_id' = 'ai.branespace.crm.simple'
     and facet.facet_id = item.value ->> 'facet_id'
     and facet.facet_declaration_digest = item.value ->> 'facet_declaration_digest'
     and facet.stable_brane_type = item.value ->> 'brane_type_id'
     and facet.version_brane_type = item.value ->> 'version_brane_type_id'
     and facet.active;
    if jsonb_array_length(p_request -> 'target_classes') not between 1 and 64
       or v_target_count <> jsonb_array_length(p_request -> 'target_classes')
       or v_distinct_target_count <> v_target_count
    then
        raise exception using errcode = '22023', message = 'CRM semantic query targets are invalid';
    end if;

    v_readiness := branespace_crm_api.semantic_relevance_readiness(jsonb_build_object(
        'schema_id', 'relevance.query.authority_local.readiness.request.v1',
        'schema_version', 1,
        'operation_id', p_request -> 'operation_id',
        'operation_nonce', v_seal -> 'operation_nonce',
        'operation_route_digest', v_route -> 'route_digest',
        'authority_scope', v_scope,
        'authority_scope_digest', v_scope_digest,
        'deadline_unix_ms', v_deadline_unix_ms
    ));
    if (v_readiness ->> 'corpus_revision')::bigint <> v_requested_revision then
        raise exception using errcode = '55000', message = 'CRM semantic query corpus changed';
    end if;
    if v_readiness ->> 'state' = 'unavailable' then
        raise exception using errcode = '55000', message = 'CRM semantic query authority is unavailable';
    end if;

    v_server_request_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'semantic.query.preflight.server_request_digest.v1',
            'request', p_request
        ), false), 'utf8'),
        'sha256'
    ), 'hex');
    if octet_length(branespace_crm_private.canonical_json(p_request, false)) > 1048576 then
        raise exception using errcode = '22023', message = 'CRM semantic query request is too large';
    end if;
    v_receipt := jsonb_build_object(
        'schema_id', 'crm.semantic.query.preflight.receipt.v1',
        'schema_version', 1,
        'accepted', true,
        'operation_id', p_request ->> 'operation_id',
        'request_digest', v_request_digest,
        'operation_route_digest', v_route_digest,
        'authority_scope_digest', v_scope_digest,
        'deadline_unix_ms', v_deadline_unix_ms,
        'corpus_revision', v_requested_revision,
        'server_request_digest', v_server_request_digest
    );
    v_preflight_receipt_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_crm_private.canonical_json(jsonb_build_object(
            'digest_protocol', 'semantic.query.preflight.receipt_digest.v1',
            'receipt', v_receipt
        ), false), 'utf8'),
        'sha256'
    ), 'hex');
    if v_deadline_unix_ms <= floor(extract(epoch from clock_timestamp()) * 1000)::bigint then
        raise exception using errcode = '57014', message = 'CRM semantic query preflight expired';
    end if;
    return v_receipt || jsonb_build_object(
        'preflight_receipt_digest', v_preflight_receipt_digest
    );
end
$function$;

create or replace function branespace_crm_api.preflight_semantic_relevance(
    p_request jsonb
) returns jsonb
language plpgsql
stable
security definer
set search_path = pg_catalog
as $function$
begin
    return branespace_crm_private.semantic_query_preflight_receipt(p_request);
end
$function$;

drop function if exists branespace_crm_api.query_semantic_relevance(jsonb, jsonb);

create or replace function branespace_crm_api.query_semantic_relevance(
    p_request jsonb,
    p_preflight jsonb,
    p_query_embedding jsonb
) returns jsonb
language plpgsql
stable
security definer
set search_path = pg_catalog
set hnsw.ef_search = 100
as $function$
declare
    v_route jsonb;
    v_generation branespace_crm_private.semantic_index_generations%rowtype;
    v_corpus_revision bigint;
    v_requested_revision bigint;
    v_max_results integer;
    v_query extensions.vector(384);
    v_claims jsonb := '[]'::jsonb;
    v_state text;
    v_coverage text;
    v_freshness text;
    v_target_count integer;
    v_expected_preflight jsonb;
begin
    v_expected_preflight := branespace_crm_private.semantic_query_preflight_receipt(p_request);
    if p_preflight is null
       or jsonb_typeof(p_preflight) is distinct from 'object'
       or p_preflight is distinct from v_expected_preflight
    then
        raise exception using errcode = '22023', message = 'CRM semantic query preflight receipt is invalid';
    end if;
    if p_request is null
       or p_query_embedding is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or p_request ->> 'schema_id' is distinct from 'relevance.query.request.v1'
       or p_request -> 'schema_version' is distinct from '1'::jsonb
       or jsonb_typeof(p_request -> 'route') is distinct from 'object'
       or jsonb_typeof(p_request -> 'target_classes') is distinct from 'array'
       or jsonb_typeof(p_request -> 'max_results') is distinct from 'number'
       or jsonb_typeof(p_query_embedding) is distinct from 'array'
    then
        raise exception using errcode = '22023', message = 'CRM relevance query is invalid';
    end if;
    if jsonb_array_length(p_request -> 'target_classes') not between 1 and 64
       or jsonb_array_length(p_query_embedding) <> 384
    then
        raise exception using errcode = '22023', message = 'CRM relevance query is invalid';
    end if;
    begin
        v_max_results := (p_request ->> 'max_results')::integer;
        v_query := p_query_embedding::text::extensions.vector(384);
    exception when invalid_text_representation or numeric_value_out_of_range or data_exception then
        raise exception using errcode = '22023', message = 'CRM relevance query is invalid';
    end;
    if v_max_results is null or v_max_results not between 1 and 256 then
        raise exception using errcode = '22023', message = 'CRM relevance query is invalid';
    end if;
    v_route := p_request -> 'route';
    begin
        v_requested_revision := (v_route ->> 'corpus_revision')::bigint;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using errcode = '22023', message = 'CRM relevance route is invalid';
    end;
    if v_requested_revision is null
       or v_requested_revision not between 1 and 9007199254740991
       or v_route ->> 'route_kind' is distinct from 'authority_local_provider'
       or v_route ->> 'source_plugin_id' is distinct from 'ai.branespace.crm.simple'
       or v_route ->> 'authority_kind' is distinct from 'external_provider'
       or v_route ->> 'authority_mode_id' is distinct from 'supabase'
       or v_route ->> 'authority_id' is distinct from 'ai.branespace.crm.simple/supabase'
       or v_route ->> 'query_mode' is distinct from 'authority_query'
       or v_route ->> 'provider_id'
           is distinct from 'ai.branespace.crm.simple.supabase_relevance'
       or v_route ->> 'provider_plugin_id' is distinct from 'ai.branespace.crm.simple'
       or v_route ->> 'provider_class' is distinct from 'cloud_api'
       or v_route ->> 'contract_id' is distinct from 'relevance.query.v1'
       or v_route ->> 'contract_digest'
           is distinct from 'sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078'
       or v_route ->> 'corpus_id' is distinct from 'crm.simple.supabase.records.v1'
       or v_route -> 'ranking' is distinct from jsonb_build_object(
           'algorithm_id', 'crm.semantic.pgvector_hnsw_cosine.v1',
           'algorithm_digest', 'sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665',
           'index_generation', 1,
           'ranking_space_id', 'crm.semantic.gte_small_cosine.v1',
           'ranking_space_digest', 'sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5',
           'rerank_rule_digest', 'sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd'
       )
    then
        raise exception using errcode = '22023', message = 'CRM relevance route is invalid';
    end if;
    select count(*) into v_target_count
    from jsonb_array_elements(p_request -> 'target_classes') as item
    join branespace_crm_private.semantic_facet_declarations as facet
      on facet.facet_id = item ->> 'facet_id'
     and facet.facet_declaration_digest = item ->> 'facet_declaration_digest'
     and facet.stable_brane_type = item ->> 'brane_type_id'
     and facet.version_brane_type = item ->> 'version_brane_type_id'
     and facet.active
    where item ->> 'source_plugin_id' = 'ai.branespace.crm.simple';
    if v_target_count <> jsonb_array_length(p_request -> 'target_classes') then
        raise exception using errcode = '22023', message = 'CRM relevance targets are invalid';
    end if;
    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_crm_private.authority_metadata as metadata
    where metadata.singleton;
    if v_requested_revision <> v_corpus_revision then
        raise exception using errcode = '55000', message = 'CRM relevance corpus changed';
    end if;
    select * into strict v_generation
    from branespace_crm_private.semantic_index_generations as generation
    where generation.generation = 1;
    if v_generation.worker_last_seen_at is null
       or v_generation.worker_last_seen_at < current_timestamp - interval '5 minutes'
    then
        v_state := 'unavailable';
        v_coverage := 'partial';
        v_freshness := 'indeterminate';
    elsif v_generation.state = 'unavailable' then
        v_state := 'unavailable';
        v_coverage := 'partial';
        v_freshness := 'indeterminate';
    elsif v_generation.indexed_through_revision = v_corpus_revision
          and v_generation.state = 'ready'
    then
        v_state := 'ready';
        v_coverage := 'complete';
        v_freshness := 'current';
    elsif v_generation.indexed_through_revision < v_corpus_revision then
        v_state := 'degraded';
        v_coverage := 'lagging';
        v_freshness := 'stale';
    else
        v_state := 'degraded';
        v_coverage := 'partial';
        v_freshness := 'indeterminate';
    end if;
    if v_state <> 'unavailable' then
        with requested_facets as (
            select
                item ->> 'brane_type_id' as brane_type_id,
                item ->> 'version_brane_type_id' as version_brane_type_id,
                item ->> 'facet_id' as facet_id,
                item ->> 'facet_declaration_digest' as facet_declaration_digest
            from jsonb_array_elements(p_request -> 'target_classes') as item
            where item ->> 'source_plugin_id' = 'ai.branespace.crm.simple'
        ), ann_candidates as materialized (
            select
                embedding.*,
                embedding.embedding operator(extensions.<=>) v_query as distance
            from branespace_crm_private.semantic_embeddings as embedding
            join requested_facets as requested on requested.facet_id = embedding.facet_id
            join branespace_crm_private.semantic_facet_declarations as facet
              on facet.facet_id = embedding.facet_id
             and facet.facet_declaration_digest = requested.facet_declaration_digest
             and facet.stable_brane_type = requested.brane_type_id
             and facet.version_brane_type = requested.version_brane_type_id
             and facet.active
            where embedding.generation = 1
            order by embedding.embedding operator(extensions.<=>) v_query,
                     embedding.facet_id collate "C",
                     embedding.record_id,
                     embedding.version_brane_id
            limit least(2048, v_max_results * 8)
        ), current_candidates as (
            select
                candidate.*,
                facet.stable_brane_type,
                facet.version_brane_type,
                facet.has_version_relation_type,
                facet.facet_declaration_digest,
                row_number() over (
                    order by candidate.distance,
                             candidate.facet_id collate "C",
                             candidate.record_id,
                             candidate.version_brane_id
                ) as rank
            from ann_candidates as candidate
            join branespace_crm_private.domain_record_current as current_record
              on current_record.record_id = candidate.record_id
             and current_record.record_type_id = candidate.record_type_id
             and current_record.declaration_digest = candidate.record_declaration_digest
             and current_record.current_version_brane_id = candidate.version_brane_id
             and current_record.lifecycle_state = 'active'
            join branespace_crm_private.semantic_facet_declarations as facet
              on facet.facet_id = candidate.facet_id
            order by candidate.distance,
                     candidate.facet_id collate "C",
                     candidate.record_id,
                     candidate.version_brane_id
            limit v_max_results
        ), claims as (
            select
                jsonb_build_object(
                    'authority_id', 'ai.branespace.crm.simple/supabase',
                    'brane_type_id', candidate.stable_brane_type,
                    'brane_id', candidate.record_id::text,
                    'version_brane_type_id', candidate.version_brane_type,
                    'version_brane_id', candidate.version_brane_id::text
                ) as brane_ref,
                candidate.*
            from current_candidates as candidate
        )
        select coalesce(
            jsonb_agg(
                jsonb_build_object(
                    'rank', claim.rank,
                    'target', claim.brane_ref,
                    'facet', jsonb_build_object(
                        'source_plugin_id', 'ai.branespace.crm.simple',
                        'facet_id', claim.facet_id,
                        'facet_declaration_digest', claim.facet_declaration_digest
                    ),
                    'presentable_parent', claim.brane_ref,
                    'source_lineage', jsonb_build_array(jsonb_build_object(
                        'relation_type_id', claim.has_version_relation_type,
                        'source', claim.brane_ref
                    )),
                    'evidence', jsonb_build_object(
                        'evidence_type_id', 'crm.semantic.pgvector_hnsw.evidence.v1',
                        'evidence_digest', 'sha256:' || encode(extensions.digest(
                            convert_to(
                                'crm.semantic.evidence.v1|' || claim.generation::text || '|'
                                || claim.record_id::text || '|' || claim.version_brane_id::text
                                || '|' || claim.facet_id || '|' || claim.material_digest,
                                'utf8'
                            ),
                            'sha256'
                        ), 'hex')
                    ),
                    'basis', jsonb_build_object(
                        'provider_id', 'ai.branespace.crm.simple.supabase_relevance',
                        'algorithm_digest', v_generation.algorithm_digest,
                        'corpus_id', v_generation.corpus_id,
                        'index_generation', v_generation.generation,
                        'ranking_space_digest', v_generation.ranking_space_digest,
                        'corpus_revision', v_corpus_revision,
                        'indexed_through_revision', v_generation.indexed_through_revision,
                        'coverage', v_coverage,
                        'freshness', v_freshness
                    ),
                    'score', jsonb_build_object(
                        'value', branespace_crm_private.canonical_decimal(1.0 - claim.distance),
                        'ranking_space_id', v_generation.ranking_space_id,
                        'ranking_space_digest', v_generation.ranking_space_digest,
                        'score_semantics_id', v_generation.score_semantics_id,
                        'score_semantics_digest', v_generation.score_semantics_digest
                    )
                ) order by claim.rank
            ),
            '[]'::jsonb
        ) into v_claims
        from claims as claim;
    end if;
    return jsonb_build_object(
        'schema_id', 'relevance.query.response.v1',
        'schema_version', 1,
        'operation_id', p_request ->> 'operation_id',
        'route_digest', v_route ->> 'route_digest',
        'state', v_state,
        'coverage', v_coverage,
        'freshness', v_freshness,
        'corpus_revision', v_corpus_revision,
        'indexed_through_revision', v_generation.indexed_through_revision,
        'provider_trace', jsonb_build_object(
            'authority_id', 'ai.branespace.crm.simple/supabase',
            'provider_id', 'ai.branespace.crm.simple.supabase_relevance',
            'provider_plugin_id', 'ai.branespace.crm.simple',
            'provider_class', 'cloud_api',
            'provider_runtime_artifact_digest', v_route ->> 'provider_runtime_artifact_digest',
            'contract_id', 'relevance.query.v1',
            'contract_digest', 'sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078',
            'algorithm_id', v_generation.algorithm_id,
            'algorithm_digest', v_generation.algorithm_digest,
            'corpus_id', v_generation.corpus_id,
            'index_generation', v_generation.generation,
            'ranking_space_id', v_generation.ranking_space_id,
            'ranking_space_digest', v_generation.ranking_space_digest,
            'rerank_rule_digest', v_generation.rerank_rule_digest
        ),
        'claims', v_claims
    );
end
$function$;

alter table branespace_crm_private.semantic_facet_declarations enable row level security;
alter table branespace_crm_private.semantic_facet_declarations force row level security;
alter table branespace_crm_private.semantic_index_generations enable row level security;
alter table branespace_crm_private.semantic_index_generations force row level security;
alter table branespace_crm_private.semantic_embedding_work enable row level security;
alter table branespace_crm_private.semantic_embedding_work force row level security;
alter table branespace_crm_private.semantic_embeddings enable row level security;
alter table branespace_crm_private.semantic_embeddings force row level security;

revoke all on all tables in schema branespace_crm_private from public, anon, authenticated;
revoke all on all functions in schema branespace_crm_private from public, anon, authenticated;
revoke all on all functions in schema branespace_crm_api from public, anon, authenticated;
revoke all on branespace_crm_private.semantic_facet_declarations from service_role;
revoke all on branespace_crm_private.semantic_index_generations from service_role;
revoke all on branespace_crm_private.semantic_embedding_work from service_role;
revoke all on branespace_crm_private.semantic_embeddings from service_role;
revoke all on function branespace_crm_private.enqueue_semantic_record() from service_role;
revoke all on function branespace_crm_private.advance_semantic_checkpoint(integer)
    from service_role;
revoke all on function branespace_crm_private.canonical_decimal(double precision)
    from service_role;
revoke all on function branespace_crm_private.canonical_json_string(text, boolean)
    from service_role;
revoke all on function branespace_crm_private.canonical_json(jsonb, boolean)
    from service_role;
revoke all on function branespace_crm_private.is_python_unpadded(text)
    from service_role;
revoke all on function branespace_crm_private.semantic_query_preflight_receipt(jsonb)
    from service_role;
revoke all on function branespace_crm_api.claim_semantic_work(uuid, integer)
    from service_role;
revoke all on function branespace_crm_api.begin_semantic_effect(jsonb) from service_role;
revoke all on function branespace_crm_api.complete_semantic_work(jsonb) from service_role;
revoke all on function branespace_crm_api.mark_semantic_effect_unresolved(jsonb)
    from service_role;
revoke all on function branespace_crm_api.fail_semantic_work(jsonb) from service_role;
revoke all on function branespace_crm_api.semantic_relevance_readiness(jsonb)
    from service_role;
revoke all on function branespace_crm_api.preflight_semantic_relevance(jsonb)
    from service_role;
revoke all on function branespace_crm_api.query_semantic_relevance(jsonb, jsonb, jsonb)
    from service_role;

alter function branespace_crm_private.enqueue_semantic_record() owner to postgres;
alter function branespace_crm_api.claim_semantic_work(uuid, integer) owner to postgres;
alter function branespace_crm_api.begin_semantic_effect(jsonb) owner to postgres;
alter function branespace_crm_api.complete_semantic_work(jsonb) owner to postgres;
alter function branespace_crm_api.mark_semantic_effect_unresolved(jsonb) owner to postgres;
alter function branespace_crm_api.fail_semantic_work(jsonb) owner to postgres;
alter function branespace_crm_api.semantic_relevance_readiness(jsonb) owner to postgres;
alter function branespace_crm_private.canonical_json_string(text, boolean) owner to postgres;
alter function branespace_crm_private.canonical_json(jsonb, boolean) owner to postgres;
alter function branespace_crm_private.is_python_unpadded(text) owner to postgres;
alter function branespace_crm_private.semantic_query_preflight_receipt(jsonb) owner to postgres;
alter function branespace_crm_api.preflight_semantic_relevance(jsonb) owner to postgres;
alter function branespace_crm_api.query_semantic_relevance(jsonb, jsonb, jsonb) owner to postgres;

grant execute on function branespace_crm_api.claim_semantic_work(uuid, integer)
    to service_role;
grant execute on function branespace_crm_api.begin_semantic_effect(jsonb)
    to service_role;
grant execute on function branespace_crm_api.complete_semantic_work(jsonb)
    to service_role;
grant execute on function branespace_crm_api.mark_semantic_effect_unresolved(jsonb)
    to service_role;
grant execute on function branespace_crm_api.fail_semantic_work(jsonb)
    to service_role;
grant execute on function branespace_crm_api.semantic_relevance_readiness(jsonb)
    to service_role;
grant execute on function branespace_crm_api.preflight_semantic_relevance(jsonb)
    to service_role;
grant execute on function branespace_crm_api.query_semantic_relevance(jsonb, jsonb, jsonb)
    to service_role;

notify pgrst, 'reload schema';

commit;
