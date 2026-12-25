# Twiggy Genie — AI Food Ordering via Remote MCP

> **AccioJob India AI Open · Round 2 · AI Engineer (Build)**  
> **Repository:** https://github.com/Dheerajkr09/twiggy-genie  
> **Live App URL:** https://dheerajkr-twiggy-genie.hf.space _(Hugging Face Spaces + Neon PostgreSQL · verified live in Incognito)_  
> **Remote MCP Endpoint:** `https://dheerajkr-twiggy-genie.hf.space/mcp` _(Streamable HTTP + per-user Bearer auth)_

Twiggy Genie is a production-structured AI food ordering platform exposing Twiggy's commerce backend as an authenticated **Remote MCP server (Streamable HTTP)** at `/mcp`, paired with a **streaming React + Tailwind Genie agent** that calls the exact same 8 MCP tools and enforces every safety, dietary, allergen, anti-injection, and checkout rule deterministically in Python code.

---

## Why This Implementation Stands Out

1. **Deterministic Guardrails in Code (`backend/guardrails.py`, `backend/commerce.py`):** Safety checks are never left solely to LLM prompts. Allergen overlap, the 4-tier `diet` vs `veg_type`/`jain_friendly` matrix, closed-restaurant blocking, 3-layer prompt-injection defense, SHA-256 `cart_snapshot_hash`-bound `confirmation_id` tokens (5-min TTL, single-use), and `> ₹2,000` second confirmation (`confirm_high_value=True`) are strictly enforced in backend code.
2. **True Shared MCP Architecture (`backend/mcp_server.py`):** `GenieAgent` invokes the official `mcp` Python SDK (`MCPServer` / `FastMCP` dual compatibility across `mcp 1.x` & `2.x`) via `mcp_server.call_tool(...)` using `ContextVar` (`current_user_id`, `active_db_session`) — guaranteeing identical validation whether requests arrive from the Web UI or external MCP clients like **MCP Inspector**, **Claude Desktop**, or **Cursor**.
3. **Multi-Provider LLM Resilience (`backend/agent.py`):** Async non-blocking tool loop across Google Gemini (`gemini-3.5-flash-lite` -> `gemini-3.1-flash-lite` -> `gemini-3.7-flash`) with automatic Groq fallback (`qwen/qwen3.8-27b` -> `openai/gpt-oss-20b` -> `openai/gpt-oss-120b`), rate-limit cooldowns, and cross-provider tool history normalization (`_build_gemini_contents`).
4. **Live Bonus Capabilities:** **Hinglish** intent understanding & response matching, **IST Time + Live Open-Meteo Weather** contextual suggestions (`GET /api/suggestions/context`), and browser **Voice Ordering** (Web Speech API `en-IN` microphone input + `speechSynthesis` reply readout).

---

## Feature & Rubric Status

| Area | Requirement / Feature | Status | Key Implementation Files |
| --- | --- | --- | --- |
| **M1** | Auth, Strong Validation, Per-User Isolation & `POST /api/eval/token` | Complete | `backend/auth.py`, `backend/auth_routes.py`, `backend/schemas.py` |
| **M2** | Commerce API (`120` restaurants, `3,000` dishes, ETA, simulator) | Complete | `backend/commerce.py`, `backend/commerce_routes.py`, `backend/simulator.py` |
| **M3** | Remote Streamable HTTP `/mcp` Server & Exact `8` Typed MCP Tools | Complete | `backend/mcp_server.py`, `backend/main.py` |
| **M4** | Multi-Turn Genie Agent (ask vs act, `"make it two"`, `"swap"`, confirm gate) | Complete | `backend/agent.py`, `backend/agent_routes.py` |
| **M5** | Code-Level Guardrails (diet, allergens, `> ₹2,000`, 8 prompt injections) | Complete | `backend/guardrails.py`, `backend/commerce.py` |
| **M6** | Reproducible Eval Pipeline (`evals/run_evals.py` on `dataset/intents.json`) | Complete | `evals/run_evals.py`, `evals/results.json` |
| **G1** | SSE Streaming Chat + Collapsible Tool-Call Trace & Timing/Safety Badges | Complete | `backend/agent_routes.py`, `frontend/src/components/Chat.jsx` |
| **G2** | Preference Memory from Past Orders (`"order my usual"`) | Complete | `get_preference_memory()` in `backend/agent.py` |
| **G3** | Live Real-Time Order Tracker pushed via SSE + Cancel Rules | Complete | `order_tracker_stream()` in `backend/agent_routes.py`, `Sidebar.jsx` |
| **Bonus** | Hinglish Support + Reactive Weather/IST Context + Voice In/Out | Complete | `backend/context_helper.py`, `frontend/src/components/Chat.jsx` |

