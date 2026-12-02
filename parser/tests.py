import json
import os
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from parser.config import get_api_key, get_api_url
from parser.deduplicator import Deduplicator
from parser.exporter import export_products
from parser.normalizer import normalize_product
from parser.validator import filter_products, validate_product


def make_raw_product(**overrides):
    payload = {
        "id": "ch3-123",
        "title": "Royal Canin Feline Health Nutrition Dry Cat Food",
        "description": "Dry cat food for adult cats.",
        "brands": [{"id": "b1", "name": "Royal Canin"}],
        "category": {"slug": "food", "title": "Food", "has_children": False},
        "offers": [
            {
                "url": "https://example.com/product/1",
                "domain": "example.com",
                "price": {
                    "price": 12.5,
                    "compare_at_price": 15.99,
                    "currency": "USD",
                },
                "availability": "InStock",
                "condition": "new",
            }
        ],
        "images": [
            {
                "url": "https://cdn.example.com/cat-food-1.jpg",
                "cleaned_url": "https://cdn.example.com/cat-food-1.jpg",
                "is_main_image": True,
                "alt_text": "Cat food bag",
            },
            {
                "url": "https://cdn.example.com/cat-food-2.jpg",
                "cleaned_url": "https://cdn.example.com/cat-food-2.jpg",
                "is_main_image": False,
                "alt_text": "Cat food bag view 2",
            },
        ],
    }
    payload.update(overrides)
    return payload


class NormalizerTests(SimpleTestCase):
    def test_normalizes_full_product(self):
        product = normalize_product(make_raw_product())
        self.assertEqual(product["channel3_id"], "ch3-123")
        self.assertEqual(product["title"], "Royal Canin Feline Health Nutrition Dry Cat Food")
        self.assertEqual(product["brand"], "Royal Canin")
        self.assertEqual(product["category"], "Food")
        self.assertEqual(str(product["price"]), "12.5")
        self.assertEqual(str(product["compare_at_price"]), "15.99")
        self.assertEqual(product["currency"], "USD")
        self.assertTrue(product["is_available"])
        self.assertEqual(len(product["images"]), 2)
        self.assertEqual(product["images"][0]["is_main"], True)

    def test_normalizes_missing_optional_fields_safely(self):
        product = normalize_product({"id": "ch3-9", "title": "Trixie dog toy"})
        self.assertEqual(product["channel3_id"], "ch3-9")
        self.assertEqual(product["title"], "Trixie dog toy")
        self.assertEqual(product["price"], Decimal("0"))
        self.assertEqual(product["currency"], "USD")
        self.assertIsNone(product["compare_at_price"])
        self.assertEqual(product["brand"], None)
        self.assertEqual(product["category"], None)

    def test_normalizes_already_normalized_product(self):
        normalized = {
            "channel3_id": "ch3-77",
            "title": "Whiskas cat treats",
            "description": "",
            "price": Decimal("3.25"),
            "compare_at_price": None,
            "currency": "USD",
            "is_available": True,
            "category": "Treats",
            "species": "Cat",
            "brand": "Whiskas",
            "source_url": "",
            "images": [],
            "raw": {},
        }
        result = normalize_product(normalized)
        self.assertEqual(result["channel3_id"], "ch3-77")
        self.assertEqual(result["title"], "Whiskas cat treats")
        self.assertEqual(str(result["price"]), "3.25")
        self.assertEqual(result["is_available"], True)


class ValidatorTests(SimpleTestCase):
    def test_valid_product_passes(self):
        ok, reasons = validate_product(normalize_product(make_raw_product()))
        self.assertTrue(ok, reasons)

    def test_missing_image_is_rejected(self):
        product = normalize_product(make_raw_product())
        product["images"] = []
        ok, reasons = validate_product(product)
        self.assertFalse(ok)
        self.assertTrue(any("image" in reason for reason in reasons))

    def test_missing_price_is_rejected(self):
        product = normalize_product(make_raw_product())
        product["price"] = Decimal("0")
        ok, reasons = validate_product(product)
        self.assertFalse(ok)
        self.assertTrue(any("price" in reason for reason in reasons))

    def test_not_pet_related_is_rejected(self):
        product = normalize_product(make_raw_product(title="Office laptop desk lamp"))
        ok, reasons = validate_product(product)
        self.assertFalse(ok)

    def test_filter_products_splits_valid_and_rejected(self):
        valid, rejected = filter_products([normalize_product(make_raw_product())])
        self.assertEqual(len(valid), 1)
        self.assertEqual(len(rejected), 0)

        invalid = normalize_product(make_raw_product())
        invalid["price"] = Decimal("0")
        valid, rejected = filter_products([invalid])
        self.assertEqual(len(valid), 0)
        self.assertEqual(len(rejected), 1)


