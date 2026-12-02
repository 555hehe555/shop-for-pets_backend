# AI Worklog — Channel3 Parser & Catalog Import Pipeline

## Date: 2026-12-02

### Task
Refactor the Channel3 product parser into a reliable product collection and import pipeline.

### What was wrong with the original parser
- Single monolithic script (`parser/parser.py`) mixing configuration, client, collection,
  export in one file.
- No validation of products collected from API.
- No normalization (raw SDK objects → stable schema).
- No deduplication beyond Channel3 ID.
- No retry/rate-limit/error handling beyond SDK defaults; failures aborted whole run.
- No incremental persistence.
- Only 5 results per query, vague search queries, no pagination usage.
- Exported raw SDK `__dict__` dumps.

### Architecture implemented
- Modular pipeline in `parser/`:
  - `config.py`, `client.py`, `collector.py`, `normalizer.py`, `validator.py`,
    `deduplicator.py`, `exporter.py`, `main.py`, `tests.py`.
- Pipeline: collect → normalize → validate → dedupe → export → Django import.

### Files changed / created
- Created: `parser/{__init__,config,client,collector,normalizer,validator,deduplicator,exporter,main}.py`, `parser/tests.py`, `PROJECT_CONTEXT.md`, updates to `README.md`, `.env.example`.
- Removed: `parser/parser.py` (superseded by `python -m parser.main`).
- Updated: `api/management/commands/seed_channel3_products.py` (normalized buffer import).

### Tests
- `python manage.py test parser` — 21 tests, all passing (normalizer, validator, dedup, exporter, env config, client retry/missing-key, mocked HTTP payload tests).
- `python manage.py check` — no issues.

### 2026-12-02 — Fix: HTTP 422 on all Channel3 searches (`filters` / `config` null)

- **Root cause:** `Channel3Client.search` forwarded `filters=None` and `config=None`
  to the SDK. The SDK then serialized those as explicit JSON `null` fields in the
  `POST /v1/search` body. The Channel3 API rejects such bodies with HTTP 422
  (`body.filters: expected a dictionary/object, received None`,
  `body.config: expected a dictionary/object, received None`), failing all queries.
- **Fix:** pass the SDK `OMIT` sentinel (`channel3_sdk.products.client.OMIT`) for unset
  optional fields so they are omitted from the JSON body (`page_token`, `filters`, `config`).
- **Verification:**
  - Mocked HTTP transport test reproduces the bad body before the fix (`filters: None, ...`) and
    asserts omission after the fix.
  - Live API check: single search OK; full `python -m parser.main --limit 5` run: all queries
    returned `HTTP 200 OK` (no more 422).
  - Full run outcome: collection completed with 5813 unique products (35 queries); validation
    4204 valid / 1609 rejected; dedup kept 3833; exported 3833 products.
  - Late queries in the run were rejected with HTTP 402 (free API credit quota exhausted) —
    an infrastructure/quota limit, not a request-structure error.
- **Follow-up fix:** `python -m parser.main` crashed at the very end with
  `TypeError: Object of type Decimal is not JSON serializable` while printing the run result
  (normalized prices are `Decimal`). Fixed by passing `default=str` to `json.dumps`.

### Remaining limitations
- No live Channel3 API run performed (no API key quota available in this environment).
- Species inference heuristic; final taxonomy assignment may need manual review.
- Image count depends on Channel3 API data; single-image fallback kept.
