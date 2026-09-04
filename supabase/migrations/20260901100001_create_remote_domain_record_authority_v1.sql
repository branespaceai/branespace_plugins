-- ERP-owned Supabase remote authority for Branespace domain records.
--
-- This migration is deliberately provider-local.  It exposes six closed,
-- fenced RPCs through branespace_erp_api and keeps every durable table in the
-- private schema.  The browser never receives the service credential and does
-- not address these RPCs directly.

begin;

create extension if not exists pgcrypto with schema extensions;

create schema if not exists branespace_erp_private;
create schema if not exists branespace_erp_api;

create table if not exists branespace_erp_private.authority_metadata (
    singleton boolean primary key default true check (singleton),
    schema_version integer not null check (schema_version = 1),
    contract_id text not null,
    contract_digest text not null check (contract_digest ~ '^sha256:[0-9a-f]{64}$'),
    plugin_id text not null,
    plugin_version text not null,
    authority_declaration_digest text not null
        check (authority_declaration_digest ~ '^sha256:[0-9a-f]{64}$'),
    record_declaration_set_digest text not null
        check (record_declaration_set_digest ~ '^sha256:[0-9a-f]{64}$'),
    corpus_revision bigint not null
        check (corpus_revision between 1 and 9007199254740991),
    latest_source_sequence bigint not null
        check (latest_source_sequence between 0 and 9007199254740991)
);

create table if not exists branespace_erp_private.domain_record_declarations (
    record_type_id text not null,
    declaration_digest text not null
        check (declaration_digest ~ '^sha256:[0-9a-f]{64}$'),
    record_schema_id text not null,
    active boolean not null default true,
    primary key (record_type_id, declaration_digest)
);

create unique index if not exists domain_record_declarations_one_active_type
    on branespace_erp_private.domain_record_declarations (record_type_id)
    where active;

create table if not exists branespace_erp_private.domain_record_reference_declarations (
    source_record_type_id text not null,
    source_declaration_digest text not null,
    field_name text not null,
    target_record_type_id text not null,
    target_declaration_digest text not null,
    relation_type_id text not null,
    primary key (source_record_type_id, source_declaration_digest, field_name),
    foreign key (source_record_type_id, source_declaration_digest)
        references branespace_erp_private.domain_record_declarations
            (record_type_id, declaration_digest),
    foreign key (target_record_type_id, target_declaration_digest)
        references branespace_erp_private.domain_record_declarations
            (record_type_id, declaration_digest)
);

create table if not exists branespace_erp_private.domain_record_versions (
    version_brane_id uuid primary key,
    record_id uuid not null,
    record_type_id text not null,
    declaration_digest text not null,
    revision bigint not null check (revision between 1 and 9007199254740991),
    content_digest text not null check (content_digest ~ '^sha256:[0-9a-f]{64}$'),
    lifecycle_state text not null check (lifecycle_state = 'active'),
    document_json text not null,
    document jsonb not null,
    action_id uuid not null,
    changed_sequence bigint not null
        check (changed_sequence between 1 and 9007199254740991),
    changed_at timestamptz not null,
    unique (record_id, revision),
    unique (
        version_brane_id,
        record_id,
        record_type_id,
        declaration_digest,
        revision
    ),
    foreign key (record_type_id, declaration_digest)
        references branespace_erp_private.domain_record_declarations
            (record_type_id, declaration_digest)
);

create table if not exists branespace_erp_private.domain_record_current (
    record_id uuid primary key,
    record_type_id text not null,
    declaration_digest text not null,
    revision bigint not null check (revision between 1 and 9007199254740991),
    current_version_brane_id uuid not null,
    content_digest text not null check (content_digest ~ '^sha256:[0-9a-f]{64}$'),
    lifecycle_state text not null check (lifecycle_state in ('active', 'tombstoned')),
    document_json text,
    document jsonb,
    created_sequence bigint not null
        check (created_sequence between 1 and 9007199254740991),
    created_at timestamptz not null,
    changed_sequence bigint not null
        check (changed_sequence between 1 and 9007199254740991),
    changed_at timestamptz not null,
    check (changed_sequence >= created_sequence),
    check (
        (lifecycle_state = 'active' and document_json is not null and document is not null)
        or
        (lifecycle_state = 'tombstoned' and document_json is null and document is null)
    ),
    unique (record_id, record_type_id, declaration_digest),
    foreign key (record_type_id, declaration_digest)
        references branespace_erp_private.domain_record_declarations
            (record_type_id, declaration_digest),
    foreign key (
        current_version_brane_id,
        record_id,
        record_type_id,
        declaration_digest,
        revision
    ) references branespace_erp_private.domain_record_versions (
        version_brane_id,
        record_id,
        record_type_id,
        declaration_digest,
        revision
    ) deferrable initially deferred
);

create index if not exists domain_record_current_query_order
    on branespace_erp_private.domain_record_current
        (record_type_id, declaration_digest, lifecycle_state, changed_sequence desc, record_id);

create index if not exists domain_record_current_semantic_order
    on branespace_erp_private.domain_record_current
        (lifecycle_state, changed_sequence desc, record_type_id, record_id);

create table if not exists branespace_erp_private.domain_record_version_references (
    version_brane_id uuid not null,
    field_name text not null,
    target_record_id uuid not null,
    target_record_type_id text not null,
    target_declaration_digest text not null,
    relation_type_id text not null,
    primary key (version_brane_id, field_name),
    foreign key (version_brane_id)
        references branespace_erp_private.domain_record_versions (version_brane_id),
    foreign key (target_record_id, target_record_type_id, target_declaration_digest)
        references branespace_erp_private.domain_record_current
            (record_id, record_type_id, declaration_digest)
);

create table if not exists branespace_erp_private.domain_record_lifecycle_facts (
    fact_id uuid primary key,
    record_id uuid not null,
    version_brane_id uuid not null,
    action_id uuid not null,
    fact_type text not null check (fact_type in ('created', 'replaced', 'tombstoned')),
    source_sequence bigint not null
        check (source_sequence between 1 and 9007199254740991),
    occurred_at timestamptz not null,
    unique (record_id, source_sequence),
    foreign key (version_brane_id)
        references branespace_erp_private.domain_record_versions (version_brane_id)
);

create table if not exists branespace_erp_private.domain_record_command_outcomes (
    action_id uuid primary key,
    request_digest text not null check (request_digest ~ '^sha256:[0-9a-f]{64}$'),
    operation text not null check (operation in ('create', 'replace', 'tombstone')),
    record_type_id text not null,
    declaration_digest text not null,
    outcome_state text not null check (outcome_state in ('pending', 'completed', 'failed')),
    result_state text,
    result_record_id uuid,
    result_version_brane_id uuid,
    result_corpus_revision bigint
        check (result_corpus_revision between 1 and 9007199254740991),
    completed_at timestamptz,
    check (
        (
            outcome_state = 'pending'
            and result_state is null
            and result_corpus_revision is null
            and completed_at is null
        )
        or
        (
            outcome_state in ('completed', 'failed')
            and result_state is not null
            and result_corpus_revision is not null
            and completed_at is not null
        )
    ),
    check (
        result_state not in ('created', 'updated', 'tombstoned')
        or result_version_brane_id is not null
    ),
    foreign key (record_type_id, declaration_digest)
        references branespace_erp_private.domain_record_declarations
            (record_type_id, declaration_digest),
    foreign key (result_version_brane_id)
        references branespace_erp_private.domain_record_versions (version_brane_id)
        deferrable initially deferred
);

