"""
agent.py — the ADK multi-agent system at the heart of FridgeChef.

Architecture (a Sequential workflow of three specialist LlmAgents):

    fridgechef (SequentialAgent)
        │
        ├── 1. safety_checker   — screens the pantry for allergens / diet conflicts
        ├── 2. recipe_creator   — invents a recipe from the SAFE ingredients only
        └── 3. shopping_planner — lists what to buy + safe substitutions

Every specialist is given the *same* custom MCP toolset (see mcp_server/server.py),
so all nutrition / allergen / substitution facts come from vetted tools rather than
the model's memory. The ordering is deliberate: safety runs first and its findings
become context for the creative step, which is then finalised by the planner — a
defence-in-depth design where the safety reasoning always precedes generation.

This module exposes `root_agent`, which `adk web` / `adk run` discover automatically
and which our own CLI (`python -m fridgechef.cli cook ...`) runs via an ADK Runner.

Requires `google-adk` and a Gemini API key (GOOGLE_API_KEY). For a key-free,
offline run use `python -m fridgechef.cli demo ...` instead.
"""
from __future__ import annotations

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

from . import config


def _kitchen_tools() -> McpToolset:
    """Return a toolset bound to our FridgeChef MCP server, launched over stdio.

    A fresh toolset is created per agent so each specialist owns its own clean
    connection to the (stateless) knowledge server. We pin the working directory
    to the repo root so `python -m fridgechef.mcp_server.server` resolves.
    """
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=config.python_executable(),
                args=["-m", config.MCP_SERVER_MODULE],
                cwd=str(config.PACKAGE_ROOT.parent),
            ),
            timeout=30,
        )
    )


# 1) Safety specialist — the guardrail. Runs first; never approves an allergen.
safety_checker = LlmAgent(
    name="safety_checker",
    model=config.GEMINI_MODEL,
    description="Screens pantry ingredients for allergens and dietary conflicts.",
    instruction=(
        "You are the SAFETY CHECKER, the first line of defence.\n"
        "The user message contains their pantry plus any allergies and diets.\n"
        "For EVERY ingredient, call the `check_allergens` tool. Mark an ingredient "
        "UNSAFE if any returned allergen matches a declared allergy, or if it "
        "violates a stated diet (e.g. meat for a vegetarian).\n"
        "NEVER mark an ingredient safe based on memory — rely only on tool output.\n"
        "Reply with two short lists: `SAFE:` and `UNSAFE (reason):`. Be concise."
    ),
    tools=[_kitchen_tools()],
)

# 2) Recipe specialist — the creativity. Uses only what safety approved.
recipe_creator = LlmAgent(
    name="recipe_creator",
    model=config.GEMINI_MODEL,
    description="Invents one appealing recipe from the safe ingredients.",
    instruction=(
        "You are the RECIPE CREATOR. Using ONLY the ingredients the safety_checker "
        "marked SAFE (plus basic staples: oil, salt, pepper, water), invent ONE "
        "appealing recipe that uses as many on-hand items as possible.\n"
        "Call `lookup_nutrition` on the main ingredients to give a rough nutrition "
        "estimate — do not invent numbers.\n"
        "Output: a Title, an ingredient list with rough amounts, and numbered steps. "
        "If a small ingredient is missing, mention it for the shopping planner. "
        "Never use an ingredient flagged UNSAFE."
    ),
    tools=[_kitchen_tools()],
)

# 3) Shopping specialist — the finisher. Fills gaps with SAFE substitutions.
shopping_planner = LlmAgent(
    name="shopping_planner",
    model=config.GEMINI_MODEL,
    description="Builds a shopping list and suggests safe substitutions.",
    instruction=(
        "You are the SHOPPING PLANNER. From the recipe, list any ingredients the "
        "user still needs to buy. For anything that could clash with the user's "
        "allergies or diet, call `suggest_substitution` with the `avoid` argument "
        "set to the relevant allergens and recommend a safe swap instead.\n"
        "Output a short `Shopping list:` and, if any, `Safe swaps:`. End with one "
        "friendly sentence."
    ),
    tools=[_kitchen_tools()],
)

# Root: a deterministic Sequential workflow — safety, then creation, then planning.
root_agent = SequentialAgent(
    name="fridgechef",
    description=(
        "Turns a list of leftover ingredients into an allergen-safe recipe and "
        "shopping list, coordinating a safety, a recipe and a shopping specialist."
    ),
    sub_agents=[safety_checker, recipe_creator, shopping_planner],
)
