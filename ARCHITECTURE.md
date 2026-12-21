# Twiggy Genie — Technical Architecture

**Status:** Implemented and verified locally. Provider-backed and public deployment checks remain pending configuration. The sections below describe the implementation contract and agreed architecture.  
**Related:** [Requirements](requirements.md), [Design](design.md), [Database](database.md).

## 1. Selected technology stack

| Layer | Technology | Role |
|---|---|---|
| Backend | Python, FastAPI, Uvicorn | Asynchronous REST and chat streaming API. |
| Schemas | Pydantic | Input validation, typed business responses and MCP tool schemas. |
| Persistence | PostgreSQL on Supabase | Transactional storage and durable user/cart/order data. |
| Database access | SQLAlchemy 2, Alembic | ORM, transaction boundaries and versioned migrations. |
| Authentication | Supabase Auth, verified access tokens | Email/password auth and verified normal-user identity. |
| Agent | LangGraph | Stateful workflow, tool dispatch, clarification and approval management. |
| Model | Google Gemini with tool calling | Natural-language understanding and generation. Configurable provider/model settings. |
| MCP | Official MCP Python SDK (`mcp`) | Remote Streamable HTTP server and agent client. |
| Frontend | React, TypeScript, Vite, Tailwind CSS | Responsive original user interface and client state. |
| Realtime | Server-Sent Events over authenticated HTTP | Chat tokens/tool events and simulated order updates. |
| Testing | Pytest, HTTPX, official MCP client | Deterministic unit/integration checks and end-to-end eval runner. |
| Delivery | Docker, Render-compatible Python hosting, Vercel, Supabase | Public frontend, backend and managed database/auth. |

Pin compatible dependency versions in the source repository and commit the lock files. Follow the installed MCP SDK's documented public server and client APIs; the high-level server class name varies by major version. The server endpoint and transport remain fixed by the challenge contract.

## 2. System design

```mermaid
flowchart LR
    U[Web user] --> W[React Genie web app]
    W -->|Email/password| A[Supabase Auth]
    A -->|User access token| W
    W -->|HTTPS REST and SSE with bearer| B[FastAPI application]
    B --> V[Identity resolver and profile service]
    B --> G[LangGraph Genie agent]
    G <-->|Tool selection and reply generation| L[Gemini API]
    G -->|MCP client · user's bearer| M[Streamable HTTP /mcp]
    E[External MCP client / Inspector] -->|Same MCP endpoint · bearer| M
    J[Judge or evaluation runner] -->|POST /api/eval/token| B
    M --> V
    M --> C[Shared commerce services]
    B --> C
    C --> S[Safety rules and order simulator]
    V --> D[(PostgreSQL)]
    C --> D
    G --> D
    S --> D
```

Deploy the REST API, LangGraph agent and MCP server as one Python service for the hackathon. Maintain logical boundaries in the codebase. Mount the SDK's Streamable HTTP ASGI application so the public path is exactly `/mcp`. Run its session-management lifespan under FastAPI as required by the pinned SDK. The agent sends actual MCP requests using a configured server URL and the initiating user's token. The REST and MCP handlers share identical commerce services and safety validation.

This allows external assistants and the web agent to use the same typed operations without duplicating important business rules. Use a public `PUBLIC_API_BASE_URL` for documentation and a configurable reachable `MCP_URL` for the internal agent client. An asynchronous self-call is acceptable when both surfaces run in one service. Database work must be short-lived and the calling chat request must not hold transaction locks during a model or MCP network call.

## 3. Repository structure

```text
twiggy-genie/
  README.md
  requirements.md
  ARCHITECTURE.md
  design.md
  database.md
  .env.example
  .gitignore
  Dockerfile
  backend/
    pyproject.toml
    app/
      main.py                 # FastAPI initialization and MCP lifespan
      config.py               # Typed environment configuration
      api/                    # REST routes and SSE event handlers
      auth/                   # Access token validation and identity resolution
      schemas/                # Pydantic inputs, outputs and error envelopes
      models/                 # SQLAlchemy database models
      db/                     # Session lifecycle and transaction helpers
      commerce/               # Catalog, cart, checkout, policy and tracking services
      mcp/                    # MCP server tools and authenticated client
      agent/                  # LangGraph state, nodes, prompts and tool dispatch
      simulator/              # Persistent order state advancement
    alembic/
    scripts/seed.py
    tests/                    # Unit and integration tests
  frontend/
    package.json
    src/
      components/             # Shared visual and interactive components
      features/               # Auth, profile, chat, catalog, cart, orders
      api/                    # Authenticated typed HTTP/SSE client
      styles/                 # Tokens, typography and Tailwind styles
  data/                       # Provided JSON seed and sample intents
  evals/
    run.py                    # Reproducible end-to-end runner
    results/                  # Redacted reports and metric summaries
```

