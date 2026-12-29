# GRC hybrid retrieval

Artifact extraction stores tenant-scoped text chunks. The `008_grc_artifact_vectors` migration adds optional 384-dimensional pgvector embeddings for those chunks. The database must have the `vector` extension available; hosted CI uses the pgvector PostgreSQL image. Hybrid retrieval has no external vector database cost.

DOCX extraction records the table and row number for top-level tables. Complete rows with ordinary cells retain their exact cell text. Merged cells, nested tables, and rows split across chunks remain searchable text without claimed cell structure. DOCX page numbers are unavailable because the file format does not encode rendered pagination. PDF, TXT and JSON extraction likewise does not claim table cells. CSV rows retain cells when a complete row fits one chunk.

`persist_chunk_embeddings` accepts output from a configured trusted embedding provider and records its `model_id`. It rejects an artifact from another tenant or assessment, an inactive evidence revision, unknown chunk ordinals, and invalid vectors. The current artifact worker does not call a live embedding model. The API therefore continues to use PostgreSQL full-text search until a provider is configured and connected in a later change.

`search_artifacts` accepts an optional query vector plus matching `model_id` for internal callers. Its query joins model-specific vectors to ready chunks, applies tenant, assessment, and current unexpired revision predicates, then ranks lexical and semantic matches. Results retain artifact ID, revision ID, SHA-256, page, section, and text for citations. Without a vector, the existing lexical path remains available.

The embedding foreign key cascades when a retained artifact's text chunks are purged. This keeps the retention worker from leaving orphan vectors.

The deterministic one-hot vectors in the integration test are synthetic fixtures. They prove vector storage, retrieval, tenant boundaries, model isolation, and revision invalidation; they make no claim about semantic quality. A production embedding model needs separate quality and adversarial evaluation before activation.

## Configured private embedding increment

The `artifact_embedding` tenant AI route may select one private OpenAI-compatible or vLLM provider from `GRC_AI_PROVIDERS_JSON`. The provider must expose `/embeddings`, return exactly 384 finite, nonzero values, and use a model identity whose provider ID plus model name fits the stored 80-character identifier. External providers, fallback routes, and priced routes are rejected for this increment. Missing configuration leaves the existing lexical retrieval path available.

After extraction marks an artifact ready, ARQ queues one embedding task per artifact. Each task handles one current chunk, charges a conservative byte-based token estimate against the tenant's daily Redis budget, persists a vector under `provider@model`, and queues the next chunk. Failed calls leave no partial vector and ARQ applies bounded retries. An operator can requeue `embed_grc_artifact_task` with a string artifact UUID after repairing a provider outage. Existing embeddings remain tied to the original model identity. Automatic backfill, full model-change reprocessing, commercial provider pricing and model-specific quality measurements remain release work.
