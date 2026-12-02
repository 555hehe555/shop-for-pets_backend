# Shop for Pets — Backend & Channel3 Parser Context

## Project Overview

Django REST backend (`shop-for-pets_backend`) + React frontend (`shop-for-pets_frontend`).

- Python 3.12, Django 5.0, DRF, SimpleJWT, django-filter, drf-spectacular, Pillow.
- SQLite (local) / PostgreSQL (prod).
- Product catalog imported from the **Channel3** API (`channel3-sdk`).

## Product Domain Model

### Product (api.models.Product)

- `title`, `description`, `price`, `discount`, `currency`, `is_available`, `channel3_id`.
- FKs: `species`, `category`, `brand` (all nullable).

### ProductImage (api.models.ProductImage)

- One image per row with `image`, `image_medium`, `image_thumbnail`, `alt`, `is_main`.
- Used for the frontend catalog (list uses thumbnail, retrieve uses medium).

### Taxonomy

- `Species` (e.g. Cat, Dog, Bird, Fish, Small animal, Reptile).
- `Category` (e.g. Food, Treats, Toys, Accessories, Beds & Furniture, ...).
- `Brand` (e.g. Royal Canin, Purina, Whiskas, ...).

### Product vs Offer

The application is not designed as a multi-store marketplace with an Offer entity.
The existing `Product` model already carries price/discount/currency/availability.

Decision: keep a single `Product` record; choose a single merchant offer from the
Channel3 response (`offers`). No parallel Offer model is introduced.

## Channel3 SDK Findings (channel3-sdk 4.9.0)

- `client.products.search(query=..., limit=5, page_token=..., filters=..., config=...)`
- `limit` default 20, max 30.
- Pagination via `page_token` (SearchResponse.next_page_token) → `SyncPager`.
- Product fields: `id`, `title`, `description`, `brands[]`, `images[]`, `category`,
  `gender`, `age`, `materials`, `key_features`, `colors`, `offers[]`, `variants`,
  `structured_attributes`, `ratings`.
- Offer fields: `url`, `domain`, `price{price, compare_at_price, currency}`,
  `availability` (InStock/OutOfStock), `condition`, `dimensions`.
- Image fields: `url`, `cleaned_url`, `is_main_image`, `shot_type`, `alt_text`.
- Errors: `BadGatewayError`, `BadRequestError`, `ServiceUnavailableError`,
  `TooManyRequestsError`, etc. (subclasses of ApiError).
- Retry behavior: SDK client `max_retries=2`; our client adds backoff.

### Critical SDK request-serialization detail (fixed 2026-12-02)

- The SDK builds the JSON body for `POST /v1/search` and uses an `OMIT` sentinel
  (`Ellipsis`, from `channel3_sdk.products.client.OMIT`) to strip optional keys from
  the payload. Passing `None` explicitly results in the key being serialized as JSON
  `null` (e.g. `"filters": null`, `"config": null`).
- The Channel3 API rejects such bodies with HTTP 422:
  - `body.filters`: expected a dictionary/object, received `None`
  - `body.config`: expected a dictionary/object, received `None`
- Fix: `Channel3Client.search` now passes the `OMIT` sentinel for unset optional
  fields (`page_token`, `filters`, `config`) so they are omitted from the JSON body.
  Explicitly supplied values are forwarded unchanged.
- Verified with mocked HTTP transport tests
  (`parser.tests.ClientTests.test_client_search_omits_null_filters_and_config_from_request_body`)
  and a live API search.

## Parser Pipeline (parser/)

- `parser/config.py` — env vars, search queries, brand/species/category maps, paths.
- `parser/client.py` — `Channel3Client` (init, retries, API key handling).
- `parser/collector.py` — `ProductCollector` (queries, pagination, incremental raw buffer).
- `parser/normalizer.py` — `normalize_product` (SDK object/dict → normalized dict).
- `parser/validator.py` — `ProductValidator` / `filter_products`.
- `parser/deduplicator.py` — `Deduplicator`.
- `parser/exporter.py` — `export_products` (JSON array).
- `parser/main.py` — `run_pipeline` orchestration.
- `parser/tests.py` — unit tests (13 tests).

Flow: collect raw → normalize → validate → dedupe → export → Django import.

### Buffers

- `parser/raw_buffer.json` — raw collected products (JSON array).
- `parser/products_buffer.json` — normalized, validated, deduplicated products (JSON array).

## Data Quality Rules

- Brands normalized (Royal Canin, Purina, Whiskas, ...).
- Species inferred (Cat, Dog, Bird, Fish, Small animal, Reptile).
- Categories mapped to compact taxonomy (Food, Treats, Toys, Accessories, Beds & Furniture, ...).
- Prices stored as Decimal; discount = compare_at − price when compare_at > price.
- Currency uppercased ISO 3-letter.

## Import (Django)

`python manage.py seed_channel3_products [--limit N] [--skip-images]`.

- Reads `parser/products_buffer.json`.
- `update_or_create` on `channel3_id`.
- Adds `ProductImage` rows from normalized `images`.

## Testing

- `python manage.py test parser` — parser unit tests (21 tests, incl. env config + mocked HTTP transport tests).
- `python manage.py check` — Django system check.

## Known Limitations

- Channel3 search `limit` max 30 per query; pagination limited.
- Species inference is heuristic (keyword based) — final assignment should be reviewed.
- Image count depends on API data.
- No real API run performed in this environment (no API key quota available).
