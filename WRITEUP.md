# FridgeChef — a multi-agent cook that turns leftovers into allergen-safe dinners

**Subtitle:** Three Google ADK specialists, a custom MCP knowledge server, and a hard safety gate that puts the user's allergies first.

**Track:** Freestyle (also a fit for Concierge Agents)

> *Paste this document into your Kaggle Writeup. It is ~1,950 words, within the 2,500-word limit. Attach `cover.png` as the cover image and `docs/architecture.png` to the Media Gallery, link the YouTube video, and link the GitHub repo as the public project.*

---

## 1. The problem

Open your fridge on a Tuesday night. There's *some* chicken, half a head of broccoli, a bit of rice, a few odds and ends. You're not out of food — you're out of **ideas**. So you order takeout, and three days later the broccoli goes in the bin. Households throw away a startling share of the food they buy, and "I didn't know what to make with it" is one of the most common reasons.

Recipe websites don't really solve this. They assume you'll shop *for* a recipe, not cook *from* what you have. And they're actively unhelpful — even unsafe — for the large number of people who have a food allergy or follow a diet. Search "quick dinner" with a dairy allergy and you'll get a wall of cheese.

The decision I wanted to automate is small but real and daily: **"What can I cook tonight, safely, with what's already in my fridge?"**

## 2. Why an agent — and why *several*?

A single LLM prompt can spit out a recipe, but this task is not one judgement, it's three, and they pull in different directions:

- A **safety** judgement: which of these ingredients can this specific person eat?
- A **creative** judgement: what appealing dish uses as much of the safe stuff as possible?
- A **practical** judgement: what's the shortest shopping list, and what are safe swaps for anything missing?

Bundling all three into one prompt makes the safety reasoning implicit and unverifiable — the model might "remember" an allergy or might not. Splitting them into specialist agents, each with its own instructions and tools, makes the pipeline **auditable** and lets me *order* it so that safety is established **before** creativity happens. That ordering is the whole point: the creative agent only ever sees ingredients that already passed the safety check.

This is why agents are a good fit rather than a buzzword here: the value comes directly from decomposing a fuzzy task into specialists and from giving those specialists trustworthy tools.

## 3. What it does (the demo)

```
You: chicken, rice, broccoli, garlic, soy sauce, milk, cheese
     allergy: dairy   diet: gluten-free

FridgeChef:
  🛡  Safety check
      safe: chicken, rice, broccoli, garlic
      blocked: soy sauce (gluten), milk (dairy), cheese (dairy)

  🍳  Quick Stir-Fry  (uses 100% of your safe fridge)
      steps: sear the chicken, stir-fry broccoli + garlic, season, serve over rice
      🛒 shopping list: a gluten-free, dairy-free sauce (olive oil)
      ~nutrition pulled from the knowledge base, not invented
      ✓ recipe independently re-verified: no allergen/diet violations
```

Notice three things: unsafe items were removed with a *reason*, the shopping list only ever suggests items that are **also** safe for the user, and the finished recipe is re-checked one more time before it's shown.

## 4. Architecture

FridgeChef has four moving parts, wrapped by a safety gate.

**(1) The CLI — the agent skill.** `python -m fridgechef.cli` is the entry point. It has two modes: `demo`, a fully offline run that needs no API key, and `cook`, the live multi-agent run. The CLI is intentionally simple to operate and is what I use in the demo video.

**(2) The Safety Gate — the security layer.** Before anything reaches the model, untrusted free-text input is sanitised and bounded (control characters stripped, length and count capped) — basic prompt-injection and denial-of-service hygiene. Then the pantry is **screened**: every ingredient is checked against the user's declared allergies and diet, and unsafe items are removed with an explanation. After a recipe is produced, it is **validated** again — if anything unsafe slipped through, the recipe is withheld. The gate fails *closed*.

**(3) The ADK multi-agent system.** The root is a `SequentialAgent` that runs three `LlmAgent` specialists in a fixed order:

- `safety_checker` — calls `check_allergens` on each item and reports SAFE / UNSAFE lists.
- `recipe_creator` — invents one recipe using only the safe items, calling `lookup_nutrition` for honest numbers.
- `shopping_planner` — lists what to buy and calls `suggest_substitution` for safe swaps.

Because it's a *sequential* workflow rather than free-form delegation, the execution is deterministic and easy to explain: the safety findings literally become the context for the creative step.

**(4) The custom MCP server.** All food knowledge lives behind a `FastMCP` server called `fridgechef-kitchen`, exposing four tools: `lookup_nutrition`, `check_allergens`, `suggest_substitution`, and `pantry_overview`. The agents connect to it through ADK's `McpToolset` over stdio. The server reads from vetted local JSON, so the model can't hallucinate that peanuts are nut-free — it has to ask the tool, and the tool reads data.

