# Twiggy Genie

Twiggy Genie is a Python-first conversational food-ordering application for India AI Open Round 2. It shares its authenticated commerce tools between a LangGraph/Gemini web agent and external MCP-compatible clients. The catalog contains the supplied 120 restaurants, 3,000 dishes and 40 evaluation intents across six Indian cities.

## Stack

Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL/Supabase, LangGraph, Google Gemini, the official MCP Python SDK, React, TypeScript, Vite and Tailwind CSS. Chat and order updates use authenticated server-sent events. Development supports an isolated SQLite demo as well as PostgreSQL.

Public repository: [imshreyanand/twiggy-genie](https://github.com/imshreyanand/twiggy-genie).

- [Product requirements](requirements.md)
- [Architecture](ARCHITECTURE.md)
- [Visual design](design.md)
- [Database specification](database.md)
- [Implementation plan](implementation-plan.md)
- [Current verification and progress](state.md)

## Run locally

### Backend

From the project root, install the pinned dependencies. Python 3.12 or newer is required.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -c backend/requirements.lock.txt './backend[test]'
cp .env.example .env  # only on a fresh checkout
```

In `.env`, set a random `EVAL_TOKEN_SIGNING_SECRET` of at least 32 characters. Generate one with `python -c 'import secrets; print(secrets.token_urlsafe(48))'`. Use the local SQLite URL for a quick demo or set `DATABASE_URL` to an empty PostgreSQL/Supabase database. Set `GOOGLE_API_KEY` and select a tool-capable `LLM_MODEL` to use Gemini. For a local demonstration without an AI key set `DEMO_AGENT=true`. The application labels this mode explicitly, and the evaluation runner distinguishes demo results from model results.

```sh
cd backend
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 5
```

The provided data retains the original dataset IDs. The importer is idempotent. The API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### Frontend

In another terminal:

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Use **Explore with a demo profile** to create an independent evaluator user. For actual signup/login, set the backend `SUPABASE_URL` and provide the matching `VITE_SUPABASE_URL` and Supabase public `VITE_SUPABASE_ANON_KEY` in `frontend/.env.local`. Set the optional legacy `SUPABASE_JWT_SECRET` in the backend only if the project uses HS256 tokens; the API supports normal verified asymmetric Supabase tokens using JWKS.

## Required judge contract

Issue a new evaluator token on each independent user scenario:

```sh
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

The response has the shape `{"token":"..."}`. Provide that token as `Authorization: Bearer <token>` on the MCP server at `http://127.0.0.1:8000/mcp` using Streamable HTTP. In MCP Inspector choose Streamable HTTP, supply the server URL and configure the Authorization header. The repository includes a real official MCP SDK interoperability check:

```sh
cd backend
python -m scripts.smoke_mcp
```

For a deployed instance, set `TWIGGY_TEST_URL` to its HTTPS API base URL. All eight tools are discoverable with typed schemas.

| Tool | Example arguments |
|---|---|
| `search_restaurants` | `{"max_price":300,"max_eta_minutes":30}` |
| `get_menu` | `{"restaurant_id":"R001"}` |
| `add_to_cart` | `{"dish_id":"D0001","quantity":1}` (subject to eligibility) |
| `view_cart` | `{}` |
| `preview_order` | `{}` |
| `place_order` | `{"confirmation_id":"<returned-id>"}` |
| `track_order` | `{"order_id":"<returned-id>"}` |
| `cancel_order` | `{"order_id":"<returned-id>"}` |

Show the preview and ask the user to approve before calling `place_order`. Orders above ₹2,000 require a separate second approval and the explicit `high_value_confirmed` flag. Confirmation IDs expire, are tied to the user, cart and profile revisions, and are consumed atomically once. The Genie graph gates these approvals and the database protects replay and concurrency.

## Tests and evaluation

```sh
cd backend
python -m pytest -q
# For full integration coverage, create a new disposable PostgreSQL database
# whose name ends in _test and supply its URL:
TEST_DATABASE_URL=postgresql+psycopg://localhost:55432/twiggy_test python -m pytest -q
python -m scripts.smoke_mcp
python -m scripts.smoke_stream
cd ../frontend
npm run test
npm run build
```

Local verification: all 18 backend tests passed on PostgreSQL, 16 passed on SQLite (the two PostgreSQL row-lock concurrency tests were skipped), the backend wheel built successfully, the frontend type check and production build passed, the external SDK invoked all eight MCP tools, and an HTTP SSE smoke test observed placement, acceptance, cancellation and reconnection. Desktop and mobile browser checks covered profile save, safe menu filtering, conversational ordering, both approval stages, tracking, cancellation and preference suggestions.

The PostgreSQL test runner requires an empty disposable test database and refuses to use existing app tables. It exercises concurrent cart/confirmation races as well as deterministic safety and integration behavior. The smoke scripts use fresh evaluator profiles against a running server.

Run the 40 supplied intents on the desired local/deployed backend:

```sh
python evals/run.py --base-url http://127.0.0.1:8000 --output evals/results/model-baseline.json
# For explicit deterministic local demo verification:
python evals/run.py --allow-demo --output evals/results/demo-baseline.json
```

Supply `--input-cost-per-million` and `--output-cost-per-million` using the selected model's current USD token rates to estimate real cost. The runner will reject an unlabeled demo-mode run by default.

### Verified local baseline (deterministic demo)

| Metric | Actual result |
|---|---:|
| Intents executed | 40 |
| Task successes | 40 / 40 |
| Observed constraint violations | 0 |
| Average tool calls | 3.33 |
| Average latency | 0.09 seconds |
| LLM cost | $0 (no LLM requests in demo mode) |

See [the actual redacted run](evals/results/demo-baseline.json). This baseline uses the deterministic demo planner through the deployed-shaped local HTTP/Streamable HTTP workflow. **A real Gemini-backed evaluation remains pending provider configuration.** Do not report this score as a Gemini or hosted deployment score.

One discovered regression was the provided office-order intent for 10 paneer biryanis in Pune. The exact dish is absent from the seeded Pune catalog. Genie initially offered generic alternatives without retaining the requested quantity. It now offers relevant compatible alternatives and requires an explicit selection, preserves the requested quantity, previews the exact total and requests a second approval when above ₹2,000. An automated regression test verifies this behavior.

## Deploy

The root `Dockerfile` and `render.yaml` describe the Python service. Configure a PostgreSQL/Supabase instance, Supabase Auth, Google Gemini key, a random evaluator signing secret, `PUBLIC_API_BASE_URL`, `MCP_URL`, and `ALLOWED_ORIGINS` on the backend host. Set `DEMO_AGENT=false` for the judged AI app. For the Render Docker deployment the internal MCP URL uses the container's local port (the blueprint assumes Render's default port 10000). The startup command applies migrations and seeds the catalog. Supabase private app tables enable row-level security, with application access through verified backend identities.

Deploy the `frontend/` directory to Vercel as a Vite app. Set `VITE_API_URL` to the backend HTTPS URL and the public Supabase settings above. Configure the backend allowed origins to include the exact frontend origin. Verify the real provider signup, HTTPS streaming, evaluator token, all MCP tools, Gemini evaluation and uptime before submission. The live hosting setup requires the project's provider credentials and connected hosting accounts. The local demo is currently the verified experience.

## Submission description draft

Twiggy Genie is an AI-powered food-ordering assistant that finds suitable restaurant meals, manages a live cart and simulates ordering through conversation and MCP clients.  
Built with Python, FastAPI, LangGraph, Gemini, PostgreSQL and React, it enforces typed tools, user isolation, dietary safety and explicit checkout approvals.  
Next, we would add real geocoding and delivery integrations, expanded multilingual support and long-running production evaluation monitoring.