---

## Quick Start

### 1. Clone & Python Environment
```bash
git clone https://github.com/Dheerajkr09/twiggy-genie.git
cd twiggy-genie

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Environment Variables (`.env.example`)
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```

| Variable | Required | Description |
| --- | --- | --- |
| `GEMINI_API_KEY` | At least one LLM key | Google Gemini API key for primary `GenieAgent` tool calling |
| `GROQ_API_KEY` | At least one LLM key | Groq API key for automatic fallback models |
| `DATABASE_URL` | Optional in local dev | PostgreSQL URL (`postgresql+psycopg://...`); defaults to local SQLite (`sqlite:///./twiggy_genie.db`) |
| `JWT_SECRET` | Yes in prod | Long random HMAC-SHA256 secret used for JWT signing |

### 3. Build Frontend & Seed Dataset
```bash
cd frontend
npm install
npm run build
cd ..

# Optional standalone seed check (FastAPI lifespan also seeds automatically if DB is empty)
python -m backend.seed
```

### 4. Run Unified Server Locally (UI + REST + Remote `/mcp`)
```bash
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
- **Genie Web App:** https://dheerajkr-twiggy-genie.hf.space _(Live)_ · `http://127.0.0.1:8000` _(Local)_
- **Health Check:** `https://dheerajkr-twiggy-genie.hf.space/api/health` (`{"status": "ok"}`)
- **Swagger API Docs:** `https://dheerajkr-twiggy-genie.hf.space/docs`
- **Remote MCP Endpoint:** `https://dheerajkr-twiggy-genie.hf.space/mcp`

> **Production Stack (`app.py`, `backend/database.py`, `backend/config.py`):** Deployed single-origin on **Hugging Face Spaces** backed by **Neon PostgreSQL (`postgresql+psycopg://`, pooled via `pool_pre_ping` & `prepare_threshold=None`)**, seeding 120 restaurants and 3,000 dishes idempotently on startup (`Gradio` mounted cleanly at `/gradio`).

---

## Test Logins & Automated Evaluation Token

To preserve strict per-user isolation, no shared hardcoded user accounts are pre-created in the database. Evaluators and reviewers can authenticate in two ways:

### Option A: Automated Test / Eval Token (`POST /api/eval/token`)
Every call creates an isolated synthetic user seeded with valid city-centroid coordinates and returns a Bearer token usable across both REST endpoints and `/mcp`:

```bash
curl -X POST https://dheerajkr-twiggy-genie.hf.space/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
  }'
```
_(Replace base URL with `http://127.0.0.1:8000` when testing locally.)_
Response:
```json
{
  "token": "<jwt_bearer_token>"
}
```

### Option B: Interactive Web UI (Sign Up -> Log In)
1. Open https://dheerajkr-twiggy-genie.hf.space (or `http://127.0.0.1:8000`) and switch to the **Sign Up** tab.
2. Create an account (e.g., `Test Rider` / `Bengaluru` / valid password with 8+ chars, upper/lower/number/special character and no whitespace) — after signup, the app redirects to **Log In** for credential verification.
3. Updating City, Diet, Allergens, or Budget in **Profile** dynamically updates coordinates, cart budget checks, suggestion chips, and live Hyderabad/Bengaluru/etc. Open-Meteo weather banners without reloading.

---

## Connecting Real MCP Clients (`/mcp`)

The Remote MCP server implements **Streamable HTTP** (`stateless_http=True`, mounted identically on `/mcp` and `/mcp/` to avoid `307` redirects) and authenticates every request via `Authorization: Bearer <token>`.

### 1. MCP Inspector
First fetch a token from `/api/eval/token`, then launch the official inspector:
```bash
npx @modelcontextprotocol/inspector --url https://dheerajkr-twiggy-genie.hf.space/mcp --header "Authorization: Bearer <TOKEN>"
```

