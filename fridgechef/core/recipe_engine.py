"""
recipe_engine.py — the deterministic, offline recipe composer.

Why a deterministic engine at all, when we have an LLM? Two reasons:
  1. Reproducibility for judges. `fridgechef demo ...` runs end-to-end with **no
     API key and no network**, so the project is guaranteed to work when reviewed.
  2. A ground truth. The same engine doubles as a fallback when no model is
     configured, and as a sanity reference for the agent's creative output.

The engine matches your pantry against a handful of flexible templates, picks the
one your ingredients cover best, fills the gaps into a shopping list, and pulls all
nutrition from the MCP knowledge base (never invented).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..mcp_server import knowledge
from .safety import UserProfile, screen_ingredient

# Ordered fallback ingredients to *buy* per slot, cheapest/most common first.
# The engine only ever buys an item that passes the user's safety profile.
_BUY_CANDIDATES = {
    "protein": ["tofu", "chickpeas", "egg", "chicken breast", "black beans"],
    "veg": ["broccoli", "spinach", "bell pepper", "onion", "carrot"],
    "grain": ["rice", "quinoa", "potato", "pasta"],
    "aromatic": ["garlic", "ginger", "scallion"],
    "sauce": ["olive oil", "soy sauce", "salsa"],
    "dairy": ["cheese", "yogurt"],
}


def _fmt(names: List[str]) -> str:
    """Join names like 'a, b and c' for readable steps."""
    names = [n for n in names if n]
    if not names:
        return "your ingredients"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


# --- Step generators (one per template) --------------------------------------
def _stir_fry(c, n):
    return [
        f"Cut {_fmt(c['protein'])} and {_fmt(c['veg'])} into bite-size pieces; mince {_fmt(c['aromatic'])}.",
        "Heat a splash of oil in a wok or large skillet over high heat.",
        f"Sear {_fmt(c['protein'])} for 3-4 minutes until browned, then push to one side.",
        f"Add {_fmt(c['veg'])} and stir-fry 3-4 minutes until crisp-tender; toss in {_fmt(c['aromatic'])} for 30 seconds.",
        f"Season with {_fmt(c['sauce'])}, toss everything together for 1 minute, and serve"
        + (f" over {_fmt(c['grain'])}." if c.get("grain") else "."),
    ]


def _fried_rice(c, n):
    return [
        f"Use cold, day-old {_fmt(c['grain'])} for the best texture.",
        f"Heat oil over high heat and stir-fry {_fmt(c['aromatic'])} until fragrant.",
        f"Add {_fmt(c['veg'])}"
        + (f" and {_fmt(c['protein'])}" if c.get("protein") else "")
        + " and cook 3-4 minutes.",
        f"Add the {_fmt(c['grain'])}, breaking up clumps, and fry 2-3 minutes.",
        f"Drizzle {_fmt(c['sauce'])} around the edge of the pan, toss to coat, and serve hot.",
    ]


def _one_pot_pasta(c, n):
    return [
        f"Boil {_fmt(c['grain'])} in salted water until al dente; reserve 1/2 cup of the cooking water.",
        f"Meanwhile, saute {_fmt(c['veg'])} in {_fmt(c['sauce'])}"
        + (f" with {_fmt(c['protein'])}" if c.get("protein") else "")
        + " for 5 minutes.",
        f"Drain the {_fmt(c['grain'])} and add it to the pan with a splash of the reserved water.",
        "Toss until glossy"
        + (f", then finish with {_fmt(c['dairy'])}." if c.get("dairy") else "."),
    ]


def _grain_bowl(c, n):
    return [
        f"Cook {_fmt(c['grain'])} according to the package and fluff.",
        f"Pan-cook or roast {_fmt(c['protein'])} and {_fmt(c['veg'])} until done.",
        f"Build bowls with the {_fmt(c['grain'])} on the bottom and everything on top.",
        f"Finish with a drizzle of {_fmt(c['sauce'])} and season to taste.",
    ]


def _omelette(c, n):
    eggs = max(2, n * 2)
    return [
        f"Beat {eggs} eggs with a pinch of salt and pepper.",
        f"Saute {_fmt(c['veg'])}"
        + (f" with {_fmt(c['aromatic'])}" if c.get("aromatic") else "")
        + " in a non-stick pan until softened.",
        "Pour in the eggs and cook gently until almost set.",
        (f"Scatter {_fmt(c['dairy'])} over the top, " if c.get("dairy") else "")
        + "fold the omelette over, and slide onto a plate.",
    ]


def _veggie_soup(c, n):
    return [
        f"Sweat {_fmt(c['aromatic'])} in a pot with a little oil for 2 minutes.",
        f"Add {_fmt(c['veg'])} and stir for another 2 minutes.",
        "Cover with water or broth and simmer 15-20 minutes until tender."
        + (f" Stir in {_fmt(c['protein'])} to make it hearty." if c.get("protein") else ""),
        (f"Add {_fmt(c['grain'])} for the last 10 minutes, " if c.get("grain") else "")
        + "season well, and serve.",
    ]


# Each template declares the slots it *needs*, slots that are *nice* to have,
# and any *specific* ingredient it can't do without (e.g. an omelette needs egg).
TEMPLATES = [
    {"name": "Quick Stir-Fry", "needs": ["protein", "veg", "aromatic", "sauce"],
     "nice": ["grain"], "requires": [], "steps": _stir_fry},
    {"name": "Fried Rice", "needs": ["grain", "veg", "aromatic", "sauce"],
     "nice": ["protein"], "requires": ["rice"], "steps": _fried_rice},
    {"name": "One-Pot Pasta", "needs": ["grain", "veg", "sauce"],
     "nice": ["protein", "dairy"], "requires": ["pasta"], "steps": _one_pot_pasta},
    {"name": "Loaded Grain Bowl", "needs": ["grain", "protein", "veg", "sauce"],
     "nice": [], "requires": [], "steps": _grain_bowl},
    {"name": "Hearty Omelette", "needs": ["veg"],
     "nice": ["dairy", "aromatic"], "requires": ["egg"], "steps": _omelette},
    {"name": "Cozy Veggie Soup", "needs": ["veg", "aromatic"],
     "nice": ["protein", "grain"], "requires": [], "steps": _veggie_soup},
]

# Max items to pull into a single slot, and a within-category preference so a
# generic "grain" slot picks rice before bread (bread doesn't boil well).
_SLOT_MAX = {"protein": 2, "veg": 3, "grain": 1, "sauce": 1, "aromatic": 2, "dairy": 1}
_SLOT_PREF = {
    "grain": ["rice", "quinoa", "pasta", "potato", "oats", "tortilla", "bread"],
}


def _ordered(category: str, items: List[str]) -> List[str]:
    """Sort the pantry items in a slot by preference; unknown items keep their order."""
    pref = _SLOT_PREF.get(category)
    if not pref:
        return items
    return sorted(items, key=lambda x: pref.index(x) if x in pref else len(pref))


def _category_of(name: str) -> Optional[str]:
    info = knowledge.lookup_nutrition(name)
    return info.get("category") if info.get("known") else None


@dataclass
class Recipe:
    title: str
    template: str
    have: List[str]                       # pantry items the recipe uses
    buy: List[str]                        # shopping list for missing slots
    steps: List[str]
    nutrition: Dict[str, float]           # estimated totals from the MCP knowledge base
    coverage: float = 0.0                 # fraction of the pantry actually used
    notes: List[str] = field(default_factory=list)


def _pools(pantry: List[str]) -> Dict[str, List[str]]:
    """Group pantry items by their food category."""
    pools: Dict[str, List[str]] = {}
    for raw in pantry:
        info = knowledge.lookup_nutrition(raw)
        if info.get("known"):
            pools.setdefault(info["category"], []).append(info["ingredient"])
    return pools


def _safe_buy(category: str, profile: Optional[UserProfile]) -> Optional[str]:
    """Pick the first fallback ingredient for a slot that the user can safely eat."""
    for cand in _BUY_CANDIDATES.get(category, []):
        if profile is None or not screen_ingredient(cand, profile).blocked:
            return cand
    return None


def _available(name: str, pools: Dict[str, List[str]], profile) -> bool:
    """Is a specific required ingredient on hand, or safely buyable?"""
    name = knowledge.normalize(name)
    have = any(name in items for items in pools.values())
    if have:
        return True
    return profile is None or not screen_ingredient(name, profile).blocked


def _build(template: dict, pools: Dict[str, List[str]], profile, servings: int,
           pantry_size: int) -> Optional[Recipe]:
    chosen: Dict[str, List[str]] = {}
    have: List[str] = []
    buy: List[str] = []
    notes: List[str] = []

    # Slots a template-specific required ingredient will own outright, so we don't
    # also stuff a generic item into the same slot (e.g. no "bread and rice").
    reserved = {_category_of(knowledge.normalize(r)) for r in template.get("requires", [])}

    slots = list(dict.fromkeys(template["needs"] + template.get("nice", [])))
    for cat in slots:
        if cat in reserved:
            continue                              # filled by the requires pass below
        is_need = cat in template["needs"]
        if pools.get(cat):
            picked = _ordered(cat, pools[cat])[: _SLOT_MAX.get(cat, 2)]
            chosen[cat] = picked
            have.extend(picked)
        elif is_need:
            sub = _safe_buy(cat, profile)
            if sub is None:
                return None                       # can't satisfy a required slot safely
            chosen[cat] = [sub]
            buy.append(sub)
        # nice-to-have slots are simply left empty when absent

    # Honour template-specific required ingredients (e.g. rice for fried rice).
    for req in template.get("requires", []):
        rname = knowledge.normalize(req)
        cat = _category_of(rname) or "protein"
        chosen[cat] = [rname]
        if rname in [i for items in pools.values() for i in items]:
            have.append(rname)
        else:
            buy.append(rname)

    steps = template["steps"](chosen, servings)
    used_pantry = list(dict.fromkeys(have))
    nutrition = estimate_nutrition(used_pantry + buy)
    coverage = round(len(used_pantry) / pantry_size, 2) if pantry_size else 0.0
    if buy:
        notes.append("Shopping list covers the few slots your fridge was missing.")
    return Recipe(
        title=template["name"],
        template=template["name"],
        have=used_pantry,
        buy=list(dict.fromkeys(buy)),
        steps=steps,
        nutrition=nutrition,
        coverage=coverage,
        notes=notes,
    )


def _score(recipe: Recipe, pools: Dict[str, List[str]], template: dict) -> float:
    """Higher is better: reward using what you have, penalise shopping."""
    have_needs = sum(1 for c in template["needs"] if pools.get(c))
    have_nice = sum(1 for c in template.get("nice", []) if pools.get(c))
    return have_needs + 0.5 * have_nice - 0.25 * len(recipe.buy)


def estimate_nutrition(ingredients: List[str]) -> Dict[str, float]:
    """Sum per-100g nutrition across ingredients, straight from the MCP knowledge
    base. Approximate (assumes ~100g each) and clearly labelled as such."""
    totals = {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}
    counted = 0
    for ing in ingredients:
        info = knowledge.lookup_nutrition(ing)
        if info.get("known"):
            counted += 1
            for k in totals:
                totals[k] += info[k]
    totals = {k: round(v, 1) for k, v in totals.items()}
    totals["basis"] = f"~100g each of {counted} ingredients"
    return totals


def compose_many(pantry: List[str], profile: Optional[UserProfile] = None,
                 servings: int = 2, k: int = 3) -> List[Recipe]:
    """Return up to `k` recipe ideas, best pantry-coverage first.

    `pantry` should already be safety-screened (see safety.screen_pantry); this
    function additionally refuses to *buy* anything the profile forbids."""
    pools = _pools(pantry)
    pantry_size = len({knowledge.normalize(p) for p in pantry})
    scored: List[tuple] = []
    for template in TEMPLATES:
        if any(not _available(r, pools, profile) for r in template.get("requires", [])):
            continue
        recipe = _build(template, pools, profile, servings, pantry_size)
        if recipe is None:
            continue
        scored.append((_score(recipe, pools, template), recipe))
    scored.sort(key=lambda x: (x[0], len(x[1].have)), reverse=True)
    return [r for _, r in scored[:k]]


def compose(pantry: List[str], profile: Optional[UserProfile] = None,
            servings: int = 2) -> Optional[Recipe]:
    """Convenience: the single best recipe for a pantry."""
    results = compose_many(pantry, profile, servings, k=1)
    return results[0] if results else None
