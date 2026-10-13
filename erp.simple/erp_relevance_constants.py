from __future__ import annotations

ERP_SUPABASE_RELEVANCE_PROVIDER_ID = "ai.branespace.erp.simple.supabase_relevance"
ERP_SUPABASE_RELEVANCE_FUNCTION = "erp-semantic-query"
ERP_SUPABASE_RELEVANCE_READINESS_FUNCTION = "erp-semantic-readiness"
ERP_SUPABASE_RELEVANCE_READINESS_REQUEST_SCHEMA_ID = (
    "relevance.query.authority_local.readiness.request.v1"
)
ERP_SUPABASE_RELEVANCE_READINESS_RESPONSE_SCHEMA_ID = (
    "relevance.query.authority_local.readiness.response.v1"
)
ERP_SUPABASE_RELEVANCE_CORPUS_ID = "erp.simple.supabase.records.v1"
ERP_SUPABASE_RELEVANCE_AUTHORITY_ID = "ai.branespace.erp.simple/supabase"
ERP_SUPABASE_RELEVANCE_ALGORITHM_ID = "erp.semantic.pgvector_hnsw_cosine.v1"
ERP_SUPABASE_RELEVANCE_ALGORITHM_DIGEST = (
    "sha256:6483ad9efcdab4b9050af146f952f62f46b23c677b1f9b8fc7c988137a0ee665"
)
ERP_SUPABASE_RELEVANCE_INDEX_GENERATION = 1
ERP_SUPABASE_RELEVANCE_RANKING_SPACE_ID = "erp.semantic.gte_small_cosine.v1"
ERP_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST = (
    "sha256:d8e4f7540657eb094252c9abbd8ad29f7f5517e60cda20f6ee9916f9e16e21d5"
)
ERP_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST = (
    "sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef50b754dd"
)
ERP_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_ID = "semantic.text.field_utf8_nfkc.v1"
ERP_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_DIGEST = (
    "sha256:ac517f2202a686f19c6b797a7282f828fdf9dc31fe62b2c64ba83f3cdb77d06b"
)
ERP_SUPABASE_RELEVANCE_SCORE_SEMANTICS_ID = "erp.semantic.cosine_similarity.v1"
ERP_SUPABASE_RELEVANCE_SCORE_SEMANTICS_DIGEST = (
    "sha256:0eadd103b2621832b373abea5f4e39a9336121e6ea514f225b138a0dfe3ee3b5"
)
ERP_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST = (
    "sha256:79ddc64e5f4259bbf7ef7097ae2caed10ddbf9905afb89612ca63f89ad36ff3a"
)
ERP_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON = (
    '{"corpus_id":"erp.simple.supabase.records.v1","facet_bundle_digest":"sha256:79ddc64e5f42'
    '59bbf7ef7097ae2caed10ddbf9905afb89612ca63f89ad36ff3a","generation":1,"model":{"dimension'
    's":384,"model_id":"gte-small","normalization":"unit_l2","pooling":"mean_pool","runtime":'
    '"supabase.edge_runtime.builtin"},"ranking":{"algorithm_digest":"sha256:6483ad9efcdab4b90'
    '50af146f952f62f46b23c677b1f9b8fc7c988137a0ee665","algorithm_id":"erp.semantic.pgvector_h'
    'nsw_cosine.v1","candidate_limit":2048,"candidate_multiplier":8,"hnsw":{"ef_construction"'
    ':64,"ef_search":100,"m":16},"ranking_space_digest":"sha256:d8e4f7540657eb094252c9abbd8ad'
    '29f7f5517e60cda20f6ee9916f9e16e21d5","ranking_space_id":"erp.semantic.gte_small_cosine.v'
    '1","rerank_rule_digest":"sha256:047630b1b8329383d90a6eaec962733ae0c9fefb9f5a55dfbd5146ef'
    '50b754dd","score_semantics_digest":"sha256:0eadd103b2621832b373abea5f4e39a9336121e6ea514'
    'f225b138a0dfe3ee3b5","score_semantics_id":"erp.semantic.cosine_similarity.v1"},"represen'
    'tation":{"recipe_digest":"sha256:ac517f2202a686f19c6b797a7282f828fdf9dc31fe62b2c64ba83f3'
    'cdb77d06b","recipe_id":"semantic.text.field_utf8_nfkc.v1"},"schema_id":"erp.semantic.gen'
    'eration.v1","schema_version":1}'
)
ERP_SUPABASE_RELEVANCE_GENERATION_DIGEST = (
    "sha256:f5243c0479374531264ca4643bff8f7fd60522ac33dc4566e65a2dd5af7dc6be"
)

