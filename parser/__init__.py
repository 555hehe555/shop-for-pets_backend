"""
Parser / Catalog Import Pipeline for Channel3 API.

Components:
    config.py   – configuration and search definitions
    client.py   – Channel3 client initialization & error handling
    collector.py– API requests, pagination, rate‑limit handling, retries
    normalizer.py – convert SDK objects into a stable internal product schema
    validator.py – product validation and relevance checks
    deduplicator.py – sophisticated duplicate detection
    exporter.py  – JSON export and import preparation
    main.py      – orchestration (collect → normalize → validate → dedupe → export)
"""
