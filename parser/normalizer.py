"""Normalization of Channel3 product data into a stable internal schema.

The normalized product dict is JSON-serializable and is consumed by the
validator, deduplicator, exporter and the Django management command.

Handles both raw Channel3 SDK objects / responses and already-normalized
dicts through small helpers, so the rest of the pipeline never depends on
Channel3 SDK models directly.
"""

from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional


def _get(obj: Any, name: str, default: Any = None) -> Any:
    """Read ``name`` from a dict or attribute-based object."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _to_decimal(value: Any) -> Optional[Decimal]:
    """Safely convert a value to a Decimal."""
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _normalize_brand(brands: Any) -> Optional[str]:
    """Extract a single canonical brand name from the brands list."""
    if not brands:
        return None

    first = brands[0] if isinstance(brands, (list, tuple)) else brands

    if isinstance(first, str):
        return first.strip() or None

    name = _get(first, "name")

    if not isinstance(name, str):
        return None

    name = name.strip()
    return name or None


def _extract_offer(offers: Any) -> Dict[str, Any]:
    """
    Pick the best offer (in-stock / new preferred, then cheapest amount) and
    return a dict with price / compare_at / currency / availability / url / domain.
    """
    if not offers:
        return {}

    best: Optional[Dict[str, Any]] = None

    candidates: List[Any] = offers if isinstance(offers, list) else [offers]
    for offer in candidates:
        price_obj = _get(offer, "price")
        if price_obj is None:
            continue
        amount = _to_decimal(_get(price_obj, "price"))
        if amount is None or amount <= 0:
            continue
        compare_at = _to_decimal(_get(price_obj, "compare_at_price"))
        currency = str(_get(price_obj, "currency", "USD") or "USD").strip().upper() or "USD"
        availability = str(_get(offer, "availability", "") or "").strip()
        condition = _get(offer, "condition")
        candidate = {
            "amount": amount,
            "compare_at": compare_at,
            "currency": currency,
            "availability": availability,
            "condition": condition,
            "url": str(_get(offer, "url", "") or ""),
            "domain": str(_get(offer, "domain", "") or ""),
        }

        if best is None:
            best = candidate
            continue

        def score(c: Dict[str, Any]) -> tuple:
            in_stock_new = c["availability"] == "InStock" and c["condition"] in (None, "new")
            in_stock = c["availability"] == "InStock"
            return (in_stock_new, in_stock, -c["amount"])

        if score(candidate) > score(best):
            best = candidate

    return best or {}


def _extract_images(images: Any) -> List[Dict[str, Any]]:
    """Extract a list of distinct image dicts, preserving original URLs."""
    result: List[Dict[str, Any]] = []
    seen_urls: set = set()

    image_list: List[Any] = images if isinstance(images, list) else (
        [images] if images is not None else []
    )
    for image in image_list:
        url = str(_get(image, "url", "") or "").strip()
        cleaned = str(_get(image, "cleaned_url", "") or "").strip()
        if not url and not cleaned:
            continue
        primary = cleaned or url
        if not primary or primary in seen_urls:
            continue
        seen_urls.add(primary)
        result.append(
            {
                "url": url,
                "cleaned_url": cleaned,
                "is_main": bool(_get(image, "is_main_image", False)),
                "alt_text": str(_get(image, "alt_text", "") or ""),
            }
        )
    return result


def _extract_category(category: Any) -> Optional[str]:
    """Extract a human-readable category title."""
    if category is None:
        return None

    if isinstance(category, str):
        return category.strip() or None

    title = _get(category, "title")
    if isinstance(title, str) and title.strip():
        return title.strip()

    slug = _get(category, "slug")
    if isinstance(slug, str) and slug.strip():
        return slug.strip()

    return None


def _infer_species(*texts: Any) -> Optional[str]:
    """Infer a pet species from category / title / brand text."""
    combined = " ".join(str(t or "") for t in texts).lower()

    species_rules = [
        ("rabbit", "Small animal"),
        ("hamster", "Small animal"),
        ("guinea pig", "Small animal"),
        ("small animal", "Small animal"),
        ("guinea", "Small animal"),
        ("feline", "Cat"),
        ("kitten", "Cat"),
        ("cat food", "Cat"),
        ("cat toy", "Cat"),
        ("cat ", "Cat"),
        ("cats", "Cat"),
        ("canine", "Dog"),
        ("puppy", "Dog"),
        ("dog ", "Dog"),
        ("dogs", "Dog"),
        ("parrot", "Bird"),
        ("bird ", "Bird"),
        ("birds", "Bird"),
        ("aquarium", "Fish"),
        ("fish ", "Fish"),
        ("reptile", "Reptile"),
        ("snake", "Reptile"),
        ("lizard", "Reptile"),
        ("turtle", "Reptile"),
    ]

    for needle, species in species_rules:
        if needle in combined:
            return species
    return None


def normalize_product(raw_product: Any) -> Dict[str, Any]:
    """
    Convert a Channel3 product (SDK model, raw response dict, or normalized
    dict) into a normalized dict with consistent types and a stable schema.

    Missing or optional fields are handled safely and never raise.
    """
    channel3_id = str(_get(raw_product, "channel3_id") or _get(raw_product, "id") or "").strip()
    title = str(_get(raw_product, "title", "") or "").strip()
    description = str(_get(raw_product, "description", "") or "").strip()

    offers = _get(raw_product, "offers")
    source_url = str(_get(raw_product, "source_url", "") or "")
    price_obj = _get(raw_product, "price")
    price = _to_decimal(price_obj)
    compare_at_raw = _get(raw_product, "compare_at_price")
    compare_at = _to_decimal(compare_at_raw)

    if offers:
        offer = _extract_offer(offers)
        amount = offer.get("amount", Decimal("0"))
        compare_at = offer.get("compare_at")
        currency = offer.get("currency", "USD")
        is_available = offer.get("availability", "InStock") == "InStock"
        source_url = offer.get("url", "") or source_url
        price = amount
    elif price is None or price <= 0:
        offer = _extract_offer(offers)
        price = offer.get("amount", Decimal("0"))
        compare_at = offer.get("compare_at")
        currency = offer.get("currency", "USD")
        is_available = offer.get("availability", "InStock") == "InStock"
        source_url = offer.get("url", "") or source_url
    else:
        currency = str(_get(raw_product, "currency", "USD") or "USD").strip().upper() or "USD"
        is_available = bool(_get(raw_product, "is_available", True))

    if compare_at is None:
        compare_at = None

    images = _extract_images(_get(raw_product, "images"))
    brand = _normalize_brand(_get(raw_product, "brands") or _get(raw_product, "brand"))
    category = _extract_category(_get(raw_product, "category"))
    species = _infer_species(category, title, brand)

    if isinstance(raw_product, dict):
        raw_snapshot: Dict[str, Any] = dict(raw_product)
    else:
        try:
            raw_snapshot = {
                key: _get(raw_product, key)
                for key in (
                    "id",
                    "title",
                    "description",
                    "category",
                    "brands",
                    "images",
                    "offers",
                    "gender",
                    "age",
                    "materials",
                    "key_features",
                    "structured_attributes",
                )
                if _get(raw_product, key) is not None
            }
        except Exception:
            raw_snapshot = {}

    return {
        "channel3_id": channel3_id,
        "title": title,
        "description": description,
        "price": price or Decimal("0"),
        "compare_at_price": compare_at,
        "currency": currency,
        "is_available": is_available,
        "category": category,
        "species": species,
        "brand": brand,
        "source_url": source_url,
        "images": images,
        "raw": raw_snapshot,
    }