ERP_SEMANTIC_FACETS = (
    (
        "erp.business_partner.name.text.v1",
        "erp.business_partner",
        "erp.business_partner.version",
        "/name",
    ),
    (
        "erp.business_partner.partner_code.text.v1",
        "erp.business_partner",
        "erp.business_partner.version",
        "/partner_code",
    ),
    (
        "erp.business_partner.role.text.v1",
        "erp.business_partner",
        "erp.business_partner.version",
        "/role",
    ),
    (
        "erp.business_partner.status.text.v1",
        "erp.business_partner",
        "erp.business_partner.version",
        "/status",
    ),
    (
        "erp.business_partner.country.text.v1",
        "erp.business_partner",
        "erp.business_partner.version",
        "/country",
    ),
    (
        "erp.business_partner.payment_terms.text.v1",
        "erp.business_partner",
        "erp.business_partner.version",
        "/payment_terms",
    ),
    (
        "erp.business_partner.notes.text.v1",
        "erp.business_partner",
        "erp.business_partner.version",
        "/notes",
    ),
    ("erp.item.name.text.v1", "erp.item", "erp.item.version", "/name"),
    ("erp.item.sku.text.v1", "erp.item", "erp.item.version", "/sku"),
    ("erp.item.item_kind.text.v1", "erp.item", "erp.item.version", "/item_kind"),
    ("erp.item.unit_of_measure.text.v1", "erp.item", "erp.item.version", "/unit_of_measure"),
    ("erp.item.category.text.v1", "erp.item", "erp.item.version", "/category"),
    ("erp.item.status.text.v1", "erp.item", "erp.item.version", "/status"),
    ("erp.item.notes.text.v1", "erp.item", "erp.item.version", "/notes"),
    ("erp.warehouse.name.text.v1", "erp.warehouse", "erp.warehouse.version", "/name"),
    (
        "erp.warehouse.warehouse_code.text.v1",
        "erp.warehouse",
        "erp.warehouse.version",
        "/warehouse_code",
    ),
    ("erp.warehouse.city.text.v1", "erp.warehouse", "erp.warehouse.version", "/city"),
    ("erp.warehouse.country.text.v1", "erp.warehouse", "erp.warehouse.version", "/country"),
    ("erp.warehouse.status.text.v1", "erp.warehouse", "erp.warehouse.version", "/status"),
    ("erp.warehouse.notes.text.v1", "erp.warehouse", "erp.warehouse.version", "/notes"),
    (
        "erp.stock_position.position_name.text.v1",
        "erp.stock_position",
        "erp.stock_position.version",
        "/position_name",
    ),
    (
        "erp.stock_position.bin_code.text.v1",
        "erp.stock_position",
        "erp.stock_position.version",
        "/bin_code",
    ),
    (
        "erp.stock_position.status.text.v1",
        "erp.stock_position",
        "erp.stock_position.version",
        "/status",
    ),
    (
        "erp.stock_position.last_count_date.text.v1",
        "erp.stock_position",
        "erp.stock_position.version",
        "/last_count_date",
    ),
    (
        "erp.stock_position.notes.text.v1",
        "erp.stock_position",
        "erp.stock_position.version",
        "/notes",
    ),
    ("erp.order.order_number.text.v1", "erp.order", "erp.order.version", "/order_number"),
    ("erp.order.order_kind.text.v1", "erp.order", "erp.order.version", "/order_kind"),
    ("erp.order.order_date.text.v1", "erp.order", "erp.order.version", "/order_date"),
    ("erp.order.due_date.text.v1", "erp.order", "erp.order.version", "/due_date"),
    ("erp.order.status.text.v1", "erp.order", "erp.order.version", "/status"),
    ("erp.order.currency.text.v1", "erp.order", "erp.order.version", "/currency"),
    ("erp.order.owner.text.v1", "erp.order", "erp.order.version", "/owner"),
    ("erp.order.notes.text.v1", "erp.order", "erp.order.version", "/notes"),
    (
        "erp.order_line.description.text.v1",
        "erp.order_line",
        "erp.order_line.version",
        "/description",
    ),
    ("erp.order_line.status.text.v1", "erp.order_line", "erp.order_line.version", "/status"),
    ("erp.order_line.notes.text.v1", "erp.order_line", "erp.order_line.version", "/notes"),
    ("erp.invoice.invoice_number.text.v1", "erp.invoice", "erp.invoice.version", "/invoice_number"),
    ("erp.invoice.invoice_date.text.v1", "erp.invoice", "erp.invoice.version", "/invoice_date"),
    ("erp.invoice.due_date.text.v1", "erp.invoice", "erp.invoice.version", "/due_date"),
    ("erp.invoice.status.text.v1", "erp.invoice", "erp.invoice.version", "/status"),
    ("erp.invoice.currency.text.v1", "erp.invoice", "erp.invoice.version", "/currency"),
    ("erp.invoice.notes.text.v1", "erp.invoice", "erp.invoice.version", "/notes"),
    (
        "erp.payment.payment_reference.text.v1",
        "erp.payment",
        "erp.payment.version",
        "/payment_reference",
    ),
    ("erp.payment.payment_date.text.v1", "erp.payment", "erp.payment.version", "/payment_date"),
    ("erp.payment.method.text.v1", "erp.payment", "erp.payment.version", "/method"),
    ("erp.payment.status.text.v1", "erp.payment", "erp.payment.version", "/status"),
    ("erp.payment.notes.text.v1", "erp.payment", "erp.payment.version", "/notes"),
)