-- A prior exact application leaves every private table FORCE RLS with no
-- policies.  The explicitly privileged migration owner temporarily removes
-- that owner restriction inside this transaction so the exact idempotent
-- seeds can be checked again.  Any failure rolls this DDL back; the final
-- statements below always restore FORCE RLS before commit.
alter table branespace_erp_private.authority_metadata no force row level security;
alter table branespace_erp_private.authority_metadata disable row level security;
alter table branespace_erp_private.domain_record_declarations no force row level security;
alter table branespace_erp_private.domain_record_declarations disable row level security;
alter table branespace_erp_private.domain_record_reference_declarations
    no force row level security;
alter table branespace_erp_private.domain_record_reference_declarations
    disable row level security;
alter table branespace_erp_private.domain_record_versions no force row level security;
alter table branespace_erp_private.domain_record_versions disable row level security;
alter table branespace_erp_private.domain_record_current no force row level security;
alter table branespace_erp_private.domain_record_current disable row level security;
alter table branespace_erp_private.domain_record_version_references
    no force row level security;
alter table branespace_erp_private.domain_record_version_references
    disable row level security;
alter table branespace_erp_private.domain_record_lifecycle_facts no force row level security;
alter table branespace_erp_private.domain_record_lifecycle_facts disable row level security;
alter table branespace_erp_private.domain_record_command_outcomes no force row level security;
alter table branespace_erp_private.domain_record_command_outcomes disable row level security;

insert into branespace_erp_private.authority_metadata (
    singleton,
    schema_version,
    contract_id,
    contract_digest,
    plugin_id,
    plugin_version,
    authority_declaration_digest,
    record_declaration_set_digest,
    corpus_revision,
    latest_source_sequence
) values (
    true,
    1,
    'domain.records.external_authority.v1',
    'sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8',
    'ai.branespace.erp.simple',
    '0.1.0',
    'sha256:ab2c7a40021b5291f1f6579a19eeebe12db3f3115e1988d524ba9f642e0fb7ca',
    'sha256:38dba4d1ccf347d6bddd21dd0924af7dd969ebb5d06fd1bbac54a640794d3979',
    1,
    0
) on conflict (singleton) do nothing;

insert into branespace_erp_private.domain_record_declarations (
    record_type_id, declaration_digest, record_schema_id, active
) values
    (
        'erp.business_partner.v1',
        'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f',
        'erp.business_partner.record.v1',
        true
    ),
    (
        'erp.invoice.v1',
        'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96',
        'erp.invoice.record.v1',
        true
    ),
    (
        'erp.item.v1',
        'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9',
        'erp.item.record.v1',
        true
    ),
    (
        'erp.order.v1',
        'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656',
        'erp.order.record.v1',
        true
    ),
    (
        'erp.order_line.v1',
        'sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d',
        'erp.order_line.record.v1',
        true
    ),
    (
        'erp.payment.v1',
        'sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5',
        'erp.payment.record.v1',
        true
    ),
    (
        'erp.stock_position.v1',
        'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f',
        'erp.stock_position.record.v1',
        true
    ),
    (
        'erp.warehouse.v1',
        'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9',
        'erp.warehouse.record.v1',
        true
    )
on conflict (record_type_id, declaration_digest) do nothing;

insert into branespace_erp_private.domain_record_reference_declarations (
    source_record_type_id,
    source_declaration_digest,
    field_name,
    target_record_type_id,
    target_declaration_digest,
    relation_type_id
) values
    (
        'erp.invoice.v1',
        'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96',
        'order_id',
        'erp.order.v1',
        'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656',
        'erp.invoice.version.has_order'
    ),
    (
        'erp.invoice.v1',
        'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96',
        'partner_id',
        'erp.business_partner.v1',
        'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f',
        'erp.invoice.version.has_business_partner'
    ),
    (
        'erp.order.v1',
        'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656',
        'partner_id',
        'erp.business_partner.v1',
        'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f',
        'erp.order.version.has_business_partner'
    ),
    (
        'erp.order_line.v1',
        'sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d',
        'item_id',
        'erp.item.v1',
        'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9',
        'erp.order_line.version.has_item'
    ),
    (
        'erp.order_line.v1',
        'sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d',
        'order_id',
        'erp.order.v1',
        'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656',
        'erp.order_line.version.has_order'
    ),
    (
        'erp.order_line.v1',
        'sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d',
        'warehouse_id',
        'erp.warehouse.v1',
        'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9',
        'erp.order_line.version.has_warehouse'
    ),
    (
        'erp.payment.v1',
        'sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5',
        'invoice_id',
        'erp.invoice.v1',
        'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96',
        'erp.payment.version.has_invoice'
    ),
    (
        'erp.stock_position.v1',
        'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f',
        'item_id',
        'erp.item.v1',
        'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9',
        'erp.stock_position.version.has_item'
    ),
    (
        'erp.stock_position.v1',
        'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f',
        'warehouse_id',
        'erp.warehouse.v1',
        'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9',
        'erp.stock_position.version.has_warehouse'
    )
on conflict (
    source_record_type_id,
    source_declaration_digest,
    field_name
) do nothing;

