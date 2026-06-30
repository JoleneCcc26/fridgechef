# 🍳 FridgeChef

**A multi-agent kitchen assistant that turns leftover ingredients into an allergen-safe recipe and a shopping list.**

Built for the Kaggle *AI Agents Intensive — Vibe Coding* capstone. FridgeChef coordinates three specialist agents on top of **Google ADK**, gives them a **custom MCP server** for vetted food knowledge, and wraps everything in a **hard safety gate** so an allergy is never an afterthought.

![FridgeChef cover](./cover.png)

---

## The problem

Most people throw away food not because they lack ingredients, but because they can't see a *meal* in a half-empty fridge — and recipe sites are useless if you have an allergy or follow a diet, because they happily suggest dishes you can't eat. "What can I cook tonight, safely, with what I already have?" is a small, real, daily decision that wastes food, time and money.

## Why agents?

This is a genuinely *multi-step, multi-skill* task, which is exactly where an agent earns its keep over a single prompt:

1. **Screen** the fridge against the eater's allergies and diet (a safety judgement).
2. **Invent** an appealing recipe from only the safe ingredients (a creative judgement).
3. **Plan** the few missing items and propose safe substitutions (a practical judgement).

Splitting these into specialists with their own instructions and tools makes each step auditable and lets the safety reasoning *precede* the creativity — a property a single monolithic prompt can't guarantee.

## The solution

```
You: chicken, rice, broccoli, garlic, soy sauce, milk, cheese   (allergy: dairy, diet: gluten-free)

FridgeChef:
  🛡  removes soy sauce (gluten), milk + cheese (dairy)
  🍳  Quick Stir-Fry using chicken, broccoli, garlic over rice
  🛒  shopping list: a gluten-free, dairy-free sauce (olive oil)
  ✓   recipe independently re-verified — no allergen/diet violations
```

---

## Architecture

![Architecture](./docs/architecture.png)

| Layer | What it does |
|---|---|
| **CLI** (`fridgechef/cli.py`) | The user-facing *agent skill*. `demo` runs offline; `cook` runs the live agents. |
| **Safety Gate** (`fridgechef/core/safety.py`) | Sanitises untrusted input, screens the pantry, and **vetoes** any unsafe final recipe. This is the project's security layer. |
| **ADK `SequentialAgent`** (`fridgechef/agent.py`) | The root agent. Runs three `LlmAgent` specialists in order: **Safety Checker → Recipe Creator → Shopping Planner**. |
| **MCP Server** (`fridgechef/mcp_server/server.py`) | A custom `FastMCP` server exposing `lookup_nutrition`, `check_allergens`, `suggest_substitution`, `pantry_overview`. Every specialist talks to it via ADK's `McpToolset`. |
| **Knowledge base** (`mcp_server/data/*.json`) | Vetted nutrition / allergen / substitution data. The model never invents these facts — it must call a tool. |
| **Offline engine** (`fridgechef/core/recipe_engine.py`) | A deterministic composer that uses the *same* knowledge + safety code, so the project runs and demos with **no API key**. |

### Design principle: the model is creative, the data is trusted

The language model is free to be imaginative with *recipes*, but anything that could harm a user — allergens, dietary rules, nutrition numbers — is computed from vetted data through MCP tools and enforced by the safety gate. The safety check runs **before** generation (screening) **and after** (validation), a defence-in-depth design.

---

## Course concepts demonstrated

This submission demonstrates **four** of the course's key concepts (three are required):

| Concept | Where | Notes |
|---|---|---|
| **Agent / Multi-agent system (ADK)** | `fridgechef/agent.py` | A `SequentialAgent` orchestrating three `LlmAgent` specialists. |
| **MCP Server** | `fridgechef/mcp_server/server.py` | Custom `FastMCP` server; connected to the agents with `McpToolset` over stdio. |
| **Security features** | `fridgechef/core/safety.py` | Input hardening + a hard allergen/diet gate that screens input and vetoes unsafe output. |
| **Agent skills / CLI + Deployability** | `fridgechef/cli.py`, `Dockerfile` | A clean CLI entry point and a container build for reproducible runs. |

---

## Quickstart

### Option A — offline demo (no API key, recommended first run)

```bash
pip install mcp                      # the only dependency the demo needs
python -m fridgechef.cli demo --have "chicken, rice, broccoli, garlic, soy sauce, egg"
```

Add an eater profile to see the safety gate work:

```bash
python -m fridgechef.cli demo \
  --have "milk, cheese, bread, tofu, spinach, onion, rice, olive oil" \
  --allergy dairy --diet vegan
```

Inspect the MCP tools directly:

```bash
python -m fridgechef.cli mcp-selftest
```

### Option B — live multi-agent run (Google ADK + Gemini)

```bash
pip install -r requirements.txt
export GOOGLE_API_KEY="..."          # free key: https://aistudio.google.com/apikey
python -m fridgechef.cli cook --have "eggs, spinach, cheese, onion"
```

You'll see each specialist (`safety_checker`, `recipe_creator`, `shopping_planner`) speak in turn.

### Option C — explore in the ADK web UI

```bash
pip install -r requirements.txt
export GOOGLE_API_KEY="..."
adk web        # then pick the "fridgechef" app and chat with the root agent
```

### Option E — inside an AI chat, no terminal (MCP)

Plug FridgeChef's kitchen tools into an MCP chat client (e.g. Claude Desktop) and
just ask in natural language. One-time setup is in **[MCP_CLIENT_SETUP.md](./MCP_CLIENT_SETUP.md)**;
the launcher is `run_mcp_server.py`.

### Option D — Docker

```bash
docker build -t fridgechef .
docker run --rm fridgechef demo --have "chicken, rice, broccoli, garlic, soy sauce"
```

---

## Project structure

```
fridgechef/
├── fridgechef/
│   ├── agent.py              # ADK SequentialAgent + 3 LlmAgent specialists  (MULTI-AGENT)
│   ├── cli.py                # CLI: `demo` (offline) and `cook` (live)        (AGENT SKILL)
│   ├── config.py             # env-based config; no secrets in code
│   ├── core/
│   │   ├── safety.py         # input hardening + allergen/diet gate            (SECURITY)
│   │   └── recipe_engine.py  # deterministic offline composer
│   └── mcp_server/
│       ├── server.py         # FastMCP server: 4 kitchen tools                (MCP SERVER)
│       ├── knowledge.py      # single source of truth for food facts
│       └── data/*.json       # vetted nutrition / allergens / substitutions
├── tests/                    # 19 unit tests (safety-critical paths covered)
├── examples/sample_session.md
├── docs/architecture.png
├── Dockerfile · requirements.txt · .env.example · LICENSE
```

---

## Tests

The deterministic core is fully tested — including the safety-critical paths that must *fail closed*.

```bash
pip install pytest mcp
pytest -q          # 19 passed
```

Highlights: allergens are blocked from input and re-blocked in finished recipes, gluten-free runs never buy gluten items, and a vegan run never puts an animal product on the shopping list.

---

## Safety & privacy notes

- **No secrets in code.** The API key is read from the environment; `.env` is git-ignored.
- **Local by default.** The knowledge base is local JSON; the offline path makes no network calls at all.
- **Informational, not medical.** Allergen handling is a best-effort convenience based on a curated dataset, not medical advice. Always read product labels.

## License

MIT — see [LICENSE](./LICENSE).