class DeduplicatorTests(SimpleTestCase):
    def test_same_channel3_id_is_duplicate(self):
        dedup = Deduplicator()
        product = normalize_product(make_raw_product())
        self.assertFalse(dedup.is_duplicate(product))
        self.assertTrue(dedup.is_duplicate(product))

    def test_different_weight_variants_are_kept(self):
        dedup = Deduplicator()
        first = normalize_product(make_raw_product())
        first["raw"] = {"structured_attributes": {"weight": ["1 kg"]}}

        second = normalize_product(
            make_raw_product(
                id="ch3-124",
                title="Royal Canin Feline Health Nutrition Dry Cat Food",
                offers=[
                    {
                        "url": "https://example.com/product/2",
                        "domain": "example.com",
                        "price": {"price": 25.0, "compare_at_price": None, "currency": "USD"},
                        "availability": "InStock",
                        "condition": "new",
                    }
                ],
                images=[
                    {
                        "url": "https://cdn.example.com/cat-food-3.jpg",
                        "cleaned_url": "https://cdn.example.com/cat-food-3.jpg",
                        "is_main_image": True,
                        "alt_text": "",
                    }
                ],
            )
        )
        second["raw"] = {"structured_attributes": {"weight": ["25 kg"]}}

        self.assertFalse(dedup.is_duplicate(first))
        self.assertFalse(dedup.is_duplicate(second))


class ExporterTests(SimpleTestCase):
    def test_export_products_writes_json_array(self):
        products = [normalize_product(make_raw_product())]
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = export_products(products, output_path=Path(tmp_dir) / "buffer.json")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertIsInstance(data, list)
            self.assertEqual(len(data), 1)
            self.assertEqual(data[0]["channel3_id"], "ch3-123")


class EnvironmentConfigTests(SimpleTestCase):
    def test_get_api_key_prefers_channel3_api_key(self):
        with mock.patch.dict(
            os.environ, {"CHANNEL3_API_KEY": "test-channel3-key", "PARSER_KEY": "legacy-key"}
        ):
            self.assertEqual(get_api_key(), "test-channel3-key")

    def test_get_api_key_falls_back_to_legacy_parser_key(self):
        with mock.patch.dict(
            os.environ, {"CHANNEL3_API_KEY": "", "PARSER_KEY": "legacy-key"}
        ):
            self.assertEqual(get_api_key(), "legacy-key")

    def test_get_api_key_falls_back_to_parser_api_key(self):
        with mock.patch.dict(
            os.environ, {"CHANNEL3_API_KEY": "", "PARSER_API_KEY": "parser-api-key"}
        ):
            self.assertEqual(get_api_key(), "parser-api-key")

    def test_get_api_key_returns_empty_when_missing(self):
        with mock.patch.dict(
            os.environ,
            {"CHANNEL3_API_KEY": "", "PARSER_API_KEY": "", "PARSER_KEY": ""},
        ):
            self.assertEqual(get_api_key(), "")

    def test_get_api_url_returns_configured_value(self):
        with mock.patch.dict(os.environ, {"CHANNEL3_API_URL": "https://example.test"}):
            self.assertEqual(get_api_url(), "https://example.test")

    def test_get_api_url_returns_default_when_missing(self):
        with mock.patch.dict(os.environ, {"CHANNEL3_API_URL": ""}):
            self.assertEqual(get_api_url(), "https://api.trychannel3.com")


class ClientTests(SimpleTestCase):
    def test_client_requires_api_key(self):
        with mock.patch.dict(
            os.environ, {"CHANNEL3_API_KEY": "", "PARSER_API_KEY": "", "PARSER_KEY": ""}
        ):
            from parser.client import Channel3Client

            with self.assertRaises(ValueError):
                Channel3Client()

    def test_client_search_retries_on_retryable_error(self):
        from parser import client as client_module
        from parser.client import Channel3Client

        client = Channel3Client(api_key="test-key")
        attempts = {"count": 0}

        def fake_search(*args, **kwargs):
            attempts["count"] += 1
            if attempts["count"] < 2:
                raise client_module.BadGatewayError("gateway error")
            return "pager"

        with mock.patch.object(
            type(client._sdk.products), "search", fake_search
        ), mock.patch.object(client_module.time, "sleep") as sleep_mock:
            result = client.search(query="Royal Canin cat food", limit=5)

        self.assertEqual(result, "pager")
        self.assertEqual(attempts["count"], 2)
        sleep_mock.assert_called_once()

    def test_client_search_omits_null_filters_and_config_from_request_body(self):
        import httpx

        from parser.client import Channel3Client

        captured: dict = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["json"] = json.loads(request.content.decode("utf-8")) if request.content else None
            return httpx.Response(200, json={"products": [], "next_page_token": None})

        client = Channel3Client(api_key="test-key")
        client._sdk._client_wrapper.httpx_client.httpx_client = httpx.Client(
            transport=httpx.MockTransport(handler)
        )

        pager = client.search(query="Royal Canin cat food", limit=5)

        body = captured.get("json")
        self.assertIsNotNone(body)
        self.assertEqual(body.get("query"), "Royal Canin cat food")
        self.assertEqual(body.get("limit"), 5)
        # `filters` / `config` must not be sent as JSON null: the API rejects
        # those bodies with a 422 validation error.
        self.assertNotIn("filters", body)
        self.assertNotIn("config", body)
        self.assertNotIn("page_token", body)

    def test_client_search_forwards_explicit_filters_and_config(self):
        import httpx

        from parser.client import Channel3Client

        captured: dict = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["json"] = json.loads(request.content.decode("utf-8")) if request.content else None
            return httpx.Response(200, json={"products": [], "next_page_token": None})

        client = Channel3Client(api_key="test-key")
        client._sdk._client_wrapper.httpx_client.httpx_client = httpx.Client(
            transport=httpx.MockTransport(handler)
        )

        client.search(query="Royal Canin cat food", limit=5, filters={"brand_ids": ["b1"]})

        body = captured.get("json")
        self.assertIsNotNone(body)
        self.assertEqual(body.get("filters"), {"brand_ids": ["b1"]})