do $migration_fence$
declare
    v_metadata branespace_erp_private.authority_metadata%rowtype;
    v_declaration_count integer;
    v_reference_count integer;
    v_reference_bundle jsonb;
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
            message = 'ERP remote authority metadata is incompatible';
    end if;

    select count(*) into v_declaration_count
    from branespace_erp_private.domain_record_declarations;
    select count(*) into v_reference_count
    from branespace_erp_private.domain_record_reference_declarations;
    if v_declaration_count <> 8 or v_reference_count <> 9 then
        raise exception using
            errcode = '55000',
            message = 'ERP remote authority declarations are incompatible';
    end if;
    if not exists (
        select 1 from branespace_erp_private.domain_record_declarations
        where record_type_id = 'erp.business_partner.v1'
          and declaration_digest = 'sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f'
          and record_schema_id = 'erp.business_partner.record.v1' and active
    ) or not exists (
        select 1 from branespace_erp_private.domain_record_declarations
        where record_type_id = 'erp.invoice.v1'
          and declaration_digest = 'sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96'
          and record_schema_id = 'erp.invoice.record.v1' and active
    ) or not exists (
        select 1 from branespace_erp_private.domain_record_declarations
        where record_type_id = 'erp.item.v1'
          and declaration_digest = 'sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9'
          and record_schema_id = 'erp.item.record.v1' and active
    ) or not exists (
        select 1 from branespace_erp_private.domain_record_declarations
        where record_type_id = 'erp.order.v1'
          and declaration_digest = 'sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656'
          and record_schema_id = 'erp.order.record.v1' and active
    ) or not exists (
        select 1 from branespace_erp_private.domain_record_declarations
        where record_type_id = 'erp.order_line.v1'
          and declaration_digest = 'sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d'
          and record_schema_id = 'erp.order_line.record.v1' and active
    ) or not exists (
        select 1 from branespace_erp_private.domain_record_declarations
        where record_type_id = 'erp.payment.v1'
          and declaration_digest = 'sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5'
          and record_schema_id = 'erp.payment.record.v1' and active
    ) or not exists (
        select 1 from branespace_erp_private.domain_record_declarations
        where record_type_id = 'erp.stock_position.v1'
          and declaration_digest = 'sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f'
          and record_schema_id = 'erp.stock_position.record.v1' and active
    ) or not exists (
        select 1 from branespace_erp_private.domain_record_declarations
        where record_type_id = 'erp.warehouse.v1'
          and declaration_digest = 'sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9'
          and record_schema_id = 'erp.warehouse.record.v1' and active
    ) then
        raise exception using
            errcode = '55000',
            message = 'ERP remote authority record declarations are incompatible';
    end if;
    -- Contract identity is defined by locale-independent UTF-8 byte ordering,
    -- never by the database's configured linguistic collation.
    select jsonb_agg(
        jsonb_build_array(
            reference.source_record_type_id,
            reference.source_declaration_digest,
            reference.field_name,
            reference.target_record_type_id,
            reference.target_declaration_digest,
            reference.relation_type_id
        ) order by
            reference.source_record_type_id collate "C",
            reference.field_name collate "C"
    ) into v_reference_bundle
    from branespace_erp_private.domain_record_reference_declarations as reference;
    if v_reference_bundle <> $expected_references$
        [
          ["erp.invoice.v1","sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96","order_id","erp.order.v1","sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656","erp.invoice.version.has_order"],
          ["erp.invoice.v1","sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96","partner_id","erp.business_partner.v1","sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f","erp.invoice.version.has_business_partner"],
          ["erp.order.v1","sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656","partner_id","erp.business_partner.v1","sha256:98e12d191cd6ae1dad63ad07ac918732bf09d0fe977d4e66753839745cfb8b4f","erp.order.version.has_business_partner"],
          ["erp.order_line.v1","sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d","item_id","erp.item.v1","sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9","erp.order_line.version.has_item"],
          ["erp.order_line.v1","sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d","order_id","erp.order.v1","sha256:ec34db81422369534ed11b1bd1784aaadc29dd9d273d9917eac27f185ca01656","erp.order_line.version.has_order"],
          ["erp.order_line.v1","sha256:d0517d76333653f1f902c9a4362ba6083efa402bf930bd923cad5e75bc67a26d","warehouse_id","erp.warehouse.v1","sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9","erp.order_line.version.has_warehouse"],
          ["erp.payment.v1","sha256:808a9473dfa751ff2064d4b2ec8d1dcc9552e25f12ba0ed31d76da6683a5c4a5","invoice_id","erp.invoice.v1","sha256:fb94595278deb3095677b829f63b08aa126078cdc04cc2af35b06f9686681d96","erp.payment.version.has_invoice"],
          ["erp.stock_position.v1","sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f","item_id","erp.item.v1","sha256:e3731bf7c15bf737430fa91d9f0753565bfdaf571770ee9643fcf132da4475c9","erp.stock_position.version.has_item"],
          ["erp.stock_position.v1","sha256:2ae7b8a21c2ae7f7cb3c08ade0d974937489c8141863de4922efd1075b62745f","warehouse_id","erp.warehouse.v1","sha256:e77b46b15e14e059d6dd9e97803d684b9d253e80a8af4cd5b496f0b8f3e967c9","erp.stock_position.version.has_warehouse"]
        ]
        $expected_references$::jsonb
    then
        raise exception using
            errcode = '55000',
            message = 'ERP remote authority reference declarations are incompatible';
    end if;
end
$migration_fence$;

create or replace function branespace_erp_private.has_exact_keys(
    p_value jsonb,
    p_keys text[]
) returns boolean
language sql
immutable
strict
set search_path = pg_catalog
as $function$
    select jsonb_typeof(p_value) = 'object'
       and (select count(*) from jsonb_object_keys(p_value)) = cardinality(p_keys)
       and not exists (
           select 1
           from jsonb_object_keys(p_value) as supplied(key)
           where not (supplied.key = any (p_keys))
       )
$function$;

create or replace function branespace_erp_private.provider_trace()
returns jsonb
language sql
immutable
set search_path = pg_catalog
as $function$
    select jsonb_build_object(
        'provider_id', 'ai.branespace.erp.simple.supabase',
        'provider_plugin_id', 'ai.branespace.erp.simple',
        'request_schema', 'domain.records.external_authority.request.v1',
        'response_schema', 'domain.records.external_authority.response.v1'
    )
$function$;

create or replace function branespace_erp_private.utc_text(p_value timestamptz)
returns text
language sql
immutable
strict
set search_path = pg_catalog
as $function$
    select to_char(
        p_value at time zone 'UTC',
        'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
    )
$function$;

create or replace function branespace_erp_private.record_content_digest(
    p_record_schema_id text,
    p_document_json text
) returns text
language sql
immutable
strict
set search_path = pg_catalog
as $function$
    select 'sha256:' || encode(
        extensions.digest(
            pg_catalog.convert_to(
                '{"record_schema_id":'
                || pg_catalog.to_jsonb(p_record_schema_id)::text
                || ',"value":'
                || p_document_json
                || '}',
                'UTF8'
            ),
            'sha256'
        ),
        'hex'
    )
$function$;

do $content_digest_vector$
begin
    if branespace_erp_private.record_content_digest(
        'erp.business_partner.record.v1',
        '{"name":"Example"}'
    ) <> 'sha256:eeb55a820f917db8ee7c19ab1b558067a1b238df09f0cef003b5b1adda94f67d'
    then
        raise exception using
            errcode = '55000',
            message = 'ERP record content digest implementation is incompatible';
    end if;
end
$content_digest_vector$;

create or replace function branespace_erp_private.assert_fence(
    p_authority_declaration_digest text,
    p_record_declaration_set_digest text
) returns void
language plpgsql
stable
set search_path = pg_catalog
as $function$
declare
    v_valid boolean;
begin
    select (
        metadata.schema_version = 1
        and metadata.contract_id = 'domain.records.external_authority.v1'
        and metadata.contract_digest = 'sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8'
        and metadata.plugin_id = 'ai.branespace.erp.simple'
        and metadata.plugin_version = '0.1.0'
        and metadata.authority_declaration_digest = p_authority_declaration_digest
        and metadata.record_declaration_set_digest = p_record_declaration_set_digest
        and p_authority_declaration_digest = 'sha256:ab2c7a40021b5291f1f6579a19eeebe12db3f3115e1988d524ba9f642e0fb7ca'
        and p_record_declaration_set_digest = 'sha256:38dba4d1ccf347d6bddd21dd0924af7dd969ebb5d06fd1bbac54a640794d3979'
    ) into v_valid
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;

    if v_valid is distinct from true then
        raise exception using
            errcode = '55000',
            message = 'ERP remote authority fence mismatch';
    end if;
end
$function$;

create or replace function branespace_erp_private.assert_declaration(
    p_record_type_id text,
    p_declaration_digest text
) returns void
language plpgsql
stable
set search_path = pg_catalog
as $function$
begin
    if not exists (
        select 1
        from branespace_erp_private.domain_record_declarations as declaration
        where declaration.record_type_id = p_record_type_id
          and declaration.declaration_digest = p_declaration_digest
          and declaration.active
    ) then
        raise exception using
            errcode = '22023',
            message = 'ERP record declaration is unavailable';
    end if;
end
$function$;

create or replace function branespace_erp_private.record_from_version(
    p_version_brane_id uuid
) returns jsonb
language sql
stable
set search_path = pg_catalog
as $function$
    select jsonb_strip_nulls(jsonb_build_object(
        'record_type_id', version.record_type_id,
        'declaration_digest', version.declaration_digest,
        'record_id', version.record_id::text,
        'revision', version.revision,
        'version_brane_id', version.version_brane_id::text,
        'content_digest', version.content_digest,
        'lifecycle_state', version.lifecycle_state,
        'created_sequence', created.changed_sequence,
        'created_at', branespace_erp_private.utc_text(created.changed_at),
        'changed_sequence', version.changed_sequence,
        'changed_at', branespace_erp_private.utc_text(version.changed_at),
        'document_json', case
            when version.lifecycle_state = 'active' then version.document_json
            else null
        end
    ))
    from branespace_erp_private.domain_record_versions as version
    join branespace_erp_private.domain_record_versions as created
      on created.record_id = version.record_id
     and created.revision = 1
    where version.version_brane_id = p_version_brane_id
