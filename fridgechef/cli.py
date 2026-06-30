"""
cli.py — FridgeChef's command-line interface (the project's "agent skill").

Two ways to cook:

    # Offline, deterministic, NO API key — guaranteed to run (great for demos/judges)
    python -m fridgechef.cli demo --have "chicken, rice, broccoli, garlic, soy sauce"

    # Live multi-agent run through Google ADK + Gemini (needs GOOGLE_API_KEY)
    python -m fridgechef.cli cook --have "eggs, spinach, cheese" --allergy none

Shared flags let you describe the eater so the safety gate can do its job:
    --allergy dairy --allergy peanut      (repeatable)
    --diet vegan                          (repeatable: vegetarian/vegan/gluten-free/...)
    --avoid mushroom                      (personal dislikes)
"""
from __future__ import annotations

import argparse
import sys
from typing import List

from . import config
from .core import recipe_engine
from .core.recipe_engine import Recipe
from .core.safety import UserProfile, sanitize_items, screen_pantry, validate_recipe

# --- small, dependency-free pretty printing ----------------------------------
BOLD, DIM, GREEN, RED, YEL, RESET = (
    "\033[1m", "\033[2m", "\033[32m", "\033[31m", "\033[33m", "\033[0m"
)


def _split(values: List[str]) -> List[str]:
    """Allow either repeated flags or one comma-separated string."""
    out: List[str] = []
    for v in values or []:
        out.extend(part.strip() for part in v.split(",") if part.strip())
    return out


def _print_safety(report) -> None:
    print(f"\n{BOLD}🛡  Safety check{RESET}")
    if report.safe_items:
        print(f"  {GREEN}safe:{RESET} {', '.join(report.safe_items)}")
    for v in report.blocked:
        print(f"  {RED}blocked:{RESET} {v.ingredient} — {', '.join(v.reasons)}")
    if not report.blocked:
        print(f"  {DIM}(nothing removed){RESET}")


def _print_recipe(recipe: Recipe, profile: UserProfile, idx: int) -> None:
    print(f"\n{BOLD}🍳 Idea {idx}: {recipe.title}{RESET}  "
          f"{DIM}(uses {int(recipe.coverage * 100)}% of your fridge){RESET}")
    if recipe.have:
        print(f"  {GREEN}you have:{RESET} {', '.join(recipe.have)}")
    if recipe.buy:
        print(f"  {YEL}shopping list:{RESET} {', '.join(recipe.buy)}")
    print(f"  {BOLD}steps:{RESET}")
    for i, step in enumerate(recipe.steps, 1):
        print(f"    {i}. {step}")
    n = recipe.nutrition
    print(f"  {DIM}~nutrition ({n['basis']}): {n['calories']} kcal, "
          f"{n['protein_g']}g protein, {n['carbs_g']}g carbs, {n['fat_g']}g fat{RESET}")

    # Defence in depth: independently re-verify the finished recipe is safe.
    final = validate_recipe(recipe.have + recipe.buy, profile)
    if final.approved:
        print(f"  {GREEN}✓ safety re-verified: no allergen/diet violations{RESET}")
    else:
        print(f"  {RED}✗ safety violation detected — recipe withheld{RESET}")
        print("    " + final.summary().replace("\n", "\n    "))


def _profile_from_args(args) -> UserProfile:
    return UserProfile.build(
        allergies=_split(args.allergy),
        diets=_split(args.diet),
        avoid=_split(args.avoid),
    )


# --- subcommand: demo (offline deterministic engine) --------------------------
def cmd_demo(args) -> int:
    pantry = sanitize_items(_split(args.have))
    if not pantry:
        print("Please pass some ingredients, e.g. --have \"chicken, rice, broccoli\"")
        return 1
    profile = _profile_from_args(args)

    print(f"{BOLD}FridgeChef{RESET} {DIM}(offline engine — no API key used){RESET}")
    print(f"fridge: {', '.join(pantry)}")

    screen = screen_pantry(pantry, profile)
    _print_safety(screen)

    recipes = recipe_engine.compose_many(
        screen.safe_items, profile, servings=args.servings, k=args.recipes
    )
    if not recipes:
        print(f"\n{YEL}Not enough safe ingredients to build a recipe. "
              f"Try adding a protein, a veg and a grain.{RESET}")
        return 0
    for i, recipe in enumerate(recipes, 1):
        _print_recipe(recipe, profile, i)
    print()
    return 0


