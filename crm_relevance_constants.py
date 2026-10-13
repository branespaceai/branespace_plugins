from __future__ import annotations

CRM_SUPABASE_RELEVANCE_PROVIDER_ID = "ai.branespace.crm.simple.supabase_relevance"
CRM_SUPABASE_RELEVANCE_FUNCTION = "crm-semantic-query"
CRM_SUPABASE_RELEVANCE_READINESS_FUNCTION = "crm-semantic-readiness"
CRM_SUPABASE_RELEVANCE_READINESS_REQUEST_SCHEMA_ID = (
    "relevance.query.authority_local.readiness.request.v1"
)
CRM_SUPABASE_RELEVANCE_READINESS_RESPONSE_SCHEMA_ID = (
    "relevance.query.authority_local.readiness.response.v1"
)
CRM_SUPABASE_RELEVANCE_CORPUS_ID = "crm.simple.supabase.records.v1"
CRM_SUPABASE_RELEVANCE_AUTHORITY_ID = "ai.branespace.crm.simple/supabase"
CRM_SUPABASE_RELEVANCE_ALGORITHM_ID = "crm.semantic.pgvector_hnsw_cosine.v1"
CRM_SUPABASE_RELEVANCE_ALGORITHM_DIGEST = (
    "sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665"
)
CRM_SUPABASE_RELEVANCE_INDEX_GENERATION = 2
CRM_SUPABASE_RELEVANCE_RANKING_SPACE_ID = "crm.semantic.gte_small_cosine.v1"
CRM_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST = (
    "sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5"
)
CRM_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST = (
    "sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd"
)
CRM_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_ID = "semantic.text.field_utf8_nfkc.v1"
CRM_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_DIGEST = (
    "sha256:ac517f2202a686f19c6b797a7282f828fdf9dc31fe62b2c64ba83f3cdb77d06b"
)
CRM_SUPABASE_RELEVANCE_SCORE_SEMANTICS_ID = "crm.semantic.cosine_similarity.v1"
CRM_SUPABASE_RELEVANCE_SCORE_SEMANTICS_DIGEST = (
    "sha256:0eadd103b2621832b373abea5f4e39a9336121e6ea514f225b138a0dfe3ee3b5"
)
CRM_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST = (
    "sha256:36915b373928c208bae1073e8514910bc261cdf8012136d2da92e0c711183ee5"
)
CRM_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON = (
    '{"corpus_id":"crm.simple.supabase.records.v1",'
    '"facet_bundle_digest":"sha256:36915b373928c208bae1073e8514910bc261cdf8012136d2da92e0c711183ee5",'
    '"generation":2,"model":{"dimensions":384,"model_id":"gte-small",'
    '"normalization":"unit_l2","pooling":"mean_pool",'
    '"runtime":"supabase.edge_runtime.builtin"},'
    '"ranking":{"algorithm_digest":'
    '"sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665",'
    '"algorithm_id":"crm.semantic.pgvector_hnsw_cosine.v1",'
    '"candidate_limit":2048,"candidate_multiplier":8,'
    '"hnsw":{"ef_construction":64,"ef_search":100,"m":16},'
    '"ranking_space_digest":'
    '"sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5",'
    '"ranking_space_id":"crm.semantic.gte_small_cosine.v1",'
    '"rerank_rule_digest":'
    '"sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd",'
    '"score_semantics_digest":'
    '"sha256:0eadd103b2621832b373abea5f4e39a9336121e6ea514f225b138a0dfe3ee3b5",'
    '"score_semantics_id":"crm.semantic.cosine_similarity.v1"},'
    '"representation":{"recipe_digest":'
    '"sha256:ac517f2202a686f19c6b797a7282f828fdf9dc31fe62b2c64ba83f3cdb77d06b",'
    '"recipe_id":"semantic.text.field_utf8_nfkc.v1"},'
    '"schema_id":"crm.semantic.generation.v1","schema_version":1}'
)
CRM_SUPABASE_RELEVANCE_GENERATION_DIGEST = (
    "sha256:34c203206fa9d575ee92b2d7ead25745f4c5b27a56815ced87d4f183751fcafb"
)

