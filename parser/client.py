import logging
import time
from typing import Any, Dict, List, Optional

from channel3_sdk import (
    BadGatewayError,
    BadRequestError,
    Channel3,
    ServiceUnavailableError,
    TooManyRequestsError,
)
from channel3_sdk.core.client_wrapper import AsyncClientWrapper, SyncClientWrapper
from channel3_sdk.products.client import OMIT

from .config import get_api_key, get_api_url

logger = logging.getLogger(__name__)

# Map SDK error types to retryable flags
_RETRYABLE_ERRORS = (
    BadGatewayError,
    BadRequestError,
    ServiceUnavailableError,
    TooManyRequestsError,
)


def _is_retryable(exc: Exception) -> bool:
    """Return True when an SDK error is transient and safe to retry."""
    return isinstance(
        exc,
        (
            BadGatewayError,
            BadRequestError,
            ServiceUnavailableError,
            TooManyRequestsError,
        ),
    )


class Channel3Client:
    """
    Thin wrapper around the official ``Channel3`` SDK client.

    Adds a retry loop with exponential backoff on transient API errors and
    keeps a stable reference to the underlying ``products`` resource.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        language: Optional[str] = None,
        country: Optional[str] = None,
        currency: Optional[str] = None,
        max_retries: int = 2,
    ) -> None:
        key = api_key or get_api_key()
        if not key:
            raise ValueError(
                "Missing Channel3 API key. Set CHANNEL3_API_KEY (or PARSER_API_KEY / PARSER_KEY) "
                "in your environment."
            )

        self._sdk = Channel3(
            api_key=key,
            base_url=base_url or get_api_url(),
            language=language,
            country=country,
            currency=currency,
            max_retries=max_retries,
        )
        self._products = self._sdk.products
        self.max_retries = max_retries

    @property
    def raw_client(self) -> SyncClientWrapper:
        return self._sdk._client_wrapper

    def search(
        self,
        query: str,
        limit: int = 5,
        page_token: Optional[str] = None,
        filters: Optional[Any] = None,
        config: Optional[Any] = None,
        retries: Optional[int] = None,
    ):
        """
        Execute a product search with a small retry loop around transient
        SDK/API failures.

        Returns the ``SyncPager`` produced by the SDK. The caller can iterate
        over ``pager`` directly to consume ``Product`` items.

        Optional fields that were not supplied (``filters``, ``config`` and
        ``page_token``) are passed to the SDK using its ``OMIT`` sentinel so the
        JSON request body simply omits them. Explicitly sending ``null`` for
        these fields makes the Channel3 API reject the whole request with a 422
        validation error ("expected a dictionary/object, received None").
        """
        attempts = 0
        max_attempts = (retries if retries is not None else self.max_retries) + 1

        while True:
            try:
                return self._products.search(
                    query=query,
                    limit=limit,
                    page_token=page_token if page_token is not None else OMIT,
                    filters=filters if filters is not None else OMIT,
                    config=config if config is not None else OMIT,
                )
            except Exception as exc:  # noqa: BLE001 - SDK raises its own types
                attempts += 1
                if attempts >= max_attempts or not _is_retryable(exc):
                    raise
                delay = 0.5 * (2 ** (attempts - 1))
                logger.warning(
                    "Channel3 search failed (attempt %d/%d): %s. Retrying in %.1fs",
                    attempts,
                    max_attempts,
                    exc,
                    delay,
                )
                time.sleep(delay)