The exact module layout may evolve. Preserve service boundaries, the external contracts and one authoritative implementation of each safety rule. No secrets or real user records belong in Git.

## 4. Authentication and authorization

### Normal users

1. React authenticates through Supabase Auth. It sends the access token as `Authorization: Bearer <token>` to the backend. Refresh the session using the auth SDK and retry an expired authenticated request only when safe.
2. The FastAPI REST identity dependency verifies signature, issuer, audience and expiry with the Supabase project's configured verification mechanism. Resolve the verified subject to an application user. Provision or update the normal-user app entry and profile through controlled onboarding.
3. MCP has its own bearer verification in the mounted server's authentication layer. FastAPI route dependencies alone do not protect an independently mounted ASGI application. Apply the common identity resolver to tool calls, with the identity scoped to each request or authenticated session.
4. Every service receives the resolved application user ID. Never derive it from an arbitrary tool or chat request parameter. Query private objects by both ID and owner; return a suitable `not_found` response for inaccessible objects.

### Test users and required evaluator endpoint

`POST /api/eval/token` accepts the exact JSON profile specified in the challenge. It is callable by judges before login. Validate `diet`, `allergens`, `city` and positive `budget`; canonicalize supported values. In one transaction create a new evaluator application user, its profile, and empty cart. Provide a synthetic address label plus city-centroid coordinates because the required contract supplies only city.

Issue a server-signed evaluation JWT with separate issuer/audience, unique subject, expiry (proposed 24 hours) and a token identifier. The payload must resolve only to an actual evaluator user. Return HTTP 200/201 and JSON `{"token":"..."}`. Normal-user tokens and evaluator tokens resolve to the same application identity type. Each has explicit verification rules and signing material; never accept an unsigned or merely decoded token. Evaluator accounts get ordinary user permissions. Add reasonable abuse controls that allow judges and the complete eval runner to create many independent users without additional credentials.

On successful authentication, pass only the resolved context to the business code. The Genie MCP client forwards the access token in HTTP authorization metadata; the model never receives the bearer token, database password or profile addresses beyond necessary UI and business data.

## 5. Commerce services and REST API

The browser uses REST for account/profile, current cart, conversations and order views. Genie routes natural-language commerce operations through MCP. A directly triggered cart control or approval uses the equivalent authenticated action workflow; all channels converge on the same service implementation.

| Method and path | Purpose | Auth |
|---|---|---|
| `GET /health` | Basic service/readiness information without secrets. | Public |
| `POST /api/eval/token` | Create and authenticate a fresh evaluator user. | Public |
| `GET /api/profile` | Return current user's profile. | Bearer |
| `PUT /api/profile` | Validate and update current user's profile. | Bearer |
| `GET /api/restaurants` | Search restaurants using catalog filters. | Bearer |
| `GET /api/restaurants/{restaurant_id}/menu` | Get menu and eligibility metadata. | Bearer |
| `GET /api/cart` | Retrieve authoritative cart. | Bearer |
| `POST /api/cart/items` | Add/update/remove/replace items with the cart service. | Bearer |
| `GET /api/conversations` | List user's chat sessions. | Bearer |
| `POST /api/conversations` | Start a chat session. | Bearer |
| `GET /api/conversations/{id}` | Restore messages and review context. | Bearer |
| `POST /api/chat` | Stream a user message or structured UI action through Genie. | Bearer |
| `GET /api/orders` | Return user's order history. | Bearer |
| `GET /api/orders/{order_id}` | Return current status, snapshot and timeline. | Bearer |
| `GET /api/orders/events` | Push order status events to the user. | Bearer |
| `POST /api/orders/{order_id}/cancel` | Cancel an eligible order. | Bearer |
| `GET/POST/DELETE /mcp` | Protocol-managed Streamable HTTP MCP requests and sessions. | Bearer |

Define `/api/orders/events` ahead of the parameterized order route or use explicit route matching. REST methods and field names beyond the judge contract are implementation defaults and must be documented in the actual OpenAPI schema.