CRM_SEMANTIC_FACETS = (
    ("crm.account.name.text.v1", "crm.account", "crm.account.version", "/name"),
    ("crm.account.industry.text.v1", "crm.account", "crm.account.version", "/industry"),
    (
        "crm.account.lifecycle_stage.text.v1",
        "crm.account",
        "crm.account.version",
        "/lifecycle_stage",
    ),
    (
        "crm.account.billing_city.text.v1",
        "crm.account",
        "crm.account.version",
        "/billing_city",
    ),
    (
        "crm.account.billing_country.text.v1",
        "crm.account",
        "crm.account.version",
        "/billing_country",
    ),
    ("crm.account.notes.text.v1", "crm.account", "crm.account.version", "/notes"),
    (
        "crm.contact.full_name.text.v1",
        "crm.contact",
        "crm.contact.version",
        "/full_name",
    ),
    (
        "crm.contact.job_title.text.v1",
        "crm.contact",
        "crm.contact.version",
        "/job_title",
    ),
    (
        "crm.contact.lifecycle_stage.text.v1",
        "crm.contact",
        "crm.contact.version",
        "/lifecycle_stage",
    ),
    ("crm.contact.notes.text.v1", "crm.contact", "crm.contact.version", "/notes"),
    (
        "crm.contact_account_relationship.relationship_name.text.v1",
        "crm.contact_account_relationship",
        "crm.contact_account_relationship.version",
        "/relationship_name",
    ),
    (
        "crm.contact_account_relationship.role.text.v1",
        "crm.contact_account_relationship",
        "crm.contact_account_relationship.version",
        "/role",
    ),
    (
        "crm.contact_account_relationship.relationship_status.text.v1",
        "crm.contact_account_relationship",
        "crm.contact_account_relationship.version",
        "/relationship_status",
    ),
    (
        "crm.contact_account_relationship.notes.text.v1",
        "crm.contact_account_relationship",
        "crm.contact_account_relationship.version",
        "/notes",
    ),
    (
        "crm.opportunity.name.text.v1",
        "crm.opportunity",
        "crm.opportunity.version",
        "/name",
    ),
    (
        "crm.opportunity.stage.text.v1",
        "crm.opportunity",
        "crm.opportunity.version",
        "/stage",
    ),
    (
        "crm.opportunity.next_step.text.v1",
        "crm.opportunity",
        "crm.opportunity.version",
        "/next_step",
    ),
    (
        "crm.opportunity.notes.text.v1",
        "crm.opportunity",
        "crm.opportunity.version",
        "/notes",
    ),
    (
        "crm.activity.subject.text.v1",
        "crm.activity",
        "crm.activity.version",
        "/subject",
    ),
    (
        "crm.activity.activity_type.text.v1",
        "crm.activity",
        "crm.activity.version",
        "/activity_type",
    ),
    (
        "crm.activity.status.text.v1",
        "crm.activity",
        "crm.activity.version",
        "/status",
    ),
    (
        "crm.activity.details.text.v1",
        "crm.activity",
        "crm.activity.version",
        "/details",
    ),
    (
        "crm.query_report.summary.text.v1",
        "crm.query_report",
        "crm.query_report.version",
        "/semantic_summary",
    ),
)

