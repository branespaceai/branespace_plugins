"""Stable identities and hard resource bounds for the local vector provider."""

from __future__ import annotations

PLUGIN_ID = "ai.branespace.relevance.local_vector"
QUERY_PROVIDER_ID = f"{PLUGIN_ID}.query"

RELEVANCE_QUERY_CAPABILITY_NAME = "relevance.query"
RELEVANCE_QUERY_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.relevance"
RELEVANCE_QUERY_CONTRACT_ID = "relevance.query.v1"
RELEVANCE_QUERY_CONTRACT_DIGEST = (
    "sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078"
)

HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID = "relevance.projection.host_local.worker.request.v1"
HOST_PROJECTION_WORKER_FACET_ID = "relevance.projection.host_local.worker.v1"
HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID = "relevance.projection.host_local.provider_receipt.v1"
HOST_PROJECTION_PROVIDER_RECOVERY_OUTCOME_SCHEMA_ID = (
    "relevance.projection.host_local.provider_recovery_outcome.v1"
)
HOST_PROJECTION_PLANNER_FACET_ID = "relevance.projection.host_local.planner.v1"
HOST_PROJECTION_PLANNER_REQUEST_SCHEMA_ID = "relevance.projection.host_local.planner.request.v1"
HOST_PROJECTION_PLANNER_RESPONSE_SCHEMA_ID = "relevance.projection.host_local.planner.response.v1"
HOST_PROJECTION_EMBEDDING_TARGET_SCHEMA_ID = "relevance.projection.host_local.embedding_target.v1"
HOST_PROJECTION_GENERATION_SCHEMA_ID = "relevance.projection.host_local.generation.v1"
HOST_PROJECTION_BASE_GENERATION_SCHEMA_ID = "relevance.projection.host_local.base_generation.v1"
PROVIDER_PROJECTION_KEY_PROTOCOL = "branespace.relevance_local_vector_projection_key.v1"
HOST_PROJECTION_RANKING_DESCRIPTOR_SCHEMA_ID = (
    "relevance.projection.host_local.ranking_descriptor.v1"
)

EXACT_ALGORITHM_ID = "relevance.local_vector.exact_f32.v2"
EXACT_ALGORITHM_DIGEST = "sha256:784774bd5dea1ffa6091cfe14a87692b9f37c79a53a8498e26b02b9f6ebb01e1"
HNSW_ALGORITHM_ID = "relevance.local_vector.usearch_hnsw_exact_f32.v2"
HNSW_ALGORITHM_DIGEST = "sha256:f701c5883d87decfd82ee80a992d6aac232fa2cbafcaf529a47c131bf526a059"
EXACT_INDEX_KIND_ID = "relevance.index.exact_f32.v1"
EXACT_INDEX_KIND_DIGEST = "sha256:ee24fc47bf26eb2f270f6f5700f3f773962266e1e8b78cd5d643a614c60f16ab"
HNSW_INDEX_KIND_ID = "relevance.index.usearch_hnsw.v1"
HNSW_INDEX_KIND_DIGEST = "sha256:49bbc98f6f151f6816945796d0885908c94aedc77c897dab089e732f2e8e1223"
RANKING_SPACE_ID = "relevance.local_vector.cosine_f32.v1"
QUERY_AGGREGATION_ID = "relevance.local_vector.whole_focus_max_cosine.v1"
QUERY_AGGREGATION_DIGEST = "sha256:b8b7e7c6c85e315f06ccf9636d9dde38a74e37c090e832ce2c2b1f49c25e8ac2"
METRIC = "cosine"
NORMALIZATION = "unit_l2"
EXACT_RERANK_ID = "relevance.local_vector.cosine_f32_rerank"
EXACT_RERANK_VERSION = 2
RERANK_RULE_DIGEST = "sha256:fbce5da931ccb0bf0830cc6a1c6f8c7599e1359adeeca30ff231629291e69e33"
SCORE_SEMANTICS_ID = "relevance.local_vector.cosine_score.v1"
SCORE_SEMANTICS_DIGEST = "sha256:495969fe7da9d47a0ba783b03e91292b0b79b02f8e790a50746ad8380767a11e"

MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID = "model.embed.vector_space.v1"
MODEL_EMBED_VECTOR_ENCODING = "base64-f32le"
MODEL_EMBED_DISTANCE_METRIC = "cosine"

EXACT_SCAN_LIMIT = 4_096
MAX_INDEX_ITEMS = 1_000_000
MAX_MAINTENANCE_ITEMS = 64
MAX_MAINTENANCE_TOMBSTONES = 256
MAX_DOCUMENT_CHARACTERS = 32_768
MAX_DOCUMENT_UTF8_BYTES = 1_048_576
MAX_QUERY_RESULTS = 256
MAX_QUERY_TEXT_ITEMS = 16
ANN_CANDIDATE_MULTIPLIER = 8
ANN_MIN_CANDIDATES = 64
ANN_CACHE_GENERATIONS = 4
MAX_GENERATION_CHAIN_DEPTH = 64
DOCUMENT_PAGE_SIZE = 16
KEY_PAGE_SIZE = 128
MAX_COW_SCANNED_ROWS = 4_000_000
MUTATION_DOCUMENT_CHUNK_SIZE = 16
MUTATION_TOMBSTONE_CHUNK_SIZE = 128

MAX_ELIGIBLE_EMBEDDING_TARGETS = 64
