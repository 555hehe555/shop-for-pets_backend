import os
from pathlib import Path

import environ

# Project root is the directory that contains the `parser` package
# (i.e. <repo root> when running from source).
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

env = environ.Env()
environ.Env.read_env(ENV_FILE)

PARSER_API_KEY = os.getenv("PARSER_API_KEY", "") or ""
CHANNEL3_API_KEY = os.getenv("CHANNEL3_API_KEY", "") or ""
CHANNEL3_API_URL = os.getenv("CHANNEL3_API_URL", "https://api.trychannel3.com") or "https://api.trychannel3.com"


def get_api_key() -> str:
    """
    Return the Channel3 API key from the environment.

    Priority: ``CHANNEL3_API_KEY`` (primary) → ``PARSER_API_KEY`` (fallback)
    → ``PARSER_KEY`` (legacy name kept for backward compatibility).
    """
    for variable in ("CHANNEL3_API_KEY", "PARSER_API_KEY", "PARSER_KEY"):
        value = os.getenv(variable, "").strip()
        if value:
            return value
    return ""


def get_api_url() -> str:
    """Return the Channel3 API base URL from the environment."""
    return os.getenv("CHANNEL3_API_URL", "https://api.trychannel3.com") or "https://api.trychannel3.com"


SEARCH_QUERIES = [
    # Food
    "Royal Canin cat food",
    "Royal Canin dog food",
    "Purina cat food",
    "Purina dog food",
    "Whiskas cat food",
    "Pedigree dog food",
    "Acana cat food",
    "Acana dog food",
    "Brit dog food",
    "Josera cat food",
    "Savic dog food",
    "Josera dog food",
    "Savic cat food",

    # Toys
    "Trixie cat toys",
    "Trixie dog toys",
    "Pet toys for cats and dogs",
    "Cat scratching post",
    "Dog chew toys",

    # Accessories
    "Pet bowls collars leashes carriers",
    "Trixie pet accessories",
    "Pet grooming products shampoos brushes",

    # Beds & Furniture
    "Cat beds scratching posts",
    "Dog beds and furniture",

    # Health & Wellness
    "Pet health and wellness products",
    "Pet vitamins and supplements",

    # Grooming
    "Pet grooming products shampoos brushes",

    # Birds
    "Bird food toys and accessories",
    "Parrot toys and accessories",

    # Fish
    "Fish food aquarium accessories",
    "Aquarium plants",

    # Small animals
    "Rabbit hamster guinea pig food and accessories",
    "Hamster accessories",
    "Guinea pig toys",

    # Reptiles
    "Reptile food and accessories",
    "Snake food",
]

BRANDS = {
    "royal canin": "Royal Canin",
    "purina": "Purina",
    "whiskas": "Whiskas",
    "acana": "Acana",
    "pedigree": "Pedigree",
    "brit": "Brit",
    "trixie": "Trixie",
    "josera": "Josera",
    "savic": "Savic",
    "beaphar": "Beaphar",
}

SPECIES_MAP = {
    "cat": "Cat",
    "dog": "Dog",
    "bird": "Bird",
    "fish": "Fish",
    "rabbit": "Small animal",
    "hamster": "Small animal",
    "guinea pig": "Small animal",
    "reptile": "Reptile",
}

CATEGORIES = {
    "food": "Food",
    "treats": "Treats",
    "toys": "Toys",
    "accessories": "Accessories",
    "beds": "Beds & Furniture",
    "grooming": "Hygiene & Grooming",
    "health": "Health & Care",
    "birds": "Birds",
    "fish": "Fish",
    "small-animal": "Small Animals",
    "reptile": "Reptiles",
}

RAW_OUTPUT_PATH = BASE_DIR / "raw_buffer.json"
OUTPUT_PATH = BASE_DIR / "products_buffer.json"
