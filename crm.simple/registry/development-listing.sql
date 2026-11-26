-- Local-development Registry projection for ai.branespace.crm.simple.
--
-- This file is intentionally suitable only for the persistent local D1 used by
-- `npm run dev:registry`. It does not publish a remote release, provide a
-- downloadable package, or make Registry acquisition available. The existing
-- Registry schema requires a `published` current-version row for catalog
-- visibility, so the artifact columns below contain an explicit non-served
-- development sentinel with zero bytes. Install the plugin from its explicit
-- local source root, as documented in this repository's README.

PRAGMA foreign_keys = ON;

INSERT OR IGNORE INTO publishers (
  id, slug, display_name, description, verification_status,
  website_url, source_profile_url, created_at, updated_at
) VALUES (
  'ai.branespace',
  'branespace',
  'branespace',
  'The official open-source Branespace project and plugin publisher.',
  'official',
  NULL,
  NULL,
  '2026-08-29T00:00:00.000Z',
  '2026-08-29T00:00:00.000Z'
);

INSERT OR IGNORE INTO categories (id, name, description) VALUES (
  'crm-and-erp',
  'CRM & ERP',
  'Business records, workflows, and operational systems.'
);
INSERT OR IGNORE INTO categories (id, name, description) VALUES (
  'productivity',
  'Productivity',
  'General-purpose work and personal productivity extensions.'
);
INSERT OR IGNORE INTO categories (id, name, description) VALUES (
  'ui-and-visualization',
  'UI & Visualization',
  'Views, renderers, and spatial presentation systems.'
);

INSERT INTO plugins (
  id, slug, publisher_id, display_name, summary, description,
  trust_mode, verification, current_version, release_channel,
  license_spdx, source_repository_url, documentation_url, icon_url,
  compatibility_json, tags_json, screenshots_json, featured, official,
  status, search_text, created_at, updated_at
) VALUES (
  'ai.branespace.crm.simple',
  'branespace-simple-crm',
  'ai.branespace',
  'Simple CRM',
  'A local-first CRM with typed relationships, declarative CRUD, a sandboxed view, and optional authority-local Supabase relevance.',
  'The official Simple CRM R&D example. The plugin owns every CRM schema, relation, semantic facet, CRUD presentation, and its bounded sandbox view. Local mode uses private local Branespace record truth and host-local semantic projection. The optional Supabase mode makes one configured remote database authoritative and performs gte-small embedding plus HNSW cosine retrieval inside that authority without synchronization, local mirroring, or host fallback. The browser view remains sandboxed. Install this development checkout from the explicit local plugin source root.',
  'trusted-native',
  'official',
  '0.7.4',
  'alpha',
  'AGPL-3.0-only',
  NULL,
  NULL,
  '/icons/crm.svg',
  '{"kernel":">=0.1.0rc1 <0.2.0","platforms":["macOS","Linux","Windows"]}',
  '["crm","contacts","local-first","supabase","remote-authority","semantic-relevance","pgvector","hnsw","sandboxed-view"]',
  '[]',
  1,
  1,
  'published',
  'ai.branespace.crm.simple simple crm local-first optional supabase remote authority authority-local semantic relevance embeddings gte-small pgvector hnsw cosine accounts contacts relationships opportunities activities pipeline canonical records declarative crud forms sandboxed application view trusted backend crm & erp productivity ui visualization',
  '2026-08-29T00:00:00.000Z',
  '2026-09-04T00:00:00.000Z'
)
ON CONFLICT(id) DO UPDATE SET
  slug = excluded.slug,
  publisher_id = excluded.publisher_id,
  display_name = excluded.display_name,
  summary = excluded.summary,
  description = excluded.description,
  trust_mode = excluded.trust_mode,
  verification = excluded.verification,
  current_version = excluded.current_version,
  release_channel = excluded.release_channel,
  license_spdx = excluded.license_spdx,
  source_repository_url = excluded.source_repository_url,
  documentation_url = excluded.documentation_url,
  icon_url = excluded.icon_url,
  compatibility_json = excluded.compatibility_json,
  tags_json = excluded.tags_json,
  screenshots_json = excluded.screenshots_json,
  featured = excluded.featured,
  official = excluded.official,
  status = excluded.status,
  search_text = excluded.search_text,
  updated_at = excluded.updated_at;

