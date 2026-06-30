# Sample sessions

These are real outputs from the offline engine (`python -m fridgechef.cli demo ...`),
which runs with **no API key and no network**.

## 1. Dairy allergy + gluten-free

```text
$ python -m fridgechef.cli demo --have "chicken, rice, broccoli, garlic, soy sauce, milk, cheese" \
      --allergy dairy --diet gluten-free --recipes 2

FridgeChef (offline engine — no API key used)
fridge: chicken, rice, broccoli, garlic, soy sauce, milk, cheese

🛡  Safety check
  safe: chicken breast, rice, broccoli, garlic
  blocked: soy sauce — not gluten-free
  blocked: milk — contains dairy (declared allergy)
  blocked: cheese — contains dairy (declared allergy)

🍳 Idea 1: Quick Stir-Fry  (uses 100% of your fridge)
  you have: chicken breast, broccoli, garlic, rice
  shopping list: olive oil
  steps:
    1. Cut chicken breast and broccoli into bite-size pieces; mince garlic.
    2. Heat a splash of oil in a wok or large skillet over high heat.
    3. Sear chicken breast for 3-4 minutes until browned, then push to one side.
    4. Add broccoli and stir-fry 3-4 minutes until crisp-tender; toss in garlic for 30 seconds.
    5. Season with olive oil, toss everything together for 1 minute, and serve over rice.
  ~nutrition (~100g each of 5 ingredients): 1362.0 kcal, 42.9g protein, 68.0g carbs, 104.8g fat
  ✓ safety re-verified: no allergen/diet violations
```

Notice the safety gate independently removed soy sauce (gluten), milk and cheese
(dairy), then re-verified the finished recipe — and the shopping list only suggests
a **gluten-free, dairy-free** sauce (olive oil), never another unsafe item.

## 2. Vegan pantry

```text
$ python -m fridgechef.cli demo --have "milk, cheese, bread, tofu, spinach, onion, rice, olive oil" \
      --diet vegan --allergy dairy

🛡  Safety check
  safe: bread, tofu, spinach, onion, rice, olive oil
  blocked: milk — contains dairy (declared allergy), not vegan
  blocked: cheese — contains dairy (declared allergy), not vegan
...
```

## 3. Inspect the MCP tools directly

```text
$ python -m fridgechef.cli mcp-selftest
lookup_nutrition('chicken'): { "ingredient": "chicken breast", "calories": 165, ... }
check_allergens('soy sauce'): { "allergens": ["soy", "gluten"], "is_allergen_free": false }
suggest_substitution('butter', avoid=['dairy']): [ "olive oil", "coconut oil" ]
```