ERP_SEMANTIC_FACET_DIGESTS = {
    "erp.business_partner.name.text.v1": "sha256:600c560f997858252f93df72461b5bf59b2ec68055fbc6bef9d5b5ff5ee7e187",
    "erp.business_partner.partner_code.text.v1": (
        "sha256:54eafa7c0a5eeb9d92bf3cb3ba38fea4e5ad5d90f43c50becafbeedc3cc4accb"
    ),
    "erp.business_partner.role.text.v1": "sha256:c52d11a87664360e2c007cb003007f0f2ef767e9b8bc80fc0668640d007358f5",
    "erp.business_partner.status.text.v1": "sha256:46d911a33b33a2e8a968891520a913bd711513b262606ae81885da8da1e64434",
    "erp.business_partner.country.text.v1": "sha256:1d7d171eb83c03a2212fbc3a682facc2b6efc6bc5b6e04c31b8d877dc8856fc4",
    "erp.business_partner.payment_terms.text.v1": (
        "sha256:60d4f3fa4482c366932bff4ca3193005e608aff43a5290e9a08e8418c5828b94"
    ),
    "erp.business_partner.notes.text.v1": "sha256:790154aa52d119c15681aa6fbe2f78ee4deaedcb33b5513468004989efcfc53f",
    "erp.item.name.text.v1": "sha256:09646b2d06bae5766a7f032765ef89ba5c391845d70999f659dd3448408ee728",
    "erp.item.sku.text.v1": "sha256:abf0c513acb6de88f6bc34bf01d4af44c63e2e7f523eade04bda9fff9ca5b558",
    "erp.item.item_kind.text.v1": "sha256:3d3070fde99260ac89198c51aa86c942701fe49e2146453947144d959ec20dd4",
    "erp.item.unit_of_measure.text.v1": "sha256:d2f1ae512fec239844a4e35d4c873ed19622681cd78f66f1c9d1e2ababa1f8a8",
    "erp.item.category.text.v1": "sha256:fd74f60876c9980131d12051b28195a1ee108f11ff41266913d963026b0de869",
    "erp.item.status.text.v1": "sha256:31132fcbcd90155d6b13a3ce3a6f2673f19ece63178d0d69b3c699c720ed275f",
    "erp.item.notes.text.v1": "sha256:0edd6b18541949fd97f4f65c1e52400d05f80c72595a52ad05890b4880b569e0",
    "erp.warehouse.name.text.v1": "sha256:33b3fded1f2bcf3fc305462ec45f2b0e42158666645a17c2b627ec4ed6894019",
    "erp.warehouse.warehouse_code.text.v1": "sha256:6872243ec6a8018005b6f83a7675f04555584fb612b111b751cac434a277ba69",
    "erp.warehouse.city.text.v1": "sha256:bf1c0164d95f205a5cbf3f042db05e99e096e0e8a49ce5398ae7c5a9a47db1a4",
    "erp.warehouse.country.text.v1": "sha256:5185de87e4ed70f368eec4eeecb650945e2df2b07891412cd3b9cd74875cbc65",
    "erp.warehouse.status.text.v1": "sha256:6cb89cc90f57fbcfc9780b473c1f1a1af41cd49017b4c41b1f94979096ed6109",
    "erp.warehouse.notes.text.v1": "sha256:58d72a0e6f65ac2ef23fae9db55c5b0966c1a22daf759f44df73faf5428c8de5",
    "erp.stock_position.position_name.text.v1": (
        "sha256:efdfb3bef8d7c845a5a56c28ee35d0a37d55f8c9120ed9b6e977fdea4a105c6a"
    ),
    "erp.stock_position.bin_code.text.v1": "sha256:44b280a611090d60805d844275821beffb61fe211c8c48ceb832600d4116e7c4",
    "erp.stock_position.status.text.v1": "sha256:285b64c411c7c66ac44e631545ced0893da8a3956bca5188cc49295ecc60d5d1",
    "erp.stock_position.last_count_date.text.v1": (
        "sha256:0055118cae6227f24bc3b1c3854bdaba38c2f899c3aed70e83d82c0469a94c51"
    ),
    "erp.stock_position.notes.text.v1": "sha256:601b0601ac078c110ae25570820d0ec537711d85bee787740c4c8aa9dded4da1",
    "erp.order.order_number.text.v1": "sha256:4cd6f376f4d64408574c681c2caa7ce4bfe19a5f62f8d08befad61a658803f21",
    "erp.order.order_kind.text.v1": "sha256:eaff58abeba2660efa1cec2f6b7ae39549ead3055917a3e49b2bb0cf538095ea",
    "erp.order.order_date.text.v1": "sha256:97439bfb7f90d4f01876d19617397887400a63052236a91554daf6903806d12f",
    "erp.order.due_date.text.v1": "sha256:5d0993c2de1c9c73430165b2339e8820628bc45d03f1f45f01326351d155330a",
    "erp.order.status.text.v1": "sha256:d139fa290a7db542120f41e13e4a2164d0ae3c4f584d37d31fe31bd0e24cdfb7",
    "erp.order.currency.text.v1": "sha256:f2e338d15019ca2daa6ac25754dab8d8d5c74afaa46c738ba6e6b56ce3fe9bc3",
    "erp.order.owner.text.v1": "sha256:38a7c43676ed4db1f4d83d7aed317e6bb2278b2fafdcefd5ea5de3a7bf47ac94",
    "erp.order.notes.text.v1": "sha256:4d3baf90a3f41cdd5c70c2f1d27084cd925306355f30a4f93a81d0f97710335e",
    "erp.order_line.description.text.v1": "sha256:092a005b9f43da604ec3e0d6044191d1dbe838e4d60ccc20f29c9431afcaf9f3",
    "erp.order_line.status.text.v1": "sha256:80aac3e74235de2bc80e5517ddfa09e65ad0eca8e64ecefb1e92f44fd40b0326",
    "erp.order_line.notes.text.v1": "sha256:c4817123a0ea457430407140d9be6347bc048d28a73f0562638dc1921d0360aa",
    "erp.invoice.invoice_number.text.v1": "sha256:a723e740da6585b2a1d3a1c0d9047e180b1930bb1d4ae87f39aec71d790d5548",
    "erp.invoice.invoice_date.text.v1": "sha256:d816b658bc7b25225a49721ec68cedb4f0a834d348d136689224dec317d50304",
    "erp.invoice.due_date.text.v1": "sha256:5a562b15f5c204252bba0b2a2dc009e09c4266313c26f1af1731e7e13587227f",
    "erp.invoice.status.text.v1": "sha256:08012f9aba7da39508603edfd3fa33b4cb318e86a4f0507daba2cab44a2666fc",
    "erp.invoice.currency.text.v1": "sha256:ce47e154f1a747bd11d21f68205fb77c90cdc760e9580b63a09d564260f676d8",
    "erp.invoice.notes.text.v1": "sha256:c81039f77634ea3da95c09f5c997b24b47b1d01b5a478f3d6dbcf9c82b73813c",
    "erp.payment.payment_reference.text.v1": "sha256:6056e359339bf00b51de0489e5e55e9cb20c0d2ea2cdec783617918bbbf8e26a",
    "erp.payment.payment_date.text.v1": "sha256:ad7d72d9d57b1f6ddeec4d429e9e33bb6902eaef01d139bef9cc8de01857218c",
    "erp.payment.method.text.v1": "sha256:1c04c4650e7a1894fd8e2f245337ad87d5cbc77342648baafd59219b6a5cc2fe",
    "erp.payment.status.text.v1": "sha256:b8d56479b05a66db34dee63fa45a8ffdc76712492290f1a56c36f0bcb5ea6b91",
    "erp.payment.notes.text.v1": "sha256:588fb9f109a6581d1a43aa0506b2d553cd091fb9825b2ed0d259c17f3f9f6bcc",
}

