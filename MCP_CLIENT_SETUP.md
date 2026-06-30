# Use FridgeChef inside an AI chat (no terminal) — MCP client setup

FridgeChef's kitchen knowledge is a **standard MCP server**, so you can plug it
into any MCP-compatible chat app (Claude Desktop, etc.). Once installed, you just
chat naturally — "what can I make with chicken, rice and broccoli if I'm allergic
to dairy?" — and the chat model calls FridgeChef's tools to answer with vetted
nutrition, allergen and substitution data.

> What gets installed are the four **kitchen tools** (`lookup_nutrition`,
> `check_allergens`, `suggest_substitution`, `pantry_overview`). The chat model does
> the recipe reasoning *using* those tools. (The full three-agent orchestration is
> the ADK path — `python -m fridgechef.cli cook` / `adk web`.)

---

## One-time setup (Claude Desktop)

### 1. Install the dependency
Open a terminal **once** and run:
```
pip install mcp
```
(That's the only time you touch a terminal. Note which Python this is — the config
below must use the same one. On Windows, `where python` shows its path.)

### 2. Add FridgeChef to the config file

Open Claude Desktop's config file (create it if it doesn't exist):

- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

Paste this (if the file already has other servers, just add the `fridgechef-kitchen`
block inside the existing `mcpServers`):

```json
{
  "mcpServers": {
    "fridgechef-kitchen": {
      "command": "python",
      "args": ["D:\\agentKaggle\\agent\\fridgechef\\run_mcp_server.py"]
    }
  }
}
```

If `python` isn't found, replace `"python"` with the full path from `where python`,
for example `"C:\\Users\\you\\AppData\\Local\\Programs\\Python\\Python311\\python.exe"`.
Keep the double backslashes `\\` in JSON.

### 3. Restart Claude Desktop
Fully quit and reopen it. You should see a tools/plug icon indicating
`fridgechef-kitchen` is connected (4 tools).

### 4. Chat with it
Try:
- "I have chicken, rice, broccoli, garlic and soy sauce. I'm allergic to dairy — what can I cook?"
- "Is soy sauce safe for someone avoiding gluten? Suggest a swap."
- "Give me the nutrition for chicken breast and rice."

---

## Verify it works (optional)
From the repo folder you can confirm the server starts:
```
python run_mcp_server.py
```
It will wait silently for an MCP client (that's correct — press Ctrl+C to stop).
To see sample tool output instead:
```
python -m fridgechef.cli mcp-selftest
```

## Other MCP clients
Any client that supports stdio MCP servers uses the same idea: set the launch
command to `python` with the argument `…\run_mcp_server.py`. The server name it
advertises is `fridgechef-kitchen`.

## Troubleshooting
- **Server not showing up:** the `args` path is wrong, or `python` lacks the `mcp`
  package. Use the full Python path and re-run `pip install mcp` for that Python.
- **Works in terminal but not in the app:** the app is using a different Python.
  Point `command` at the exact `python.exe` that has `mcp` installed.