$function$;

create or replace function branespace_erp_private.record_from_current(
    p_record_id uuid
) returns jsonb
language sql
stable
set search_path = pg_catalog
as $function$
    select jsonb_strip_nulls(jsonb_build_object(
        'record_type_id', current_record.record_type_id,
        'declaration_digest', current_record.declaration_digest,
        'record_id', current_record.record_id::text,
        'revision', current_record.revision,
        'version_brane_id', current_record.current_version_brane_id::text,
        'content_digest', current_record.content_digest,
        'lifecycle_state', current_record.lifecycle_state,
        'created_sequence', current_record.created_sequence,
        'created_at', branespace_erp_private.utc_text(current_record.created_at),
        'changed_sequence', current_record.changed_sequence,
        'changed_at', branespace_erp_private.utc_text(current_record.changed_at),
        'document_json', case
            when current_record.lifecycle_state = 'active' then current_record.document_json
            else null
        end
    ))
    from branespace_erp_private.domain_record_current as current_record
    where current_record.record_id = p_record_id
$function$;

create or replace function branespace_erp_private.validate_and_lock_references(
    p_record_type_id text,
    p_declaration_digest text,
    p_document jsonb
) returns void
language plpgsql
volatile
set search_path = pg_catalog
as $function$
declare
    v_reference record;
    v_target_id uuid;
    v_target_type_id text;
    v_target_declaration_digest text;
    v_target_lifecycle_state text;
begin
    if jsonb_typeof(p_document) <> 'object' then
        raise exception using errcode = '22023', message = 'ERP record document is invalid';
    end if;

    for v_reference in
        select
            declaration.field_name,
            declaration.target_record_type_id,
            declaration.target_declaration_digest
        from branespace_erp_private.domain_record_reference_declarations as declaration
        where declaration.source_record_type_id = p_record_type_id
          and declaration.source_declaration_digest = p_declaration_digest
          and p_document ? declaration.field_name
          and p_document -> declaration.field_name <> 'null'::jsonb
        order by (p_document ->> declaration.field_name), declaration.field_name
    loop
        if jsonb_typeof(p_document -> v_reference.field_name) <> 'string' then
            raise exception using
                errcode = '22023',
                message = 'ERP record reference is invalid';
        end if;
        begin
            v_target_id := (p_document ->> v_reference.field_name)::uuid;
        exception when invalid_text_representation then
            raise exception using
                errcode = '22023',
                message = 'ERP record reference is invalid';
        end;
        if v_target_id::text <> p_document ->> v_reference.field_name then
            raise exception using
                errcode = '22023',
                message = 'ERP record reference is invalid';
        end if;

        select
            target.record_type_id,
            target.declaration_digest,
            target.lifecycle_state
        into
            v_target_type_id,
            v_target_declaration_digest,
            v_target_lifecycle_state
        from branespace_erp_private.domain_record_current as target
        where target.record_id = v_target_id
        for update;

        if not found
           or v_target_type_id <> v_reference.target_record_type_id
           or v_target_declaration_digest <> v_reference.target_declaration_digest
           or v_target_lifecycle_state <> 'active'
        then
            raise exception using
                errcode = '23503',
                message = 'ERP record reference target is unavailable';
        end if;
    end loop;
end
$function$;

create or replace function branespace_erp_private.write_version_references(
    p_version_brane_id uuid,
    p_record_type_id text,
    p_declaration_digest text,
    p_document jsonb
) returns void
language plpgsql
volatile
set search_path = pg_catalog
as $function$
declare
    v_reference record;
begin
    for v_reference in
        select
            declaration.field_name,
            (p_document ->> declaration.field_name)::uuid as target_record_id,
            declaration.target_record_type_id,
            declaration.target_declaration_digest,
            declaration.relation_type_id
        from branespace_erp_private.domain_record_reference_declarations as declaration
        where declaration.source_record_type_id = p_record_type_id
          and declaration.source_declaration_digest = p_declaration_digest
          and p_document ? declaration.field_name
          and p_document -> declaration.field_name <> 'null'::jsonb
        order by declaration.field_name
    loop
        insert into branespace_erp_private.domain_record_version_references (
            version_brane_id,
            field_name,
            target_record_id,
            target_record_type_id,
            target_declaration_digest,
            relation_type_id
        ) values (
            p_version_brane_id,
            v_reference.field_name,
            v_reference.target_record_id,
            v_reference.target_record_type_id,
            v_reference.target_declaration_digest,
            v_reference.relation_type_id
        );
    end loop;
end
$function$;

create or replace function branespace_erp_private.mutation_response(
    p_action_id uuid,
    p_replayed boolean
) returns jsonb
language plpgsql
stable
set search_path = pg_catalog
as $function$
declare
    v_outcome branespace_erp_private.domain_record_command_outcomes%rowtype;
    v_response jsonb;
begin
    select * into strict v_outcome
    from branespace_erp_private.domain_record_command_outcomes as outcome
    where outcome.action_id = p_action_id;

    if v_outcome.outcome_state = 'pending' then
        raise exception using
            errcode = '55000',
            message = 'ERP command outcome is pending';
    end if;

    v_response := jsonb_build_object(
        'schema_version', 1,
        'operation', v_outcome.operation,
        'corpus_revision', v_outcome.result_corpus_revision,
        'provider_trace', branespace_erp_private.provider_trace(),
        'record_type_id', v_outcome.record_type_id,
        'declaration_digest', v_outcome.declaration_digest,
        'action_id', v_outcome.action_id::text,
        'request_digest', v_outcome.request_digest,
        'result_state', v_outcome.result_state,
        'replayed', p_replayed
    );
    if v_outcome.result_version_brane_id is not null then
        v_response := v_response || jsonb_build_object(
            'record', case
                when v_outcome.operation = 'tombstone' then
                    branespace_erp_private.record_from_current(v_outcome.result_record_id)
                else
                    branespace_erp_private.record_from_version(
                        v_outcome.result_version_brane_id
                    )
            end
        );
    end if;
    return v_response;
end
$function$;

create or replace function branespace_erp_api.authority_status(
    p_authority_declaration_digest text,
    p_record_declaration_set_digest text
) returns jsonb
language plpgsql
stable
security invoker
set search_path = pg_catalog
as $function$
declare
    v_metadata branespace_erp_private.authority_metadata%rowtype;
    v_declarations jsonb;
begin
    perform branespace_erp_private.assert_fence(
        p_authority_declaration_digest,
        p_record_declaration_set_digest
    );
    select * into strict v_metadata
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    select coalesce(
        jsonb_agg(
            jsonb_build_object(
                'record_type_id', declaration.record_type_id,
                'declaration_digest', declaration.declaration_digest
            ) order by declaration.record_type_id collate "C"
        ),
        '[]'::jsonb
    ) into v_declarations
    from branespace_erp_private.domain_record_declarations as declaration
    where declaration.active;

    return jsonb_build_object(
        'schema_version', 1,
        'ready', true,
        'contract_id', v_metadata.contract_id,
        'contract_digest', v_metadata.contract_digest,
        'plugin_id', v_metadata.plugin_id,
        'authority_declaration_digest', v_metadata.authority_declaration_digest,
        'record_declaration_set_digest', v_metadata.record_declaration_set_digest,
        'record_declarations', v_declarations,
        'corpus_revision', v_metadata.corpus_revision
    );