__all__ = (
    "ERP_SEMANTIC_FACETS",
    "ERP_SEMANTIC_FACET_DIGESTS",
    "ERP_SUPABASE_RELEVANCE_ALGORITHM_DIGEST",
    "ERP_SUPABASE_RELEVANCE_ALGORITHM_ID",
    "ERP_SUPABASE_RELEVANCE_AUTHORITY_ID",
    "ERP_SUPABASE_RELEVANCE_CORPUS_ID",
    "ERP_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST",
    "ERP_SUPABASE_RELEVANCE_FUNCTION",
    "ERP_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON",
    "ERP_SUPABASE_RELEVANCE_GENERATION_DIGEST",
    "ERP_SUPABASE_RELEVANCE_INDEX_GENERATION",
    "ERP_SUPABASE_RELEVANCE_PROVIDER_ID",
    "ERP_SUPABASE_RELEVANCE_RANKING_SPACE_DIGEST",
    "ERP_SUPABASE_RELEVANCE_RANKING_SPACE_ID",
    "ERP_SUPABASE_RELEVANCE_READINESS_FUNCTION",
    "ERP_SUPABASE_RELEVANCE_READINESS_REQUEST_SCHEMA_ID",
    "ERP_SUPABASE_RELEVANCE_READINESS_RESPONSE_SCHEMA_ID",
    "ERP_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_DIGEST",
    "ERP_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_ID",
    "ERP_SUPABASE_RELEVANCE_RERANK_RULE_DIGEST",
    "ERP_SUPABASE_RELEVANCE_SCORE_SEMANTICS_DIGEST",
    "ERP_SUPABASE_RELEVANCE_SCORE_SEMANTICS_ID",
)