DELETE FROM plugin_categories WHERE plugin_id = 'ai.branespace.crm.simple';
DELETE FROM plugin_permissions WHERE plugin_id = 'ai.branespace.crm.simple';
DELETE FROM plugin_contributions WHERE plugin_id = 'ai.branespace.crm.simple';
DELETE FROM plugin_dependencies WHERE plugin_id = 'ai.branespace.crm.simple';
DELETE FROM plugin_versions WHERE plugin_id = 'ai.branespace.crm.simple';

INSERT INTO plugin_categories (plugin_id, category_id) VALUES
  ('ai.branespace.crm.simple', 'crm-and-erp'),
  ('ai.branespace.crm.simple', 'productivity'),
  ('ai.branespace.crm.simple', 'ui-and-visualization');

INSERT INTO plugin_permissions (
  plugin_id, permission_id, title, description, risk
) VALUES
  ('ai.branespace.crm.simple', 'backend.trusted-native', 'Trusted backend runtime', 'Loads the exact verified Python provider inside the local Branespace process.', 'high'),
  ('ai.branespace.crm.simple', 'domain.records.external-authority', 'Remote CRM record authority', 'May make one explicitly selected remote database authoritative for this plugin record set after exact authorization.', 'high'),
  ('ai.branespace.crm.simple', 'network.configured-supabase', 'Configured Supabase network access', 'Connects only to the user-configured Supabase project endpoint through the fixed CRM API schema.', 'high'),
  ('ai.branespace.crm.simple', 'relevance.query.remote', 'Remote semantic relevance', 'May send sealed eligible query material to the selected CRM Supabase authority for exact embedding and relevance ranking.', 'high'),
  ('ai.branespace.crm.simple', 'secrets.supabase', 'Supabase secret', 'Reads the user-managed server-side credential only inside one bounded provider invocation.', 'high');

INSERT INTO plugin_contributions (
  plugin_id, kind, contribution_count, label
) VALUES
  ('ai.branespace.crm.simple', 'domain-record-type', 6, 'CRM record types'),
  ('ai.branespace.crm.simple', 'presentation', 21, 'CRM CRUD forms'),
  ('ai.branespace.crm.simple', 'view', 3, 'Sandboxed Simple CRM application'),
  ('ai.branespace.crm.simple', 'external-authority-provider', 1, 'Optional Supabase CRM authority'),
  ('ai.branespace.crm.simple', 'semantic-facet', 23, 'Mode-independent CRM semantic facets'),
  ('ai.branespace.crm.simple', 'relevance-provider', 1, 'Supabase authority-local semantic relevance');

INSERT INTO plugin_versions (
  plugin_id, version, channel, published_at, changelog,
  manifest_json, manifest_sha256,
  artifact_r2_key, artifact_sha256, artifact_size_bytes,
  signature_status, compatibility_json, status
) VALUES (
  'ai.branespace.crm.simple',
  '0.7.4',
  'alpha',
  '2026-09-04T00:00:00.000Z',
  'Adds mode-independent semantic facets and an authority-local Supabase gte-small/pgvector HNSW relevance projection with durable checkpointing, content-free readiness, and no local mirror or fallback. Install from the explicit plugin source root; Registry acquisition is unavailable.',
  '{"$schema":"https://branespace.ai/schemas/plugin-manifest.schema.json","manifestVersion":"1.0","id":"ai.branespace.crm.simple","name":"Simple CRM","version":"0.7.4","publisher":"ai.branespace","license":"AGPL-3.0-only","trust":"trusted-native","summary":"A local-first CRM with optional Supabase record authority and authority-local semantic relevance.","compatibility":{"kernel":">=0.1.0rc1 <0.2.0","platforms":["macOS","Linux","Windows"]},"permissions":["backend.trusted-native","domain.records.external-authority","network.configured-supabase","relevance.query.remote","secrets.supabase"],"dependencies":[]}',
  'bed448d9995244fd8885e6d403d0c5ada30bd86e03ca6cd36ca2ede776c94567',
  'development-unavailable/ai.branespace.crm.simple/0.7.4',
  '0b71e168c9bf815b0d6f6a28fea8880f611b77f81f9a34afd48393fc42e537fa',
  0,
  'prototype-unsigned',
  '{"kernel":">=0.1.0rc1 <0.2.0","platforms":["macOS","Linux","Windows"]}',
  'published'
);

INSERT INTO registry_metadata (key, value, updated_at) VALUES (
  'catalog_revision',
  'local-rnd-2026-09-04.crm-simple.9',
  '2026-09-04T00:00:00.000Z'
)
ON CONFLICT(key) DO UPDATE SET
  value = excluded.value,
  updated_at = excluded.updated_at;