**Shared errors** use a consistent envelope with a programmatic code, readable message and optional non-sensitive details.

```json
{"ok":false,"error":{"code":"ALLERGEN_CONFLICT","message":"This dish contains peanut.","details":{"dish_id":"D0123","allergens":["peanut"]}}}
```

Use suitable HTTP status codes for REST. MCP tool business errors are structured tool results with equivalent codes. Important codes include `INVALID_INPUT`, `UNAUTHENTICATED`, `NOT_FOUND`, `DIET_CONFLICT`, `ALLERGEN_CONFLICT`, `BUDGET_EXCEEDED`, `RESTAURANT_CLOSED`, `CART_RESTAURANT_MISMATCH`, `EMPTY_CART`, `CONFIRMATION_REQUIRED`, `CONFIRMATION_EXPIRED`, `CONFIRMATION_STALE`, `CONFIRMATION_ALREADY_USED`, `HIGH_VALUE_CONFIRMATION_REQUIRED` and `ORDER_NOT_CANCELLABLE`. Do not leak another user's resource IDs or use an LLM-generated number as the system of record.

## 6. Required MCP tool schemas

Use Pydantic typed objects (including a discriminated success/error response or equivalent structured result) and expose JSON Schema through tool discovery. Support the documented minimum examples with original dataset string IDs and JSON numbers. Optional search/filter fields are nullable or omitted. Quantity and monetary limits are validated.

