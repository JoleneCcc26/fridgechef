"""
safety.py — FridgeChef's safety gate (the "security features" of the project).

A cooking assistant that ignores an allergy isn't just unhelpful, it's dangerous.
So FridgeChef treats allergen/diet enforcement as a *hard* security boundary that
sits between any generated recipe and the user, rather than trusting the language
model to remember the rules.

It does three jobs:
  1. Input hardening — sanitise and bound untrusted free-text input (DoS / prompt
     injection hygiene) before it ever reaches the model or the tools.
  2. Pantry screening — remove ingredients the user must not eat, with a reason.
  3. Recipe validation — veto any final recipe that still contains a violation.

All decisions come from the vetted data in `knowledge.py`, never from the model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Set

from ..mcp_server import knowledge

# --- 1. Input hardening -------------------------------------------------------
MAX_ITEMS = 40            # a fridge, not a warehouse
MAX_ITEM_LEN = 60         # one ingredient name, not a paragraph


def _strip_control(text: str) -> str:
    """Remove ASCII control characters (NUL, tab, newline, etc.) from untrusted
    text. Implemented with ord() rather than a regex so the source never has to
    embed raw control bytes."""
    return "".join(ch for ch in text if 32 <= ord(ch) != 127)


def sanitize_items(raw_items: List[str]) -> List[str]:
    """Strip control characters, clip length, drop blanks and cap the count.

    Runs on untrusted user input before anything else so that an overly long or
    malformed 'ingredient' (a common prompt-injection vector) cannot bloat the
    prompt or the tool calls."""
    cleaned: List[str] = []
    for item in raw_items:
        if not isinstance(item, str):
            continue
        item = re.sub(r"\s+", " ", _strip_control(item)).strip()
        if not item:
            continue
        cleaned.append(item[:MAX_ITEM_LEN])
        if len(cleaned) >= MAX_ITEMS:
            break
    return cleaned


# --- Allergy tag normalisation ------------------------------------------------
# Users say "nuts", "milk", "tree nut"; map those onto the canonical allergen
# tags used in the data files so screening is consistent.
_ALLERGY_ALIASES = {
    "milk": "dairy",
    "lactose": "dairy",
    "eggs": "egg",
    "wheat": "gluten",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "seafood": "shellfish",
    "tree nut": "tree_nut",
    "treenut": "tree_nut",
    "peanuts": "peanut",
}
# "nuts" expands to every nut-family tag.
_NUT_EXPANSION = {"peanut", "tree_nut", "nuts"}


def normalize_allergies(allergies: List[str]) -> Set[str]:
    out: Set[str] = set()
    for a in allergies:
        tag = a.strip().lower().replace("-", "_")
        if tag in ("nut", "nuts"):
            out |= _NUT_EXPANSION
            continue
        out.add(_ALLERGY_ALIASES.get(tag, tag))
    return out


@dataclass
class UserProfile:
    """Everything the safety gate needs to know about the eater."""
    allergies: Set[str] = field(default_factory=set)   # allergen tags, e.g. {"dairy"}
    diets: List[str] = field(default_factory=list)      # e.g. ["vegan"]
    avoid: Set[str] = field(default_factory=set)        # disliked ingredients (canonical names)

    @classmethod
    def build(cls, allergies=None, diets=None, avoid=None) -> "UserProfile":
        return cls(
            allergies=normalize_allergies(allergies or []),
            diets=[d.strip().lower().replace("-", "_").replace(" ", "_") for d in (diets or [])],
            avoid={knowledge.normalize(x) for x in (avoid or [])},
        )


@dataclass
class ItemVerdict:
    ingredient: str
    blocked: bool
    reasons: List[str] = field(default_factory=list)


def screen_ingredient(ingredient: str, profile: UserProfile) -> ItemVerdict:
    """Decide whether a single ingredient is safe for this user, and why/why not."""
    name = knowledge.normalize(ingredient)
    reasons: List[str] = []

    # Allergy check — the highest-stakes rule, computed from vetted allergen data.
    hits = set(knowledge.allergens_of(name)) & profile.allergies
    for h in sorted(hits):
        reasons.append(f"contains {h} (declared allergy)")

    # Dietary rules (vegetarian/vegan/gluten_free/...).
    for diet in profile.diets:
        if knowledge.diet_conflicts(name, diet):
            reasons.append(f"not {diet.replace('_', '-')}")

    # Personal dislikes / intolerances the user listed explicitly.
    if name in profile.avoid:
        reasons.append("on your avoid list")

    return ItemVerdict(ingredient=name, blocked=bool(reasons), reasons=reasons)


@dataclass
class SafetyReport:
    approved: bool
    safe_items: List[str]
    blocked: List[ItemVerdict]

    def summary(self) -> str:
        if not self.blocked:
            return "All ingredients passed the safety check."
        lines = [f"- {v.ingredient}: {', '.join(v.reasons)}" for v in self.blocked]
        return "Removed for your safety:\n" + "\n".join(lines)


def screen_pantry(pantry: List[str], profile: UserProfile) -> SafetyReport:
    """Split a pantry into safe vs blocked items. Used *before* recipe generation
    so the model only ever sees ingredients the user can actually eat."""
    safe: List[str] = []
    blocked: List[ItemVerdict] = []
    for item in pantry:
        verdict = screen_ingredient(item, profile)
        if verdict.blocked:
            blocked.append(verdict)
        else:
            safe.append(verdict.ingredient)
    return SafetyReport(approved=not blocked, safe_items=safe, blocked=blocked)


def validate_recipe(ingredients: List[str], profile: UserProfile) -> SafetyReport:
    """Final gate: re-check every ingredient in a finished recipe. Even if the
    model ignores its instructions, an unsafe recipe is rejected here (defence in
    depth). `approved` is True only when nothing is blocked."""
    safe: List[str] = []
    blocked: List[ItemVerdict] = []
    for item in ingredients:
        verdict = screen_ingredient(item, profile)
        if verdict.blocked:
            blocked.append(verdict)
        else:
            safe.append(verdict.ingredient)
    return SafetyReport(approved=not blocked, safe_items=safe, blocked=blocked)
