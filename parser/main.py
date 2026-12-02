"""
Orchestration entry point for the Channel3 product pipeline.

Usage (as a Django management command or standalone script):

    from parser.main import run_pipeline

    stats = run_pipeline(client, limit=10)
    print(stats)

The pipeline performs:
    1. Collect raw products via Channel3 search queries.
    2. Normalize each product into an internal schema.
    3. Validate required fields and pet relevance.
    4. Deduplicate by normalized identity.
    5. Export a structured JSON buffer (products_buffer.json).
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List

from .client import Channel3Client
from .collector import ProductCollector
from .normalizer import normalize_product
from .validator import filter_products
from .deduplicator import Deduplicator
from .exporter import export_products

BUFFER_VERSION = 1
logger = logging.getLogger(__name__)


def run_pipeline(
    client: Channel3Client,
    limit_per_query: int = 5,
) -> Dict[str, Any]:
    """
    Full pipeline:

        collect → normalize → validate → dedupe → export

    Returns a dict with keys:
        - collected_stats
        - valid_products
        - rejected_products
        - buffer_path
    """
    # 1. Collect raw products
    collector = ProductCollector(client, limit_per_query)
    raw_stats = collector.run()

    # 2. Normalize raw products to internal schema
    normalized_raw: List[Dict[str, Any]] = []
    for raw in collector.raw_products:
        try:
            norm = normalize_product(raw)
            normalized_raw.append(norm)
        except Exception as exc:
            logger.warning(
                "Normalization failed for %s: %s",
                raw.get("channel3_id", ""),
                exc,
            )
            continue

    # 3. Validate
    valid, rejected = filter_products(normalized_raw)

    # 4. Deduplicate
    deduped = Deduplicator().deduplicate(valid)

    # 5. Export
    output_path = export_products(deduped, version=BUFFER_VERSION)

    return {
        "collected_stats": raw_stats,
        "valid_count": len(deduped),
        "rejected_count": len(rejected),
        "buffer_path": str(output_path),
        "deduped_products": deduped,
    }


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 2:
        print("Usage: python -m parser.main [--limit N]")
        sys.exit(1)

    limit = 5
    if "--limit" in sys.argv:
        idx = sys.argv.index("--limit") + 1
        if idx < len(sys.argv):
            limit = int(sys.argv[idx])

    client = Channel3Client()
    result = run_pipeline(client, limit_per_query=limit)
    # `default=str` allows Decimal values (prices) to be rendered in the report.
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))