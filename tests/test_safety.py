"""Tests for the safety gate — the security boundary of the project.

These are the most important tests: a regression here could let an allergen
through to a user, so they assert the gate fails closed."""
from fridgechef.core import safety
from fridgechef.core.safety import UserProfile


def test_sanitize_items_strips_control_chars_and_caps_length():
    items = safety.sanitize_items(["  chicken\n", "ri\x00ce", "x" * 200, "  ", "egg"])
    assert "chicken" in items
    assert "rice" in items          # embedded NUL byte stripped, leaving "rice"
    assert all(len(i) <= safety.MAX_ITEM_LEN for i in items)
    assert "" not in items


def test_sanitize_items_caps_count():
    many = [f"item{i}" for i in range(100)]
    assert len(safety.sanitize_items(many)) == safety.MAX_ITEMS


def test_normalize_allergies_expands_nuts():
    tags = safety.normalize_allergies(["nuts", "milk"])
    assert "peanut" in tags and "tree_nut" in tags
    assert "dairy" in tags          # milk alias -> dairy


def test_allergy_blocks_ingredient():
    profile = UserProfile.build(allergies=["dairy"])
    verdict = safety.screen_ingredient("cheese", profile)
    assert verdict.blocked is True
    assert any("dairy" in r for r in verdict.reasons)


def test_diet_blocks_ingredient():
    profile = UserProfile.build(diets=["vegan"])
    assert safety.screen_ingredient("chicken", profile).blocked is True
    assert safety.screen_ingredient("tofu", profile).blocked is False


def test_avoid_list_blocks_ingredient():
    profile = UserProfile.build(avoid=["mushroom"])
    assert safety.screen_ingredient("mushrooms", profile).blocked is True


def test_screen_pantry_splits_safe_and_blocked():
    profile = UserProfile.build(allergies=["dairy"], diets=["vegetarian"])
    report = safety.screen_pantry(["milk", "rice", "chicken", "spinach"], profile)
    assert "rice" in report.safe_items and "spinach" in report.safe_items
    blocked_names = {v.ingredient for v in report.blocked}
    assert blocked_names == {"milk", "chicken breast"}   # names are canonicalised
    assert report.approved is False


def test_validate_recipe_vetoes_unsafe_recipe():
    """Even if generation slips up, a finished recipe with an allergen is rejected."""
    profile = UserProfile.build(allergies=["shellfish"])
    bad = safety.validate_recipe(["rice", "shrimp", "garlic"], profile)
    assert bad.approved is False

    good = safety.validate_recipe(["rice", "tofu", "garlic"], profile)
    assert good.approved is True
