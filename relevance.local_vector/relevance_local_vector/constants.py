"""Stable identities and hard resource bounds for the local vector provider."""

from __future__ import annotations

PLUGIN_ID = "ai.branespace.relevance.local_vector"
QUERY_PROVIDER_ID = f"{PLUGIN_ID}.query"

RELEVANCE_QUERY_CAPABILITY_NAME = "relevance.query"
RELEVANCE_QUERY_CONTRACT_STEWARD_PLUGIN_ID = "ai.branespace.core.relevance"
RELEVANCE_QUERY_CONTRACT_ID = "relevance.query.v1"
RELEVANCE_QUERY_CONTRACT_DIGEST = (
    "sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323"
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

EXACT_ALGORITHM_ID = "relevance.local_vector.hybrid_exact.v1"
EXACT_ALGORITHM_DIGEST = "sha256:becb7d1fcf27d12b71d442e7946b8ca5cfeaa4721b4fd6ebd8d9e5394d9f5342"
HNSW_ALGORITHM_ID = "relevance.local_vector.hybrid_hnsw.v1"
HNSW_ALGORITHM_DIGEST = "sha256:2a210387f95258f704bf1d986fea1712e850dca2f0145a854fce7a1a001ba7e8"
NATIVE_IVF_ALGORITHM_ID = "relevance.local_vector.hybrid_native_ivf.v1"
NATIVE_IVF_ALGORITHM_DIGEST = (
    "sha256:4fedf5732379eb4991138ad211351bd6927fb5fe0542839b0e4686ffe730f86c"
)
NATIVE_HNSW_ALGORITHM_ID = "relevance.local_vector.hybrid_native_hnsw.v1"
NATIVE_HNSW_ALGORITHM_DIGEST = (
    "sha256:3ffb777b1a05bb23d210964f08ddfd2f56dc12c43439d0f29bfcb2d6e37f7cfa"
)
NATIVE_ALGORITHMS = {
    "ivf": (NATIVE_IVF_ALGORITHM_ID, NATIVE_IVF_ALGORITHM_DIGEST),
    "hnsw": (NATIVE_HNSW_ALGORITHM_ID, NATIVE_HNSW_ALGORITHM_DIGEST),
}
NATIVE_ALGORITHM_DIGESTS = dict(NATIVE_ALGORITHMS.values())
EXACT_INDEX_KIND_ID = "relevance.index.exact_f32.v1"
EXACT_INDEX_KIND_DIGEST = "sha256:ee24fc47bf26eb2f270f6f5700f3f773962266e1e8b78cd5d643a614c60f16ab"
HNSW_INDEX_KIND_ID = "relevance.index.usearch_hnsw.v1"
HNSW_INDEX_KIND_DIGEST = "sha256:49bbc98f6f151f6816945796d0885908c94aedc77c897dab089e732f2e8e1223"
RANKING_SPACE_ID = "relevance.local_vector.hybrid_tfidf.v1"
QUERY_AGGREGATION_ID = "relevance.local_vector.whole_focus_hybrid.v1"
QUERY_AGGREGATION_DIGEST = "sha256:be81a3d1d1751e7c33e308a1cc2f69b33f4dbbd2c095ebece99906a9d21a9818"
METRIC = "cosine"
NORMALIZATION = "unit_l2"
EXACT_RERANK_ID = "relevance.local_vector.hybrid_rerank"
EXACT_RERANK_VERSION = 3
RERANK_RULE_DIGEST = "sha256:e1b8213c984a6d8f7defb58d03a6b1fee15b75ea501e5c3c0efcf0cb5a6f87b9"
SCORE_SEMANTICS_ID = "relevance.local_vector.lexical_70_dense_30.v1"
SCORE_SEMANTICS_DIGEST = "sha256:7dac283d877a71ede0d12839b456ed28946e4e4d31e618850c6230204bc19fd9"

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
DOCUMENT_PAGE_SIZE = 8
KEY_PAGE_SIZE = 128
MAX_COW_SCANNED_ROWS = 4_000_000
MUTATION_DOCUMENT_CHUNK_SIZE = 8
MUTATION_TOMBSTONE_CHUNK_SIZE = 128

MAX_ELIGIBLE_EMBEDDING_TARGETS = 64