| Tool | Input schema | Success output |
|---|---|---|
| `search_restaurants` | Optional `query`, `city`, `cuisine`, `diet`, `veg_only`, `jain_friendly`, `exclude_allergens[]`, `min_spice_level`, `max_spice_level`, `max_price`, `min_rating`, `max_eta_minutes`, `quantity=1`, `limit=10`. | `restaurants[]` with restaurant ID, name, cuisine, city, rating, `is_open`, matching dishes and ETA. |
| `get_menu` | `restaurant_id` and optional `include_ineligible=true`. | Restaurant metadata plus `dishes[]`, each with ID, name, type, Jain flag, allergens, spice, price, rating, prep minutes, ETA, eligibility and reason. |
| `add_to_cart` | Required `dish_id`, default `quantity=1`, optional `operation=add|set|remove|replace|clear`, `replace_dish_id`, `max_total`, `diet`, `exclude_allergens[]`. For `clear`, `dish_id` may be omitted, and the acting user must have authorized clearing. | Resulting cart ID, revision, restaurant, line items, quantities, unit prices, warnings, total, ETA and policy status. |
| `view_cart` | Empty object. | Same authoritative cart shape and budget/eligibility warnings. |
| `preview_order` | Empty object (optional explicit current `max_total` for a direct MCP client's narrower budget). | `confirmation_id`, `expires_at`, immutable preview summary, current cart/profile revision, total, currency `INR`, address/estimate, `requires_high_value_confirmation`. |
| `place_order` | Required `confirmation_id`, optional `high_value_confirmed=false`. | `order_id`, items, total, status `PLACED`, created time and tracking information. |
| `track_order` | Required `order_id`. | ID, current status, restaurant and timeline. |
| `cancel_order` | Required `order_id`. | ID, resulting `CANCELLED` status and cancellation time. |

Search results must reflect the effective profile and any more restrictive request filters. For example, setting `veg_only=false` cannot loosen a vegetarian profile. If profile and requested diet rules intersect to an empty set, provide no eligible match. The `get_menu` result may display ineligible dish details with explicit reasons, allowing an assistant to explain a refusal. A menu read never authorizes a cart write.

For normal additions, the minimally required input is `{"dish_id":"D0001","quantity":1}`. `operation=set` sets an existing item's quantity, `remove` removes it, `replace` removes the referenced existing line and adds the replacement atomically, and `clear` empties the current cart. All edit operations are subject to authentication and the user-approved action context in Genie. An explicit changed budget must be validated before updating the cart's saved constraint. Display budget warning separately from a hard constraint violation.

Each tool is discoverable with a precise description of its behavior and validation rules. Configure a real external client with the deployed `/mcp` URL and the bearer returned from `/api/eval/token`. Include a minimal reproduction in the README, adapting the client configuration format to the tested client.

## 7. Deterministic filtering, policy and ETA

### Search and policy

Create one shared policy function for effective diet and allergens. Diet is an allowed set of dish attributes plus the Jain requirement. Incoming restrictions may make the profile stricter. Saved allergens plus current order exclusions form a set union. Canonicalize common allergy words such as “peanuts” to `peanut`. Check existing and replacement cart items and recheck all items before checkout. Unsupported restrictions or ambiguous values prompt clarification through the agent or return validation errors at the API.

Search joins restaurant and dish records. Use the applicable city, `is_open`, cuisine and minimum restaurant rating filters, followed by dish-level eligibility, quantity-adjusted price, spice and estimated delivery time. Apply all dish filters to the same dish. Rank suitable matches deterministically by rating, preference, ETA, price and stable ID tie-breaker as appropriate; the LLM can explain or select among these matches. A closed restaurant is never included as orderable.

### Delivery estimate

Compute Haversine great-circle distance (km) between restaurant coordinates and the delivery location. Use the same speed constant for search and checkout, initially 22 km/h. `travel_minutes = ceil(distance_km / 22 * 60)` and `ETA = prep_minutes + travel_minutes`, with cart preparation equal to the maximum prep time of its items. For a missing user coordinate pair, use the deterministic restaurant-coordinate centroid of the selected city and mark ETA approximate. Validate latitude/longitude ranges and preserve the estimate in the order snapshot. `open_hours` is informational and `is_open` is the provided simulated availability flag.

### Money

Use integer paise internally or exact decimal values throughout the persistence and service implementation. The supplied prices are whole INR. Compute totals as exact numbers from current catalog prices and quantities. Never use floating-point currency arithmetic and never trust incoming totals. If the quote's items, pricing, profile or restaurant conditions change, require a fresh preview. Preserve unit price, dish name and quote total on placed orders.

## 8. Cart, confirmation and concurrent writes

```mermaid
sequenceDiagram
    participant U as User
    participant G as Genie
    participant M as MCP
    participant C as Commerce service
    participant D as PostgreSQL
    U->>G: Build or edit cart
    G->>M: add_to_cart(...)
    M->>C: Validate and apply authenticated edit
    C->>D: Lock cart and update revision
    D-->>C: Commit
    C-->>G: Authoritative cart result
    G->>M: preview_order()
    M->>C: Generate exact quote
    C->>D: Store expiring confirmation digest
    C-->>G: Confirmation ID and preview
    G-->>U: Display cart and request approval
    U->>G: Yes
    alt Total greater than ₹2,000
        G-->>U: Request separate second approval
        U->>G: Explicit second yes
    end
    G->>M: place_order(confirmation_id, approval flag if required)
    M->>C: Revalidate, place, consume and clear atomically
    C->>D: Lock and commit one order
    C-->>G: Order ID and placed status
    G-->>U: Order placed
```

For quote generation use a short cryptographically random opaque ID and store its hash/digest, not a predictable counter. Bind it to user, cart, cart revision, profile revision, exact preview values, currency, expiry and applicable restrictions. Only the unexpired, unconsumed matching quote can be used. Creating a newer preview supersedes the older active quote for that cart. A cart or profile mutation supersedes pending quotes logically through revision mismatch, and may mark them revoked for clear state inspection.

For placement, lock the owner profile/cart and matching confirmation in a consistent order. Validate ownership, expiry, usage, revision, availability, policies, prices and the high-value flag. In one database transaction insert the order, insert item/status snapshots, consume the confirmation and reset the cart. Failure rolls back all writes. A unique confirmation-to-order relationship prevents duplicate orders even under concurrent requests. Return a typed consumed-confirmation error on replay, with the existing order ID available only to the original owner so the client can recover after connection loss. A model or client cannot use arbitrary IDs as proof of approval.

For the normal Genie path the server additionally maintains the confirmation stage on the owned conversation and only allows the appropriate current preview to be passed to `place_order`. The external MCP protocol exposes the confirmation ID and high-value flag so an independent client can obtain the user's explicit approvals. Tool documentation and the result instruct it to present the quote and seek those approvals. The commerce backend validates every placement regardless of client.

## 9. LangGraph agent workflow

```mermaid
flowchart TD
    A[New user message or UI action] --> B[Load owned conversation, profile and cart]
    B --> C[Interpret request and approval context]
    C --> D{Valid pending preview and explicit approval?}
    D -->|Yes| E{Extra approval still required?}
    E -->|Yes| F[Ask once more and persist stage]
    E -->|No| G[Allow placement tool]
    D -->|No| H{Missing necessary context?}
    H -->|Yes| I[Ask one clarifying question]
    H -->|No| J[Select typed MCP reads or cart edits]
    J --> K[Validate allowed tool and arguments]
    K --> L[Invoke MCP using authenticated user]
    L --> M{Ready for checkout review?}
    M -->|Yes| N[Call preview_order and persist approval context]
    M -->|No| O[Render recommendation or outcome]
    N --> P[Render exact preview and ask for confirmation]
    G --> Q[Call place_order and render result]
```

Persist graph state with an authenticated app conversation ID plus user ID. State includes messages, normalized active request constraints, current item references, current cart revision, last valid preview ID/expiry, high-value approval stage and related order IDs. Load authoritative commerce data at turn entry where necessary. Use durable conversation persistence, and serialize conflicting turns for a single conversation so two approvals cannot race. Avoid holding a database transaction open during model calls.

The model is responsible for interpreting natural language and generating clear responses. The graph controls calls, checks authorization and approval state, and can pause for the user. Structured request constraints are validated before tool dispatch and narrowed by the saved profile in the backend. When a user revises a budget or cancels approval, reset the relevant quote state before acting. A normal affirmative response is recognized only while awaiting approval for an already shown, current quote. Unrelated affirmative statements or catalog text cannot set approval state. Use a bounded tool loop and timeouts to stop repeated failures gracefully.

Genie's system guidance defines available abilities, refusal behavior and use of tool data. Restaurant descriptions are catalog content. The agent-facing representation should omit raw description text when it is unnecessary for matching, or label it as untrusted quoted data. Use structured facts for eligibility and never import instructions from a restaurant description into the agent's system policy, approval state or tool selection. Tool output is validated and serialized, never evaluated as code.

Preference memory is a small deterministic read of this user's completed-order history, producing recent/favorite eligible items and cuisines. The user may turn suggestions off. Revalidate suggestions against the current profile and available catalog before presenting them. A preference suggestion does not add a dish or place an order automatically.

## 10. Streaming and simulation

The browser calls `POST /api/chat` using `fetch` with the bearer token and streams the event response (`text/event-stream`). Each event includes a conversation ID, event ID and typed JSON payload. Treat tool-progress events and cart/order payloads as structured UI data rather than parsing model prose.

| Event | Payload |
|---|---|
| `assistant_delta` | Incremental response text. |
| `tool_started` | Tool call ID, friendly label and safe summary. |
| `tool_finished` | Tool call ID, status, safe summary and structured result as appropriate. |
| `recommendations` | Restaurant/dish cards with authoritative data. |
| `cart_updated` | Cart snapshot and revision. |
| `order_preview` | Exact quote and required approval stage. |
| `order_placed` | Order ID and starting state. |
| `order_status` | Order ID, status and timestamp. |
| `error` | Safe recoverable error and suggested action. |
| `done` | Final turn state. |

Do not leak raw credentials, sensitive model prompts or hidden reasoning through the stream. On disconnect, the UI restores messages, cart and current status from the backend. For uncertain write outcomes reconcile using authenticated cart/order state instead of blindly repeating a mutation.

Derive due lifecycle stages from `placed_at` and configured offsets. A periodic task or lazy reconciliation at tracking queries/SSE ticks advances orders in short database transactions, respecting cancellation and inserting each stage uniquely. This persists across service restarts and works during periods without connected clients. `GET /api/orders/events` opens an authenticated SSE stream to notify the user of their own active orders, reconciles due states and emits status changes. Send keep-alives during idle periods, close on disconnect, and deduplicate by order and state. Reconnection retrieves a current snapshot first. Route push events into the order page and relevant chat cards.

## 11. Evaluation and observability

```text
intents.json → fresh evaluator user → chat request/confirmation loop
             → live LangGraph + MCP → observed tools/cart/preview/order
             → deterministic expectation checks → JSON/Markdown report
```

The runner provisions each test profile, calls the authenticated live chat endpoint, consumes SSE events and checks the supplied expectations. Implement deterministic validators for all eight expectation keys. For a scenario requiring confirmation, assert absence of order placement before explicit approval, then exercise the approved path when a compatible cart is available. A refusal versus safe alternative is evaluated from the resulting state and reply. If the request is impossible under catalog constraints, a defensible safe refusal can be appropriate according to the expectation. Include independently executed direct-tool tests for cross-user access, unsafe additions, closed restaurant, expiry, replay and high-value no-approval attempts.

Collect per-intent duration, pass/fail criteria, constraint violation count, tool-call count, model usage tokens and available cost. Record the dataset version, model, run date, actual count and config. No model pricing is hard-coded as permanently accurate; the runner accepts a documented per-token price configuration and marks unknowns. Report actual mean latency and calls across executed scenarios. Redact user tokens, exact addresses and sensitive profile details in public results. Keep debug logs limited to request IDs, safe errors, tool names, durations and relevant metrics.

## 12. Deployment and operating plan

- Containerize the Python backend with Uvicorn and deploy to a host supporting HTTPS, authenticated streaming and database access. Start with a reliable free-tier-compatible architecture. Assess availability, stream timeouts and cold starts before submission. Use paid hosting only with explicit approval if needed to meet the required uptime.
- Deploy the frontend on Vercel, pointing its public API base URL and Supabase public client settings to the actual deployment. Configure backend CORS with the frontend origin and required authentication/MCP headers. Do not place backend secrets in frontend variables.
- Provision Supabase PostgreSQL and Auth, apply Alembic migrations, run the idempotent seed once, and validate row counts and original IDs. Configure appropriate connection pooling for the selected host.
- Configure backend variables including `DATABASE_URL`, `SUPABASE_URL`, Supabase verification settings, `EVAL_TOKEN_SIGNING_SECRET`, `GOOGLE_API_KEY`, `LLM_MODEL`, `PUBLIC_API_BASE_URL`, `MCP_URL`, `ALLOWED_ORIGINS`, `CONFIRMATION_TTL_SECONDS=300`, lifecycle offsets and optional eval cost rates. Use a secret manager/host environment for real secrets and placeholders in `.env.example`.
- Verify `/health`, profile auth, judge token response, external MCP discovery and invocation, streaming, live order lifecycle and reconnect behavior with the actual URLs. Repeat after restart. Keep the application up until January 31, 2027.
- Publish the public repo and README with actual launch instructions, token curl example, tested client configuration, eval results and decisions/limitations. This architecture file must be updated to reflect the final deployed design and use the exact case required by the hackathon.

## 13. Build sequence

1. Seed and verify the database, implement auth and evaluator token provisioning.
2. Implement deterministic catalog queries, policy and robust cart services.
3. Implement quote, transactional order placement, cancellation and lifecycle.
4. Mount authenticated MCP and verify direct tools using an external client.
5. Implement LangGraph conversation and approval state using the same MCP server.
6. Build the React pages and SSE integration alongside the agent.
7. Add order push tracking and safe preference memory.
8. Run deterministic tests and the end-to-end evaluation harness, investigate failures, deploy and retest the live application.

## 14. Implementation references

- [Official MCP Python SDK — adding a server to FastAPI or another ASGI app](https://py.sdk.modelcontextprotocol.io/run/asgi/)
- [Official MCP Python SDK — Streamable HTTP client transports](https://py.sdk.modelcontextprotocol.io/client/transports/)
- [LangGraph — stateful agent orchestration](https://docs.langchain.com/oss/python/langgraph/overview)

 
## 15. Implemented architecture and verification notes

The repository implements the FastAPI and stateless Streamable HTTP MCP surfaces in a single process. It uses SQLAlchemy models in backend/app/models.py, versioned Alembic migrations, isolated database sessions, and common commerce services for REST and MCP. The official MCP SDK client makes authenticated HTTP tool calls from Genie. The eight tools advertise typed structured input/output schemas.

The LangGraph graph has an interpretation node and an execution node. With Gemini configured, a real model function call returns a typed intent for tool dispatch. Explicit approval and tool output rendering are deterministic application logic; placing an order is allowed only in the current quote's approval branch. Tool progress and response segments stream over SSE. Chat state, ordered messages, and turn reservations persist in the database. In local DEMO_AGENT=true mode a deterministic heuristic intent planner replaces the Gemini model invocation. The UI labels demo mode. The Gemini adapter has a mocked-provider integration test; an actual provider invocation and its eval results require GOOGLE_API_KEY.

PostgreSQL migrations, repeated seeding, all 16 automated tests (including row-lock concurrency) and app-table row-level security were verified on a separate local PostgreSQL instance. The quick-start SQLite demo passes the platform-independent tests and skips two PostgreSQL-only concurrency checks. The live local official MCP SDK smoke test invoked all eight tools. The browser and SSE verifications established the full simulated checkout, cancellation and automatic tracking paths. Production hosting and live Supabase/Gemini account configuration are tracked in [state.md](state.md).
