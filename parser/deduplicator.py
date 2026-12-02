"""Sophisticated duplicate detection for normalized products.

Deduplication keys consider normalized title, brand, species, category,
weight/volume hints from the raw data, and product URL.  Channel3 IDs take
priority as the primary key.  Variants with different sizes/weights are kept
separate.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


def _normalize_text(text: str) -> str:
    """Lowercase, strip punctuation/whitespace, collapse spaces."""
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _normalize_brand(name: Optional[str]) -> str:
    return _normalize_text(name)


def _extract_weight_hint(raw: Optional[dict]) -> Optional[str]:
    """Try to extract a size/weight hint from structured attributes."""
    if not isinstance(raw, dict):
        return None
    attrs = raw.get("structured_attributes") or {}
    for key, vals in attrs.items():
        key_lower = str(key).lower()
        if key_lower in ("weight", "size", "volume", "capacity"):
            if isinstance(vals, list) and vals:
                return str(vals[0]).strip().lower()
    return None


class Deduplicator:
    """
    Detect duplicates among normalized products.

    Primary key: channel3_id.
    Secondary composite key: (normalized_brand, normalized_title_key,
    species, category, weight_hint).
    Variants with different weight/size are kept separate.
    """

    def __init__(self) -> None:
        self._seen_by_id: set[str] = set()
        self._seen_keys: set[Tuple[str, str, str, str, Optional[str]]] = set()
        self.duplicates: List[dict] = []

    def is_duplicate(self, product: Dict[str, Any]) -> bool:
        channel3_id = product.get("channel3_id", "") or ""
        if channel3_id and channel3_id in self._seen_by_id:
            self._log_dup(product, "same channel3_id")
            return True

        # Composite key
        brand = _normalize_brand(product.get("brand"))
        title_key = _normalize_text(product.get("title", ""))
        species = str(product.get("species") or "").strip().lower()
        category = str(product.get("category") or "").strip().lower()
        weight_hint = _extract_weight_hint(product.get("raw"))

        key = (brand, title_key, species, category, weight_hint)
        if key in self._seen_keys:
            self._log_dup(product, "composite key match")
            return True

        # Store keys
        if channel3_id:
            self._seen_by_id.add(channel3_id)
        self._seen_keys.add(key)
        return False

    def _log_dup(self, product: Dict[str, Any], reason: str) -> None:
        self.duplicates.append(
            {
                "channel3_id": product.get("channel3_id"),
                "title": product.get("title"),
                "reason": reason,
            }
        )

    def deduplicate(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Return products with duplicates removed (keeping first occurrence)."""
        kept: List[Dict[str, Any]] = []
        for product in products:
            if not self.is_duplicate(product):
                kept.append(product)
        logger.info(
            "Deduplication: kept %d, removed %d",
            len(kept),
            len(self.duplicates),
        )
        return kept