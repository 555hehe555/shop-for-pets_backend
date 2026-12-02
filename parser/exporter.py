"""JSON export and import preparation for validated products."""

import json
import logging
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

from .config import OUTPUT_PATH

logger = logging.getLogger(__name__)

BUFFER_VERSION = 1


def _jsonable(value: Any) -> Any:
    """Convert Decimal values and other non-JSON types to JSON-friendly values."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (set, tuple)):
        return list(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if hasattr(value, "dict"):
        return _jsonable(value.dict())
    if hasattr(value, "to_dict"):
        return _jsonable(value.to_dict())
    return value


def export_products(
    products: List[Dict[str, Any]],
    output_path: Path = OUTPUT_PATH,
    version: int = BUFFER_VERSION,
) -> Path:
    """
    Export normalized products into a predictable JSON buffer.

    The buffer is a plain JSON array of normalized product dicts, each
    containing original source information for debugging.

    Returns the path the file was written to.
    """
    payload = [_jsonable(p) for p in products]

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=str)

    logger.info("Exported %d products to %s", len(products), output_path)
    return output_path
