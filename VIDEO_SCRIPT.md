# FridgeChef — 5-minute video script

**Target length:** 4:30–5:00 (hard limit 5:00). **Format:** screen recording + voiceover.
**Tip:** record the terminal demo *first* with the offline `demo` command so it never fails on camera, then record narration over your slides and the captured terminal.

The five scenes map directly to the judging rubric: Problem → Why agents → Architecture → Demo → The build.

---

## Scene 1 — Hook & problem (0:00–0:50)

**On screen:** the `cover.png` title card, then a photo/clip of a half-empty fridge.

> "Open your fridge on a weeknight. You've got some chicken, half a broccoli, a bit of rice — you're not out of food, you're out of ideas. So you order takeout, and a few days later that broccoli goes in the bin.
> Recipe sites don't help: they assume you'll shop *for* a recipe, and they're worse than useless if you have an allergy — search 'quick dinner' with a dairy allergy and you get a wall of cheese.
> I built **FridgeChef** to answer one small, daily question: *what can I cook tonight, safely, with what I already have?*"

## Scene 2 — Why agents (0:50–1:35)

**On screen:** three labelled boxes appear — Safety, Recipe, Shopping.

> "This looks like one question, but it's really three judgements that pull in different directions. First, **safety** — what can *this* person actually eat? Second, **creativity** — what tasty dish uses the most of what's safe? Third, **planning** — what's the short shopping list, and what are safe swaps?
> Cram all that into one prompt and the safety part becomes a hope, not a guarantee. So FridgeChef splits the work into three specialist agents and runs safety **first**, so the creative agent only ever sees ingredients the user can eat. That ordering is the whole idea."

## Scene 3 — Architecture (1:35–2:50)

**On screen:** `docs/architecture.png`, highlighting each layer as you mention it.

> "Here's how it fits together. Everything is wrapped in a **safety gate**. It hardens the raw input, then screens your fridge against your allergies and diet, removing unsafe items with a reason.
> The core is a **Google ADK `SequentialAgent`** running three `LlmAgent` specialists in order: a **Safety Checker**, a **Recipe Creator**, and a **Shopping Planner**.
> All three share a **custom MCP server** I wrote, called `fridgechef-kitchen`. It exposes four tools — nutrition, allergen checks, substitutions, and a pantry overview — and the agents connect to it through ADK's `McpToolset`. The tools read from vetted local data, so the model can't *hallucinate* that peanuts are nut-free; it has to ask, and the tool answers from data.
> And after a recipe is generated, the safety gate validates it **again**. Creative model, trusted data — that's the principle."

## Scene 4 — Live demo (2:50–4:05)

**On screen:** your terminal. Run the offline command (no key needed, reliable on camera):

```bash
python -m fridgechef.cli demo \
  --have "chicken, rice, broccoli, garlic, soy sauce, milk, cheese" \
  --allergy dairy --diet gluten-free
```

> "Let's run it. I'll give it a real fridge — chicken, rice, broccoli, garlic, soy sauce, milk, cheese — and tell it I'm allergic to dairy and eating gluten-free.
> Watch the safety check: it removes soy sauce for gluten, and milk and cheese for dairy — each with a reason.
> Then it builds a Quick Stir-Fry from what's left, with steps, a nutrition estimate pulled from the MCP knowledge base, and a shopping list — and notice the only thing it suggests buying is a sauce that's *also* gluten-free and dairy-free.
> Finally, that green check: the finished recipe was independently re-verified — no violations."

*(Optional, if you have a key: briefly run `cook` to show the live agents speaking in turn — `safety_checker`, then `recipe_creator`, then `shopping_planner`.)*

## Scene 5 — The build & close (4:05–4:55)

**On screen:** a quick scroll of the repo tree and the passing `pytest` output.

> "Under the hood: Google ADK for the agents, the MCP Python SDK for the server, Gemini as the model, and a deterministic offline engine so the whole thing runs and is fully tested with no API key — nineteen passing tests, focused on the safety-critical paths.
> That's FridgeChef: three specialists, one custom MCP server, and a safety gate that refuses to compromise — turning a messy real-world decision into a safe, useful, and slightly delightful dinner. Thanks for watching, and the code's on GitHub."

---

## Recording checklist

- [ ] Terminal font large enough to read (≥16pt); clear the screen before the demo.
- [ ] Record the demo command once and keep the best take.
- [ ] Keep total runtime under 5:00 — trim Scene 4 if needed, it's the most flexible.
- [ ] Export 1080p, upload to YouTube as **Public** (or Unlisted is allowed if the link works without login), then attach the link to the Writeup's Media Gallery.
