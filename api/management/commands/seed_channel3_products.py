import json
import logging
import re
from decimal import Decimal
from pathlib import Path

import requests
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from api.models import Brand, Category, Product, ProductImage, Species
from parser.normalizer import normalize_product

logger = logging.getLogger(__name__)


def get_named_record(model, name, max_length=50):
    name = str(name or "").strip()[:max_length]
    if not name:
        return None
    record = model.objects.filter(name__iexact=name).first()
    return record or model.objects.create(name=name)


def get_category_name(category):
    if isinstance(category, dict):
        return category.get("title") or category.get("name")
    return category


def get_brands(raw_brands):
    brands = []
    for raw_brand in raw_brands or []:
        name = raw_brand.get("name") if isinstance(raw_brand, dict) else raw_brand.get("name")
        brand = get_named_record(Brand, name)
        if brand:
            brands.append(brand)
    return brands


def get_species(product, category_name):
    text = " ".join(
        str(part or "")
        for part in (
            product.get("title"),
            product.get("description"),
            category_name or "",
            json.dumps(product.get("structured_attributes") or {}, ensure_ascii=False),
        )
    ).lower()

    matches = (
        ("Cat", r"\bcat(s)?\b | feline"),
        ("Dog", r"\bdog(s)?\b | canine | puppy | puppies"),
        ("Bird", r"\bbird(s)?\b | parrot"),
        ("Fish", r"\bfish\b | aquarium"),
        ("Reptile", r"\breptile(s)?\b | amphibian"),
        ("Small animal", r"rabbit|hamster|guinea pig|small animal"),
    )
    for species_name, pattern in matches:
        if re.search(pattern, text):
            return get_named_record(Species, species_name)
    return None


def get_product_images(product: dict) -> list:
    """Return a list of image dicts for a normalized product."""
    images = product.get("images") or []
    if isinstance(images, dict):
        images = [images]
    result = []
    for image in images or []:
        if isinstance(image, str):
            image = {"url": image}
        data = image or {}
        url = data.get("url") or data.get("cleaned_url") or ""
        if url:
            result.append(
                {
                    "url": url,
                    "is_main": bool(data.get("is_main", False)),
                    "alt": data.get("alt_text", "") or "",
                }
            )
    return result


class Command(BaseCommand):
    help = "Seed the local catalog from parser/products_buffer.json"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--skip-images", action="store_true")

    def handle(self, *args, **options):
        data_path = Path(settings.BASE_DIR) / "parser" / "products_buffer.json"
        if not data_path.exists():
            raise CommandError(f"Product data file was not found: {data_path}")

        try:
            products_data = json.loads(data_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f"Could not read product data: {error}") from error

        if not isinstance(products_data, list):
            raise CommandError("Expected products_buffer.json to contain a JSON array")

        if options["limit"] is not None:
            products_data = products_data[: max(options["limit"], 0)]

        created = updated = skipped = images_added = 0
        for raw_product in products_data:
            if not isinstance(raw_product, dict):
                skipped += 1
                continue

            normalized = normalize_product(raw_product)
            channel3_id = normalized.get("channel3_id") or ""
            title = (normalized.get("title") or "").strip()[:70]
            price = normalized.get("price") or Decimal("0")
            compare_at = normalized.get("compare_at_price") or None

            if not channel3_id or not title or price <= 0:
                skipped += 1
                continue

            final_price = compare_at if compare_at and compare_at > price else price
            discount = compare_at - price if compare_at and compare_at > price else Decimal("0")
            currency = (normalized.get("currency") or "USD")[:3].upper()
            is_available = bool(normalized.get("is_available", True))

            category = get_named_record(Category, normalized.get("category"))
            brand = get_named_record(Brand, normalized.get("brand"))
            species = get_species(normalized, normalized.get("category") or "")

            product_values = {
                "title": title,
                "description": str(normalized.get("description") or ""),
                "price": final_price,
                "discount": discount,
                "currency": currency,
                "is_available": is_available,
                "species": species,
                "category": category,
                "brand": brand,
            }

            product, was_created = Product.objects.update_or_create(
                channel3_id=channel3_id,
                defaults=product_values,
            )
            created += int(was_created)
            updated += int(not was_created)

            if not options["skip_images"] and product.images.count() == 0:
                images = get_product_images(normalized)
                for index, image in enumerate(images):
                    try:
                        image_url = image.get("url") or image.get("cleaned_url")
                        if not image_url:
                            continue
                        response = requests.get(image_url, timeout=20)
                        response.raise_for_status()
                        content_type = response.headers.get("Content-Type", "image/jpeg").split(";")[0]
                        ext = {
                            "image/jpeg": ".jpg",
                            "image/png": ".png",
                            "image/webp": ".webp",
                        }.get(content_type, ".jpg")
                        product_image = ProductImage(product=product, alt=image.get("alt") or "", is_main=image.get("is_main"))
                        product_image.image.save(
                            f"channel3_{channel3_id}_{index}{ext}",
                            ContentFile(response.content),
                            save=True,
                        )
                        images_added += 1
                    except (requests.RequestException, OSError, ValueError) as error:
                        logger.error("Could not import image for %s: %s", channel3_id, error)

        self.stdout.write(
            self.style.SUCCESS(
                f"Channel3 seed finished: {created} created, {updated} updated, "
                f"{skipped} skipped, {images_added} main images added."
            )
        )
