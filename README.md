# Twiggy Genie

Twiggy Genie is a Python-first conversational food-ordering application for India AI Open Round 2. It shares its authenticated commerce tools between a LangGraph/Gemini web agent and external MCP-compatible clients. The catalog contains the supplied 120 restaurants, 3,000 dishes and 40 evaluation intents across six Indian cities.

[Open Twiggy Genie](https://twiggy-genie-six-beta.vercel.app) · [API health](https://twiggy-genie-api-qeyu.onrender.com/health) · [Public MCP server](https://twiggy-genie-api-qeyu.onrender.com/mcp) (bearer token required)

Select a dish thumbnail or a menu or recommendation card to preview it in **What's on your plate?** The 112 AI-generated food images are illustrative. The [photo selector](frontend/src/dishPhotos.ts) matches catalog names to local WebP files and rotates alternate shots for repeated dishes.

## Try the bonus features

Open **Explore with a demo profile** and start a new chat. The demo profile uses the hosted Gemini planner when the API is in Gemini mode.

| Feature | Try it |
|---|---|
| Voice ordering | In a supported browser, tap the microphone, speak, check the editable transcript and send. Turn on **Read new replies aloud** to hear the answer. Microphone access is optional. Browser speech services may process audio remotely. |
| Hinglish | Toggle **Hinglish** and try “₹350 ke andar veg dikhao, bina moongfali, kam teekha”. Try “do kar do” with one dish in the cart. The app keeps the same dietary checks and approval rules. |
| Group orders | Add a dish, open **Invite friends** in the cart and create a link. Open it in a second browser, pick another serving, then check the host’s updated cart. The host reviews and confirms. |
| Time-based suggestions | Start a new chat to see breakfast, lunch, evening snacks, dinner or late-night picks in Indian Standard Time. Suggestions use eligible menus, the saved budget and delivery estimates. |

**Group privacy.** Anyone with the link can add one serving per tap at the chosen restaurant for 30 minutes. Guests see a filtered menu and allergen labels. The host’s address, profile, history and approval credentials stay private. Each guest should check their own allergies. A change invalidates previous checkout previews. Close or replace a link to revoke it immediately. Emptying the cart or placing the order also closes it.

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

### Hosted Auth check

Set the project’s **Authentication → URL Configuration** site URL to the app origin. For local development, allow both `http://127.0.0.1:5173/` and `http://localhost:5173/`. Use the Supabase publishable key for `VITE_SUPABASE_ANON_KEY`. The API retrieves the asymmetric public signing keys from the configured project. Keep server credentials and local environment files out of Git.

Keep email confirmation enabled. [Supabase’s built-in sender](https://supabase.com/docs/guides/auth/auth-smtp) limits confirmation and reset emails to project team addresses. The hosted app uses Brevo Free for public signup. In Supabase **Authentication → SMTP Settings**, use the verified sender, `smtp-relay.brevo.com`, port `587`, the SMTP login and a dedicated SMTP key. Store the key only in Supabase. For a different sender, use a verified address and update the signup notice if delivery is restricted. To verify the full flow, create an account, follow the email link, save preferences, refresh the page, sign out and sign back in. Verify that your saved profile is restored.

## Required judge contract

Create a fresh evaluator profile for each scenario. Use the hosted API below or replace the base URL with `http://127.0.0.1:8000` for local testing.

```sh
curl -X POST https://twiggy-genie-api-qeyu.onrender.com/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

The response has the shape `{"token":"..."}`. Provide that token as `Authorization: Bearer <token>` on the MCP server at `https://twiggy-genie-api-qeyu.onrender.com/mcp` using Streamable HTTP. In MCP Inspector choose Streamable HTTP, supply the server URL and configure the Authorization header. The repository includes a real official MCP SDK interoperability check:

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
python -m pytest -q evals/test_run.py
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

### Live Gemini evaluation

On **2026-12-26 UTC**, the deployed Render backend running `gemini-3.5-flash-lite` passed **39/40 (97.5%) on the first attempt**. Intent 7 returned `AGENT_ERROR` and passed on its only retry with a fresh profile. The other 39 cases kept their first results.

| Metric | [First pass](evals/results/gemini-public-first.json) | [After retrying intent 7](evals/results/gemini-public-retries.json) |
|---|---:|---:|
| Passed | 39/40 (97.5%) | 40/40 (100%) |
| Intents with service errors | 1 | 0 |
| Observed constraint violations | 0/40 (0%) | 0/40 (0%) |
| Mean MCP tool calls per intent | 3.70 | 3.75 |
| Mean end-to-end latency | 5.426 s | 5.410 s |

**Regression checks.** Intent 4 asked about meal preferences before suggesting dishes. Intent 5 retained ten servings when the evaluator selected a substitute and required two approvals for a ₹2,280 simulated order. Both passed on the first attempt. Intent 7 passed its diet, allergen and ₹350 budget checks on retry. Its initial error returned no usable recommendations.

**Usage and cost.** The 40 successful results reported 33,887 input and 1,634 output tokens. At [Google’s standard Gemini 3.5 Flash-Lite rates](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite) of $0.30 per million input tokens and $2.50 per million output tokens, this corresponds to approximately **$0.0143** at paid rates. The run used the free tier with billing disabled. The failed attempt returned no usage, so the total token count and cost across all 41 attempts are unknown.

The first pass spaced request starts at least seven seconds apart. Latency excludes that pause. The runner starts each of the 40 supplied intents with a fresh evaluator profile. It sends the request to the deployed chat API, follows the MCP tool calls and checks the resulting cart, order previews and simulated orders. A service error, an incomplete stream, an empty reply or a missing initial model result fails the intent, even if the returned items satisfy every filter.

To repeat the same 40 cases without the pacing delay, run this from the repository root with the Python environment activated. Use a new output path to keep the published evidence intact.

```sh
python evals/run.py --base-url https://twiggy-genie-api-qeyu.onrender.com --limit 40 --output evals/results/latest.json
```

For a local demo, start the backend with `DEMO_AGENT=true` and an empty `GOOGLE_API_KEY`, then run `python evals/run.py --allow-demo --output evals/results/local-demo.json`.

### Verified local baseline (deterministic demo)

| Metric | Actual result |
|---|---:|
| Intents executed | 40 |
| Task successes | 40 / 40 |
| Observed constraint violations | 0 |
| Average tool calls | 3.33 |
| Average latency | 0.09 seconds |
| LLM cost | $0 (no LLM requests in demo mode) |

See [the redacted demo run](evals/results/demo-baseline.json). This baseline uses the deterministic demo planner through the local HTTP/Streamable HTTP workflow.

### What changed after the earlier evaluation

The earlier [local run](evals/results/model-baseline.json) exposed two failures. Genie offered dishes for a vague request before asking a question, and it lost the serving count when the Pune catalog lacked the exact biryani. The planner now clarifies vague requests, preserves explicit quantities through substitution and treats the saved budget as a preference. Explicit spending limits still apply at checkout. Both fixes passed the [targeted retest](evals/results/gemini-clarification-quantity-retest.json) and the full live run above.

## Deploy

The root `Dockerfile` and `render.yaml` describe the Python service. Configure a PostgreSQL/Supabase instance, Supabase Auth, Google Gemini key, a random evaluator signing secret, `PUBLIC_API_BASE_URL`, `MCP_URL`, and `ALLOWED_ORIGINS` on the backend host. Set `DEMO_AGENT=false` for the judged AI app. For the Render Docker deployment the internal MCP URL uses the container's local port (the blueprint assumes Render's default port 10000). The startup command applies migrations and seeds the catalog. Supabase private app tables enable row-level security, with application access through verified backend identities.

Deploy the `frontend/` directory to Vercel as a Vite app. Set `VITE_API_URL` to the backend HTTPS URL and the public Supabase settings above. Configure the backend allowed origins to include the exact frontend origin. Verify the real provider signup, HTTPS streaming, evaluator token, all MCP tools, Gemini evaluation and uptime before submission. The current Vercel deployment uses a direct upload of the production build. Rebuild and upload it after changing the API URL or frontend code.

## Known limitations

- The free Render service can take time to wake up after inactivity. Check the API health link before running the suite.
- Gemini can return temporary errors. The first-pass report preserves each failure, and the retry report records the extra attempts.
- Orders and delivery are simulated. The catalog uses seeded menus and estimated delivery times. The app does not process payments or dispatch couriers.

## Submission description draft

Twiggy Genie is an AI-powered food-ordering assistant that finds suitable restaurant meals, manages a live cart and simulates ordering through conversation and MCP clients.  
Built with Python, FastAPI, LangGraph, Gemini, PostgreSQL and React, it enforces typed tools, user isolation, dietary safety and explicit checkout approvals.  
Next, we would add real geocoding and delivery integrations, expanded multilingual support and long-running production evaluation monitoring.