end
$function$;

create or replace function branespace_erp_api.read_record(
    p_authority_declaration_digest text,
    p_record_declaration_set_digest text,
    p_request jsonb
) returns jsonb
language plpgsql
stable
security invoker
set search_path = pg_catalog
as $function$
declare
    v_record_type_id text;
    v_declaration_digest text;
    v_record_id uuid;
    v_record jsonb;
    v_corpus_revision bigint;
    v_response jsonb;
begin
    perform branespace_erp_private.assert_fence(
        p_authority_declaration_digest,
        p_record_declaration_set_digest
    );
    if not branespace_erp_private.has_exact_keys(
        p_request,
        array['schema_version', 'operation', 'record_type_id', 'declaration_digest', 'record_id']
    ) or p_request -> 'schema_version' <> '1'::jsonb
      or p_request ->> 'operation' <> 'read'
    then
        raise exception using errcode = '22023', message = 'ERP read request is invalid';
    end if;
    v_record_type_id := p_request ->> 'record_type_id';
    v_declaration_digest := p_request ->> 'declaration_digest';
    perform branespace_erp_private.assert_declaration(
        v_record_type_id,
        v_declaration_digest
    );
    begin
        v_record_id := (p_request ->> 'record_id')::uuid;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'ERP read request is invalid';
    end;
    if v_record_id is null or v_record_id::text <> p_request ->> 'record_id' then
        raise exception using errcode = '22023', message = 'ERP read request is invalid';
    end if;

    select branespace_erp_private.record_from_current(current_record.record_id)
    into v_record
    from branespace_erp_private.domain_record_current as current_record
    where current_record.record_id = v_record_id
      and current_record.record_type_id = v_record_type_id
      and current_record.declaration_digest = v_declaration_digest;
    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;

    v_response := jsonb_build_object(
        'schema_version', 1,
        'operation', 'read',
        'corpus_revision', v_corpus_revision,
        'provider_trace', branespace_erp_private.provider_trace(),
        'record_type_id', v_record_type_id,
        'declaration_digest', v_declaration_digest,
        'found', v_record is not null
    );
    if v_record is not null then
        v_response := v_response || jsonb_build_object('record', v_record);
    end if;
    return v_response;
end
$function$;

create or replace function branespace_erp_api.query_records(
    p_authority_declaration_digest text,
    p_record_declaration_set_digest text,
    p_request jsonb
) returns jsonb
language plpgsql
stable
security invoker
set search_path = pg_catalog
as $function$
declare
    v_record_type_id text;
    v_declaration_digest text;
    v_limit integer;
    v_cursor_sequence bigint;
    v_cursor_record_id uuid;
    v_has_cursor boolean;
    v_row record;
    v_count integer := 0;
    v_records jsonb := '[]'::jsonb;
    v_candidate jsonb;
    v_payload_bytes bigint := 0;
    v_truncated boolean := false;
    v_last_sequence bigint;
    v_last_record_id uuid;
    v_corpus_revision bigint;
    v_response jsonb;
begin
    perform branespace_erp_private.assert_fence(
        p_authority_declaration_digest,
        p_record_declaration_set_digest
    );
    v_has_cursor := p_request ? 'cursor';
    if not branespace_erp_private.has_exact_keys(
        p_request,
        case when v_has_cursor then
            array['schema_version', 'operation', 'record_type_id', 'declaration_digest', 'limit', 'cursor']
        else
            array['schema_version', 'operation', 'record_type_id', 'declaration_digest', 'limit']
        end
    ) or p_request -> 'schema_version' <> '1'::jsonb
      or p_request ->> 'operation' <> 'query'
      or jsonb_typeof(p_request -> 'limit') <> 'number'
    then
        raise exception using errcode = '22023', message = 'ERP query request is invalid';
    end if;
    begin
        v_limit := (p_request ->> 'limit')::integer;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using errcode = '22023', message = 'ERP query request is invalid';
    end;
    if v_limit not between 1 and 50 then
        raise exception using errcode = '22023', message = 'ERP query request is invalid';
    end if;
    v_record_type_id := p_request ->> 'record_type_id';
    v_declaration_digest := p_request ->> 'declaration_digest';
    perform branespace_erp_private.assert_declaration(
        v_record_type_id,
        v_declaration_digest
    );

    if v_has_cursor then
        if jsonb_typeof(p_request -> 'cursor') <> 'string'
           or (p_request ->> 'cursor') !~ '^[1-9][0-9]{0,15}:[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$'
        then
            raise exception using errcode = '22023', message = 'ERP query cursor is invalid';
        end if;
        begin
            v_cursor_sequence := split_part(p_request ->> 'cursor', ':', 1)::bigint;
            v_cursor_record_id := split_part(p_request ->> 'cursor', ':', 2)::uuid;
        exception when invalid_text_representation or numeric_value_out_of_range then
            raise exception using errcode = '22023', message = 'ERP query cursor is invalid';
        end;
        if v_cursor_sequence not between 1 and 9007199254740991
           or v_cursor_record_id::text <> split_part(p_request ->> 'cursor', ':', 2)
        then
            raise exception using errcode = '22023', message = 'ERP query cursor is invalid';
        end if;
    end if;

    for v_row in
        select current_record.record_id, current_record.changed_sequence
        from branespace_erp_private.domain_record_current as current_record
        where current_record.record_type_id = v_record_type_id
          and current_record.declaration_digest = v_declaration_digest
          and current_record.lifecycle_state = 'active'
          and (
              not v_has_cursor
              or current_record.changed_sequence < v_cursor_sequence
              or (
                  current_record.changed_sequence = v_cursor_sequence
                  and current_record.record_id > v_cursor_record_id
              )
          )
        order by current_record.changed_sequence desc, current_record.record_id
        limit v_limit + 1
    loop
        v_count := v_count + 1;
        if v_count <= v_limit then
            v_candidate := branespace_erp_private.record_from_current(v_row.record_id);
            if v_candidate is null then
                raise exception using
                    errcode = '55000',
                    message = 'ERP query record is unavailable';
            end if;
            if v_payload_bytes + octet_length(v_candidate::text) + 1 > 3900000 then
                v_truncated := true;
                exit;
            end if;
            v_records := v_records || jsonb_build_array(v_candidate);
            v_payload_bytes := v_payload_bytes + octet_length(v_candidate::text) + 1;
            v_last_sequence := v_row.changed_sequence;
            v_last_record_id := v_row.record_id;
        else
            v_truncated := true;
        end if;
    end loop;

    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    v_response := jsonb_build_object(
        'schema_version', 1,
        'operation', 'query',
        'corpus_revision', v_corpus_revision,
        'provider_trace', branespace_erp_private.provider_trace(),
        'record_type_id', v_record_type_id,
        'declaration_digest', v_declaration_digest,
        'records', v_records,
        'truncated', v_truncated
    );
    if v_truncated then
        v_response := v_response || jsonb_build_object(
            'cursor', v_last_sequence::text || ':' || v_last_record_id::text
        );
    end if;
    return v_response;
end
$function$;

