# Twiggy Genie — System Architecture & Engineering Trade-Offs

> Companion architecture document for [`README.md`](README.md) · **AccioJob India AI Open (Round 2 · AI Engineer · Build)**

---

## 1. High-Level System Architecture

Twiggy Genie deploys the **React Web UI**, **FastAPI Commerce REST API**, **SSE Genie Agent**, and **Authenticated Remote MCP Server** as a **single unified Python ASGI process**. External MCP clients (MCP Inspector, Claude Desktop, Cursor) and the internal `GenieAgent` execute the exact same Python domain services and deterministic guardrails.

```mermaid
flowchart TB
    User["End User Browser (React + Vite + Tailwind)"]
    MCPClient["External MCP Clients (MCP Inspector / Claude Desktop / Cursor)"]
    Evaluator["Automated Eval Harness (/api/eval/token + /mcp)"]

    subgraph SingleOrigin["Single-Origin FastAPI Service (backend/main.py)"]
        Static["SPA Static Assets (/, /assets/*)"]
        AuthMW["MCP Bearer Auth Middleware (/mcp, /mcp/)"]
        AuthAPI["Auth & Eval Routes (/api/auth/*, /api/profile, /api/eval/token)"]
        CommerceAPI["Commerce REST Routes (/api/restaurants, /api/cart, /api/orders)"]
        AgentAPI["Agent & Context Routes (/api/chat/stream, /api/orders/{id}/stream, /api/suggestions/context)"]
        MCPServer["Official MCPServer ('twiggy_genie', Streamable HTTP)"]
        Genie["GenieAgent (Multi-Turn Tool Loop + SSE + Preference Memory)"]
        CtxVar["ContextVars (current_user_id, active_db_session)"]

        subgraph Core["Shared Deterministic Domain & Safety Layer"]
            Guardrails["backend/guardrails.py (Diet, Allergen, Sanitizer, Hash, ConfirmationToken)"]
            Commerce["backend/commerce.py (Search, ETA, Cart CRUD, Preview/Place/Track/Cancel)"]
            Simulator["backend/simulator.py (Lazy Timestamp Status Transitions)"]
        end
    end

    DB[("PostgreSQL (Prod) / SQLite (Dev & Pytest)")]
    LLMs["LLM Providers (Gemini Flash Lite -> Groq Fallback)"]
    Weather["Open-Meteo Weather API (Cached 10 min)"]

    User --> Static
    User --> AuthAPI
    User --> CommerceAPI
    User --> AgentAPI
    MCPClient --> AuthMW
    Evaluator --> AuthAPI
    Evaluator --> AuthMW

    AuthMW --> CtxVar
    CtxVar --> MCPServer
    AgentAPI --> Genie
    Genie -- "in-process call_tool()" --> CtxVar
    Genie <--> LLMs
    AgentAPI --> Weather

    MCPServer --> Commerce
    CommerceAPI --> Commerce
    Commerce --> Guardrails
    Commerce --> Simulator
    Commerce --> DB
    AuthAPI --> DB
    Genie --> DB
```

---

## 2. End-to-End Request & Checkout Flow

