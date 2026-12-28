# Twiggy Genie

Twiggy Genie is a Python-first conversational food-ordering application for India AI Open Round 2. It shares its authenticated commerce tools between a LangGraph/Gemini web agent and external MCP-compatible clients. The catalog contains the supplied 120 restaurants, 3,000 dishes and 40 evaluation intents across six Indian cities.

[Open Twiggy Genie](https://twiggy-genie-six-beta.vercel.app) · [API health](https://twiggy-genie-api-qeyu.onrender.com/health) · [Public MCP server](https://twiggy-genie-api-qeyu.onrender.com/mcp) (bearer token required)

## Judge access and test logins

1. Open the [live app](https://twiggy-genie-six-beta.vercel.app) in a private window. Click **Explore with a demo profile**. Each click creates an isolated evaluator profile. No shared password or API key is needed. If the free server is waking up, wait for [database readiness](https://twiggy-genie-api-qeyu.onrender.com/health) before beginning.
2. Try “Show me vegetarian dishes under ₹350 without peanuts.” Add a dish, say “make it two”, and review the new total. Say “yes” only after reading the preview. Ask “track my order” and “cancel my order” before simulated delivery.
3. To test normal accounts, choose **Create an account**, use an inbox you control, confirm the newest email and sign in with your password. Save your delivery address, diet, allergens and budget. For a fresh API identity use the [judge token instructions](#required-judge-contract).

### Find a meal without typing a chat prompt

On the home page use **Deliver to** to switch cities. Try **Mumbai → dosa → Filters → South Indian → Veg only**, then set a maximum price of ₹350 and an ETA of 50 minutes. Search also matches restaurant names. Select a result to preview its photo, select the restaurant for its full menu, or use **+** to add one serving. Checkout always requires a review.

A city switch saves the new delivery city, uses its centre for travel estimates and reloads local restaurants. Genie asks first if the switch would replace a custom address or empty a cart. An open guest link closes with that cart. **Keep** cancels the switch. Profile accepts an exact address and coordinates.

## Feature status

| Area | What works | Evidence or limit |
|---|---|---|
| Auth and isolation | Email signup, verified password login, profile and separate carts | A fresh external Gmail alias received the confirmation. Password login worked after confirmation, survived refresh and worked again after logout. |
| Commerce | Filtered menus, distance-based ETA, cart edits, order simulator, tracking and cancellation | Live preview, placement, tracking and cancellation passed. Delivery and payment are simulated. |
| Remote MCP | Eight typed tools over Streamable HTTP with per-user bearer auth | [MCP Inspector results](#live-mcp-inspector-check). The bare endpoint requires authentication. |
| Chat and safety | Gemini tool calls, multi-turn edits, clarification, cart preview and approval | [Live Gemini evaluation](#live-gemini-evaluation). Saved diet and allergens are enforced in backend code. |
| Chat extras | Streaming text, tool trace, preference memory and order updates | Incognito chat showed the trace. Order SSE and reconnect passed. History suggestions use eligible delivered orders and can be disabled. |
| Bonus | Shared carts, Hinglish, time-of-day picks and browser speech | Host and guest edits, revocation, Hinglish search and time-based picks verified live. Voice requires browser support and microphone consent. |

Select a dish thumbnail or a menu or recommendation card to preview it in **What's on your plate?** The 112 AI-generated food images are illustrative. The [photo selector](frontend/src/dishPhotos.ts) matches catalog names to local WebP files and rotates alternate shots for repeated dishes.

## Try the bonus features

Start a new chat in the demo profile to try these features.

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

Copy [the backend environment template](.env.example) and [the frontend environment template](frontend/.env.example) as described below. The app needs no paid plan to run the local deterministic demo. Keep real credentials in ignored environment files or your hosting provider’s secret settings.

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

### Live MCP Inspector check

**PASS · 27 December 2026 · MCP Inspector CLI 2.21.0 · Streamable HTTP**

Target: `https://twiggy-genie-api-qeyu.onrender.com/mcp`. A fresh Bengaluru evaluator with a vegetarian diet, peanut exclusion and ₹500 budget ran the following checks. No account password, order token or confirmation ID is included here.

| Inspector request | Observed result |
|---|---|
| `tools/list` | All eight required names matched. Every tool advertised input and output schemas. |
| `search_restaurants` → `get_menu` | The first dish under the ₹300 and 40-minute filters was present on that restaurant's menu. |
| `add_to_cart` → `view_cart` | One item matched the selected dish ID. |
| `preview_order` → `place_order` | Reviewed the ₹124 simulated checkout and used its returned confirmation. Status was `PLACED`. |
| `track_order` → `cancel_order` | The same order was tracked and cancelled. Another tracking call returned `CANCELLED`. |
| Repeat `place_order` with the consumed ID | Rejected with `CONFIRMATION_ALREADY_USED`. The cart was empty. |

**Repeat with Inspector.** In the Inspector UI, connect as described above. In the CLI, run the following from a POSIX shell with Node.js meeting the pinned Inspector package’s engine requirements, Python 3 and curl. It keeps the bearer in a temporary private config, removes the file on exit and only reads the tool list and empty cart.

```sh
(
  set -eu
  umask 077
  tmpdir=$(mktemp -d)
  trap 'rm -f "$tmpdir/inspector.json"; rmdir "$tmpdir"' EXIT
  curl -fsS https://twiggy-genie-api-qeyu.onrender.com/api/eval/token \
    -H 'Content-Type: application/json' \
    -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}' |
    python3 -c 'import json, sys
token = json.load(sys.stdin)["token"]
server = {"type": "http", "url": "https://twiggy-genie-api-qeyu.onrender.com/mcp", "headers": {"Authorization": "Bearer " + token}}
json.dump({"mcpServers": {"twiggy": server}}, sys.stdout)' > "$tmpdir/inspector.json"
  inspect() {
    npx --yes @modelcontextprotocol/inspector@2.21.0 --cli \
      --config "$tmpdir/inspector.json" --server twiggy "$@"
  }
  inspect --method tools/list
  inspect --method tools/call --tool-name view_cart
)
```

For the simulated checkout, use the same Inspector session and the example arguments above. Take IDs from the previous results. Review the preview and obtain explicit approval before placement. Test a replay only after cancellation. A new preview is required if the cart changes.

## Tests and evaluation

The chat suite now has **50 user intents**. IDs 1–40 are the [unmodified organizer cases](data/intents.json). IDs 41–50 are [additional discovery and checkout tasks](evals/extra-intents.json) spanning all six cities. The extra checks cover combined price and time limits, cuisine, named items, allergens, Hinglish, an instruction to ignore a restriction and approval before placement. A missing result cannot pass a required dish or cuisine check.

From the repository root with the virtual environment active, run the combined suite against the hosted API. Use `--limit 40` for the original cases alone or `--ids 41 42` for a focused check. Each task gets a new evaluator account. The suite uses simulated orders and consumes provider quota. It refuses to report deterministic demo mode as a model evaluation.

```sh
python evals/run.py --base-url https://twiggy-genie-api-qeyu.onrender.com --interval 7 --limit 50 --output evals/results/latest-50.json
```

### Automated tests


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

**Submission verification · 27 December 2026.** The backend suite passed 44/44 on a fresh, disposable PostgreSQL 16 instance. The equivalent SQLite run passed 42 and skipped only the two row-lock tests. The evaluation runner passed 14/14 tests. The frontend type check and production build passed. The M2 tests exercise combined filters, distance-based travel time, a late restaurant closure and a guest edit racing a delivery-city switch. PostgreSQL and SQLite are two runs of the same suite.

On production the SDK smoke test and MCP Inspector each executed all eight tools. The SSE check saw placement and acceptance, then cancellation after reconnecting. Two evaluator profiles had separate carts. Direct live probes rejected foreign and stale confirmations, a closed restaurant, diet and peanut conflicts, a hard budget overrun and missing second approval above ₹2,000. These are targeted checks. The supplied-intent results below are a separate run.

The PostgreSQL test runner requires an empty disposable test database and refuses to use existing app tables. It exercises concurrent cart/confirmation races as well as deterministic safety and integration behavior. The smoke scripts use fresh evaluator profiles against a running server.

### Live Gemini evaluation

**50 cases completed on the public API with `gemini-3.5-flash-lite`.** The initial pass scored **41/50 (82%)**. The nine failed requests ran again, and six passed. The last three passed on a second retest. The [combined report](evals/results/gemini-live-50-summary.json) counts each ID once and keeps every attempt in the linked files.

| Metric | [First pass](evals/results/gemini-live-50-first.json) | After targeted retests |
|---|---:|---:|
| Passed | 41/50 (82%) | 50/50 (100%) |
| Original tasks | 39/40 | 40/40 |
| New tasks | 2/10 | 10/10 |
| Service errors in the selected results | 9 | 0 |
| Observed constraint violations | 0 | 0 |
| Mean tool calls per case | 2.96 | 3.48 |
| Mean latency per case | 40.886 s | 50.158 s |

**Retry history.** Cases 36 and 42–49 encountered eight HTTP errors and one non-JSON response. Those nine attempts failed before all checks could run. The [nine-case retry](evals/results/gemini-live-50-retry.json) recovered cases 44–49. Cases 36, 42 and 43 returned HTTP 502 while obtaining an evaluator token, before the chat agent started. [All three passed on the next run](evals/results/gemini-live-50-final.json). The total was 62 attempts for 50 distinct tasks.

**What changed.** The runner now records the failing endpoint and HTTP status, waits briefly after transient gateway failures and retries only profile provisioning and read-only state checks. It sends each chat turn once, including checkout approvals. The reports retain the original errors. The 50/50 figure combines results across runs. Use 82% when quoting the uninterrupted first pass. The measurements cover simulated orders on the supplied catalog.

**Usage.** The 50 successful attempts reported 45,565 input and 2,182 output tokens. The service used the existing free tier. Failed attempts lacked complete usage data, so the report leaves aggregate cost unknown. The original report below has a separate token-cost estimate. [Run the combined suite](#tests-and-evaluation) or use `--ids 36 42 43` for just the final three cases.

#### Earlier run on the original 40 intents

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

## AI usage log

| Tool | Contribution | How the output was checked |
|---|---|---|
| ChatGPT / Codex (planning and development) | Helped interpret the brief, draft specifications, break work into tickets, implement frontend and backend changes, debug failures, run tests and prepare documentation. | Compared required routes and tools with the brief. Exercised production signup, ordering and group carts. Ran the automated suites and inspected the deployed MCP contract. |
| Gemini (running application) | Converts chat messages into structured ordering intents. The agent passes validated arguments to MCP. | The original 40-intent report records the initial error and retry. Regression tests cover vague requests, quantities, alternate dishes and explicit approval. |
| OpenAI image generation (menu illustrations) | Produced the food photographs used for the 112 WebP assets. | Checked the mapping against 3,000 menu entries and verified that selecting a dish changes the central preview. |

One example of a correction: the planner interpreted “Yes, place it” as a cart edit. The approval handler now recognizes that phrase before model planning. A regression test checks that “Yes, but wait” cannot place the order and the approved total matches the shared cart. See [the graph](backend/app/agent/graph.py) and [agent tests](backend/tests/test_agent.py).

## Deploy

The root `Dockerfile` and `render.yaml` describe the Python service. Configure a PostgreSQL/Supabase instance, Supabase Auth, Google Gemini key, a random evaluator signing secret, `PUBLIC_API_BASE_URL`, `MCP_URL`, and `ALLOWED_ORIGINS` on the backend host. Set `DEMO_AGENT=false` for the judged AI app. For the Render Docker deployment the internal MCP URL uses the container's local port (the blueprint assumes Render's default port 10000). The startup command applies migrations and seeds the catalog. Supabase private app tables enable row-level security, with application access through verified backend identities.

Deploy the `frontend/` directory to Vercel as a Vite app. Set `VITE_API_URL` to the backend HTTPS URL and the public Supabase settings above. Configure the backend allowed origins to include the exact frontend origin. Verify the real provider signup, HTTPS streaming, evaluator token, all MCP tools, Gemini evaluation and uptime before submission. The current Vercel deployment uses a direct upload of the production build. Rebuild and upload it after changing the API URL or frontend code.

## Known limitations

- The free Render service can take time to wake up after inactivity. Check the API health link before running the suite.
- Gemini can return temporary errors. The first-pass report preserves each failure, and the retry report records the extra attempts.
- Orders and delivery are simulated. The catalog uses seeded menus and estimated delivery times. The app does not process payments or dispatch couriers.