create or replace function branespace_erp_api.semantic_snapshot(
    p_authority_declaration_digest text,
    p_record_declaration_set_digest text,
    p_request jsonb
) returns jsonb
language plpgsql
stable
security invoker
set search_path = pg_catalog
as $function$
declare
    v_limit integer;
    v_row record;
    v_count integer := 0;
    v_records jsonb := '[]'::jsonb;
    v_candidate jsonb;
    v_payload_bytes bigint := 0;
    v_truncated boolean := false;
    v_corpus_revision bigint;
begin
    perform branespace_erp_private.assert_fence(
        p_authority_declaration_digest,
        p_record_declaration_set_digest
    );
    if not branespace_erp_private.has_exact_keys(
        p_request,
        array['schema_version', 'operation', 'limit']
    ) or p_request -> 'schema_version' <> '1'::jsonb
      or p_request ->> 'operation' <> 'semantic_snapshot'
      or jsonb_typeof(p_request -> 'limit') <> 'number'
    then
        raise exception using
            errcode = '22023',
            message = 'ERP semantic snapshot request is invalid';
    end if;
    begin
        v_limit := (p_request ->> 'limit')::integer;
    exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception using
            errcode = '22023',
            message = 'ERP semantic snapshot request is invalid';
    end;
    if v_limit not between 1 and 257 then
        raise exception using
            errcode = '22023',
            message = 'ERP semantic snapshot request is invalid';
    end if;

    for v_row in
        select current_record.record_id
        from branespace_erp_private.domain_record_current as current_record
        where current_record.lifecycle_state = 'active'
        order by
            current_record.changed_sequence desc,
            current_record.record_type_id,
            current_record.record_id
        limit v_limit + 1
    loop
        v_count := v_count + 1;
        if v_count <= v_limit then
            v_candidate := branespace_erp_private.record_from_current(v_row.record_id);
            if v_candidate is null then
                raise exception using
                    errcode = '55000',
                    message = 'ERP semantic record is unavailable';
            end if;
            if v_payload_bytes + octet_length(v_candidate::text) + 1 > 3900000 then
                v_truncated := true;
                exit;
            end if;
            v_records := v_records || jsonb_build_array(v_candidate);
            v_payload_bytes := v_payload_bytes + octet_length(v_candidate::text) + 1;
        else
            v_truncated := true;
        end if;
    end loop;

    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    return jsonb_build_object(
        'schema_version', 1,
        'operation', 'semantic_snapshot',
        'corpus_revision', v_corpus_revision,
        'provider_trace', branespace_erp_private.provider_trace(),
        'records', v_records,
        'truncated', v_truncated
    );
end
$function$;

create or replace function branespace_erp_api.apply_record_command(
    p_authority_declaration_digest text,
    p_record_declaration_set_digest text,
    p_request jsonb
) returns jsonb
language plpgsql
volatile
security invoker
set search_path = pg_catalog
as $function$
declare
    v_operation text;
    v_record_type_id text;
    v_declaration_digest text;
    v_action_id uuid;
    v_request_digest text;
    v_record_id uuid;
    v_expected_revision bigint;
    v_document_json text;
    v_document jsonb;
    v_record_schema_id text;
    v_content_digest text;
    v_existing_outcome branespace_erp_private.domain_record_command_outcomes%rowtype;
    v_current branespace_erp_private.domain_record_current%rowtype;
    v_now timestamptz;
    v_source_sequence bigint;
    v_corpus_revision bigint;
    v_version_brane_id uuid;
    v_new_revision bigint;
    v_result_state text;
