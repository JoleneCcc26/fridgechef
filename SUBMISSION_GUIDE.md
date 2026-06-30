# Submission guide — step by step

Everything for a **valid** Kaggle capstone submission is in this folder. Here's how to ship it. Plan ~1–2 hours, most of it recording the video.

## What the judges require (the four pieces)

1. **Kaggle Writeup** (≤2,500 words) — use `WRITEUP.md`.
2. **Media Gallery** with a **cover image** — use `cover.png`; also add `docs/architecture.png`.
3. **A public YouTube video** (≤5 min) — record with `VIDEO_SCRIPT.md`.
4. **A public project link** — your GitHub repo (this folder) counts.

You must also demonstrate **≥3 course concepts**. This project demonstrates four (ADK multi-agent, MCP server, security, CLI/deployability) — all documented in `README.md`.

---

## Step 1 — Put the code on GitHub (public)

```bash
cd fridgechef
git init
git add .
git commit -m "FridgeChef: multi-agent allergen-safe recipe assistant"
# create an EMPTY public repo on github.com first, then:
git remote add origin https://github.com/<your-username>/fridgechef.git
git branch -M main
git push -u origin main
```

Before pushing, double-check **no secrets**: there is no `.env` in the repo (only `.env.example`), and `.gitignore` excludes it. 🚨 Never commit an API key.

Sanity-check the repo runs from a clean clone:

```bash
pip install mcp
python -m fridgechef.cli demo --have "chicken, rice, broccoli, garlic, soy sauce"
pip install pytest && pytest -q     # expect 19 passed
```

## Step 2 — Record & upload the video

1. Follow `VIDEO_SCRIPT.md` (5 scenes, ~5 min).
2. Record the offline `demo` command live — it needs no key, so it won't fail on camera.
3. Upload to **YouTube**, set visibility to **Public** (Unlisted is acceptable only if the link opens with no login). Copy the link.

## Step 3 — Create the Kaggle Writeup

1. On the competition page, click **New Writeup**.
2. **Title:** `FridgeChef — a multi-agent cook that turns leftovers into allergen-safe dinners`
   **Subtitle:** `Three Google ADK specialists, a custom MCP knowledge server, and a hard safety gate.`
3. Paste the body of `WRITEUP.md`. Confirm it's under 2,500 words (it is ~1,950).
4. **Select the Track: Freestyle.** (Concierge Agents is also a defensible choice if you prefer the "keeps personal info safe" framing.)

## Step 4 — Attach the assets (Media Gallery)

1. Upload `cover.png` and set it as the **cover image** (required).
2. Upload `docs/architecture.png` to the Media Gallery.
3. Attach the **YouTube link** (required).
4. Attach the **GitHub repo URL** as the public project link.

## Step 5 — Submit

1. **Save** the Writeup.
2. Click **Submit** (top-right). ⚠️ A saved draft is **not** a submission — judges only see submitted Writeups.
3. Note: any private Kaggle resource you attach becomes public after the deadline, so make sure nothing private/sensitive is attached.

---

## Final pre-flight checklist

- [ ] GitHub repo is **public** and clones+runs cleanly.
- [ ] No API keys anywhere in the code or commit history.
- [ ] `README.md` explains problem, solution, architecture, setup (✓ included).
- [ ] Writeup ≤ 2,500 words, Track selected = **Freestyle**.
- [ ] Cover image set (`cover.png`).
- [ ] YouTube video ≤ 5:00, public, linked.
- [ ] GitHub link attached as the project link.
- [ ] Clicked **Submit** (not just Save) before the deadline.

You've got this. 🍳
