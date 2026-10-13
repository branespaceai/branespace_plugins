-- Authority-local semantic relevance for the Simple ERP Supabase mode.
--
-- Canonical ERP writes remain owned by the baseline authority migration. This
-- additive migration creates only rebuildable projection state: exact facet
-- declarations, an identity-only durable work queue, immutable generation
-- coordinates, gte-small vectors, and bounded worker/query RPCs. Edge Functions
-- are deployed and scheduled separately; configuring or activating the plugin
-- never provisions or calls this schema.

begin;

create extension if not exists vector with schema extensions;

do $baseline_fence$
declare
    v_metadata branespace_erp_private.authority_metadata%rowtype;
begin
    select * into strict v_metadata
    from branespace_erp_private.authority_metadata
    where singleton;
    if v_metadata.schema_version <> 1
       or v_metadata.contract_id <> 'domain.records.external_authority.v1'
       or v_metadata.contract_digest <> 'sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8'
       or v_metadata.plugin_id <> 'ai.branespace.erp.simple'
       or v_metadata.plugin_version <> '0.1.0'
       or v_metadata.authority_declaration_digest <> 'sha256:ab2c7a40021b5291f1f6579a19eeebe12db3f3115e1988d524ba9f642e0fb7ca'
       or v_metadata.record_declaration_set_digest <> 'sha256:38dba4d1ccf347d6bddd21dd0924af7dd969ebb5d06fd1bbac54a640794d3979'
    then
        raise exception using
            errcode = '55000',
            message = 'ERP semantic relevance baseline is incompatible';
    end if;
end
$baseline_fence$;