begin
    perform branespace_erp_private.assert_fence(
        p_authority_declaration_digest,
        p_record_declaration_set_digest
    );
    if jsonb_typeof(p_request) <> 'object'
       or p_request -> 'schema_version' <> '1'::jsonb
    then
        raise exception using errcode = '22023', message = 'ERP command request is invalid';
    end if;
    v_operation := p_request ->> 'operation';
    if (
        v_operation = 'create'
        and not branespace_erp_private.has_exact_keys(
            p_request,
            array[
                'schema_version', 'operation', 'record_type_id', 'declaration_digest',
                'action_id', 'request_digest', 'document_json'
            ]
        )
    ) or (
        v_operation = 'replace'
        and not branespace_erp_private.has_exact_keys(
            p_request,
            array[
                'schema_version', 'operation', 'record_type_id', 'declaration_digest',
                'action_id', 'request_digest', 'record_id', 'expected_revision',
                'document_json'
            ]
        )
    ) or (
        v_operation = 'tombstone'
        and not branespace_erp_private.has_exact_keys(
            p_request,
            array[
                'schema_version', 'operation', 'record_type_id', 'declaration_digest',
                'action_id', 'request_digest', 'record_id', 'expected_revision'
            ]
        )
    ) or v_operation not in ('create', 'replace', 'tombstone')
    then
        raise exception using errcode = '22023', message = 'ERP command request is invalid';
    end if;

    v_record_type_id := p_request ->> 'record_type_id';
    v_declaration_digest := p_request ->> 'declaration_digest';
    v_request_digest := p_request ->> 'request_digest';
    if v_request_digest is null
       or v_request_digest !~ '^sha256:[0-9a-f]{64}$'
    then
        raise exception using errcode = '22023', message = 'ERP command request is invalid';
    end if;
    perform branespace_erp_private.assert_declaration(
        v_record_type_id,
        v_declaration_digest
    );
    select declaration.record_schema_id into strict v_record_schema_id
    from branespace_erp_private.domain_record_declarations as declaration
    where declaration.record_type_id = v_record_type_id
      and declaration.declaration_digest = v_declaration_digest
      and declaration.active;
    begin
        v_action_id := (p_request ->> 'action_id')::uuid;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'ERP command request is invalid';
    end;
    if v_action_id is null or v_action_id::text <> p_request ->> 'action_id' then
        raise exception using errcode = '22023', message = 'ERP command request is invalid';
    end if;

    if v_operation in ('replace', 'tombstone') then
        begin
            v_record_id := (p_request ->> 'record_id')::uuid;
            v_expected_revision := (p_request ->> 'expected_revision')::bigint;
        exception when invalid_text_representation or numeric_value_out_of_range then
            raise exception using errcode = '22023', message = 'ERP command request is invalid';
        end;
        if v_record_id is null
           or v_expected_revision is null
           or v_record_id::text <> p_request ->> 'record_id'
           or v_expected_revision not between 1 and 9007199254740991
           or jsonb_typeof(p_request -> 'expected_revision') <> 'number'
        then
            raise exception using errcode = '22023', message = 'ERP command request is invalid';
        end if;
    end if;

    if v_operation in ('create', 'replace') then
        if jsonb_typeof(p_request -> 'document_json') <> 'string' then
            raise exception using errcode = '22023', message = 'ERP record document is invalid';
        end if;
        v_document_json := p_request ->> 'document_json';
        if octet_length(v_document_json) > 65536 then
            raise exception using errcode = '22023', message = 'ERP record document is invalid';
        end if;
        begin
            v_document := v_document_json::jsonb;
        exception when invalid_text_representation then
            raise exception using errcode = '22023', message = 'ERP record document is invalid';
        end;
        if jsonb_typeof(v_document) <> 'object' then
            raise exception using errcode = '22023', message = 'ERP record document is invalid';
        end if;
        v_content_digest := branespace_erp_private.record_content_digest(
            v_record_schema_id,
            v_document_json
        );
    end if;

    perform pg_advisory_xact_lock(hashtextextended(v_action_id::text, 154));
    select * into v_existing_outcome
    from branespace_erp_private.domain_record_command_outcomes as outcome
    where outcome.action_id = v_action_id;
    if found then
        if v_existing_outcome.request_digest = v_request_digest
           and v_existing_outcome.operation = v_operation
           and v_existing_outcome.record_type_id = v_record_type_id
           and v_existing_outcome.declaration_digest = v_declaration_digest
        then
            return branespace_erp_private.mutation_response(v_action_id, true);
        end if;
        select metadata.corpus_revision into strict v_corpus_revision
        from branespace_erp_private.authority_metadata as metadata
        where metadata.singleton;
        return jsonb_build_object(
            'schema_version', 1,
            'operation', v_operation,
            'corpus_revision', v_corpus_revision,
            'provider_trace', branespace_erp_private.provider_trace(),
            'record_type_id', v_record_type_id,
            'declaration_digest', v_declaration_digest,
            'action_id', v_action_id::text,
            'request_digest', v_request_digest,
            'result_state', 'idempotency_conflict',
            'replayed', false
        );
    end if;

    insert into branespace_erp_private.domain_record_command_outcomes (
        action_id,
        request_digest,
        operation,
        record_type_id,
        declaration_digest,
        outcome_state
    ) values (
        v_action_id,
        v_request_digest,
        v_operation,
        v_record_type_id,
        v_declaration_digest,
        'pending'
    );

    if v_operation in ('replace', 'tombstone') then
        select * into v_current
        from branespace_erp_private.domain_record_current as current_record
        where current_record.record_id = v_record_id
          and current_record.record_type_id = v_record_type_id
          and current_record.declaration_digest = v_declaration_digest
        for update;
        if not found then
            v_result_state := 'not_found';
        elsif v_current.lifecycle_state = 'tombstoned' then
            v_result_state := 'already_tombstoned';
        elsif v_current.revision <> v_expected_revision then
            v_result_state := 'revision_conflict';
        end if;
        if v_result_state is not null then
            select metadata.corpus_revision into strict v_corpus_revision
            from branespace_erp_private.authority_metadata as metadata
            where metadata.singleton;
            update branespace_erp_private.domain_record_command_outcomes as outcome
            set outcome_state = 'completed',
                result_state = v_result_state,
                result_record_id = v_record_id,
                result_corpus_revision = v_corpus_revision,
                completed_at = clock_timestamp()
            where outcome.action_id = v_action_id;
            return branespace_erp_private.mutation_response(v_action_id, false);
        end if;
        if v_operation = 'replace' and v_current.revision = 9007199254740991 then
            raise exception using errcode = '22003', message = 'ERP record revision is exhausted';
        end if;
    end if;

    if v_operation in ('create', 'replace') then
        perform branespace_erp_private.validate_and_lock_references(
            v_record_type_id,
            v_declaration_digest,
            v_document
        );
    end if;

    update branespace_erp_private.authority_metadata as metadata
    set latest_source_sequence = metadata.latest_source_sequence + 1,
        corpus_revision = metadata.corpus_revision + 1
    where metadata.singleton
      and metadata.latest_source_sequence < 9007199254740991
      and metadata.corpus_revision < 9007199254740991
    returning metadata.latest_source_sequence, metadata.corpus_revision
    into v_source_sequence, v_corpus_revision;
    if not found then
        raise exception using errcode = '22003', message = 'ERP authority sequence is exhausted';
    end if;
    v_now := clock_timestamp();

    if v_operation = 'create' then
        v_version_brane_id := pg_catalog.gen_random_uuid();
        v_record_id := pg_catalog.gen_random_uuid();
        v_new_revision := 1;
        insert into branespace_erp_private.domain_record_versions (
            version_brane_id,
            record_id,
            record_type_id,
            declaration_digest,
            revision,
            content_digest,
            lifecycle_state,
            document_json,
            document,
            action_id,
            changed_sequence,
            changed_at
        ) values (
            v_version_brane_id,
            v_record_id,
            v_record_type_id,
            v_declaration_digest,
            v_new_revision,
            v_content_digest,
            'active',
            v_document_json,
            v_document,
            v_action_id,
            v_source_sequence,
            v_now
        );
        insert into branespace_erp_private.domain_record_current (
            record_id,
            record_type_id,
            declaration_digest,
            revision,
            current_version_brane_id,
            content_digest,
            lifecycle_state,
            document_json,
            document,
            created_sequence,
            created_at,
            changed_sequence,
            changed_at
        ) values (
            v_record_id,
            v_record_type_id,
            v_declaration_digest,
            v_new_revision,
            v_version_brane_id,
            v_content_digest,
            'active',
            v_document_json,
            v_document,
            v_source_sequence,
            v_now,
            v_source_sequence,
            v_now
        );
        perform branespace_erp_private.write_version_references(
            v_version_brane_id,
            v_record_type_id,
            v_declaration_digest,
            v_document
        );
        v_result_state := 'created';
    elsif v_operation = 'replace' then
        v_version_brane_id := pg_catalog.gen_random_uuid();
        v_new_revision := v_current.revision + 1;
        insert into branespace_erp_private.domain_record_versions (
            version_brane_id,
            record_id,
            record_type_id,
            declaration_digest,
            revision,
            content_digest,
            lifecycle_state,
            document_json,
            document,
            action_id,
            changed_sequence,
            changed_at
        ) values (
            v_version_brane_id,
            v_record_id,
            v_record_type_id,
            v_declaration_digest,
            v_new_revision,
            v_content_digest,
            'active',
            v_document_json,
            v_document,
            v_action_id,
            v_source_sequence,
            v_now
        );
        update branespace_erp_private.domain_record_current as current_record
        set revision = v_new_revision,
            current_version_brane_id = v_version_brane_id,
            content_digest = v_content_digest,
            lifecycle_state = 'active',
            document_json = v_document_json,
            document = v_document,
            changed_sequence = v_source_sequence,
            changed_at = v_now
        where current_record.record_id = v_record_id;
        perform branespace_erp_private.write_version_references(
            v_version_brane_id,
            v_record_type_id,
            v_declaration_digest,
            v_document
        );
        v_result_state := 'updated';
    else
        v_new_revision := v_current.revision;
        v_version_brane_id := v_current.current_version_brane_id;
        v_content_digest := v_current.content_digest;
        update branespace_erp_private.domain_record_current as current_record
        set lifecycle_state = 'tombstoned',
            document_json = null,
            document = null,
            changed_sequence = v_source_sequence,
            changed_at = v_now
        where current_record.record_id = v_record_id;
        v_result_state := 'tombstoned';
    end if;

    insert into branespace_erp_private.domain_record_lifecycle_facts (
        fact_id,
        record_id,
        version_brane_id,
        action_id,
        fact_type,
        source_sequence,
        occurred_at
    ) values (
        pg_catalog.gen_random_uuid(),
        v_record_id,
        v_version_brane_id,
        v_action_id,
        case v_operation
            when 'create' then 'created'
            when 'replace' then 'replaced'
            else 'tombstoned'
        end,
        v_source_sequence,
        v_now
    );
    update branespace_erp_private.domain_record_command_outcomes as outcome
    set outcome_state = 'completed',
        result_state = v_result_state,
        result_record_id = v_record_id,
        result_version_brane_id = v_version_brane_id,
        result_corpus_revision = v_corpus_revision,
        completed_at = v_now
    where outcome.action_id = v_action_id;
    return branespace_erp_private.mutation_response(v_action_id, false);
end
$function$;

