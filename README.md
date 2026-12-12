# AutoFrame AI — Selenium Mini-Framework Generator

An AI-powered QA engineering studio where you can point to **any website URL**, automatically inspect its DOM and rank resilient Selenium locators, generate a **complete, compact, runnable Java 21 + Selenium 4 automation framework**, edit the generated files in-browser, test **self-healing locators**, and export the entire project as a ready-to-run `.zip`.

## Key Features
- **Live Website Crawler:** Headless Chrome (Selenium 4) crawls single or multi-page sites, captures real screenshot previews, and falls back gracefully to HTTP DOM parsing if Chrome is blocked.
- **Locator Resilience Ranker:** Evaluates `data-testid`/`data-test`/`data-cy`, static `id` (detecting dynamic/hashed IDs), `name`, `aria-label`, `placeholder`, `linkText`, CSS, and XPath with 0–100 stability scores and ranked fallbacks.
- **3-Tier AI Test Planner:**
  - **Built-in Heuristic Engine** (zero API key required — works out of the box)
  - **Cloud LLMs** — Google Gemini (`gemini-2.5-flash`), OpenAI (`gpt-4o-mini`), Anthropic Claude (`claude-3-5-haiku-latest`)
  - **Local / Offline** — Ollama (`llama3.2` or any local model)
- **Full Mini-Framework Generator (ZIP Export):** Generates `pom.xml`, `testng.xml`, `config.properties`, `ConfigManager`, `DriverManager`, `BasePage`, per-page Page Objects with ranked locators + fallback comments, `Hooks` (with failure screenshots), `TestRunner`, step defs, `.feature` file, `.github/workflows/ci.yml`, and `README.md`.
- **Interactive React Studio UI:**
  - Framework Explorer (file tree + inline code editing + copy)
  - Locator Inspector (filter by page & stability tier)
  - Preview & Test Plan (live screenshot + planned scenarios)
  - Self-Healing Lab (paste updated HTML or simulate ID drift to detect broken locators and auto-heal)

## Quick Start

### Option 1: One-command launch (Windows PowerShell)
```powershell
.\start.ps1
```

### Option 2: Manual launch
**Backend (FastAPI — port 8000):**
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

**Frontend (Vite + React — port 5173):**
```powershell
cd frontend
pnpm dev
```

Open **http://localhost:5173** in your browser.
