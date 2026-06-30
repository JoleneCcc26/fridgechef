"""
server.py — FridgeChef's custom MCP (Model Context Protocol) server.

This exposes the food knowledge base in `knowledge.py` as MCP *tools* over stdio.
The ADK agent connects to this exact server via `McpToolset` (see agent.py), which
is the cleanest demonstration of the "MCP Server" course concept: the model never
gets nutrition or allergen facts from its own weights — it must call these tools,
and the tools read from vetted local data.

Run standalone for debugging:
    python -m fridgechef.mcp_server.server          # speaks MCP over stdio
    python -m fridgechef.mcp_server.server --selftest  # prints a few sample calls

No external services or API keys are required.
"""
from __future__ import annotations

import sys
from typing import List, Optional

from mcp.server.fastmcp import FastMCP

from . import knowledge

# The server name is what the ADK agent / any MCP client will see on connect.
mcp = FastMCP("fridgechef-kitchen")


@mcp.tool()
def lookup_nutrition(ingredient: str) -> dict:
    """Return per-100g nutrition (calories, protein, carbs, fat) for an ingredient.

    Use this for any nutrition claim instead of estimating from memory.
    Returns {"known": false} when the ingredient is not in the database.
    """
    return knowledge.lookup_nutrition(ingredient)


@mcp.tool()
def check_allergens(ingredient: str) -> dict:
    """List the standard food allergens contained in an ingredient
    (e.g. dairy, gluten, soy, egg, shellfish, fish, tree_nut, peanut).

    Always call this before recommending an ingredient to a user who has
    declared an allergy. `is_allergen_free` is True only when no allergens match.
    """
    return knowledge.check_allergens(ingredient)


@mcp.tool()
def suggest_substitution(ingredient: str, avoid: Optional[List[str]] = None) -> dict:
    """Suggest safe substitutes for an ingredient.

    Pass `avoid` (e.g. ["dairy"]) to only return swaps that remove those allergens,
    so a user who cannot have dairy gets butter -> olive oil rather than another
    dairy product.
    """
    return knowledge.suggest_substitution(ingredient, avoid)


@mcp.tool()
def pantry_overview(ingredients: List[str]) -> dict:
    """Summarise a whole pantry at once: category of each item, total estimated
    calories per 100g, and the union of all allergens present. Handy for the
    agent to reason about a fridge in a single call."""
    items = []
    all_allergens: set[str] = set()
    total_cals = 0.0
    for raw in ingredients:
        nut = knowledge.lookup_nutrition(raw)
        alg = knowledge.check_allergens(raw)
        all_allergens.update(alg["allergens"])
        if nut.get("known"):
            total_cals += nut["calories"]
        items.append(
            {
                "ingredient": nut["ingredient"],
                "known": nut.get("known", False),
                "category": nut.get("category"),
                "allergens": alg["allergens"],
            }
        )
    return {
        "items": items,
        "allergens_present": sorted(all_allergens),
        "approx_calories_per_100g_sum": round(total_cals, 1),
    }


def _selftest() -> None:
    """Tiny smoke test so a human can eyeball the tools without an MCP client."""
    import json

    print("lookup_nutrition('chicken'):")
    print(json.dumps(knowledge.lookup_nutrition("chicken"), indent=2))
    print("\ncheck_allergens('soy sauce'):")
    print(json.dumps(knowledge.check_allergens("soy sauce"), indent=2))
    print("\nsuggest_substitution('butter', avoid=['dairy']):")
    print(json.dumps(knowledge.suggest_substitution("butter", ["dairy"]), indent=2))
    print("\npantry_overview(['chicken','bread','milk']):")
    print(json.dumps(pantry_overview(["chicken", "bread", "milk"]), indent=2))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        # Default: run as a real MCP server over stdio (what ADK connects to).
        mcp.run(transport="stdio")