create table if not exists branespace_erp_private.semantic_facet_declarations (
    facet_id text primary key,
    facet_declaration_digest text not null unique
        check ((facet_declaration_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    record_type_id text not null,
    record_declaration_digest text not null,
    stable_brane_type text not null,
    version_brane_type text not null,
    has_version_relation_type text not null,
    material_selector text not null
        check ((material_selector collate "C") ~ '^/[a-z_]+$'),
    representation_recipe_id text not null,
    presentable_source_relation_type text not null,
    active boolean not null default true,
    foreign key (record_type_id, record_declaration_digest)
        references branespace_erp_private.domain_record_declarations
            (record_type_id, declaration_digest)
);

create table if not exists branespace_erp_private.semantic_index_generations (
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
    algorithm_digest text not null
        check ((algorithm_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    ranking_space_id text not null,
    ranking_space_digest text not null
        check ((ranking_space_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
    rerank_rule_digest text not null
        check ((rerank_rule_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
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

create table if not exists branespace_erp_private.semantic_embedding_work (
    job_id uuid primary key,
    generation integer not null
        references branespace_erp_private.semantic_index_generations (generation),
    record_id uuid not null,
    record_type_id text not null,
    record_declaration_digest text not null,
    record_revision bigint not null check (record_revision between 1 and 9007199254740991),
    version_brane_id uuid not null,
    facet_id text not null
        references branespace_erp_private.semantic_facet_declarations (facet_id),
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
    ) references branespace_erp_private.domain_record_versions (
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
            and completed_at is null
        )
        or
        (
            state = 'leased'
            and lease_token is not null
            and lease_expires_at is not null
            and operation_id is null
            and effect_started_at is null
            and completion_receipt_digest is null
            and completed_at is null
        )
        or
        (
            state = 'effect_unresolved'
            and lease_token is not null
            and lease_expires_at is null
            and operation_id is not null
            and effect_started_at is not null
            and completion_receipt_digest is null
            and completed_at is null
        )
        or
        (
            state = 'completed'
            and lease_token is not null
            and lease_expires_at is null
            and (operation_id is null) = (effect_started_at is null)
            and completion_receipt_digest is not null
            and completed_at is not null
        )
    )
);

create index if not exists semantic_embedding_work_claim_order
    on branespace_erp_private.semantic_embedding_work
        (state, available_at, source_corpus_revision, job_id);

create table if not exists branespace_erp_private.semantic_embeddings (
    generation integer not null
        references branespace_erp_private.semantic_index_generations (generation),
    record_id uuid not null,
    record_type_id text not null,
    record_declaration_digest text not null,
    record_revision bigint not null check (record_revision between 1 and 9007199254740991),
    version_brane_id uuid not null,
    facet_id text not null
        references branespace_erp_private.semantic_facet_declarations (facet_id),
    material_digest text not null
        check ((material_digest collate "C") ~ '^sha256:[0-9a-f]{64}$'),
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
    ) references branespace_erp_private.domain_record_versions (
        version_brane_id,
        record_id,
        record_type_id,
        declaration_digest,
        revision
    )
);

create index if not exists semantic_embeddings_hnsw_cosine_v1
    on branespace_erp_private.semantic_embeddings
    using hnsw (embedding extensions.vector_cosine_ops)
    with (m = 16, ef_construction = 64);

insert into branespace_erp_private.semantic_facet_declarations (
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
    ('erp.business_partner.name.text.v1', 'sha256:600c560f997858252f93df72461b5bf59b2ec68055fbc6bef9d5b5ff5ee7e187', 'erp.business_partner.v1', 'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f', 'erp.business_partner', 'erp.business_partner.version', 'erp.business_partner.has_version', '/name', 'semantic.text.field_utf8_nfkc.v1', 'erp.business_partner.has_version', true),
    ('erp.business_partner.partner_code.text.v1', 'sha256:54eafa7c0a5eeb9d92bf3cb3ba38fea4e5ad5d90f43c50becafbeedc3cc4accb', 'erp.business_partner.v1', 'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f', 'erp.business_partner', 'erp.business_partner.version', 'erp.business_partner.has_version', '/partner_code', 'semantic.text.field_utf8_nfkc.v1', 'erp.business_partner.has_version', true),
    ('erp.business_partner.role.text.v1', 'sha256:c52d11a87664360e2c007cb003007f0f2ef767e9b8bc80fc0668640d007358f5', 'erp.business_partner.v1', 'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f', 'erp.business_partner', 'erp.business_partner.version', 'erp.business_partner.has_version', '/role', 'semantic.text.field_utf8_nfkc.v1', 'erp.business_partner.has_version', true),
    ('erp.business_partner.status.text.v1', 'sha256:46d911a33b33a2e8a968891520a913bd711513b262606ae81885da8da1e64434', 'erp.business_partner.v1', 'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f', 'erp.business_partner', 'erp.business_partner.version', 'erp.business_partner.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'erp.business_partner.has_version', true),
    ('erp.business_partner.country.text.v1', 'sha256:1d7d171eb83c03a2212fbc3a682facc2b6efc6bc5b6e04c31b8d877dc8856fc4', 'erp.business_partner.v1', 'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f', 'erp.business_partner', 'erp.business_partner.version', 'erp.business_partner.has_version', '/country', 'semantic.text.field_utf8_nfkc.v1', 'erp.business_partner.has_version', true),
    ('erp.business_partner.payment_terms.text.v1', 'sha256:60d4f3fa4482c366932bff4ca3193005e608aff43a5290e9a08e8418c5828b94', 'erp.business_partner.v1', 'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f', 'erp.business_partner', 'erp.business_partner.version', 'erp.business_partner.has_version', '/payment_terms', 'semantic.text.field_utf8_nfkc.v1', 'erp.business_partner.has_version', true),
    ('erp.business_partner.notes.text.v1', 'sha256:790154aa52d119c15681aa6fbe2f78ee4deaedcb33b5513468004989efcfc53f', 'erp.business_partner.v1', 'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f', 'erp.business_partner', 'erp.business_partner.version', 'erp.business_partner.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'erp.business_partner.has_version', true),
    ('erp.item.name.text.v1', 'sha256:09646b2d06bae5766a7f032765ef89ba5c391845d70999f659dd3448408ee728', 'erp.item.v1', 'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9', 'erp.item', 'erp.item.version', 'erp.item.has_version', '/name', 'semantic.text.field_utf8_nfkc.v1', 'erp.item.has_version', true),
    ('erp.item.sku.text.v1', 'sha256:abf0c513acb6de88f6bc34bf01d4af44c63e2e7f523eade04bda9fff9ca5b558', 'erp.item.v1', 'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9', 'erp.item', 'erp.item.version', 'erp.item.has_version', '/sku', 'semantic.text.field_utf8_nfkc.v1', 'erp.item.has_version', true),
    ('erp.item.item_kind.text.v1', 'sha256:3d3070fde99260ac89198c51aa86c942701fe49e2146453947144d959ec20dd4', 'erp.item.v1', 'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9', 'erp.item', 'erp.item.version', 'erp.item.has_version', '/item_kind', 'semantic.text.field_utf8_nfkc.v1', 'erp.item.has_version', true),
    ('erp.item.unit_of_measure.text.v1', 'sha256:d2f1ae512fec239844a4e35d4c873ed19622681cd78f66f1c9d1e2ababa1f8a8', 'erp.item.v1', 'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9', 'erp.item', 'erp.item.version', 'erp.item.has_version', '/unit_of_measure', 'semantic.text.field_utf8_nfkc.v1', 'erp.item.has_version', true),
    ('erp.item.category.text.v1', 'sha256:fd74f60876c9980131d12051b28195a1ee108f11ff41266913d963026b0de869', 'erp.item.v1', 'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9', 'erp.item', 'erp.item.version', 'erp.item.has_version', '/category', 'semantic.text.field_utf8_nfkc.v1', 'erp.item.has_version', true),
    ('erp.item.status.text.v1', 'sha256:31132fcbcd90155d6b13a3ce3a6f2673f19ece63178d0d69b3c699c720ed275f', 'erp.item.v1', 'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9', 'erp.item', 'erp.item.version', 'erp.item.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'erp.item.has_version', true),
    ('erp.item.notes.text.v1', 'sha256:0edd6b18541949fd97f4f65c1e52400d05f80c72595a52ad05890b4880b569e0', 'erp.item.v1', 'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9', 'erp.item', 'erp.item.version', 'erp.item.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'erp.item.has_version', true),
    ('erp.warehouse.name.text.v1', 'sha256:33b3fded1f2bcf3fc305462ec45f2b0e42158666645a17c2b627ec4ed6894019', 'erp.warehouse.v1', 'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9', 'erp.warehouse', 'erp.warehouse.version', 'erp.warehouse.has_version', '/name', 'semantic.text.field_utf8_nfkc.v1', 'erp.warehouse.has_version', true),
    ('erp.warehouse.warehouse_code.text.v1', 'sha256:6872243ec6a8018005b6f83a7675f04555584fb612b111b751cac434a277ba69', 'erp.warehouse.v1', 'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9', 'erp.warehouse', 'erp.warehouse.version', 'erp.warehouse.has_version', '/warehouse_code', 'semantic.text.field_utf8_nfkc.v1', 'erp.warehouse.has_version', true),
    ('erp.warehouse.city.text.v1', 'sha256:bf1c0164d95f205a5cbf3f042db05e99e096e0e8a49ce5398ae7c5a9a47db1a4', 'erp.warehouse.v1', 'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9', 'erp.warehouse', 'erp.warehouse.version', 'erp.warehouse.has_version', '/city', 'semantic.text.field_utf8_nfkc.v1', 'erp.warehouse.has_version', true),
    ('erp.warehouse.country.text.v1', 'sha256:5185de87e4ed70f368eec4eeecb650945e2df2b07891412cd3b9cd74875cbc65', 'erp.warehouse.v1', 'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9', 'erp.warehouse', 'erp.warehouse.version', 'erp.warehouse.has_version', '/country', 'semantic.text.field_utf8_nfkc.v1', 'erp.warehouse.has_version', true),
    ('erp.warehouse.status.text.v1', 'sha256:6cb89cc90f57fbcfc9780b473c1f1a1af41cd49017b4c41b1f94979096ed6109', 'erp.warehouse.v1', 'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9', 'erp.warehouse', 'erp.warehouse.version', 'erp.warehouse.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'erp.warehouse.has_version', true),
    ('erp.warehouse.notes.text.v1', 'sha256:58d72a0e6f65ac2ef23fae9db55c5b0966c1a22daf759f44df73faf5428c8de5', 'erp.warehouse.v1', 'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9', 'erp.warehouse', 'erp.warehouse.version', 'erp.warehouse.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'erp.warehouse.has_version', true),
    ('erp.stock_position.position_name.text.v1', 'sha256:efdfb3bef8d7c845a5a56c28ee35d0a37d55f8c9120ed9b6e977fdea4a105c6a', 'erp.stock_position.v1', 'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f', 'erp.stock_position', 'erp.stock_position.version', 'erp.stock_position.has_version', '/position_name', 'semantic.text.field_utf8_nfkc.v1', 'erp.stock_position.has_version', true),
    ('erp.stock_position.bin_code.text.v1', 'sha256:44b280a611090d60805d844275821beffb61fe211c8c48ceb832600d4116e7c4', 'erp.stock_position.v1', 'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f', 'erp.stock_position', 'erp.stock_position.version', 'erp.stock_position.has_version', '/bin_code', 'semantic.text.field_utf8_nfkc.v1', 'erp.stock_position.has_version', true),
    ('erp.stock_position.status.text.v1', 'sha256:285b64c411c7c66ac44e631545ced0893da8a3956bca5188cc49295ecc60d5d1', 'erp.stock_position.v1', 'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f', 'erp.stock_position', 'erp.stock_position.version', 'erp.stock_position.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'erp.stock_position.has_version', true),
    ('erp.stock_position.last_count_date.text.v1', 'sha256:0055118cae6227f24bc3b1c3854bdaba38c2f899c3aed70e83d82c0469a94c51', 'erp.stock_position.v1', 'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f', 'erp.stock_position', 'erp.stock_position.version', 'erp.stock_position.has_version', '/last_count_date', 'semantic.text.field_utf8_nfkc.v1', 'erp.stock_position.has_version', true),
    ('erp.stock_position.notes.text.v1', 'sha256:601b0601ac078c110ae25570820d0ec537711d85bee787740c4c8aa9dded4da1', 'erp.stock_position.v1', 'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f', 'erp.stock_position', 'erp.stock_position.version', 'erp.stock_position.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'erp.stock_position.has_version', true),
    ('erp.order.order_number.text.v1', 'sha256:4cd6f376f4d64408574c681c2caa7ce4bfe19a5f62f8d08befad61a658803f21', 'erp.order.v1', 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656', 'erp.order', 'erp.order.version', 'erp.order.has_version', '/order_number', 'semantic.text.field_utf8_nfkc.v1', 'erp.order.has_version', true),
    ('erp.order.order_kind.text.v1', 'sha256:eaff58abeba2660efa1cec2f6b7ae39549ead3055917a3e49b2bb0cf538095ea', 'erp.order.v1', 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656', 'erp.order', 'erp.order.version', 'erp.order.has_version', '/order_kind', 'semantic.text.field_utf8_nfkc.v1', 'erp.order.has_version', true),
    ('erp.order.order_date.text.v1', 'sha256:97439bfb7f90d4f01876d19617397887400a63052236a91554daf6903806d12f', 'erp.order.v1', 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656', 'erp.order', 'erp.order.version', 'erp.order.has_version', '/order_date', 'semantic.text.field_utf8_nfkc.v1', 'erp.order.has_version', true),
    ('erp.order.due_date.text.v1', 'sha256:5d0993c2de1c9c73430165b2339e8820628bc45d03f1f45f01326351d155330a', 'erp.order.v1', 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656', 'erp.order', 'erp.order.version', 'erp.order.has_version', '/due_date', 'semantic.text.field_utf8_nfkc.v1', 'erp.order.has_version', true),
    ('erp.order.status.text.v1', 'sha256:d139fa290a7db542120f41e13e4a2164d0ae3c4f584d37d31fe31bd0e24cdfb7', 'erp.order.v1', 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656', 'erp.order', 'erp.order.version', 'erp.order.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'erp.order.has_version', true),
    ('erp.order.currency.text.v1', 'sha256:f2e338d15019ca2daa6ac25754dab8d8d5c74afaa46c738ba6e6b56ce3fe9bc3', 'erp.order.v1', 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656', 'erp.order', 'erp.order.version', 'erp.order.has_version', '/currency', 'semantic.text.field_utf8_nfkc.v1', 'erp.order.has_version', true),
    ('erp.order.owner.text.v1', 'sha256:38a7c43676ed4db1f4d83d7aed317e6bb2278b2fafdcefd5ea5de3a7bf47ac94', 'erp.order.v1', 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656', 'erp.order', 'erp.order.version', 'erp.order.has_version', '/owner', 'semantic.text.field_utf8_nfkc.v1', 'erp.order.has_version', true),
    ('erp.order.notes.text.v1', 'sha256:4d3baf90a3f41cdd5c70c2f1d27084cd925306355f30a4f93a81d0f97710335e', 'erp.order.v1', 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656', 'erp.order', 'erp.order.version', 'erp.order.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'erp.order.has_version', true),
    ('erp.order_line.description.text.v1', 'sha256:092a005b9f43da604ec3e0d6044191d1dbe838e4d60ccc20f29c9431afcaf9f3', 'erp.order_line.v1', 'sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d', 'erp.order_line', 'erp.order_line.version', 'erp.order_line.has_version', '/description', 'semantic.text.field_utf8_nfkc.v1', 'erp.order_line.has_version', true),
    ('erp.order_line.status.text.v1', 'sha256:80aac3e74235de2bc80e5517ddfa09e65ad0eca8e64ecefb1e92f44fd40b0326', 'erp.order_line.v1', 'sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d', 'erp.order_line', 'erp.order_line.version', 'erp.order_line.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'erp.order_line.has_version', true),
    ('erp.order_line.notes.text.v1', 'sha256:c4817123a0ea457430407140d9be6347bc048d28a73f0562638dc1921d0360aa', 'erp.order_line.v1', 'sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d', 'erp.order_line', 'erp.order_line.version', 'erp.order_line.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'erp.order_line.has_version', true),
    ('erp.invoice.invoice_number.text.v1', 'sha256:a723e740da6585b2a1d3a1c0d9047e180b1930bb1d4ae87f39aec71d790d5548', 'erp.invoice.v1', 'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96', 'erp.invoice', 'erp.invoice.version', 'erp.invoice.has_version', '/invoice_number', 'semantic.text.field_utf8_nfkc.v1', 'erp.invoice.has_version', true),
    ('erp.invoice.invoice_date.text.v1', 'sha256:d816b658bc7b25225a49721ec68cedb4f0a834d348d136689224dec317d50304', 'erp.invoice.v1', 'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96', 'erp.invoice', 'erp.invoice.version', 'erp.invoice.has_version', '/invoice_date', 'semantic.text.field_utf8_nfkc.v1', 'erp.invoice.has_version', true),
    ('erp.invoice.due_date.text.v1', 'sha256:5a562b15f5c204252bba0b2a2dc009e09c4266313c26f1af1731e7e13587227f', 'erp.invoice.v1', 'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96', 'erp.invoice', 'erp.invoice.version', 'erp.invoice.has_version', '/due_date', 'semantic.text.field_utf8_nfkc.v1', 'erp.invoice.has_version', true),
    ('erp.invoice.status.text.v1', 'sha256:08012f9aba7da39508603edfd3fa33b4cb318e86a4f0507daba2cab44a2666fc', 'erp.invoice.v1', 'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96', 'erp.invoice', 'erp.invoice.version', 'erp.invoice.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'erp.invoice.has_version', true),
    ('erp.invoice.currency.text.v1', 'sha256:ce47e154f1a747bd11d21f68205fb77c90cdc760e9580b63a09d564260f676d8', 'erp.invoice.v1', 'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96', 'erp.invoice', 'erp.invoice.version', 'erp.invoice.has_version', '/currency', 'semantic.text.field_utf8_nfkc.v1', 'erp.invoice.has_version', true),
    ('erp.invoice.notes.text.v1', 'sha256:c81039f77634ea3da95c09f5c997b24b47b1d01b5a478f3d6dbcf9c82b73813c', 'erp.invoice.v1', 'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96', 'erp.invoice', 'erp.invoice.version', 'erp.invoice.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'erp.invoice.has_version', true),
    ('erp.payment.payment_reference.text.v1', 'sha256:6056e359339bf00b51de0489e5e55e9cb20c0d2ea2cdec783617918bbbf8e26a', 'erp.payment.v1', 'sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5', 'erp.payment', 'erp.payment.version', 'erp.payment.has_version', '/payment_reference', 'semantic.text.field_utf8_nfkc.v1', 'erp.payment.has_version', true),
    ('erp.payment.payment_date.text.v1', 'sha256:ad7d72d9d57b1f6ddeec4d429e9e33bb6902eaef01d139bef9cc8de01857218c', 'erp.payment.v1', 'sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5', 'erp.payment', 'erp.payment.version', 'erp.payment.has_version', '/payment_date', 'semantic.text.field_utf8_nfkc.v1', 'erp.payment.has_version', true),
    ('erp.payment.method.text.v1', 'sha256:1c04c4650e7a1894fd8e2f245337ad87d5cbc77342648baafd59219b6a5cc2fe', 'erp.payment.v1', 'sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5', 'erp.payment', 'erp.payment.version', 'erp.payment.has_version', '/method', 'semantic.text.field_utf8_nfkc.v1', 'erp.payment.has_version', true),
    ('erp.payment.status.text.v1', 'sha256:b8d56479b05a66db34dee63fa45a8ffdc76712492290f1a56c36f0bcb5ea6b91', 'erp.payment.v1', 'sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5', 'erp.payment', 'erp.payment.version', 'erp.payment.has_version', '/status', 'semantic.text.field_utf8_nfkc.v1', 'erp.payment.has_version', true),
    ('erp.payment.notes.text.v1', 'sha256:588fb9f109a6581d1a43aa0506b2d553cd091fb9825b2ed0d259c17f3f9f6bcc', 'erp.payment.v1', 'sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5', 'erp.payment', 'erp.payment.version', 'erp.payment.has_version', '/notes', 'semantic.text.field_utf8_nfkc.v1', 'erp.payment.has_version', true)
on conflict (facet_id) do nothing;

insert into branespace_erp_private.semantic_index_generations (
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
    'sha256:f5243c0479374531264ca4643bff8f7fd60522ac33dc4566e65a2dd5af7dc6be',
    'indexing',
    'erp.simple.supabase.records.v1',
    'gte-small',
    384,
    'semantic.text.field_utf8_nfkc.v1',
    'sha256:ac517f2202a686f19c6b797a7282f828fdf9dc31fe62b2c64ba83f3cdb77d06b',
    'erp.semantic.pgvector_hnsw_cosine.v1',
    'sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665',
    'erp.semantic.gte_small_cosine.v1',
    'sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5',
    'sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd',
    'erp.semantic.cosine_similarity.v1',
    'sha256:0eadd103b2621832b373abea5f4e39a9336121e6ea514f225b138a0dfe3ee3b5',
    metadata.corpus_revision,
    0,
    clock_timestamp(),
    clock_timestamp()
from branespace_erp_private.authority_metadata as metadata
where metadata.singleton
on conflict (generation) do nothing;

do $semantic_fence$
declare
    v_generation branespace_erp_private.semantic_index_generations%rowtype;
    v_facet_count integer;
    v_facet_bundle_digest text;
begin
    select * into strict v_generation
    from branespace_erp_private.semantic_index_generations
    where generation = 1;
    select count(*) into v_facet_count
    from branespace_erp_private.semantic_facet_declarations;
    -- Facet identity is defined by locale-independent UTF-8 byte ordering,
    -- never by the database's configured linguistic collation.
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
    from branespace_erp_private.semantic_facet_declarations as facet;
    if v_facet_count <> 47
       or v_facet_bundle_digest <> '79ddc64e5f4259bbf7ef7097ae2caed10ddbf9905afb89612ca63f89ad36ff3a'
       or v_generation.schema_version <> 1
       or v_generation.generation_digest <> 'sha256:f5243c0479374531264ca4643bff8f7fd60522ac33dc4566e65a2dd5af7dc6be'
       or v_generation.corpus_id <> 'erp.simple.supabase.records.v1'
       or v_generation.model_id <> 'gte-small'
       or v_generation.dimensions <> 384
       or v_generation.representation_recipe_id <> 'semantic.text.field_utf8_nfkc.v1'
       or v_generation.representation_recipe_digest <> 'sha256:ac517f2202a686f19c6b797a7282f828fdf9dc31fe62b2c64ba83f3cdb77d06b'
       or v_generation.algorithm_id <> 'erp.semantic.pgvector_hnsw_cosine.v1'
       or v_generation.algorithm_digest <> 'sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665'
       or v_generation.ranking_space_id <> 'erp.semantic.gte_small_cosine.v1'
       or v_generation.ranking_space_digest <> 'sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5'
       or v_generation.rerank_rule_digest <> 'sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd'
       or v_generation.score_semantics_id <> 'erp.semantic.cosine_similarity.v1'
       or v_generation.score_semantics_digest <> 'sha256:0eadd103b2621832b373abea5f4e39a9336121e6ea514f225b138a0dfe3ee3b5'
    then
        raise exception using
            errcode = '55000',
            message = 'ERP semantic relevance generation is incompatible';
    end if;
end
$semantic_fence$;

create or replace function branespace_erp_private.enqueue_semantic_record()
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
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    insert into branespace_erp_private.semantic_embedding_work (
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
    from branespace_erp_private.semantic_index_generations as generation
    join branespace_erp_private.semantic_facet_declarations as facet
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
    update branespace_erp_private.semantic_index_generations as generation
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
    on branespace_erp_private.domain_record_current;
create trigger domain_record_current_semantic_enqueue
after insert or update of current_version_brane_id, lifecycle_state
on branespace_erp_private.domain_record_current
for each row execute function branespace_erp_private.enqueue_semantic_record();

insert into branespace_erp_private.semantic_embedding_work (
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
from branespace_erp_private.domain_record_current as current_record
join branespace_erp_private.semantic_facet_declarations as facet
  on facet.record_type_id = current_record.record_type_id
 and facet.record_declaration_digest = current_record.declaration_digest
 and facet.active
cross join branespace_erp_private.authority_metadata as metadata
where current_record.lifecycle_state = 'active'
  and metadata.singleton
on conflict (
    generation,
    record_id,
    version_brane_id,
    facet_id,
    source_corpus_revision
) do nothing;

update branespace_erp_private.semantic_index_generations as generation
set state = 'ready',
    indexed_through_revision = generation.backfill_revision,
    updated_at = clock_timestamp()
where generation.generation = 1
  and not exists (
      select 1
      from branespace_erp_private.semantic_embedding_work as work
      where work.generation = generation.generation
        and work.state <> 'completed'
  );

create or replace function branespace_erp_private.advance_semantic_checkpoint(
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
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    select min(work.source_corpus_revision),
           coalesce(bool_or(work.state = 'failed' and work.attempts >= 8), false),
           coalesce(bool_or(work.state = 'effect_unresolved'), false)
    into v_pending_revision, v_terminal_failure, v_effect_unresolved
    from branespace_erp_private.semantic_embedding_work as work
    where work.generation = p_generation
      and work.state <> 'completed';
    update branespace_erp_private.semantic_index_generations as generation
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
            when v_effect_unresolved or v_terminal_failure then 'degraded'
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

create or replace function branespace_erp_api.claim_semantic_work(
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
        raise exception using errcode = '22023', message = 'ERP semantic work claim is invalid';
    end if;
    update branespace_erp_private.semantic_index_generations as generation
    set worker_last_seen_at = clock_timestamp(),
        updated_at = clock_timestamp()
    where generation.generation = 1;
    with candidates as (
        select work.job_id
        from branespace_erp_private.semantic_embedding_work as work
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
        update branespace_erp_private.semantic_embedding_work as work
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
    join branespace_erp_private.semantic_facet_declarations as facet
      on facet.facet_id = leased.facet_id
    left join branespace_erp_private.domain_record_current as current_record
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

create or replace function branespace_erp_api.begin_semantic_effect(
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
    v_work branespace_erp_private.semantic_embedding_work%rowtype;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_erp_private.has_exact_keys(
           p_request,
           array['schema_version', 'job_id', 'lease_token', 'operation_id']
       ), false)
       or p_request -> 'schema_version' is distinct from '1'::jsonb
    then
        raise exception using errcode = '22023', message = 'ERP semantic effect begin is invalid';
    end if;
    begin
        v_job_id := (p_request ->> 'job_id')::uuid;
        v_lease_token := (p_request ->> 'lease_token')::uuid;
        v_operation_id := (p_request ->> 'operation_id')::uuid;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'ERP semantic effect begin is invalid';
    end;
    if v_job_id is null
       or v_lease_token is null
       or v_operation_id is null
       or v_job_id::text is distinct from p_request ->> 'job_id'
       or v_lease_token::text is distinct from p_request ->> 'lease_token'
       or v_operation_id::text is distinct from p_request ->> 'operation_id'
    then
        raise exception using errcode = '22023', message = 'ERP semantic effect begin is invalid';
    end if;
    select * into strict v_work
    from branespace_erp_private.semantic_embedding_work as work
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
        raise exception using errcode = '55000', message = 'ERP semantic lease is unavailable';
    end if;
    update branespace_erp_private.semantic_embedding_work as work
    set state = 'effect_unresolved',
        lease_expires_at = null,
        operation_id = v_operation_id,
        effect_started_at = clock_timestamp(),
        last_failure_code = 'embedding_outcome_unknown'
    where work.job_id = v_work.job_id;
    perform branespace_erp_private.advance_semantic_checkpoint(v_work.generation);
    return jsonb_build_object(
        'schema_version', 1,
        'accepted', true,
        'replayed', false,
        'state', 'effect_unresolved'
    );
exception when no_data_found then
    raise exception using errcode = '55000', message = 'ERP semantic lease is unavailable';
end
$function$;

create or replace function branespace_erp_api.complete_semantic_work(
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
    v_work branespace_erp_private.semantic_embedding_work%rowtype;
    v_current branespace_erp_private.domain_record_current%rowtype;
    v_current_matches boolean;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_erp_private.has_exact_keys(
           p_request,
           array[
               'schema_version', 'job_id', 'lease_token', 'operation_id', 'outcome',
               'material_digest', 'embedding'
           ]
       ), false)
       or p_request -> 'schema_version' is distinct from '1'::jsonb
    then
        raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
    end if;
    begin
        v_job_id := (p_request ->> 'job_id')::uuid;
        v_lease_token := (p_request ->> 'lease_token')::uuid;
        if p_request -> 'operation_id' is distinct from 'null'::jsonb then
            v_operation_id := (p_request ->> 'operation_id')::uuid;
        end if;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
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
        raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
    end if;
    v_outcome := p_request ->> 'outcome';
    if v_outcome is null or v_outcome not in ('embedded', 'skipped') then
        raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
    end if;
    if v_outcome = 'embedded' then
        if v_operation_id is null
           or jsonb_typeof(p_request -> 'operation_id') is distinct from 'string'
        then
            raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
        end if;
        v_material_digest := p_request ->> 'material_digest';
        if not coalesce(
            (v_material_digest collate "C") ~ '^sha256:[0-9a-f]{64}$', false
        )
           or jsonb_typeof(p_request -> 'embedding') is distinct from 'array'
        then
            raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
        end if;
        if jsonb_array_length(p_request -> 'embedding') <> 384 then
            raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
        end if;
        begin
            v_embedding := (p_request -> 'embedding')::text::extensions.vector(384);
        exception when invalid_text_representation or data_exception then
            raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
        end;
    elsif p_request -> 'operation_id' is distinct from 'null'::jsonb
       or p_request -> 'material_digest' <> 'null'::jsonb
       or p_request -> 'embedding' <> 'null'::jsonb
    then
        raise exception using errcode = '22023', message = 'ERP semantic completion is invalid';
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
    from branespace_erp_private.semantic_embedding_work as work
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
        raise exception using errcode = '55000', message = 'ERP semantic completion conflicts';
    end if;
    if (
        v_outcome = 'embedded'
        and (
            v_work.state <> 'effect_unresolved'
            or v_work.lease_token is distinct from v_lease_token
            or v_work.operation_id is distinct from v_operation_id
        )
    ) or (
        v_outcome = 'skipped'
        and (
            v_work.state <> 'leased'
            or v_work.lease_token is distinct from v_lease_token
            or v_work.lease_expires_at <= clock_timestamp()
            or v_work.operation_id is not null
        )
    ) then
        raise exception using errcode = '55000', message = 'ERP semantic lease is unavailable';
    end if;
    select * into v_current
    from branespace_erp_private.domain_record_current as current_record
    where current_record.record_id = v_work.record_id
      and current_record.record_type_id = v_work.record_type_id
      and current_record.declaration_digest = v_work.record_declaration_digest;
    v_current_matches := found
        and v_current.current_version_brane_id = v_work.version_brane_id;
    if v_current_matches then
        delete from branespace_erp_private.semantic_embeddings as embedding
        where embedding.generation = v_work.generation
          and embedding.record_id = v_work.record_id
          and embedding.facet_id = v_work.facet_id;
    else
        delete from branespace_erp_private.semantic_embeddings as embedding
        where embedding.generation = v_work.generation
          and embedding.record_id = v_work.record_id
          and embedding.version_brane_id = v_work.version_brane_id
          and embedding.facet_id = v_work.facet_id;
    end if;
    if v_outcome = 'embedded'
       and v_current_matches
       and v_current.lifecycle_state = 'active'
    then
        insert into branespace_erp_private.semantic_embeddings (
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
    update branespace_erp_private.semantic_embedding_work as work
    set state = 'completed',
        lease_expires_at = null,
        completion_receipt_digest = v_completion_receipt_digest,
        last_failure_code = null,
        completed_at = clock_timestamp()
    where work.job_id = v_work.job_id;
    perform branespace_erp_private.advance_semantic_checkpoint(v_work.generation);
    return jsonb_build_object(
        'schema_version', 1,
        'accepted', true,
        'replayed', false,
        'state', 'completed'
    );
exception when no_data_found then
    raise exception using errcode = '55000', message = 'ERP semantic lease is unavailable';
end
$function$;

create or replace function branespace_erp_api.mark_semantic_effect_unresolved(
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
    v_work branespace_erp_private.semantic_embedding_work%rowtype;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_erp_private.has_exact_keys(
           p_request,
           array['schema_version', 'job_id', 'lease_token', 'operation_id']
       ), false)
       or p_request -> 'schema_version' is distinct from '1'::jsonb
    then
        raise exception using
            errcode = '22023',
            message = 'ERP semantic unresolved-effect marker is invalid';
    end if;
    begin
        v_job_id := (p_request ->> 'job_id')::uuid;
        v_lease_token := (p_request ->> 'lease_token')::uuid;
        v_operation_id := (p_request ->> 'operation_id')::uuid;
    exception when invalid_text_representation then
        raise exception using
            errcode = '22023',
            message = 'ERP semantic unresolved-effect marker is invalid';
    end;
    if v_job_id is null
       or v_lease_token is null
       or v_operation_id is null
       or v_job_id::text is distinct from p_request ->> 'job_id'
       or v_lease_token::text is distinct from p_request ->> 'lease_token'
       or v_operation_id::text is distinct from p_request ->> 'operation_id'
    then
        raise exception using
            errcode = '22023',
            message = 'ERP semantic unresolved-effect marker is invalid';
    end if;
    select * into strict v_work
    from branespace_erp_private.semantic_embedding_work as work
    where work.job_id = v_job_id
    for update;
    if v_work.lease_token is distinct from v_lease_token
       or v_work.operation_id is distinct from v_operation_id
       or v_work.state not in ('effect_unresolved', 'completed')
    then
        raise exception using errcode = '55000', message = 'ERP semantic effect is unavailable';
    end if;
    if v_work.state = 'effect_unresolved' then
        update branespace_erp_private.semantic_embedding_work as work
        set last_failure_code = 'embedding_outcome_unknown'
        where work.job_id = v_work.job_id;
        perform branespace_erp_private.advance_semantic_checkpoint(v_work.generation);
    end if;
    return jsonb_build_object(
        'schema_version', 1,
        'accepted', true,
        'replayed', true,
        'state', v_work.state
    );
exception when no_data_found then
    raise exception using errcode = '55000', message = 'ERP semantic effect is unavailable';
end
$function$;

create or replace function branespace_erp_api.fail_semantic_work(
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
    v_work branespace_erp_private.semantic_embedding_work%rowtype;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_erp_private.has_exact_keys(
           p_request,
           array['schema_version', 'job_id', 'lease_token', 'failure_code']
       ), false)
       or p_request -> 'schema_version' is distinct from '1'::jsonb
    then
        raise exception using errcode = '22023', message = 'ERP semantic failure is invalid';
    end if;
    begin
        v_job_id := (p_request ->> 'job_id')::uuid;
        v_lease_token := (p_request ->> 'lease_token')::uuid;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'ERP semantic failure is invalid';
    end;
    if v_job_id is null
       or v_lease_token is null
       or v_job_id::text is distinct from p_request ->> 'job_id'
       or v_lease_token::text is distinct from p_request ->> 'lease_token'
    then
        raise exception using errcode = '22023', message = 'ERP semantic failure is invalid';
    end if;
    v_failure_code := p_request ->> 'failure_code';
    if v_failure_code is null
       or v_failure_code not in ('pre_dispatch_failed', 'material_invalid', 'completion_failed')
    then
        raise exception using errcode = '22023', message = 'ERP semantic failure is invalid';
    end if;
    select * into strict v_work
    from branespace_erp_private.semantic_embedding_work as work
    where work.job_id = v_job_id
      and work.state = 'leased'
      and work.lease_token = v_lease_token
    for update;
    update branespace_erp_private.semantic_embedding_work as work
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
    perform branespace_erp_private.advance_semantic_checkpoint(v_work.generation);
    return jsonb_build_object('schema_version', 1, 'accepted', true);
exception when no_data_found then
    raise exception using errcode = '55000', message = 'ERP semantic lease is unavailable';
end
$function$;

create or replace function branespace_erp_private.canonical_decimal(p_value double precision)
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

create or replace function branespace_erp_private.canonical_query_json(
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
    v_kind text := jsonb_typeof(p_value);
    v_text text;
    v_result text;
    v_character text;
    v_code_point integer;
    v_scalar integer;
    v_high integer;
    v_low integer;
    v_index integer;
begin
    if v_kind = 'null' or v_kind = 'boolean' then
        return p_value::text;
    elsif v_kind = 'number' then
        v_text := p_value::text;
        if not coalesce(
            (v_text collate "C") ~ '^-?(0|[1-9][0-9]*)$', false
        ) then
            raise exception using errcode = '22023', message = 'ERP canonical JSON number is invalid';
        end if;
        begin
            perform v_text::bigint;
        exception when invalid_text_representation or numeric_value_out_of_range then
            raise exception using errcode = '22023', message = 'ERP canonical JSON number is invalid';
        end;
        return v_text;
    elsif v_kind = 'string' then
        v_text := p_value #>> '{}';
        v_result := '"';
        if char_length(v_text) > 0 then
            for v_index in 1..char_length(v_text) loop
                v_character := substr(v_text, v_index, 1);
                v_code_point := ascii(v_character);
                if v_character = '"' then
                    v_result := v_result || chr(92) || '"';
                elsif v_character = chr(92) then
                    v_result := v_result || chr(92) || chr(92);
                elsif p_ascii_only and v_character = chr(8) then
                    v_result := v_result || chr(92) || 'b';
                elsif p_ascii_only and v_character = chr(9) then
                    v_result := v_result || chr(92) || 't';
                elsif p_ascii_only and v_character = chr(10) then
                    v_result := v_result || chr(92) || 'n';
                elsif p_ascii_only and v_character = chr(12) then
                    v_result := v_result || chr(92) || 'f';
                elsif p_ascii_only and v_character = chr(13) then
                    v_result := v_result || chr(92) || 'r';
                elsif v_code_point <= 31 then
                    v_result := v_result || chr(92) || 'u00'
                        || lpad(to_hex(v_code_point), 2, '0');
                elsif p_ascii_only and v_code_point >= 127 then
                    if v_code_point <= 65535 then
                        v_result := v_result || chr(92) || 'u'
                            || lpad(to_hex(v_code_point), 4, '0');
                    else
                        v_scalar := v_code_point - 65536;
                        v_high := 55296 + (v_scalar >> 10);
                        v_low := 56320 + (v_scalar & 1023);
                        v_result := v_result || chr(92) || 'u' || to_hex(v_high)
                            || chr(92) || 'u' || to_hex(v_low);
                    end if;
                else
                    v_result := v_result || v_character;
                end if;
            end loop;
        end if;
        return v_result || '"';
    elsif v_kind = 'array' then
        select '[' || coalesce(string_agg(
            branespace_erp_private.canonical_query_json(item.value, p_ascii_only),
            ',' order by item.ordinality
        ), '') || ']'
        into v_result
        from jsonb_array_elements(p_value) with ordinality as item(value, ordinality);
        return v_result;
    elsif v_kind = 'object' then
        select '{' || coalesce(string_agg(
            branespace_erp_private.canonical_query_json(to_jsonb(item.key), p_ascii_only)
                || ':'
                || branespace_erp_private.canonical_query_json(item.value, p_ascii_only),
            ',' order by item.key collate "C"
        ), '') || '}'
        into v_result
        from jsonb_each(p_value) as item(key, value);
        return v_result;
    end if;
    raise exception using errcode = '22023', message = 'ERP canonical JSON value is invalid';
end
$function$;

create or replace function branespace_erp_private.is_core_unpadded_string(
    p_value text,
    p_maximum_utf8_bytes integer
) returns boolean
language sql
immutable
strict
security invoker
set search_path = pg_catalog
as $function$
    select p_value <> ''
       and octet_length(p_value) <= p_maximum_utf8_bytes
       and not (substr(p_value, 1, 1) = any (array[
           chr(9), chr(10), chr(11), chr(12), chr(13),
           chr(28), chr(29), chr(30), chr(31), chr(32),
           chr(133), chr(160), chr(5760),
           chr(8192), chr(8193), chr(8194), chr(8195), chr(8196), chr(8197),
           chr(8198), chr(8199), chr(8200), chr(8201), chr(8202),
           chr(8232), chr(8233), chr(8239), chr(8287), chr(12288)
       ]))
       and not (substr(p_value, char_length(p_value), 1) = any (array[
           chr(9), chr(10), chr(11), chr(12), chr(13),
           chr(28), chr(29), chr(30), chr(31), chr(32),
           chr(133), chr(160), chr(5760),
           chr(8192), chr(8193), chr(8194), chr(8195), chr(8196), chr(8197),
           chr(8198), chr(8199), chr(8200), chr(8201), chr(8202),
           chr(8232), chr(8233), chr(8239), chr(8287), chr(12288)
       ]))
$function$;

create or replace function branespace_erp_private.semantic_query_preflight_receipt(
    p_request jsonb
) returns jsonb
language plpgsql
stable
strict
security invoker
set search_path = pg_catalog
as $function$
declare
    v_seal jsonb;
    v_caller jsonb;
    v_scope jsonb;
    v_focus jsonb;
    v_query jsonb;
    v_route jsonb;
    v_operation_id uuid;
    v_operation_nonce uuid;
    v_deadline_unix_ms bigint;
    v_requested_revision bigint;
    v_max_results integer;
    v_query_item_count integer;
    v_query_item_identity_count integer;
    v_query_material_bytes bigint;
    v_query_items_valid boolean;
    v_target_count integer;
    v_target_identity_count integer;
    v_targets_valid boolean;
    v_route_digest text;
    v_authority_scope_digest text;
    v_request_digest text;
    v_server_request_digest text;
    v_preflight_receipt_digest text;
    v_corpus_revision bigint;
    v_generation branespace_erp_private.semantic_index_generations%rowtype;
    v_expected_scope jsonb;
    v_expected_seal jsonb;
    v_receipt jsonb;
begin
    if jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_erp_private.has_exact_keys(
           p_request,
           array[
               'schema_id', 'schema_version', 'operation_id', 'operation_seal',
               'caller', 'authority_scope', 'focus', 'query', 'target_classes',
               'max_results', 'route', 'deadline_unix_ms'
           ]
       ), false)
       or p_request ->> 'schema_id' is distinct from 'relevance.query.request.v1'
       or p_request -> 'schema_version' is distinct from '1'::jsonb
       or jsonb_typeof(p_request -> 'operation_id') is distinct from 'string'
       or jsonb_typeof(p_request -> 'operation_seal') is distinct from 'object'
       or jsonb_typeof(p_request -> 'caller') is distinct from 'object'
       or jsonb_typeof(p_request -> 'authority_scope') is distinct from 'object'
       or jsonb_typeof(p_request -> 'focus') is distinct from 'object'
       or jsonb_typeof(p_request -> 'query') is distinct from 'object'
       or jsonb_typeof(p_request -> 'target_classes') is distinct from 'array'
       or jsonb_typeof(p_request -> 'max_results') is distinct from 'number'
       or jsonb_typeof(p_request -> 'route') is distinct from 'object'
       or jsonb_typeof(p_request -> 'deadline_unix_ms') is distinct from 'number'
    then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end if;
    if octet_length(branespace_erp_private.canonical_query_json(p_request, false)) > 1048576 then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end if;

    v_seal := p_request -> 'operation_seal';
    v_caller := p_request -> 'caller';
    v_scope := p_request -> 'authority_scope';
    v_focus := p_request -> 'focus';
    v_query := p_request -> 'query';
    v_route := p_request -> 'route';
    if not coalesce(branespace_erp_private.has_exact_keys(
        v_seal,
        array[
            'schema_version', 'operation_nonce', 'operation_id', 'caller_plugin_id',
            'capability_name', 'risk_class', 'deadline_unix_ms', 'request_digest',
            'authority_scope_schema_id', 'authority_scope_digest', 'route_digest'
        ]
    ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_caller, array['plugin_id', 'purpose_id']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_focus,
           array[
               'authority_id', 'conversation_brane_id', 'conversation_version_brane_id',
               'completed_content_revision', 'completed_content_digest'
           ]
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_query, array['mode', 'modality', 'material_class', 'items']
       ), false)
       or jsonb_typeof(v_query -> 'items') is distinct from 'array'
       or not coalesce(branespace_erp_private.has_exact_keys(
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
    then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end if;

    if not coalesce(((p_request ->> 'operation_id') collate "C") ~
        '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$', false)
       or not coalesce(((v_seal ->> 'operation_nonce') collate "C") ~
        '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$', false)
       or not coalesce(((p_request ->> 'deadline_unix_ms') collate "C")
           ~ '^(0|[1-9][0-9]*)$', false)
       or not coalesce(((p_request ->> 'max_results') collate "C")
           ~ '^(0|[1-9][0-9]*)$', false)
    then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end if;
    begin
        v_operation_id := (p_request ->> 'operation_id')::uuid;
        v_operation_nonce := (v_seal ->> 'operation_nonce')::uuid;
        v_deadline_unix_ms := (p_request ->> 'deadline_unix_ms')::bigint;
        v_max_results := (p_request ->> 'max_results')::integer;
        v_requested_revision := (v_route ->> 'corpus_revision')::bigint;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end;
    if v_operation_id::text is distinct from p_request ->> 'operation_id'
       or v_operation_nonce::text is distinct from v_seal ->> 'operation_nonce'
       or v_operation_id = v_operation_nonce
       or v_deadline_unix_ms not between 1 and 9007199254740991
       or v_deadline_unix_ms <= floor(extract(epoch from clock_timestamp()) * 1000)::bigint
       or v_max_results not between 1 and 256
       or not coalesce(((v_route ->> 'corpus_revision') collate "C")
           ~ '^(0|[1-9][0-9]*)$', false)
       or v_requested_revision not between 0 and 9007199254740991
    then
        raise exception using errcode = '57014', message = 'ERP relevance query is expired or invalid';
    end if;

    if jsonb_typeof(v_caller -> 'plugin_id') is distinct from 'string'
       or jsonb_typeof(v_caller -> 'purpose_id') is distinct from 'string'
       or not coalesce(((v_caller ->> 'plugin_id') collate "C") ~
           '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$', false)
       or not coalesce(((v_caller ->> 'purpose_id') collate "C") ~
           '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$', false)
       or octet_length(v_caller ->> 'plugin_id') > 255
       or octet_length(v_caller ->> 'purpose_id') > 255
       or jsonb_typeof(v_focus -> 'authority_id') is distinct from 'string'
       or not coalesce(((v_focus ->> 'authority_id') collate "C") ~
           '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*/[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$',
           false
       )
       or octet_length(split_part(v_focus ->> 'authority_id', '/', 1)) > 255
       or octet_length(split_part(v_focus ->> 'authority_id', '/', 2)) > 255
       or jsonb_typeof(v_focus -> 'conversation_brane_id') is distinct from 'string'
       or not coalesce(branespace_erp_private.is_core_unpadded_string(
           v_focus ->> 'conversation_brane_id', 255
       ), false)
       or jsonb_typeof(v_focus -> 'conversation_version_brane_id') is distinct from 'string'
       or not coalesce(branespace_erp_private.is_core_unpadded_string(
           v_focus ->> 'conversation_version_brane_id', 255
       ), false)
       or jsonb_typeof(v_focus -> 'completed_content_revision') is distinct from 'number'
       or not coalesce(((v_focus ->> 'completed_content_revision') collate "C")
           ~ '^(0|[1-9][0-9]*)$', false)
       or (v_focus ->> 'completed_content_revision')::numeric not between 0 and 9007199254740991
       or not coalesce(((v_focus ->> 'completed_content_digest') collate "C")
           ~ '^sha256:[0-9a-f]{64}$', false)
    then
        raise exception using errcode = '22023', message = 'ERP relevance query focus is invalid';
    end if;

    if v_query ->> 'mode' is distinct from 'authority_query'
       or v_query ->> 'modality' is distinct from 'text'
       or v_query ->> 'material_class' is distinct from 'conversation.completed_content'
       or jsonb_array_length(v_query -> 'items') not between 1 and 16
    then
        raise exception using errcode = '22023', message = 'ERP relevance query material is invalid';
    end if;
    select
        count(*),
        count(distinct item.value ->> 'content_version_brane_id'),
        coalesce(sum(octet_length(item.value ->> 'text')), 0),
        coalesce(bool_and(
            jsonb_typeof(item.value) = 'object'
            and coalesce(branespace_erp_private.has_exact_keys(
                item.value,
                array['content_brane_id', 'content_version_brane_id', 'text']
            ), false)
            and jsonb_typeof(item.value -> 'content_brane_id') = 'string'
            and coalesce(branespace_erp_private.is_core_unpadded_string(
                item.value ->> 'content_brane_id', 255
            ), false)
            and jsonb_typeof(item.value -> 'content_version_brane_id') = 'string'
            and coalesce(branespace_erp_private.is_core_unpadded_string(
                item.value ->> 'content_version_brane_id', 255
            ), false)
            and jsonb_typeof(item.value -> 'text') = 'string'
            and nullif(item.value ->> 'text', '') is not null
            and char_length(item.value ->> 'text') <= 32768
        ), false)
    into
        v_query_item_count,
        v_query_item_identity_count,
        v_query_material_bytes,
        v_query_items_valid
    from jsonb_array_elements(v_query -> 'items') as item(value);
    if not v_query_items_valid
       or v_query_item_identity_count <> v_query_item_count
       or v_query_material_bytes > 65536
    then
        raise exception using errcode = '22023', message = 'ERP relevance query material is invalid';
    end if;

    if not coalesce(branespace_erp_private.has_exact_keys(
        v_route -> 'source_runtime', array['kind', 'artifact_digest']
    ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_route -> 'settings', array['kind', 'revision']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_route -> 'connection', array['kind', 'binding_digest']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_route -> 'query_space', array['kind']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_route -> 'destination', array['destination_id', 'egress_class']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_route -> 'ranking',
           array[
               'algorithm_id', 'algorithm_digest', 'index_generation',
               'ranking_space_id', 'ranking_space_digest', 'rerank_rule_digest'
           ]
       ), false)
       or v_route ->> 'route_kind' is distinct from 'authority_local_provider'
       or v_route ->> 'source_plugin_id' is distinct from 'ai.branespace.erp.simple'
       or v_route ->> 'source_plugin_version' is distinct from '0.2.0'
       or not coalesce(((v_route ->> 'source_manifest_digest') collate "C")
           ~ '^sha256:[0-9a-f]{64}$', false)
       or v_route -> 'source_runtime' ->> 'kind' is distinct from 'artifact'
       or not coalesce(
           ((v_route -> 'source_runtime' ->> 'artifact_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_route ->> 'authority_kind' is distinct from 'external_provider'
       or v_route ->> 'authority_mode_id' is distinct from 'supabase'
       or v_route ->> 'authority_id' is distinct from 'ai.branespace.erp.simple/supabase'
       or not coalesce(((v_route ->> 'authority_binding_digest') collate "C")
           ~ '^sha256:[0-9a-f]{64}$', false)
       or v_route -> 'settings' ->> 'kind' is distinct from 'revision'
       or jsonb_typeof(v_route -> 'settings' -> 'revision') is distinct from 'string'
       or not coalesce(branespace_erp_private.is_core_unpadded_string(
           v_route -> 'settings' ->> 'revision', 255
       ), false)
       or v_route -> 'connection' ->> 'kind' is distinct from 'bound'
       or not coalesce(
           ((v_route -> 'connection' ->> 'binding_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_route ->> 'query_mode' is distinct from 'authority_query'
       or v_route -> 'query_space' ->> 'kind' is distinct from 'provider_private'
       or v_route ->> 'provider_id'
           is distinct from 'ai.branespace.erp.simple.supabase_relevance'
       or v_route ->> 'provider_plugin_id' is distinct from 'ai.branespace.erp.simple'
       or v_route ->> 'provider_class' is distinct from 'cloud_api'
       or v_route ->> 'provider_plugin_version' is distinct from '0.2.0'
       or (v_route ->> 'provider_manifest_digest')
           is distinct from (v_route ->> 'source_manifest_digest')
       or not coalesce(
           ((v_route ->> 'provider_runtime_artifact_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
       )
       or v_route ->> 'contract_id' is distinct from 'relevance.query.v1'
       or v_route ->> 'contract_digest'
           is distinct from 'sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078'
       or not coalesce(((v_route ->> 'privacy_scope_digest') collate "C")
           ~ '^sha256:[0-9a-f]{64}$', false)
       or not coalesce(((v_route ->> 'tenant_scope_digest') collate "C")
           ~ '^sha256:[0-9a-f]{64}$', false)
       or v_route ->> 'authority_scope_schema_id'
           is distinct from 'relevance.query.authority_scope.v1'
       or not coalesce(((v_route ->> 'authority_scope_digest') collate "C")
           ~ '^sha256:[0-9a-f]{64}$', false)
       or v_route ->> 'corpus_id' is distinct from 'erp.simple.supabase.records.v1'
       or jsonb_typeof(v_route -> 'corpus_revision') is distinct from 'number'
       or v_route -> 'destination' is distinct from jsonb_build_object(
           'destination_id', 'ai.branespace.erp.simple.supabase_relevance',
           'egress_class', 'user_owned_remote'
       )
       or v_route -> 'ranking' is distinct from jsonb_build_object(
           'algorithm_id', 'erp.semantic.pgvector_hnsw_cosine.v1',
           'algorithm_digest', 'sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665',
           'index_generation', 1,
           'ranking_space_id', 'erp.semantic.gte_small_cosine.v1',
           'ranking_space_digest', 'sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5',
           'rerank_rule_digest', 'sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd'
       )
    then
        raise exception using errcode = '22023', message = 'ERP relevance route is invalid';
    end if;

    v_expected_scope := jsonb_build_object(
        'schema_version', 1,
        'caller', v_caller,
        'authority', jsonb_build_object(
            'kind', v_route ->> 'authority_kind',
            'mode_id', v_route ->> 'authority_mode_id',
            'authority_id', v_route ->> 'authority_id',
            'binding_digest', v_route ->> 'authority_binding_digest'
        ),
        'source', jsonb_build_object(
            'plugin_id', v_route ->> 'source_plugin_id',
            'plugin_version', v_route ->> 'source_plugin_version',
            'manifest_digest', v_route ->> 'source_manifest_digest',
            'runtime', v_route -> 'source_runtime'
        ),
        'settings', v_route -> 'settings',
        'connection', v_route -> 'connection',
        'provider', jsonb_build_object(
            'provider_id', v_route ->> 'provider_id',
            'plugin_id', v_route ->> 'provider_plugin_id',
            'provider_class', v_route ->> 'provider_class',
            'plugin_version', v_route ->> 'provider_plugin_version',
            'manifest_digest', v_route ->> 'provider_manifest_digest',
            'runtime_artifact_digest', v_route ->> 'provider_runtime_artifact_digest'
        ),
        'contract', jsonb_build_object(
            'contract_id', v_route ->> 'contract_id',
            'contract_digest', v_route ->> 'contract_digest'
        ),
        'corpus_id', v_route ->> 'corpus_id',
        'privacy_scope_digest', v_route ->> 'privacy_scope_digest',
        'tenant_scope_digest', v_route ->> 'tenant_scope_digest',
        'route_kind', v_route ->> 'route_kind',
        'query_mode', v_route ->> 'query_mode',
        'disclosure', jsonb_build_object(
            'class', 'query_content',
            'modality', v_query ->> 'modality',
            'material_class', v_query ->> 'material_class'
        ),
        'destination', v_route -> 'destination'
    );
    if v_scope is distinct from v_expected_scope then
        raise exception using errcode = '22023', message = 'ERP relevance authority scope is invalid';
    end if;
    v_authority_scope_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_erp_private.canonical_query_json(v_scope, true), 'utf8'),
        'sha256'
    ), 'hex');
    if v_route ->> 'authority_scope_digest' is distinct from v_authority_scope_digest then
        raise exception using errcode = '22023', message = 'ERP relevance authority scope is invalid';
    end if;

    v_route_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_erp_private.canonical_query_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.route_digest.v1',
            'route', v_route - 'route_digest'
        ), false), 'utf8'),
        'sha256'
    ), 'hex');
    if v_route ->> 'route_digest' is distinct from v_route_digest then
        raise exception using errcode = '22023', message = 'ERP relevance route digest is invalid';
    end if;

    if jsonb_array_length(p_request -> 'target_classes') not between 1 and 64 then
        raise exception using errcode = '22023', message = 'ERP relevance targets are invalid';
    end if;
    select
        count(*),
        count(distinct item.value ->> 'facet_id'),
        coalesce(bool_and(
            jsonb_typeof(item.value) = 'object'
            and coalesce(branespace_erp_private.has_exact_keys(
                item.value,
                array[
                    'source_plugin_id', 'brane_type_id', 'version_brane_type_id',
                    'facet_id', 'facet_declaration_digest'
                ]
            ), false)
            and item.value ->> 'source_plugin_id' = 'ai.branespace.erp.simple'
            and ((item.value ->> 'facet_declaration_digest') collate "C")
                ~ '^sha256:[0-9a-f]{64}$'
            and facet.facet_id is not null
        ), false)
    into v_target_count, v_target_identity_count, v_targets_valid
    from jsonb_array_elements(p_request -> 'target_classes') as item(value)
    left join branespace_erp_private.semantic_facet_declarations as facet
      on facet.facet_id = item.value ->> 'facet_id'
     and facet.facet_declaration_digest = item.value ->> 'facet_declaration_digest'
     and facet.stable_brane_type = item.value ->> 'brane_type_id'
     and facet.version_brane_type = item.value ->> 'version_brane_type_id'
     and facet.active;
    if not v_targets_valid or v_target_identity_count <> v_target_count then
        raise exception using errcode = '22023', message = 'ERP relevance targets are invalid';
    end if;

    v_request_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_erp_private.canonical_query_json(jsonb_build_object(
            'digest_protocol', 'relevance.query.request_digest.v1',
            'request', p_request - 'operation_seal'
        ), false), 'utf8'),
        'sha256'
    ), 'hex');
    v_expected_seal := jsonb_build_object(
        'schema_version', 1,
        'operation_nonce', v_seal ->> 'operation_nonce',
        'operation_id', p_request ->> 'operation_id',
        'caller_plugin_id', v_caller ->> 'plugin_id',
        'capability_name', 'relevance.query',
        'risk_class', 'high',
        'deadline_unix_ms', v_deadline_unix_ms,
        'request_digest', v_request_digest,
        'authority_scope_schema_id', 'relevance.query.authority_scope.v1',
        'authority_scope_digest', v_authority_scope_digest,
        'route_digest', v_route_digest
    );
    if v_seal is distinct from v_expected_seal then
        raise exception using errcode = '22023', message = 'ERP relevance operation seal is invalid';
    end if;

    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    if v_requested_revision <> v_corpus_revision then
        raise exception using errcode = '55000', message = 'ERP relevance corpus changed';
    end if;
    select * into strict v_generation
    from branespace_erp_private.semantic_index_generations as generation
    where generation.generation = 1;
    if v_generation.worker_last_seen_at is null
       or v_generation.worker_last_seen_at < current_timestamp - interval '5 minutes'
       or v_generation.state = 'unavailable'
    then
        raise exception using errcode = '55000', message = 'ERP relevance is unavailable';
    end if;

    v_server_request_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_erp_private.canonical_query_json(jsonb_build_object(
            'digest_protocol', 'semantic.query.preflight.server_request_digest.v1',
            'request', p_request
        ), false), 'utf8'),
        'sha256'
    ), 'hex');
    v_receipt := jsonb_build_object(
        'schema_id', 'erp.semantic.query.preflight.receipt.v1',
        'schema_version', 1,
        'operation_id', p_request ->> 'operation_id',
        'request_digest', v_request_digest,
        'operation_route_digest', v_route_digest,
        'authority_scope_digest', v_authority_scope_digest,
        'deadline_unix_ms', v_deadline_unix_ms,
        'corpus_revision', v_corpus_revision,
        'server_request_digest', v_server_request_digest
    );
    v_preflight_receipt_digest := 'sha256:' || encode(extensions.digest(
        convert_to(branespace_erp_private.canonical_query_json(jsonb_build_object(
            'digest_protocol', 'semantic.query.preflight.receipt_digest.v1',
            'receipt', v_receipt
        ), false), 'utf8'),
        'sha256'
    ), 'hex');
    return v_receipt || jsonb_build_object(
        'preflight_receipt_digest', v_preflight_receipt_digest
    );
end
$function$;

create or replace function branespace_erp_api.preflight_semantic_relevance(
    p_request jsonb
) returns jsonb
language plpgsql
stable
security definer
set search_path = pg_catalog
as $function$
begin
    return branespace_erp_private.semantic_query_preflight_receipt(p_request);
end
$function$;

create or replace function branespace_erp_api.semantic_relevance_readiness(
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
    v_generation branespace_erp_private.semantic_index_generations%rowtype;
    v_corpus_revision bigint;
    v_deadline_unix_ms bigint;
    v_state text;
    v_coverage text;
    v_freshness text;
begin
    if p_request is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or not coalesce(branespace_erp_private.has_exact_keys(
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
       or p_request ->> 'operation_id' is null
       or p_request ->> 'operation_nonce' is null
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
        raise exception using errcode = '22023', message = 'ERP relevance readiness is invalid';
    end if;
    begin
        perform (p_request ->> 'operation_id')::uuid;
        perform (p_request ->> 'operation_nonce')::uuid;
        v_deadline_unix_ms := (p_request ->> 'deadline_unix_ms')::bigint;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using errcode = '22023', message = 'ERP relevance readiness is invalid';
    end;
    if v_deadline_unix_ms not between 1 and 9007199254740991
       or v_deadline_unix_ms <= floor(extract(epoch from clock_timestamp()) * 1000)::bigint
    then
        raise exception using errcode = '57014', message = 'ERP relevance readiness expired';
    end if;

    v_scope := p_request -> 'authority_scope';
    if not coalesce(branespace_erp_private.has_exact_keys(
        v_scope,
        array[
            'schema_version', 'caller', 'authority', 'source', 'settings', 'connection',
            'provider', 'contract', 'corpus_id', 'privacy_scope_digest',
            'tenant_scope_digest', 'route_kind', 'query_mode', 'disclosure', 'destination'
        ]
    ), false)
       or v_scope -> 'schema_version' is distinct from '1'::jsonb
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'caller', array['plugin_id', 'purpose_id']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'authority', array['kind', 'mode_id', 'authority_id', 'binding_digest']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'source', array['plugin_id', 'plugin_version', 'manifest_digest', 'runtime']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'source' -> 'runtime', array['kind', 'artifact_digest']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'settings', array['kind', 'revision']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'connection', array['kind', 'binding_digest']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'provider',
           array[
               'provider_id', 'plugin_id', 'provider_class', 'plugin_version',
               'manifest_digest', 'runtime_artifact_digest'
           ]
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'contract', array['contract_id', 'contract_digest']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'disclosure', array['class', 'modality', 'material_class']
       ), false)
       or not coalesce(branespace_erp_private.has_exact_keys(
           v_scope -> 'destination', array['destination_id', 'egress_class']
       ), false)
       or nullif(v_scope -> 'caller' ->> 'plugin_id', '') is null
       or nullif(v_scope -> 'caller' ->> 'purpose_id', '') is null
    then
        raise exception using errcode = '22023', message = 'ERP relevance readiness scope is invalid';
    end if;
    v_authority := v_scope -> 'authority';
    v_source := v_scope -> 'source';
    v_provider := v_scope -> 'provider';
    if v_authority ->> 'kind' is distinct from 'external_provider'
       or v_authority ->> 'mode_id' is distinct from 'supabase'
       or v_authority ->> 'authority_id' is distinct from 'ai.branespace.erp.simple/supabase'
       or not coalesce(
           ((v_authority ->> 'binding_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$',
           false
       )
       or v_source ->> 'plugin_id' is distinct from 'ai.branespace.erp.simple'
       or v_source ->> 'plugin_version' is distinct from '0.2.0'
       or not coalesce(
           ((v_source ->> 'manifest_digest') collate "C")
               ~ '^sha256:[0-9a-f]{64}$', false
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
           is distinct from 'ai.branespace.erp.simple.supabase_relevance'
       or v_provider ->> 'plugin_id' is distinct from 'ai.branespace.erp.simple'
       or v_provider ->> 'provider_class' is distinct from 'cloud_api'
       or v_provider ->> 'plugin_version' is distinct from '0.2.0'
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
       or v_scope ->> 'corpus_id' is distinct from 'erp.simple.supabase.records.v1'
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
           'destination_id', 'ai.branespace.erp.simple.supabase_relevance',
           'egress_class', 'user_owned_remote'
       )
    then
        raise exception using errcode = '22023', message = 'ERP relevance readiness scope is invalid';
    end if;

    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    select * into strict v_generation
    from branespace_erp_private.semantic_index_generations as generation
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
        'authority_id', 'ai.branespace.erp.simple/supabase',
        'corpus_id', v_generation.corpus_id,
        'provider_id', 'ai.branespace.erp.simple.supabase_relevance',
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

drop function if exists branespace_erp_api.query_semantic_relevance(jsonb, jsonb);

create or replace function branespace_erp_api.query_semantic_relevance(
    p_request jsonb,
    p_query_embedding jsonb,
    p_preflight_receipt jsonb
) returns jsonb
language plpgsql
stable
security definer
set search_path = pg_catalog
set hnsw.ef_search = 100
as $function$
declare
    v_route jsonb;
    v_generation branespace_erp_private.semantic_index_generations%rowtype;
    v_corpus_revision bigint;
    v_requested_revision bigint;
    v_max_results integer;
    v_query extensions.vector(384);
    v_claims jsonb := '[]'::jsonb;
    v_state text;
    v_coverage text;
    v_freshness text;
    v_target_count integer;
    v_expected_preflight_receipt jsonb;
begin
    v_expected_preflight_receipt :=
        branespace_erp_private.semantic_query_preflight_receipt(p_request);
    if p_preflight_receipt is distinct from v_expected_preflight_receipt then
        raise exception using
            errcode = '22023',
            message = 'ERP relevance preflight receipt is invalid';
    end if;
    if p_request is null
       or p_query_embedding is null
       or p_preflight_receipt is null
       or jsonb_typeof(p_request) is distinct from 'object'
       or p_request ->> 'schema_id' is distinct from 'relevance.query.request.v1'
       or p_request -> 'schema_version' is distinct from '1'::jsonb
       or jsonb_typeof(p_request -> 'route') is distinct from 'object'
       or jsonb_typeof(p_request -> 'target_classes') is distinct from 'array'
       or jsonb_typeof(p_request -> 'max_results') is distinct from 'number'
       or jsonb_typeof(p_query_embedding) is distinct from 'array'
    then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end if;
    if jsonb_array_length(p_request -> 'target_classes') not between 1 and 64
       or jsonb_array_length(p_query_embedding) <> 384
    then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end if;
    begin
        v_max_results := (p_request ->> 'max_results')::integer;
        v_query := p_query_embedding::text::extensions.vector(384);
    exception when invalid_text_representation or numeric_value_out_of_range or data_exception then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end;
    if v_max_results is null or v_max_results not between 1 and 256 then
        raise exception using errcode = '22023', message = 'ERP relevance query is invalid';
    end if;
    v_route := p_request -> 'route';
    begin
        v_requested_revision := (v_route ->> 'corpus_revision')::bigint;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using errcode = '22023', message = 'ERP relevance route is invalid';
    end;
    if v_requested_revision is null
       or v_requested_revision not between 1 and 9007199254740991
       or v_route ->> 'route_kind' is distinct from 'authority_local_provider'
       or v_route ->> 'source_plugin_id' is distinct from 'ai.branespace.erp.simple'
       or v_route ->> 'authority_kind' is distinct from 'external_provider'
       or v_route ->> 'authority_mode_id' is distinct from 'supabase'
       or v_route ->> 'authority_id' is distinct from 'ai.branespace.erp.simple/supabase'
       or v_route ->> 'query_mode' is distinct from 'authority_query'
       or v_route ->> 'provider_id'
           is distinct from 'ai.branespace.erp.simple.supabase_relevance'
       or v_route ->> 'provider_plugin_id' is distinct from 'ai.branespace.erp.simple'
       or v_route ->> 'provider_class' is distinct from 'cloud_api'
       or v_route ->> 'contract_id' is distinct from 'relevance.query.v1'
       or v_route ->> 'contract_digest'
           is distinct from 'sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078'
       or v_route ->> 'corpus_id' is distinct from 'erp.simple.supabase.records.v1'
       or v_route -> 'ranking' is distinct from jsonb_build_object(
           'algorithm_id', 'erp.semantic.pgvector_hnsw_cosine.v1',
           'algorithm_digest', 'sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665',
           'index_generation', 1,
           'ranking_space_id', 'erp.semantic.gte_small_cosine.v1',
           'ranking_space_digest', 'sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5',
           'rerank_rule_digest', 'sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd'
       )
    then
        raise exception using errcode = '22023', message = 'ERP relevance route is invalid';
    end if;
    select count(*) into v_target_count
    from jsonb_array_elements(p_request -> 'target_classes') as item
    join branespace_erp_private.semantic_facet_declarations as facet
      on facet.facet_id = item ->> 'facet_id'
     and facet.facet_declaration_digest = item ->> 'facet_declaration_digest'
     and facet.stable_brane_type = item ->> 'brane_type_id'
     and facet.version_brane_type = item ->> 'version_brane_type_id'
     and facet.active
    where item ->> 'source_plugin_id' = 'ai.branespace.erp.simple';
    if v_target_count <> jsonb_array_length(p_request -> 'target_classes') then
        raise exception using errcode = '22023', message = 'ERP relevance targets are invalid';
    end if;
    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    if v_requested_revision <> v_corpus_revision then
        raise exception using errcode = '55000', message = 'ERP relevance corpus changed';
    end if;
    select * into strict v_generation
    from branespace_erp_private.semantic_index_generations as generation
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
            where item ->> 'source_plugin_id' = 'ai.branespace.erp.simple'
        ), ann_candidates as materialized (
            select
                embedding.*,
                embedding.embedding operator(extensions.<=>) v_query as distance
            from branespace_erp_private.semantic_embeddings as embedding
            join requested_facets as requested on requested.facet_id = embedding.facet_id
            join branespace_erp_private.semantic_facet_declarations as facet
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
            join branespace_erp_private.domain_record_current as current_record
              on current_record.record_id = candidate.record_id
             and current_record.record_type_id = candidate.record_type_id
             and current_record.declaration_digest = candidate.record_declaration_digest
             and current_record.current_version_brane_id = candidate.version_brane_id
             and current_record.lifecycle_state = 'active'
            join branespace_erp_private.semantic_facet_declarations as facet
              on facet.facet_id = candidate.facet_id
            order by candidate.distance,
                     candidate.facet_id collate "C",
                     candidate.record_id,
                     candidate.version_brane_id
            limit v_max_results
        ), claims as (
            select
                jsonb_build_object(
                    'authority_id', 'ai.branespace.erp.simple/supabase',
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
                        'source_plugin_id', 'ai.branespace.erp.simple',
                        'facet_id', claim.facet_id,
                        'facet_declaration_digest', claim.facet_declaration_digest
                    ),
                    'presentable_parent', claim.brane_ref,
                    'source_lineage', jsonb_build_array(jsonb_build_object(
                        'relation_type_id', claim.has_version_relation_type,
                        'source', claim.brane_ref
                    )),
                    'evidence', jsonb_build_object(
                        'evidence_type_id', 'erp.semantic.pgvector_hnsw.evidence.v1',
                        'evidence_digest', 'sha256:' || encode(extensions.digest(
                            convert_to(
                                'erp.semantic.evidence.v1|' || claim.generation::text || '|'
                                || claim.record_id::text || '|' || claim.version_brane_id::text
                                || '|' || claim.facet_id || '|' || claim.material_digest,
                                'utf8'
                            ),
                            'sha256'
                        ), 'hex')
                    ),
                    'basis', jsonb_build_object(
                        'provider_id', 'ai.branespace.erp.simple.supabase_relevance',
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
                        'value', branespace_erp_private.canonical_decimal(1.0 - claim.distance),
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
            'authority_id', 'ai.branespace.erp.simple/supabase',
            'provider_id', 'ai.branespace.erp.simple.supabase_relevance',
            'provider_plugin_id', 'ai.branespace.erp.simple',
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

alter table branespace_erp_private.semantic_facet_declarations enable row level security;
alter table branespace_erp_private.semantic_facet_declarations force row level security;
alter table branespace_erp_private.semantic_index_generations enable row level security;
alter table branespace_erp_private.semantic_index_generations force row level security;
alter table branespace_erp_private.semantic_embedding_work enable row level security;
alter table branespace_erp_private.semantic_embedding_work force row level security;
alter table branespace_erp_private.semantic_embeddings enable row level security;
alter table branespace_erp_private.semantic_embeddings force row level security;

revoke all on all tables in schema branespace_erp_private from public, anon, authenticated;
revoke all on all functions in schema branespace_erp_private from public, anon, authenticated;
revoke all on all functions in schema branespace_erp_api from public, anon, authenticated;
revoke all on branespace_erp_private.semantic_facet_declarations from service_role;
revoke all on branespace_erp_private.semantic_index_generations from service_role;
revoke all on branespace_erp_private.semantic_embedding_work from service_role;
revoke all on branespace_erp_private.semantic_embeddings from service_role;
revoke all on function branespace_erp_private.enqueue_semantic_record() from service_role;
revoke all on function branespace_erp_private.advance_semantic_checkpoint(integer)
    from service_role;
revoke all on function branespace_erp_private.canonical_decimal(double precision)
    from service_role;
revoke all on function branespace_erp_private.canonical_query_json(jsonb, boolean)
    from service_role;
revoke all on function branespace_erp_private.is_core_unpadded_string(text, integer)
    from service_role;
revoke all on function branespace_erp_private.semantic_query_preflight_receipt(jsonb)
    from service_role;
revoke all on function branespace_erp_api.claim_semantic_work(uuid, integer)
    from service_role;
revoke all on function branespace_erp_api.begin_semantic_effect(jsonb) from service_role;
revoke all on function branespace_erp_api.complete_semantic_work(jsonb) from service_role;
revoke all on function branespace_erp_api.mark_semantic_effect_unresolved(jsonb)
    from service_role;
revoke all on function branespace_erp_api.fail_semantic_work(jsonb) from service_role;
revoke all on function branespace_erp_api.semantic_relevance_readiness(jsonb)
    from service_role;
revoke all on function branespace_erp_api.preflight_semantic_relevance(jsonb)
    from service_role;
revoke all on function branespace_erp_api.query_semantic_relevance(jsonb, jsonb, jsonb)
    from service_role;

alter function branespace_erp_private.enqueue_semantic_record() owner to postgres;
alter function branespace_erp_api.claim_semantic_work(uuid, integer) owner to postgres;
alter function branespace_erp_api.begin_semantic_effect(jsonb) owner to postgres;
alter function branespace_erp_api.complete_semantic_work(jsonb) owner to postgres;
alter function branespace_erp_api.mark_semantic_effect_unresolved(jsonb) owner to postgres;
alter function branespace_erp_api.fail_semantic_work(jsonb) owner to postgres;
alter function branespace_erp_api.semantic_relevance_readiness(jsonb) owner to postgres;
alter function branespace_erp_api.preflight_semantic_relevance(jsonb) owner to postgres;
alter function branespace_erp_api.query_semantic_relevance(jsonb, jsonb, jsonb) owner to postgres;

grant execute on function branespace_erp_api.claim_semantic_work(uuid, integer)
    to service_role;
grant execute on function branespace_erp_api.begin_semantic_effect(jsonb)
    to service_role;
grant execute on function branespace_erp_api.complete_semantic_work(jsonb)
    to service_role;
grant execute on function branespace_erp_api.mark_semantic_effect_unresolved(jsonb)
    to service_role;
grant execute on function branespace_erp_api.fail_semantic_work(jsonb)
    to service_role;
grant execute on function branespace_erp_api.semantic_relevance_readiness(jsonb)
    to service_role;
grant execute on function branespace_erp_api.preflight_semantic_relevance(jsonb)
    to service_role;
grant execute on function branespace_erp_api.query_semantic_relevance(jsonb, jsonb, jsonb)
    to service_role;

notify pgrst, 'reload schema';

commit;