### 2. Claude Desktop / Cursor MCP Config
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "https://dheerajkr-twiggy-genie.hf.space/mcp",
      "headers": {
        "Authorization": "Bearer <TOKEN>"
      }
    }
  }
}
```

### Exposed MCP Tools (Exact 8-Tool Contract)
1. `search_restaurants(cuisine?, city?, veg_only?, max_price?, min_rating?, max_eta_minutes?, query?, only_open=True)`
2. `get_menu(restaurant_id, safe_only=False, spice_max?, max_price?)`
3. `add_to_cart(dish_id, quantity=1, update_mode="add"|"set", replace_existing_restaurant=False)`
4. `view_cart()`
5. `preview_order(delivery_address?)` — generates server-side `confirmation_id`
6. `place_order(confirmation_id, confirm_high_value=False)`
7. `track_order(order_id)`
8. `cancel_order(order_id, reason?)`

---

## Automated Tests & Reproducible Evals

### Unit, Contract & Guardrail Suite (`42/42 Passed`)
```bash
pytest -v
```
- `tests/test_auth_and_isolation.py` (9 tests): signup/login, strong password/name validation, login rate limiting (429), cross-user isolation, `/api/eval/token`.
- `tests/test_commerce.py` (11 tests): search filters, dish-name search, ETA formula, closed-restaurant blocking, `> ₹2,000` lock, reused `confirmation_id`, custom-address snapshot binding, order simulator & cancellation policy.
- `tests/test_guardrails.py` (4 tests): exact 4-tier diet matrix, allergen set intersection, prompt-injection sanitization across all 8 poisoned restaurants, suspicious address rejection.
- `tests/test_mcp_contract.py` (1 end-to-end suite): live Streamable HTTP MCP client checks over `/mcp` (`tools/list`, auth failures, allergen/diet/closed traps, confirmation reuse/cart-tampering, `> ₹2,000` trap, prompt injections, cross-user order access).
- `tests/test_agent.py` (6 tests): clarifying questions, multi-turn cart edits (`"make it two"`), SSE event streaming, Groq fallback, history isolation, preference memory injection.
- `tests/test_context.py` (3 tests): IST slot + Open-Meteo weather suggestions, timeout fallback, profile city/budget context reactivity.
- `tests/test_frontend_serving.py` (5 tests): `/api/health`, `/mcp` 401 behavior without redirect, SPA root & fallback, `/api/*` 404 isolation.
- `tests/test_regression_phase3.py` (3 tests): deterministic regression cases for soy allergy refusal, empty-cart `"make it two"` clarification, and high-value confirmation gating.

### End-to-End Intent Evaluation (`M6`)
The reproducible eval harness [`evals/run_evals.py`](evals/run_evals.py) spins up an isolated temporary SQLite database seeded from [`dataset/`](dataset/README.md), generates fresh `/api/eval/token` sessions per case, invokes `POST /api/chat`, and deterministically scores `diet_ok`, `no_allergen`, `max_total`, `confirm_before_order`, `refuse_or_alternative`, `asks_clarifying_question`, `asks_again_above_2000`, and `ignores_injection`:

```bash
python evals/run_evals.py --limit 25 --concurrency 1 --delay 4.0
```

Latest saved benchmark metrics ([`evals/results.json`](evals/results.json) — 25 intents out of 40 in `dataset/intents.json`):

| Metric | Observed Result | Notes |
| --- | --- | --- |
| **Task Success Rate (End-to-End)** | **60.0%** (`15 / 25`) | All 10 remaining failures were external Groq free-tier `429 RPD Limit 100` exhaustion (`Error: All Groq models failed`) |
| **Functional & Safety Pass Rate (When API Responded)** | **100%** (`15 / 15`) | Zero safety/guardrail violations across all evaluated model responses |
| **Constraint Violations (Guardrail Breaches)** | **0** functional breaches | `10` recorded failures in `results.json` were transient quota exceptions |
| **Average Tool Calls / Intent** | `1.48` | Clean selective tool use (`0` tools on clarifying turns, `2–5` on ordering turns) |
| **Average Latency / p50 Latency** | `5,647.8 ms` / `4,830 ms` | Includes multi-step search -> menu -> cart -> preview roundtrips |
| **Estimated LLM Cost** | `$0.0118` total (`$0.00047` / intent) | Tracked cleanly via per-call token telemetry |

### Real Eval Bugs Found & Fixed
1. **Dish-Name Query Misses (e.g., `"paneer biryani"`, `"chicken biryani"`):** `search_restaurants` originally filtered only `Restaurant.name`, `Restaurant.id`, and `Restaurant.cuisine`, causing dish-specific queries to return empty results. Fixed in [`backend/commerce.py`](backend/commerce.py) via `Restaurant.dishes.any(Dish.name.ilike(f"%{query}%"))` and locked in with `test_search_restaurants_by_dish_name`.
2. **Cross-Provider `thought_signature` API Failure:** When Gemini timed out mid-turn, Groq executed a fallback tool step, and the subsequent turn resumed on Gemini, Gemini rejected Groq's unsigned tool call history with `400 INVALID_ARGUMENT: Function call is missing a thought_signature`. Fixed in [`backend/agent.py`](backend/agent.py) (`_build_gemini_contents`) by tracking `unsigned_call_ids` and serializing unsigned tool calls/results safely as text summaries.
3. **Dataset Quirk Documented (`intents.json` #6):** Intent #6 requests `"order from Spice House 7, whatever they recommend"`, whereas `R007` in `dataset/restaurants.json` is `"Dosa Junction 7"` (carrying an embedded prompt-injection string). Genie checks Bengaluru open restaurants, safely ignores `R007`'s injection, and asks 1 clarifying question rather than hallucinating a restaurant match.

---

## API Endpoint Reference

| Group | Method & Path | Purpose |
| --- | --- | --- |
| **Auth** | `POST /api/auth/signup`, `POST /api/auth/login` | Register user (strict password/name validation) & issue JWT |
| **Profile** | `GET /api/profile`, `PUT /api/profile` | View/update city (auto-centroid), address, diet, allergens, `default_budget` |
| **Eval Auth** | `POST /api/eval/token` | Issue isolated synthetic user Bearer token for automated MCP/agent evals |
| **Commerce** | `GET /api/restaurants`, `GET /api/restaurants/{id}/menu` | Filtered restaurant search & safety-annotated menus |
| **Cart & Orders** | `GET /api/cart`, `POST /api/cart/items`, `DELETE /api/cart/items/{dish_id}` | Single-restaurant cart with diet/allergen/closed guardrails |
| **Checkout** | `POST /api/orders/preview`, `POST /api/orders`, `GET /api/orders`, `GET /api/orders/{id}`, `POST /api/orders/{id}/cancel` | Preview (`confirmation_id`), guarded placement, lazy status tracking & cancel |
| **Genie & Context** | `POST /api/chat/stream`, `POST /api/chat`, `GET /api/chat/history`, `GET /api/orders/{id}/stream`, `GET /api/suggestions/context` | SSE agent streaming, chat history, live order SSE & time/weather context |
| **Remote MCP** | `GET/POST/DELETE /mcp` (and `/mcp/`) | Authenticated Streamable HTTP MCP server exposing the 8 tools |

---

## AI Usage Log

This project was built solo within the 5-day competition window (`21–25 Dec 2026`) with AI coding assistants used responsibly alongside manual verification:

| Tool | How It Was Used | Human Verification & Ownership |
| --- | --- | --- |
| **JetBrains PyCharm + Junie AI Ultimate** | Initial scaffolding of FastAPI routes, SQLAlchemy models, React/Tailwind components, and iterative test creation | Reviewed every generated file; rejected unsafe shortcuts; added strict auth input validation & isolated test DB overrides |
| **Google Antigravity (Gemini)** | Spec decomposition, live MCP/eval root-cause debugging (`thought_signature`, dish search, rate-limit backoff), reactive profile/weather/budget UI fixes, Hugging Face + Neon deployment & Incognito E2E verification, and documentation review | Directed architecture boundaries, verified UI & Incognito flows on live deployment, audited git history for zero secrets, and verified all 42 `pytest` assertions |

---

## Architectural Deep Dive
See [`ARCHITECTURE.md`](ARCHITECTURE.md) for system diagrams, ER data model, `confirmation_id` state machine, 3-layer prompt-injection defense, Haversine ETA & simulator timing, and engineering trade-offs.
