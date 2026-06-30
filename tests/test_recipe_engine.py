"""Tests for the offline recipe engine — the part judges can run without a key."""
from fridgechef.core import recipe_engine
from fridgechef.core.recipe_engine import compose, compose_many, estimate_nutrition
from fridgechef.core.safety import UserProfile, screen_pantry


def _safe(pantry, profile):
    """Helper: screen a pantry and return only the safe items (as the CLI does)."""
    return screen_pantry(pantry, profile).safe_items


def test_compose_uses_pantry_items():
    recipe = compose(["chicken", "rice", "broccoli", "garlic", "soy sauce"])
    assert recipe is not None
    assert "chicken breast" in recipe.have
    assert recipe.steps and isinstance(recipe.steps[0], str)
    assert recipe.coverage > 0


def test_nutrition_comes_from_knowledge_base():
    n = estimate_nutrition(["chicken", "rice"])
    # chicken 165 + rice 130 = 295 kcal, computed from data, not invented.
    assert n["calories"] == 295.0
    assert "basis" in n


def test_grain_slot_holds_one_item_no_bread_and_rice():
    recipe = compose(["bread", "rice", "tofu", "spinach", "garlic", "olive oil"])
    grains = [i for i in recipe.have if i in ("bread", "rice", "pasta", "quinoa")]
    assert len(grains) <= 1            # never both bread and rice in one dish


def test_gluten_free_excludes_pasta_dish_and_items():
    profile = UserProfile.build(diets=["gluten_free"])
    safe = _safe(["pasta", "bread", "rice", "tofu", "spinach", "garlic", "olive oil"], profile)
    assert "pasta" not in safe and "bread" not in safe
    recipes = compose_many(safe, profile, k=5)
    titles = {r.title for r in recipes}
    assert "One-Pot Pasta" not in titles   # pasta isn't safely buyable for GF
    # And nothing recommended should be a gluten item.
    for r in recipes:
        assert "pasta" not in r.have + r.buy
        assert "bread" not in r.have + r.buy


def test_vegan_only_buys_safe_fallbacks():
    profile = UserProfile.build(diets=["vegan"])
    safe = _safe(["spinach", "onion", "garlic"], profile)
    recipes = compose_many(safe, profile, k=5)
    assert recipes, "should still produce ideas by buying vegan staples"
    for r in recipes:
        for bought in r.buy:
            # no animal products should ever appear on the shopping list for a vegan
            assert bought not in {"chicken breast", "egg", "cheese", "milk", "ground beef"}


def test_omelette_requires_egg():
    # Without egg available, the omelette can still buy one (egg is a safe staple
    # for non-vegans); for a vegan it must never appear.
    vegan = UserProfile.build(diets=["vegan"])
    safe = _safe(["spinach", "onion"], vegan)
    titles = {r.title for r in compose_many(safe, vegan, k=6)}
    assert "Hearty Omelette" not in titles