# --- subcommand: cook (live ADK + Gemini multi-agent run) ---------------------
def cmd_cook(args) -> int:
    if not config.has_api_key():
        print(f"{YEL}No GOOGLE_API_KEY found.{RESET} The live agent needs a Gemini key.")
        print("Get a free key at https://aistudio.google.com/apikey, then:")
        print('  export GOOGLE_API_KEY="..."')
        print("Or run the offline engine instead:  python -m fridgechef.cli demo --have \"...\"")
        return 1

    pantry = sanitize_items(_split(args.have))
    if not pantry:
        print("Please pass some ingredients with --have")
        return 1

    allergies = _split(args.allergy) or ["none"]
    diets = _split(args.diet) or ["none"]
    prompt = (
        f"My fridge has: {', '.join(pantry)}.\n"
        f"Allergies: {', '.join(allergies)}.\n"
        f"Diets: {', '.join(diets)}.\n"
        f"Servings: {args.servings}.\n"
        "Please screen the ingredients, then suggest one allergen-safe recipe "
        "and a shopping list."
    )

    try:
        import asyncio

        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService
        from google.genai import types

        from .agent import root_agent
    except Exception as exc:  # pragma: no cover - needs optional deps
        print(f"{RED}Could not load the ADK agent ({exc}).{RESET}")
        print("Install deps with:  pip install -r requirements.txt")
        print("Meanwhile, try:     python -m fridgechef.cli demo --have \"...\"")
        return 1

    async def _run() -> None:
        session_service = InMemorySessionService()
        await session_service.create_session(
            app_name=config.APP_NAME, user_id="local", session_id="s1"
        )
        runner = Runner(
            agent=root_agent, app_name=config.APP_NAME, session_service=session_service
        )
        content = types.Content(role="user", parts=[types.Part(text=prompt)])
        print(f"{BOLD}FridgeChef{RESET} {DIM}(live ADK multi-agent run){RESET}\n")
        async for event in runner.run_async(
            user_id="local", session_id="s1", new_message=content
        ):
            if event.content and event.content.parts:
                text = "".join(p.text or "" for p in event.content.parts).strip()
                if text:
                    print(f"{BOLD}[{event.author}]{RESET} {text}\n")

    asyncio.run(_run())
    return 0


# --- subcommand: mcp-selftest -------------------------------------------------
def cmd_mcp_selftest(args) -> int:
    from .mcp_server import server
    server._selftest()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fridgechef",
        description="Turn leftover ingredients into allergen-safe recipes.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p):
        p.add_argument("--have", action="append", default=[],
                       help="ingredients you have (comma-separated or repeated)")
        p.add_argument("--allergy", action="append", default=[],
                       help="an allergy to avoid, e.g. dairy (repeatable)")
        p.add_argument("--diet", action="append", default=[],
                       help="a diet, e.g. vegan / gluten-free (repeatable)")
        p.add_argument("--avoid", action="append", default=[],
                       help="an ingredient you dislike (repeatable)")
        p.add_argument("--servings", type=int, default=2)

    p_demo = sub.add_parser("demo", help="offline, no API key (deterministic engine)")
    add_common(p_demo)
    p_demo.add_argument("--recipes", type=int, default=3, help="how many ideas to show")
    p_demo.set_defaults(func=cmd_demo)

    p_cook = sub.add_parser("cook", help="live multi-agent run via Google ADK + Gemini")
    add_common(p_cook)
    p_cook.set_defaults(func=cmd_cook)

    p_self = sub.add_parser("mcp-selftest", help="print sample MCP tool calls")
    p_self.set_defaults(func=cmd_mcp_selftest)

    return parser


def main(argv: List[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
