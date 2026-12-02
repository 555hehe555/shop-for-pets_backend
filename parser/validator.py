"""Product validation and relevance filtering.

Validates normalized product dicts and rejects those that are obviously
invalid, incomplete, or not pet-related.
"""

import logging
import re
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Keywords that suggest a product is NOT pet-related
NON_PET_KEYWORDS = [
    r"\bhuman\b",
    r"\bpeople\b",
    r"\bhome\b",
    r"\bgarden\b",
    r"\bhousehold\b",
    r"\bcleaning\b",
    r"\bkitchen\b",
    r"\bbathroom\b",
    r"\bfurniture\b",
    r"\bappliance\b",
    r"\belectronics\b",
    r"\bphone\b",
    r"\blaptop\b",
    r"\bcomputer\b",
    r"\bclothing\b",
    r"\bapparel\b",
    r"\bshoe\b",
    r"\bwatch\b",
    r"\bjewelry\b",
    r"\bcosmetic\b",
    r"\bmakeup\b",
    r"\bperfume\b",
    r"\bvitamin\b",
    r"\bsupplement\b",  # human supplements
]

# Pet-related keywords that indicate a valid product
PET_POSITIVE_KEYWORDS = [
    r"\bpet\b",
    r"\bcat\b",
    r"\bdog\b",
    r"\bkitten\b",
    r"\bpuppy\b",
    r"\bfeline\b",
    r"\bcanine\b",
    r"\bbird\b",
    r"\bparrot\b",
    r"\bfish\b",
    r"\baquarium\b",
    r"\bhamster\b",
    r"\brabbit\b",
    r"\bguinea\b",
    r"\breptile\b",
    r"\bsnake\b",
    r"\bturtle\b",
    r"\blizard\b",
    r"\bpet\b",
    r"\banimal\b",
]

NON_PET_PATTERN = re.compile("|".join(NON_PET_KEYWORDS), re.IGNORECASE)
PET_POSITIVE_PATTERN = re.compile("|".join(PET_POSITIVE_KEYWORDS), re.IGNORECASE)


def _has_pet_context(text: str) -> bool:
    """Heuristic: does the product look pet-related?"""
    if not text:
        return False
    if NON_PET_PATTERN.search(text):
        return False
    if PET_POSITIVE_PATTERN.search(text):
        return True
    return False


class ProductValidator:
    """
    Validates normalized product dicts.  Products that fail validation are
    returned with a list of rejection reasons so the caller can decide what
    to do with them.
    """

    REQUIRED_FIELDS = (
        "channel3_id",
        "title",
    )

    MIN_TITLE_LENGTH = 3
    MIN_PRICE = Decimal("0.01")

    def validate(self, product: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate a single product.

        Returns (is_valid, list_of_reasons).  An empty reasons list means
        the product passed all checks.
        """
        reasons: List[str] = []

        # Required fields present
        for field in self.REQUIRED_FIELDS:
            if not product.get(field):
                reasons.append(f"missing required field: {field}")

        # Title sanity
        title = product.get("title", "")
        if len(title) < self.MIN_TITLE_LENGTH:
            reasons.append(f"title too short (< {self.MIN_TITLE_LENGTH} chars)")

        # Price sanity
        price = product.get("price")
        if price is not None:
            try:
                if Decimal(str(price)) < self.MIN_PRICE:
                    reasons.append("price <= 0")
            except Exception:
                reasons.append("invalid price format")
        else:
            reasons.append("missing price")

        # Currency sanity
        currency = product.get("currency", "")
        if currency and not re.match(r"^[A-Z]{3}$", str(currency)):
            reasons.append("currency code not 3-letter ISO")

        # Images - at least one with a valid URL
        images = product.get("images", [])
        if not images or not any(self._valid_image_url(img) for img in images):
            reasons.append("no valid image URL")

        # Pet relevance
        combined_text = " ".join(
            filter(
                None,
                [
                    product.get("title", ""),
                    product.get("description", ""),
                    product.get("category", ""),
                    product.get("brand", ""),
                ],
            )
        )
        if not _has_pet_context(combined_text):
            reasons.append("not pet-related (negative keyword match)")

        # Category/brand/species are optional but if present should be non-empty
        for field in ("category", "brand", "species"):
            val = product.get(field, "")
            if val is not None and isinstance(val, str) and not val.strip():
                # empty string is fine — treated as missing
                pass

        return len(reasons) == 0, reasons

    @staticmethod
    def _valid_image_url(image: Any) -> bool:
        if not isinstance(image, dict):
            return False
        url = image.get("url", "").strip()
        cleaned = image.get("cleaned_url", "").strip()
        return bool(url or cleaned)


def validate_product(product: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Convenience function: validate a single product."""
    return ProductValidator().validate(product)


def filter_products(
    products: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Tuple[Dict[str, Any], List[str]]]]:
    """
    Split a list of products into (valid, rejected_with_reasons).

    Rejected entries are returned with their rejection reasons for logging.
    """
    valid: List[Dict[str, Any]] = []
    rejected: List[Tuple[Dict[str, Any], List[str]]] = []

    validator = ProductValidator()
    for product in products:
        ok, reasons = validator.validate(product)
        if ok:
            valid.append(product)
        else:
            rejected.append((product, reasons))
            logger.debug("Rejected product %s: %s", product.get("channel3_id"), reasons)

    logger.info("Validation: %d valid, %d rejected", len(valid), len(rejected))
    return valid, rejected