"""Tests for the MCP knowledge base — the vetted facts the whole app relies on."""
from fridgechef.mcp_server import knowledge


def test_normalize_aliases_and_plurals():
    assert knowledge.normalize("Chicken Breasts") == "chicken breast"
    assert knowledge.normalize("green onions") == "scallion"
    assert knowledge.normalize("garbanzo beans") == "chickpeas"
    assert knowledge.normalize("tomatoes") == "tomato"
    assert knowledge.normalize("spaghetti") == "pasta"


def test_lookup_nutrition_known_and_unknown():
    chicken = knowledge.lookup_nutrition("chicken")
    assert chicken["known"] is True
    assert chicken["ingredient"] == "chicken breast"
    assert chicken["calories"] == 165
    assert chicken["category"] == "protein"

    unknown = knowledge.lookup_nutrition("dragon fruit")
    assert unknown["known"] is False


def test_check_allergens():
    soy = knowledge.check_allergens("soy sauce")
    assert set(soy["allergens"]) == {"soy", "gluten"}
    assert soy["is_allergen_free"] is False

    rice = knowledge.check_allergens("rice")
    assert rice["is_allergen_free"] is True


def test_suggest_substitution_filters_by_avoid():
    # All butter swaps should remove dairy.
    res = knowledge.suggest_substitution("butter", ["dairy"])
    assert res["substitutions"], "expected at least one dairy-free butter swap"
    assert all("dairy" in s["avoids"] for s in res["substitutions"])

    # Asking to avoid an allergen the swaps don't address yields nothing.
    none = knowledge.suggest_substitution("butter", ["peanut"])
    assert none["substitutions"] == []


def test_diet_conflicts():
    assert knowledge.diet_conflicts("chicken", "vegetarian") is True
    assert knowledge.diet_conflicts("egg", "vegetarian") is False
    assert knowledge.diet_conflicts("egg", "vegan") is True
    assert knowledge.diet_conflicts("bread", "gluten_free") is True
    assert knowledge.diet_conflicts("rice", "gluten_free") is False
