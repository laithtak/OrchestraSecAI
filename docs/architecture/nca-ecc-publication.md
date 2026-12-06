# NCA ECC-2:2024 publication evidence packet

Status: proposed procedure for the intended first real framework. No NCA content has been qualified, ingested, or approved. The existing catalog API accepts only synthetic documents. This procedure must be completed before a non-synthetic publication path is enabled.

## Source and rights record

The proposed publisher is the Saudi National Cybersecurity Authority (NCA), and the proposed edition is Essential Cybersecurity Controls ECC-2:2024. These names are candidates from the product plan. The acquisition owner must obtain the authoritative publisher page and exact edition file, then record the following in a controlled evidence register before extraction. A search result, third-party mirror, or filename alone does not establish the edition.

| Field | Required record |
| --- | --- |
| Publisher and edition | Publisher's own edition designation, language, publication date and any amendment or errata identifier. |
| Source | Official landing page URL, retrieval time, final download URL, media type, file size, SHA-256 digest and retained original bytes. Record each Arabic and English file separately. |
| Applicability | Jurisdictions, entity types, effective date and interpretation boundaries confirmed by qualified reviewers. |
| Rights | Recorded permission or legal assessment covering ingestion, translation, derived control text, search indexing, model processing, display, export, SaaS use and customer-managed redistribution. Record the evidence, decision maker, date and any restrictions. Public download availability alone is insufficient. |
| Data handling | Approved storage location, tenant visibility, retention and allowed inference destinations for both the source and derived text. |
| Review | Named content author, independent qualified regulatory reviewer, publisher, role grants, approval date, exact source digest and exact draft digest. |

No official source URL or file digest has been verified for this packet. The acquisition owner must supply those values from the original publisher material. The rights owner must resolve SaaS and customer-managed permissions separately. Any restriction should be applied to the corresponding deployment and export path before publication.

## Qualification sequence

1. Archive the original source files with read-only access, record SHA-256 hashes, and verify that publisher, edition, language, dates and page count match the official source record. Keep original bytes for future audit and comparison.
2. Parse Arabic and English independently. Preserve exact page and section identifiers, document language, original wording and extraction method. Compare representative first, middle and final pages, all tables, Arabic text direction, numbering and control identifiers against the originals. Record mismatches and rejected extraction runs. OCR output needs manual checking of every control identifier and sampled prose before use.
3. Build a draft whose controls each carry the original source digest and page or section references. Keep translations and interpretations separate from source wording. A qualified reviewer checks the control inventory, hierarchy, applicability, evidence expectations and cross-language alignment against the original files. Record unresolved ambiguity as a draft annotation.
4. Compare the candidate against the previous immutable edition. Record added, removed and changed controls, changed applicability and references, and the effect on assessments pinned to older editions. Do not rewrite prior versions or approvals.
5. Have an independent qualified reviewer sign off the exact draft digest and source digests. A separate authorized publisher confirms rights, reviewer independence, and the deployment's allowed distribution before publishing. Record both decisions and immutable audit events.
6. Publish only through an API path that validates the source and rights record, enforces distinct actors, and persists an immutable version. Recheck all control references and digests after publication. Exercise tenant visibility and historical assessments. Reindex derived search records against the exact published version, verify counts and source references, and retain lexical search if vector processing fails.

A solo founder can author and operate the deployment but needs an external qualified reviewer for regulatory interpretation. An authorized publication decision should be recorded by a distinct actor after that review. If a second qualified reviewer or legally sufficient rights evidence cannot be obtained, the corpus stays a draft and the synthetic catalog remains the only published demonstration.

## Current implementation and required engineering gate

The catalog document schema in `apps/api/src/orchestrasecai/api/grc_catalog_schemas.py` requires `synthetic: true` and a `synthetic-` framework key. The API in `apps/api/src/orchestrasecai/api/v1/grc_catalog.py` stores an immutable draft digest, rejects self-publication, checks that digest on publication, and supports edition comparison. `apps/api/tests/integration/test_grc_catalog.py` verifies those controls and tenant isolation for synthetic catalogs. These checks qualify the mechanism only for synthetic content.

A reviewable engineering change is required before real NCA publication. It must introduce an explicit non-synthetic provenance and rights record, validate source digests and independent reviewer attestations, preserve source language and exact references, and enforce publication prerequisites on the server. The change also needs tests for absent or mismatched source hashes, rights restrictions, unqualified or self-review, immutable published versions, cross-tenant denial, edition comparison and reindex failure recovery. Migration and API compatibility for existing synthetic records must be preserved.

## Release evidence and blockers

The release record must link the authoritative source and rights decision, acquisition hashes, bilingual extraction review, signed content and publication approvals, exact repository commit and CI run, database migration rehearsal, browser workflow, reindex result and backup/restore evidence. The current blocker is the absence of a verified official source packet, usage rights for both deployment models, qualified independent review, and the non-synthetic publication implementation. No real regulatory catalog should be presented as authoritative until all four are complete.
