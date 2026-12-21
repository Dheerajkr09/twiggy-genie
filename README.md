# Twiggy Genie — AI Food Ordering via Remote MCP

> India AI Open (Round 2 · AI Engineer · Build)

AI-first food ordering platform exposing Twiggy's commerce API as an authenticated Remote MCP server (Streamable HTTP), paired with a streaming React Genie agent and deterministic code-enforced safety guardrails.

## Planned Architecture
- **Twiggy Commerce API (`FastAPI` + `SQLAlchemy`):** 120 restaurants across 6 cities, 3,000 dishes, search & ETA filtering, isolated user carts/orders, and order lifecycle simulator (`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`).
- **Remote MCP Server (`/mcp`):** Official Python MCP SDK over Streamable HTTP with per-user Bearer authentication and typed tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
- **Deterministic Code Guardrails:** Server-side allergen blocking, diet matrix enforcement (`veg`, `jain`, `eggetarian`, `nonveg`), closed-restaurant rules, server-issued `confirmation_id` gating, `> ₹2,000` second-confirmation lock, and prompt-injection defense.
- **Genie Web App (`React` + `Vite` + `Tailwind CSS`):** Streaming chat with readable tool-call traces, live cart panel, and real-time order updates.

## Official Dataset
Seed data (`restaurants.json`, `dishes.json`, `intents.json`, CSVs) is included in [`dataset/`](dataset/README.md).

## Project Status (Day 1 Setup)
- [x] Official `twiggy_genie_v1` dataset imported and verified
- [x] Repository initialized with secret-safe `.gitignore` & `.env.example`
- [x] Phase 1: Auth (`/api/eval/token`), Database Seeder, Code Guardrails & Commerce API (`18/18` pytest checks passing)
- [ ] Phase 2: Remote `/mcp` Server, Guardrails, Genie Agent & Web UI
- [ ] Phase 3: Reproducible Evals (`25–40` intents), Bonus Features & Live Deployment
