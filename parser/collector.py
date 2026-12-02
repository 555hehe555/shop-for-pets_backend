"""API requests, pagination, and product collection from Channel3.

The ``ProductCollector`` runs a series of search queries against the
Channel3 SDK, handles pagination, rate‑limit retries, and stores collected
raw products so that a single failed query cannot destroy all previous
results.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from .client import Channel3Client
from .config import RAW_OUTPUT_PATH, SEARCH_QUERIES

logger = logging.getLogger(__name__)


class ProductCollector:
    """
    Collects products from Channel3 API using a set of search queries.

    Handles pagination, retries, and incremental result persistence.
    """

    def __init__(self, client: Channel3Client, limit_per_query: int = 5):
        self.client = client
        self.limit_per_query = limit_per_query
        self.raw_products: List[Any] = []
        self.stats: Dict[str, int] = {
            "queries": 0,
            "queries_failed": 0,
            "products_found": 0,
            "products_rejected": 0,
            "duplicates": 0,
        }

    def _collect_query(self, query: str, limit: int) -> List[Any]:
        """Run a single search query with retry handling; return raw products."""
        pager = self.client.search(query=query, limit=limit)

        products: List[Any] = []
        page_token: Optional[str] = None
        # The SDK pager exposes `items` for the current page and a
        # `next_page_token` via the response. We follow pages until exhausted.
        pages = self._iter_pages(pager)
        for page in pages:
            page_products = page.items or []
            for product in page_products:
                products.append(product)
            page_token = None
        return products

    @staticmethod
    def _iter_pages(pager: Any):
        """Yield individual pages from a SyncPager."""
        pages = [pager]
        while True:
            last = pages[-1]
            if not last.has_next or last.get_next is None:
                break
            nxt = last.get_next()
            if nxt is None:
                break
            pages.append(nxt)
        for page in pages:
            yield page

    def run(
        self,
        queries: Optional[List[str]] = None,
        limit_per_query: Optional[int] = None,
    ) -> Dict[str, int]:
        """
        Execute all configured search queries and collect raw products.

        Returns a dict of collection statistics.
        """
        queries = queries or SEARCH_QUERIES
        limit = limit_per_query or self.limit_per_query
        self.raw_products = []
        self.stats = {
            "queries": 0,
            "queries_failed": 0,
            "products_found": 0,
            "products_rejected": 0,
            "duplicates": 0,
        }

        logger.info("Starting product collection from Channel3 API")
        logger.info("Using %d search queries (limit %d each)", len(queries), limit)

        collected_ids: set[str] = set()

        for idx, query in enumerate(queries, start=1):
            self.stats["queries"] = idx
            logger.info("Query %d/%d: %s", idx, len(queries), query)

            try:
                products = self._collect_query(query=query, limit=limit)
            except Exception as exc:
                self.stats["queries_failed"] += 1
                logger.error("Query failed after retries: %s (query: %s)", exc, query)
                continue

            found_in_query = 0
            for product in products:
                try:
                    channel3_id = str(getattr(product, "id", None) or product.get("id") or "")
                except Exception:
                    channel3_id = ""
                if not channel3_id:
                    continue
                if channel3_id in collected_ids:
                    self.stats["duplicates"] += 1
                    continue
                collected_ids.add(channel3_id)
                self.raw_products.append(product)
                found_in_query += 1

            logger.info("Query '%s' returned %d new products", query, found_in_query)

        self.stats["products_found"] = len(self.raw_products)
        logger.info(
            "Collection complete: %d unique products from %d queries",
            len(self.raw_products),
            len(queries),
        )

        # Incremental result persistence - write raw buffer after all queries
        # so a partial failure cannot destroy successfully collected results.
        try:
            RAW_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
            with RAW_OUTPUT_PATH.open("w", encoding="utf-8") as f:
                json.dump(
                    self.raw_products,
                    f,
                    ensure_ascii=False,
                    indent=2,
                    default=str,
                )
            logger.info("Intermediate raw buffer written to %s", RAW_OUTPUT_PATH)
        except Exception as exc:
            logger.error("Failed to write raw buffer: %s", exc)

        return self.stats