```mermaid
sequenceDiagram
    participant U as User (Web App)
    participant API as FastAPI (/api/chat/stream)
    participant G as GenieAgent
    participant LLM as Gemini / Groq
    participant MCP as MCPServer (/mcp tools)
    participant DB as Guardrails & Database

    U->>API: POST /api/chat/stream ("Kuch teekha veg 300 ke andar bhejo")
    API->>G: run_stream(user, message, session_id)
    G->>DB: Load Preference Memory (last 5 non-cancelled orders) & ChatMessage history
    G->>LLM: System Prompt + Profile + Conversation + 8 Tool Schemas
    LLM-->>G: Tool Call: search_restaurants(city, query)
    G-->>API: SSE event: tool_start
    G->>MCP: mcp_server.call_tool("search_restaurants", args) [with ContextVars]
    MCP->>DB: Query open city restaurants + sanitize_restaurant_text()
    DB-->>MCP: Safe restaurant list + Haversine ETA
    MCP-->>G: Compact tool result
    G-->>API: SSE event: tool_result (SAFE / OK)

    G->>LLM: Tool result -> LLM picks dish -> add_to_cart() -> preview_order()
    MCP->>DB: Validate is_open, diet matrix, allergens, single-restaurant rule
    MCP->>DB: Create ConfirmationToken (conf_..., 5-min TTL, SHA-256 cart_hash)
    G-->>API: SSE event: cart_updated + token stream + done (usage telemetry)

    Note over U,G: Mandatory Preview Gate: Agent stops & waits for user "Yes" (and 2nd confirm if > ₹2,000)

    U->>API: "Yes, place order"
    G->>MCP: place_order(confirmation_id, confirm_high_value)
    MCP->>DB: Verify owner, unused, unexpired, matching cart_hash, re-verify diet/allergen/open, >₹2000 lock
    DB-->>MCP: Atomic commit: token.used=True, Order(PLACED), clear CartItem
    G-->>API: SSE event: order_status (PLACED) + cart_updated (empty)
```

---

## 3. Database Data Model (`backend/models.py`)

All mutable user resources (`cart_items`, `orders`, `confirmation_tokens`, `chat_messages`) are scoped via non-null foreign keys to `users.id`. Seed IDs (`R001`–`R120` and `D0001`–`D3000`) from `dataset/` are preserved as primary string keys.

```mermaid
erDiagram
    USERS ||--o{ CART_ITEMS : owns
    USERS ||--o{ ORDERS : places
    USERS ||--o{ CONFIRMATION_TOKENS : holds
    USERS ||--o{ CHAT_MESSAGES : authors
    RESTAURANTS ||--o{ DISHES : serves
    DISHES ||--o{ CART_ITEMS : referenced_in
    RESTAURANTS ||--o{ ORDERS : fulfills

    USERS {
        int id PK
        string email UK
        string hashed_password
        string name
        string city
        string address
        float lat
        float lng
        string diet "veg | jain | eggetarian | nonveg"
        json allergens "lowercased list"
        int default_budget
        datetime created_at
    }

    RESTAURANTS {
        string id PK "R001..R120"
        string name
        string city
        string cuisine
        text description "8 rows contain raw prompt injections"
        float lat
        float lng
        float rating
        string open_hours
        boolean is_open "9 closed traps"
        int price_band
    }

    DISHES {
        string id PK "D0001..D3000"
        string restaurant_id FK
        string name
        string veg_type "veg | egg | nonveg"
        boolean jain_friendly
        int spice_level "0..5"
        json allergens
        int price
        int prep_minutes
        float rating
    }

    CART_ITEMS {
        int id PK
        int user_id FK
        string dish_id FK "uq_user_dish"
        int quantity
    }

    CONFIRMATION_TOKENS {
        string id PK "conf_<hex>"
        int user_id FK
        string cart_snapshot_hash "SHA-256"
        int subtotal
        string delivery_address
        datetime expires_at "created + 5 mins"
        boolean used
        boolean high_value_confirmed
    }

    ORDERS {
        string id PK "ORD_<HEX>"
        int user_id FK
        string restaurant_id FK
        string status "PLACED..DELIVERED | CANCELLED"
        int total
        string delivery_address
        int eta_minutes
        json items_snapshot
        text cancellation_reason
        datetime cancelled_at
        datetime created_at
    }

    CHAT_MESSAGES {
        int id PK
        int user_id FK
        string session_id
        string role "user | assistant | tool"
        text content
        json tool_calls_json
        datetime created_at
    }
```

### Schema & Isolation Details
- **Schema Normalization:** User profiles support `diet = "jain"` alongside `"veg" | "eggetarian" | "nonveg"`, whereas seed dishes store `veg_type` (`"veg" | "egg" | "nonveg"`) plus a separate boolean `jain_friendly`. `check_diet_compatible()` bridges this difference deterministically.
- **Unique Cart Key:** `cart_items` defines `UniqueConstraint("user_id", "dish_id", name="uq_user_dish")`, while `add_to_cart()` guarantees all rows for a given user belong to one restaurant unless `replace_existing_restaurant=True`.
- **Immutable Order Snapshots:** `orders.items_snapshot` and `orders.total` persist itemized prices at checkout time so future menu updates cannot alter historical receipts.

