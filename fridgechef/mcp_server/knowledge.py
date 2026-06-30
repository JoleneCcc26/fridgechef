"""
knowledge.py — the single source of truth for FridgeChef's food knowledge.

Both the MCP server (server.py) and the offline recipe engine import from here,
so nutrition, allergen and substitution facts can never drift apart. Keeping this
logic deterministic and data-driven (rather than asking the LLM to "remember"
nutrition or allergens) is a deliberate safety choice: the language model is free
to be creative with *recipes*, but anything that could hurt a user — allergens,
dietary rules — is computed from vetted data, not hallucinated.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List

# Data files live next to this module so the package is relocatable.
_DATA_DIR = Path(__file__).resolve().parent / "data"


@lru_cache(maxsize=1)
def _load(name: str) -> dict:
    """Load and cache a JSON data file by stem name."""
    with open(_DATA_DIR / f"{name}.json", "r", encoding="utf-8") as fh:
        return json.load(fh)


def nutrition_table() -> Dict[str, dict]:
    return _load("nutrition")


def allergen_table() -> Dict[str, list]:
    return _load("allergens")


def substitution_table() -> Dict[str, list]:
    return _load("substitutions")


# --- Name normalisation -------------------------------------------------------
# Users type messy input ("Chicken Breasts", "green onions", "garbanzo beans").
# We map everything onto the canonical keys used in the data files. Doing this in
# one place means every tool and the safety gate agree on what an ingredient is.
_ALIASES = {
    "chicken": "chicken breast",
    "chicken breasts": "chicken breast",
    "beef": "ground beef",
    "minced beef": "ground beef",
    "hamburger": "ground beef",
    "eggs": "egg",
    "prawn": "shrimp",
    "prawns": "shrimp",
    "garbanzo": "chickpeas",
    "garbanzo beans": "chickpeas",
    "chick peas": "chickpeas",
    "scallions": "scallion",
    "green onion": "scallion",
    "green onions": "scallion",
    "spring onion": "scallion",
    "spring onions": "scallion",
    "noodles": "pasta",
    "spaghetti": "pasta",
    "peppers": "bell pepper",
    "capsicum": "bell pepper",
    "mushrooms": "mushroom",
    "tomatoes": "tomato",
    "potatoes": "potato",
    "carrots": "carrot",
    "onions": "onion",
    "wheat flour": "flour",
    "all purpose flour": "flour",
    "olive": "olive oil",
}


def normalize(name: str) -> str:
    """Lower-case, de-pluralise simple cases and resolve aliases to canonical keys."""
    key = re.sub(r"\s+", " ", name.strip().lower())
    if key in _ALIASES:
        return _ALIASES[key]
    if key in nutrition_table():
        return key
    # naive singularisation as a last resort ("zucchinis" -> "zucchini")
    if key.endswith("es") and key[:-2] in nutrition_table():
        return key[:-2]
    if key.endswith("s") and key[:-1] in nutrition_table():
        return key[:-1]
    return key


# --- Dietary classification ---------------------------------------------------
# Standard top allergens are stored in allergens.json. Diet conflicts (vegetarian
# etc.) are derived from category + a couple of small sets so we never duplicate
# the same fact in two places.
_MEAT = {"chicken breast", "ground beef", "bacon", "shrimp", "salmon"}
_ANIMAL_NON_MEAT = {"egg", "milk", "butter", "cheese", "yogurt"}
_NUT_ALLERGENS = {"peanut", "tree_nut", "nuts"}

SUPPORTED_DIETS = ["vegetarian", "vegan", "gluten_free", "dairy_free", "nut_free"]


def allergens_of(ingredient: str) -> List[str]:
    """Return the list of standard allergens for one ingredient (canonicalised)."""
    return list(allergen_table().get(normalize(ingredient), []))


def diet_conflicts(ingredient: str, diet: str) -> bool:
    """True if `ingredient` violates `diet`."""
    name = normalize(ingredient)
    allergens = set(allergens_of(name))
    diet = diet.strip().lower().replace("-", "_").replace(" ", "_")
    if diet == "vegetarian":
        return name in _MEAT
    if diet == "vegan":
        return name in _MEAT or name in _ANIMAL_NON_MEAT
    if diet == "gluten_free":
        return "gluten" in allergens
    if diet == "dairy_free":
        return "dairy" in allergens
    if diet == "nut_free":
        return bool(allergens & _NUT_ALLERGENS)
    return False  # unknown diet -> no opinion


# --- Tool-level lookups (also exposed over MCP) -------------------------------
def lookup_nutrition(ingredient: str) -> dict:
    """Per-100g nutrition for an ingredient, or a `known: False` stub if unseen."""
    name = normalize(ingredient)
    row = nutrition_table().get(name)
    if not row:
        return {"ingredient": name, "known": False}
    return {
        "ingredient": name,
        "known": True,
        "category": row["category"],
        "per": "100g",
        "calories": row["calories"],
        "protein_g": row["protein_g"],
        "carbs_g": row["carbs_g"],
        "fat_g": row["fat_g"],
    }


def check_allergens(ingredient: str) -> dict:
    """Allergens present in an ingredient. Returns a structured, explainable result."""
    name = normalize(ingredient)
    found = allergens_of(name)
    return {
        "ingredient": name,
        "allergens": found,
        "is_allergen_free": len(found) == 0,
        "known": name in nutrition_table(),
    }


def suggest_substitution(ingredient: str, avoid: List[str] | None = None) -> dict:
    """Suggest swaps for an ingredient, optionally filtered to those that avoid
    a given list of allergens (e.g. avoid=["dairy"])."""
    name = normalize(ingredient)
    avoid_set = {a.strip().lower() for a in (avoid or [])}
    options = substitution_table().get(name, [])
    if avoid_set:
        options = [o for o in options if avoid_set.issubset(set(o.get("avoids", [])))]
    return {"ingredient": name, "substitutions": options}