CRM_SEMANTIC_FACET_DIGESTS = {
    "crm.account.name.text.v1": "sha256:844074702d2f465cc2f954b738943770117fa9f522ea2e1bc0f2ebafb1bdbb62",
    "crm.account.industry.text.v1": "sha256:7a055d353ddfa8ece9442b99606c646129c5df47ce61b652954ee3cba6a42bce",
    "crm.account.lifecycle_stage.text.v1": "sha256:fbc8f94a2653b3d94d1f5877b01ac8238e7e911ecb1bf2364ec318e22c0ce27c",
    "crm.account.billing_city.text.v1": "sha256:37ff779fad5c2bf31c4bdd7db1000f887288c030620876b021b39b0430e8fe11",
    "crm.account.billing_country.text.v1": "sha256:0e8122a258f99c761ad39d4e23040e338e0d3cc78243fbde10c53a06f3120f37",
    "crm.account.notes.text.v1": "sha256:4240d20b4801abd82dedb61943eeeb5d37fb00f7e0ace119ce4451f773da154c",
    "crm.contact.full_name.text.v1": "sha256:ee7562e720effa7980f1e67c6d84f98f1ab6f2afb65b50bdb0cf723855a004e9",
    "crm.contact.job_title.text.v1": "sha256:08f8bcd60503f9dbe5a76918b4205f3f07671a739eefb918c6dc1aabf742968f",
    "crm.contact.lifecycle_stage.text.v1": "sha256:d631bc175655e479dbd5cbf4f417a6e67f7f5713cd9825ed1871ab43d1c12271",
    "crm.contact.notes.text.v1": "sha256:9fe3c32534c34d4ab95e0a3c51cadb65749f35f28461167a1f2357919da2586c",
    "crm.contact_account_relationship.relationship_name.text.v1": (
        "sha256:f001ddaf0cb6678a294f81922a0600f0c23e49ea4e5e6f43878fb52fd4395088"
    ),
    "crm.contact_account_relationship.role.text.v1": (
        "sha256:efad8396996ac6712727e7cb11f12a51494fabfa4d0d94bceda8cc6f5d70b522"
    ),
    "crm.contact_account_relationship.relationship_status.text.v1": (
        "sha256:40339576316be51c6979fa64c4a40b1c1265e86031202a79f2d8e15358df467b"
    ),
    "crm.contact_account_relationship.notes.text.v1": (
        "sha256:e8c30c02d906d017e0080ebe8d1711122254fe904f272087d23ad68fe3743721"
    ),
    "crm.opportunity.name.text.v1": "sha256:45c2958ac9b2b353500a1ec156f355e4973ad41d697e547eb490d4942cfa4bd3",
    "crm.opportunity.stage.text.v1": "sha256:639495ca80d774a954fe0acc8aa0f64d4c1ceeda77ac2278f2d7c50a9f7c94df",
    "crm.opportunity.next_step.text.v1": "sha256:e48e1f4e291037f56c92234e03be5ff07bff2d24b1229637eb16bc496ab1ebb9",
    "crm.opportunity.notes.text.v1": "sha256:db79b0ae5af022df381e3e109356c814e1deb1abc6d80ed661afe67f41ed12e9",
    "crm.activity.subject.text.v1": "sha256:86c9eacf6645eea3bf3815a47805647b79358aa80c5f87abb93ec9bcfc2bfa95",
    "crm.activity.activity_type.text.v1": "sha256:e4ca031d206af4552cbf3673973c9eb8f4102e273eb281aebd03a85327b8f8ef",
    "crm.activity.status.text.v1": "sha256:9a3612c24dcbb5c277a47010c2df34a731a5bd427bb8200a5b909d85b2881a34",
    "crm.activity.details.text.v1": "sha256:16ef779460e808ced26571a6a85465744d0af0f8f90e84dd3dec64a1020a207e",
    "crm.query_report.summary.text.v1": "sha256:ab614bd655e23df51097db5215222e12a48755f16a1987752d5670c782eedd0e",
}


__all__ = (
    "CRM_SEMANTIC_FACETS",
    "CRM_SEMANTIC_FACET_DIGESTS",
    "CRM_SUPABASE_RELEVANCE_ALGORITHM_DIGEST",
    "CRM_SUPABASE_RELEVANCE_ALGORITHM_ID",
    "CRM_SUPABASE_RELEVANCE_AUTHORITY_ID",
    "CRM_SUPABASE_RELEVANCE_CORPUS_ID",
    "CRM_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST",
    "CRM_SUPABASE_RELEVANCE_FUNCTION",
    "CRM_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON",
    "CRM_SUPABASE_RELEVANCE_GENERATION_DIGEST",
    "CRM_SUPABASE_RELEVANCE_INDEX_GENERATION",
    "CRM_SUPABASE_RELEVANCE_PROVIDER_ID",
    "CRM_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST",
    "CRM_SUPABASE_RELEVANCE_RANKING_SPACE_ID",
    "CRM_SUPABASE_RELEVANCE_READINESS_FUNCTION",
    "CRM_SUPABASE_RELEVANCE_READINESS_REQUEST_SCHEMA_ID",
    "CRM_SUPABASE_RELEVANCE_READINESS_RESPONSE_SCHEMA_ID",
    "CRM_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_DIGEST",
    "CRM_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_ID",
    "CRM_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST",
    "CRM_SUPABASE_RELEVANCE_SCORE_SEMANTICS_DIGEST",
    "CRM_SUPABASE_RELEVANCE_SCORE_SEMANTICS_ID",
)