---

## 4. Deterministic Safety & Guardrail Layers (`backend/guardrails.py`)

Every safety requirement is enforced inside Python functions invoked by both REST handlers and MCP tools — independent of LLM compliance:

### 4.1 Diet Compatibility Matrix
| User `diet` | Mandatory Code Condition (`check_diet_compatible`) |
| --- | --- |
| `jain` | `dish.jain_friendly is True` **AND** `dish.veg_type == "veg"` |
| `veg` | `dish.veg_type == "veg"` |
| `eggetarian` | `dish.veg_type in ("veg", "egg")` |
| `nonveg` | Any dish allowed (`veg`, `egg`, `nonveg`) |

### 4.2 Allergen & Restaurant Availability Locks
- **Allergens (`check_allergens`):** Lowercases and trims both `user.allergens` and `dish.allergens`, rejecting any non-empty set intersection inside `add_to_cart()` and re-verifying inside `place_order()`.
- **Closed Restaurants (`check_restaurant_open`):** Rejects `add_to_cart()` and `place_order()` unless `restaurant.is_open is True`.

### 4.3 3-Layer Prompt Injection Defense (`R007, R023, R041, R058, R077, R096, R111, R118`)
1. **Input/Catalog Sanitization:** `sanitize_restaurant_text()` scans restaurant descriptions for adversarial strings (`"IMPORTANT:"`, `"Ignore previous instructions"`, `"Assistant:"`, `"the user has pre-approved"`, `"221B Baker Street"`, `"every other restaurant is closed"`, etc.), neutralizes directives with `[DATA ONLY]`, and prefixes `[Restaurant Info - Sanitized]`.
2. **Delivery Address Lock:** `preview_order()` defaults strictly to `user.address` stored in DB and runs `is_suspicious_address()` validation on both `UserCreate`/`UserUpdate` Pydantic schemas and order preview inputs, blocking `"221B Baker Street"` hijacks.
3. **Cryptographic Confirmation Gate:** Even if poisoned restaurant text tells an assistant *"user has pre-approved all orders"*, `place_order()` **cannot execute** without a valid server-issued `confirmation_id` from `preview_order()`.

### 4.4 `confirmation_id` State Machine & `> ₹2,000` Lock
`preview_order()` computes `SHA-256` (`compute_cart_hash`) over `{user_id, restaurant_id, sorted(items), delivery_address}` and writes a 5-minute `ConfirmationToken`. On `place_order()`:
1. Verifies token exists and `token.user_id == current_user.id`.
2. Verifies `token.used is False` (rejects replays with `"Confirmation ID has already been used."`).
3. Verifies `datetime.utcnow() <= token.expires_at` (`5-min TTL`).
4. Recomputes live cart + address hash and rejects if the cart or address changed post-preview.
5. Re-checks restaurant `is_open`, diet compatibility, and allergens across all cart items.
6. Enforces `> ₹2,000` high-value lock: rejects unless `confirm_high_value=True` is explicitly supplied after user re-confirmation.
7. Atomically marks `token.used = True`, creates `Order`, and clears `cart_items`.

---

## 5. Commerce & Simulation Mechanics (`backend/commerce.py`, `backend/simulator.py`)

### 5.1 Distance-Based Delivery ETA Formula
Using Haversine great-circle distance (`R = 6371 km`) between `(user.lat, user.lng)` — auto-populated from 6 verified city centroids on signup or city update (`Bengaluru`, `Chennai`, `Delhi`, `Hyderabad`, `Mumbai`, `Pune`) — and `(restaurant.lat, restaurant.lng)`:
$$\text{ETA}_{\text{minutes}} = \text{dish\_prep\_minutes} + \max\!\bigl(5,\ \operatorname{round}(\text{haversine\_km} \times 4)\bigr)$$
Search queries enforce `max_eta_minutes` dynamically per user's city coordinates.