**(5) The offline engine.** A deterministic recipe composer (`recipe_engine.py`) matches the pantry against a handful of flexible templates (stir-fry, fried rice, grain bowl, omelette, soup, one-pot pasta), fills gaps into a shopping list, and pulls nutrition from the **same** knowledge base and through the **same** safety gate. It exists for two reasons: it guarantees the project runs end-to-end for judges with no key, and it acts as a deterministic ground truth.

![Architecture](attachment-or-repo-docs-architecture.png)

### The guiding principle

> The model is allowed to be **creative**; the data is required to be **trusted**.

Recipes, phrasing, and presentation come from the LLM. Allergens, dietary rules, and nutrition come from MCP tools over vetted data and are enforced by the safety gate, before and after generation. That separation is what makes an "AI that suggests food to allergic people" responsible rather than reckless.

## 5. Course concepts applied

The capstone asks for at least three key concepts. FridgeChef uses four:

| Concept | Where in the code |
|---|---|
| **Agent / multi-agent system (ADK)** | `fridgechef/agent.py` — a `SequentialAgent` over three `LlmAgent`s |
| **MCP Server** | `fridgechef/mcp_server/server.py` — custom `FastMCP` server, wired in via `McpToolset` |
| **Security features** | `fridgechef/core/safety.py` — input hardening + a hard allergen/diet gate that screens input and vetoes output |
| **Agent skills / Deployability** | `fridgechef/cli.py` (clean CLI) and a `Dockerfile` for reproducible runs |

I leaned on clever reuse of existing toolsets too: `FastMCP` for the server, ADK's `McpToolset` to adapt MCP tools into ADK tools automatically, and ADK's `SequentialAgent` to get a deterministic workflow for free rather than hand-rolling orchestration.

## 6. How I built it

I started from the *contract* between the model and the world: I wrote the MCP knowledge server first (`knowledge.py` + `server.py`) and tested it in isolation with a self-test, because everything else depends on those facts being right and singular. Keeping a single source of truth (`knowledge.py`) means the MCP server, the safety gate, and the offline engine can never disagree about whether soy sauce contains gluten.

Next I built the safety gate as pure, deterministic Python with its own tests — this is the part that must never regress, so it gets the most coverage. Only then did I add the ADK agents on top, giving each specialist the MCP toolset and instructions that explicitly forbid trusting memory over tools.

Finally I added the offline engine and the CLI so the whole thing is demonstrable without an API key, and a Dockerfile so it's reproducible.

**Tooling.** Google ADK (`LlmAgent`, `SequentialAgent`, `McpToolset`), the MCP Python SDK (`FastMCP`), Gemini as the model, and plain `pytest`. The project is deliberately dependency-light: the offline demo and the entire test suite need only the `mcp` package.

## 7. Challenges and what I learned

- **Trust boundaries beat bigger prompts.** My first instinct was one clever prompt that "knows" about allergies. It worked until it didn't — the model occasionally rationalised an unsafe item. Moving allergen logic out of the prompt and into a deterministic gate, run both before and after the model, was the single biggest improvement in reliability.
- **MCP makes tools composable.** Exposing the knowledge base as an MCP server (rather than ordinary Python functions) meant the exact same tools are usable by the ADK agents today and by any other MCP client tomorrow, and they're independently testable via a self-test.
- **A deterministic fallback is a feature, not a cop-out.** Building the offline engine forced me to define what a "good" recipe is precisely enough to compute it, which in turn gave me a ground truth to sanity-check the LLM's output — and it guarantees a judge can run the project in ten seconds.

## 8. Results

The deterministic core ships with 19 unit tests, all passing, focused on the safety-critical paths: allergens are blocked from input and re-blocked in finished recipes; a gluten-free run never adds a gluten item to the shopping list; a vegan run never puts an animal product on it; and the omelette template never appears for a vegan. The offline demo runs in well under a second with no network, and the live ADK path streams each specialist's contribution in turn.

## 9. What's next

Natural extensions: a richer ingredient/allergen dataset (or wrapping a real food-data API behind the same MCP interface, with the safety gate unchanged), portion-aware nutrition, a "use-it-before-it-spoils" priority, and a thin web UI in front of the existing CLI. Because the safety and knowledge layers are cleanly separated behind MCP, each of these is an additive change rather than a rewrite.

## 10. Try it

```bash
# offline, no key
pip install mcp
python -m fridgechef.cli demo --have "chicken, rice, broccoli, garlic, soy sauce" --allergy dairy

# live multi-agent (ADK + Gemini)
pip install -r requirements.txt
export GOOGLE_API_KEY="..."     # free at aistudio.google.com/apikey
python -m fridgechef.cli cook --have "eggs, spinach, cheese, onion"
```

Code, setup instructions, and tests are in the linked GitHub repository. FridgeChef shows that a small, focused agent — three specialists, one custom MCP server, and a safety gate that refuses to compromise — can take a messy real-world decision and make it safe, useful, and a little bit delightful.