create or replace function branespace_erp_api.inspect_action(
    p_authority_declaration_digest text,
    p_record_declaration_set_digest text,
    p_request jsonb
) returns jsonb
language plpgsql
volatile
security invoker
set search_path = pg_catalog
as $function$
declare
    v_action_id uuid;
    v_request_digest text;
    v_outcome branespace_erp_private.domain_record_command_outcomes%rowtype;
    v_found_outcome boolean;
    v_corpus_revision bigint;
    v_response jsonb;
begin
    perform branespace_erp_private.assert_fence(
        p_authority_declaration_digest,
        p_record_declaration_set_digest
    );
    if not branespace_erp_private.has_exact_keys(
        p_request,
        array['schema_version', 'operation', 'action_id', 'request_digest']
    ) or p_request -> 'schema_version' <> '1'::jsonb
      or p_request ->> 'operation' <> 'inspect_action'
      or p_request ->> 'request_digest' is null
      or (p_request ->> 'request_digest') !~ '^sha256:[0-9a-f]{64}$'
    then
        raise exception using errcode = '22023', message = 'ERP action inspection is invalid';
    end if;
    v_request_digest := p_request ->> 'request_digest';
    begin
        v_action_id := (p_request ->> 'action_id')::uuid;
    exception when invalid_text_representation then
        raise exception using errcode = '22023', message = 'ERP action inspection is invalid';
    end;
    if v_action_id is null or v_action_id::text <> p_request ->> 'action_id' then
        raise exception using errcode = '22023', message = 'ERP action inspection is invalid';
    end if;

    perform pg_advisory_xact_lock(hashtextextended(v_action_id::text, 154));
    select * into v_outcome
    from branespace_erp_private.domain_record_command_outcomes as outcome
    where outcome.action_id = v_action_id;
    v_found_outcome := found;
    select metadata.corpus_revision into strict v_corpus_revision
    from branespace_erp_private.authority_metadata as metadata
    where metadata.singleton;
    v_response := jsonb_build_object(
        'schema_version', 1,
        'operation', 'inspect_action',
        'corpus_revision', v_corpus_revision,
        'provider_trace', branespace_erp_private.provider_trace(),
        'action_id', v_action_id::text,
        'request_digest', v_request_digest
    );
    if not v_found_outcome then
        return v_response || jsonb_build_object('inspection_state', 'missing');
    end if;
    if v_outcome.request_digest <> v_request_digest then
        return v_response || jsonb_build_object(
            'inspection_state', 'failed',
            'original_operation', v_outcome.operation,
            'record_type_id', v_outcome.record_type_id,
            'declaration_digest', v_outcome.declaration_digest,
            'result_state', 'idempotency_conflict',
            'replayed', false
        );
    end if;
    if v_outcome.outcome_state = 'pending' then
        return v_response || jsonb_build_object('inspection_state', 'pending');
    end if;
    v_response := v_response || jsonb_build_object(
        'inspection_state', v_outcome.outcome_state,
        'original_operation', v_outcome.operation,
        'record_type_id', v_outcome.record_type_id,
        'declaration_digest', v_outcome.declaration_digest,
        'result_state', v_outcome.result_state,
        'replayed', true
    );
    if v_outcome.result_version_brane_id is not null then
        v_response := v_response || jsonb_build_object(
            'record', case
                when v_outcome.operation = 'tombstone' then
                    branespace_erp_private.record_from_current(v_outcome.result_record_id)
                else
                    branespace_erp_private.record_from_version(
                        v_outcome.result_version_brane_id
                    )
            end
        );
    end if;
    return v_response;
end
$function$;

alter table branespace_erp_private.authority_metadata enable row level security;
alter table branespace_erp_private.authority_metadata force row level security;
alter table branespace_erp_private.domain_record_declarations enable row level security;
alter table branespace_erp_private.domain_record_declarations force row level security;
alter table branespace_erp_private.domain_record_reference_declarations enable row level security;
alter table branespace_erp_private.domain_record_reference_declarations force row level security;
alter table branespace_erp_private.domain_record_versions enable row level security;
alter table branespace_erp_private.domain_record_versions force row level security;
alter table branespace_erp_private.domain_record_current enable row level security;
alter table branespace_erp_private.domain_record_current force row level security;
alter table branespace_erp_private.domain_record_version_references enable row level security;
alter table branespace_erp_private.domain_record_version_references force row level security;
alter table branespace_erp_private.domain_record_lifecycle_facts enable row level security;
alter table branespace_erp_private.domain_record_lifecycle_facts force row level security;
alter table branespace_erp_private.domain_record_command_outcomes enable row level security;
alter table branespace_erp_private.domain_record_command_outcomes force row level security;

revoke all on schema branespace_erp_private from public, anon, authenticated;
revoke all on schema branespace_erp_api from public, anon, authenticated;
revoke all on all tables in schema branespace_erp_private from public, anon, authenticated;
revoke all on all functions in schema branespace_erp_private from public, anon, authenticated;
revoke all on all functions in schema branespace_erp_api from public, anon, authenticated;
revoke all on schema branespace_erp_private from service_role;
revoke all on schema branespace_erp_api from service_role;
revoke all on all tables in schema branespace_erp_private from service_role;
revoke all on all functions in schema branespace_erp_private from service_role;
revoke all on all functions in schema branespace_erp_api from service_role;

grant usage on schema branespace_erp_private to service_role;
grant usage on schema branespace_erp_api to service_role;
grant usage on schema extensions to service_role;
grant execute on function extensions.digest(bytea, text) to service_role;
grant select, update on branespace_erp_private.authority_metadata to service_role;
grant select on branespace_erp_private.domain_record_declarations to service_role;
grant select on branespace_erp_private.domain_record_reference_declarations to service_role;
grant select, insert on branespace_erp_private.domain_record_versions to service_role;
grant select, insert, update on branespace_erp_private.domain_record_current to service_role;
grant select, insert on branespace_erp_private.domain_record_version_references to service_role;
grant select, insert on branespace_erp_private.domain_record_lifecycle_facts to service_role;
grant select, insert, update on branespace_erp_private.domain_record_command_outcomes
    to service_role;
grant execute on function branespace_erp_private.has_exact_keys(jsonb, text[])
    to service_role;
grant execute on function branespace_erp_private.provider_trace()
    to service_role;
grant execute on function branespace_erp_private.utc_text(timestamptz)
    to service_role;
grant execute on function branespace_erp_private.record_content_digest(text, text)
    to service_role;
grant execute on function branespace_erp_private.assert_fence(text, text)
    to service_role;
grant execute on function branespace_erp_private.assert_declaration(text, text)
    to service_role;
grant execute on function branespace_erp_private.record_from_version(uuid)
    to service_role;
grant execute on function branespace_erp_private.record_from_current(uuid)
    to service_role;
grant execute on function branespace_erp_private.validate_and_lock_references(
    text, text, jsonb
) to service_role;
grant execute on function branespace_erp_private.write_version_references(
    uuid, text, text, jsonb
) to service_role;
grant execute on function branespace_erp_private.mutation_response(uuid, boolean)
    to service_role;
grant execute on function branespace_erp_api.authority_status(text, text)
    to service_role;
grant execute on function branespace_erp_api.query_records(text, text, jsonb)
    to service_role;
grant execute on function branespace_erp_api.read_record(text, text, jsonb)
    to service_role;
grant execute on function branespace_erp_api.semantic_snapshot(text, text, jsonb)
    to service_role;
grant execute on function branespace_erp_api.apply_record_command(text, text, jsonb)
    to service_role;
grant execute on function branespace_erp_api.inspect_action(text, text, jsonb)
    to service_role;

notify pgrst, 'reload schema';

commit;