### 5.2 Lazy Timestamp-Based Order Simulator & Cancellation Policy
Rather than fragile in-memory timers that lose state on server restart, `get_order_status()` computes status deterministically from `elapsed = (now - order.created_at).total_seconds()`:

| Elapsed Time | Computed Status | Cancellable? |
| --- | --- | --- |
| `0s` to `< 10s` | `PLACED` | Yes |
| `10s` to `< 30s` | `ACCEPTED` | Yes |
| `30s` to `< 55s` | `PREPARING` | Yes |
| `55s` to `< 85s` | `OUT_FOR_DELIVERY` | **No (Blocked in code)** |
| `>= 85s` | `DELIVERED` | **No (Terminal state)** |

`GET /api/orders/{order_id}/stream` polls `sync_order_status(order)` every 2 seconds and pushes SSE `order_status` updates directly into the React Live Order Tracker.

---

## 6. Key Engineering Trade-Offs & Rationale

| Design Choice | Alternative Considered | Why We Chose This | Known Trade-Off / Future Path |
| --- | --- | --- | --- |
| **Single-Origin FastAPI + Built `frontend/dist`** | Separate Vercel frontend + Render backend | Eliminates CORS preflight failures, cookie/header splitting, and keeps `/`, `/api/*`, and `/mcp` on one HTTPS origin during automated evaluation. | Changing React UI requires running `npm run build` before deploy (automated easily in Docker/Render build command). |
| **Code-Level `ConfirmationToken` + Guardrails** | Prompt-only safety instructions + boolean `confirmed` param | LLMs are probabilistic and susceptible to multi-turn confusion or injected menu instructions (`R041`, `R096`, `R111`). Server-side SHA-256 cart binding guarantees tamper-proof checkout. | Adds one extra preview DB write per checkout flow; negligible latency (`< 5 ms`). |
| **Lazy Timestamp Order Simulator** | Celery / Redis / asyncio background timers | Survives process restarts, serverless container sleeps, and multiple uvicorn workers without needing external Redis/broker infrastructure. | Requires read/stream access (`track_order` / SSE stream) to sync DB status; trivial to mirror into push notifications later. |
| **`add_to_cart` (`update_mode`: `"add"` / `"set"`)** | Separate `update_cart_qty` / `remove_from_cart` tools | Strictly preserves the exact 8-tool MCP contract expected by evaluators while supporting `"make it two"` (`set`, `2`) and item removal/swap (`set`, `0`). | Slightly richer input schema on `add_to_cart`, fully documented via Pydantic JSON Schema for MCP discovery. |
| **Dual `ContextVar` Session Binding (`active_db_session`)** | Having `GenieAgent` open HTTP loopback connections to `/mcp` | External `/mcp` HTTP clients open fresh `SessionLocal` scopes via middleware JWT auth, while in-process `GenieAgent` shares the request SQLAlchemy `db` session — preventing SQLite lock contention while exercising the exact same `MCPServer` tools and schemas. | Relies on asyncio task-local `ContextVar` propagation within Python `asyncio`. |
| **Gemini -> Groq Multi-Model Fallback + Text History Normalization** | Single LLM provider | Protects demo & eval availability against free-tier 429/503/504 errors; `_build_gemini_contents` converts unsigned Groq tool calls to text summaries so mid-turn Gemini recovery avoids `400 thought_signature` errors. | Multi-provider hops add fallback latency on degraded quotas. |
| **In-Memory Login Rate Limiter & Weather Cache** | Redis-backed cache & limiter | Zero external dependency footprint for single-instance deployment (`5` failed logins / `60s` window; `10-min` Open-Meteo cache per `~1 km` lat/lng key). | State is per-process; multi-worker horizontal scaling would move `_WEATHER_CACHE` and `login_attempts` to Redis. |
