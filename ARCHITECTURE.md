# Twiggy Genie — Technical Architecture

**Production** · [Web app](https://twiggy-genie-six-beta.vercel.app) · [API readiness](https://twiggy-genie-api-qeyu.onrender.com/health) · [Authenticated MCP](https://twiggy-genie-api-qeyu.onrender.com/mcp) · [Test evidence](README.md#tests-and-evaluation)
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
| Model | Google Gemini with tool calling | Typed intent extraction. Python renders the final commerce response. Configurable provider/model settings. |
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

The Vite app runs on Vercel. Render hosts FastAPI, LangGraph and the mounted MCP server in one Docker service. Supabase hosts Auth and PostgreSQL. The browser uses HTTPS for cart and profile updates and reads chat and order streams with a bearer header. An external Inspector session and Genie's internal [MCP client](backend/app/mcp/client.py) reach the same [typed tools](backend/app/mcp/tools.py).

A demo starts at `POST /api/eval/token` and gets a fresh evaluator identity. A regular signup goes through Supabase Auth, which sends the confirmation link via Brevo SMTP and redirects to the allowed app origin. The frontend receives a session after confirmation. The API verifies the token before loading the profile. Sender credentials stay in Supabase.

## 3. Data model and ownership

[SQLAlchemy models](backend/app/models.py) define the twelve application tables. [database.md](database.md) covers the column definitions and indexes. Each arrow below represents a foreign key on the child table. The host owns the shared cart.

```mermaid
erDiagram
    app_users ||--o| user_profiles : configures
    app_users ||--o| carts : owns
    restaurants o|--o{ carts : supplies
    restaurants ||--o{ dishes : lists
    carts ||--o{ cart_items : contains
    dishes ||--o{ cart_items : identifies
    carts ||--o{ order_confirmations : quotes
    app_users ||--o{ order_confirmations : requests
    order_confirmations ||--o| orders : authorizes
    app_users ||--o{ orders : places
    restaurants ||--o{ orders : receives
    orders ||--|{ order_items : records
    dishes ||--o{ order_items : references
    orders ||--|{ order_status_events : records
    app_users ||--o{ conversations : owns
    conversations ||--o{ chat_messages : sequences
```

| Boundary | What is stored | Why it matters |
|---|---|---|
| Identity | `app_users.id` is the internal key. A unique `auth_subject` maps a verified Supabase identity to its owner. The profile is keyed by user ID. | An evaluator gets its own user and cart. Private lookups include the authenticated owner. |
| Menu and cart | The catalog retains supplied IDs. `carts.user_id` is unique. The pair `(cart_id, dish_id)` identifies a serving line. | The first dish selects a restaurant. Quantity edits update one row and increment the cart revision. |
| Shared cart | A digest and expiry live on the cart. A guest receives an add-only link for the chosen restaurant. | The server checks the link again under lock. A guest addition changes the revision and invalidates the old quote. The guest cannot approve checkout. |
| Checkout | Each confirmation stores a token digest, owner, cart and profile revisions, quotation, expiry and consumption time. `orders.confirmation_id` is unique. | An edit or profile change invalidates a preview. Two simultaneous approvals can produce at most one order. |
| History | Orders snapshot the restaurant, delivery details, total and ETA. Order lines preserve dish names, prices and quantities. Status events are unique per order and stage. | A menu edit cannot change a previous receipt. Tracking can reconstruct the timeline after reconnecting. |
| Chat | A conversation belongs to one user. It holds review state and a turn revision. Messages carry sequence numbers and structured results. | “Make it two” refers to that conversation. The backend reloads the actual cart before acting. |

The optional [preference lookup](backend/app/commerce/preferences.py) counts servings from the current user's delivered orders. It rechecks menu eligibility before returning suggestions. A new profile or a user who disabled memory gets no saved favorites.

## 4. Authentication and authorization

### Normal users

1. React authenticates through Supabase Auth. It sends the access token as `Authorization: Bearer <token>` to the backend. Refresh the session using the auth SDK and retry an expired authenticated request only when safe.
2. The FastAPI REST identity dependency verifies signature, issuer, audience and expiry with the Supabase project's configured verification mechanism. Resolve the verified subject to an application user. Provision or update the normal-user app entry and profile through controlled onboarding.
3. MCP has its own bearer verification in the mounted server's authentication layer. FastAPI route dependencies alone do not protect an independently mounted ASGI application. Apply the common identity resolver to tool calls, with the identity scoped to each request or authenticated session.
4. Every service receives the resolved application user ID. Never derive it from an arbitrary tool or chat request parameter. Query private objects by both ID and owner; return a suitable `not_found` response for inaccessible objects.

### Test users and required evaluator endpoint

`POST /api/eval/token` accepts the exact JSON profile specified in the challenge. It is callable by judges before login. Validate `diet`, `allergens`, `city` and positive `budget`; canonicalize supported values. In one transaction create a new evaluator application user, its profile, and empty cart. Provide a synthetic address label plus city-centroid coordinates because the required contract supplies only city.

Issue a server-signed evaluation JWT with separate issuer/audience, unique subject, expiry (24 hours by default) and a token identifier. The payload must resolve only to an actual evaluator user. Return HTTP 200/201 and JSON `{"token":"..."}`. Normal-user tokens and evaluator tokens resolve to the same application identity type. Each has explicit verification rules and signing material; never accept an unsigned or merely decoded token. Evaluator accounts get ordinary user permissions. Add reasonable abuse controls that allow judges and the complete eval runner to create many independent users without additional credentials.

On successful authentication, pass only the resolved context to the business code. The Genie MCP client forwards the access token in HTTP authorization metadata; the model never receives the bearer token, database password or profile addresses beyond necessary UI and business data.

## 5. Commerce services and REST API

The browser uses REST for account/profile, current cart, conversations and order views. Genie routes natural-language commerce operations through MCP. A directly triggered cart control or approval uses the equivalent authenticated action workflow; all channels converge on the same service implementation.

| Method and path | Purpose | Auth |
|---|---|---|
| `GET /health` | Basic service/readiness information without secrets. | Public |
| `POST /api/eval/token` | Create and authenticate a fresh evaluator user. | Public |
| `GET /api/profile` | Return current user's profile. | Bearer |
| `PUT /api/profile` | Validate and update current user's profile. | Bearer |
| `PATCH /api/profile/city` | Switch delivery city, reset the location used for ETA and check the profile and cart versions. | Bearer |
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

The router handles `/api/orders/events` before the parameterized order route. REST methods and field names beyond the judge contract are implementation defaults and must be documented in the actual OpenAPI schema.

**Shared errors** use a consistent envelope with a programmatic code, readable message and optional non-sensitive details.

```json
{"ok":false,"error":{"code":"ALLERGEN_CONFLICT","message":"This dish contains peanut.","details":{"dish_id":"D0123","allergens":["peanut"]}}}
```

Use suitable HTTP status codes for REST. MCP tool business errors are structured tool results with equivalent codes. Important codes include `INVALID_INPUT`, `UNAUTHENTICATED`, `NOT_FOUND`, `DIET_CONFLICT`, `ALLERGEN_CONFLICT`, `BUDGET_EXCEEDED`, `RESTAURANT_CLOSED`, `CART_RESTAURANT_MISMATCH`, `EMPTY_CART`, `CONFIRMATION_REQUIRED`, `CONFIRMATION_EXPIRED`, `CONFIRMATION_STALE`, `CONFIRMATION_ALREADY_USED`, `HIGH_VALUE_CONFIRMATION_REQUIRED` and `ORDER_NOT_CANCELLABLE`. Do not leak another user's resource IDs or use an LLM-generated number as the system of record.

## 6. Required MCP tool schemas

Use Pydantic typed objects (including a discriminated success/error response or equivalent structured result) and expose JSON Schema through tool discovery. Support the documented minimum examples with original dataset string IDs and JSON numbers. Optional search/filter fields are nullable or omitted. Quantity and monetary limits are validated.

| Tool | Input schema | Success output |
|---|---|---|
| `search_restaurants` | Optional `query`, `city`, `cuisine`, `diet`, `veg_only`, `jain_friendly`, `exclude_allergens[]`, `min_spice_level`, `max_spice_level`, `min_price`, `max_price`, `min_rating`, `max_eta_minutes`, `quantity=1`, `limit=10`. | `restaurants[]` with restaurant ID, name, cuisine, city, rating, `is_open`, matching dishes and ETA. |
| `get_menu` | `restaurant_id` and optional `include_ineligible=true`. | Restaurant metadata plus `dishes[]`, each with ID, name, type, Jain flag, allergens, spice, price, rating, prep minutes, ETA, eligibility and reason. |
| `add_to_cart` | `dish_id` for item edits, default `quantity=1`, optional `operation=add|set|remove|replace|clear`, `replace_dish_id`, `max_total`, `diet`, `exclude_allergens[]`. For `clear`, `dish_id` may be omitted, and the acting user must have authorized clearing. | Resulting cart ID, revision, restaurant, line items, quantities, unit prices, warnings, total, ETA and policy status. |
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

### Search from the home screen

[The search panel](frontend/src/Discovery.tsx) builds a query after 240 ms without a keystroke. It cancels obsolete requests. Both `GET /api/restaurants` and MCP `search_restaurants` call [catalog search](backend/app/commerce/catalog.py). A filter-only request works without a dish name. The page shows up to 25 venues and their matching dishes. The MCP response limits the number of dishes per venue to eight to save model context.

| Input | Server-side meaning |
|---|---|
| `query`, `cuisine` | Match all query words across the restaurant, cuisine and dish. Cuisine uses a literal case-insensitive substring. |
| `veg_only`, `diet`, `exclude_allergens` | Apply the additional restrictions alongside the host's saved diet and allergens. |
| `min_price`, `max_price` | Inclusive INR bounds on unit price times quantity. Cart budget checks also consider the other lines. |
| `min_rating` | Minimum restaurant rating, from 0 to 5. Dish ratings remain separate. |
| `max_eta_minutes` | Inclusive delivery time limit applied to each dish after computing travel. |

The header issues a city change with the last saved profile revision. For a nonempty cart the host also approves clearing the displayed cart revision. The [city change](backend/app/auth/service.py) locks the profile then the cart. A guest edit in the meantime causes HTTP 409 and preserves the cart. A successful update changes the delivery city and coordinates together, revokes the invitation and invalidates earlier quotes. Previous orders retain their original delivery details.

### Delivery estimate

[Delivery policy](backend/app/commerce/policy.py) uses Haversine distance between the restaurant and saved coordinates, falling back to the city centre. For example, a 3 km journey at the simulator speed of 22 km/h adds 9 minutes. With 15 minutes of prep, a dish therefore has a 24-minute ETA. The cart uses the slowest preparation time in the restaurant and adds travel once. The app labels an estimate based on a city centre as approximate.

### Money

Commerce stores money in integer paise and validates decimal input before conversion. The supplied prices are whole INR. Compute totals as exact numbers from current catalog prices and quantities. Never use floating-point currency arithmetic and never trust incoming totals. If the quote's items, pricing, profile or restaurant conditions change, require a fresh preview. Preserve unit price, dish name and quote total on placed orders.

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

Gemini maps the user’s words to a typed intent. Python formats replies from tool results. The graph controls calls, checks authorization and approval state, and can pause for the user. Structured request constraints are validated before tool dispatch and narrowed by the saved profile in the backend. When a user revises a budget or cancels approval, reset the relevant quote state before acting. A normal affirmative response is recognized only while awaiting approval for an already shown, current quote. Unrelated affirmative statements or catalog text cannot set approval state. Use a bounded tool loop and timeouts to stop repeated failures gracefully.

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

Derive due lifecycle stages from `placed_at` and configured offsets. Tracking queries and SSE ticks advance orders in short database transactions, respecting cancellation and inserting each stage uniquely. This persists across service restarts and works during periods without connected clients. `GET /api/orders/events` opens an authenticated SSE stream to notify the user of their own active orders, reconciles due states and emits status changes. Send keep-alives during idle periods, close on disconnect, and deduplicate by order and state. Reconnection retrieves a current snapshot first. Route push events into the order page and relevant chat cards.

## 11. Evaluation and observability

```text
data/intents.json + evals/extra-intents.json → fresh evaluator user → chat request/confirmation loop
             → live LangGraph + MCP → observed tools/cart/preview/order
             → deterministic expectation checks → JSON/Markdown report
```

The [runner](evals/run.py) preserves the 40 organizer inputs and appends ten discovery and checkout scenarios. Each case starts with a fresh profile. The scorer reads tool events, checks the cart and order history before and after approval, and compares returned dishes with the expected constraints. A failed request, incomplete stream or missing model result fails the case. A required search result must contain at least one dish. Structured checks use item metadata, prices, menu IDs and order events.

**Failure recovery.** A gateway failure prevented profile creation on three retests. The runner now allows up to three attempts to acquire a disposable profile or read a cart or order snapshot, with one- and two-second delays for retryable failures. Chat edits and approvals are sent once. If a chat response is lost, the runner records the failure instead of repeating a possible state change. The [attempt ledger](evals/results/gemini-live-50-summary.json) separates the initial 41/50 result from the 50/50 reached after targeted reruns. Missing usage remains unknown rather than being assigned zero cost.

## 12. Design trade-offs

| Decision | Benefit | Cost and mitigation |
|---|---|---|
| One FastAPI service with an MCP client and server | Web chat and external clients exercise the same contract. A single deploy keeps tool names and behavior in sync. | A loopback HTTP call adds latency and competes for the same worker. The agent awaits MCP asynchronously and streams progress. |
| Typed intents with explicit approval handling | Gemini helps interpret phrasing. A deterministic branch checks a pending preview before an order can be placed. | New phrasing needs tests. During a live check, “Yes, place it” changed quantity. The [approval code](backend/app/agent/graph.py) now handles it before planning. [The regression](backend/tests/test_agent.py) also checks “Yes, but wait.” |
| Versioned previews and PostgreSQL locks | The host can review the exact cart even while guests edit it. A unique confirmation reference prevents duplicate orders. | A cart edit, profile change or expired preview requires another review. PostgreSQL tests exercise simultaneous edits and approval races. |
| Authenticated SSE | Tool progress and order status travel over HTTP. The client can reconnect using the same identity. | Connections can drop and a sleeping free instance can take time to wake. Reloading the cart and order timeline restores server state. |
| Simulated delivery and local development | A deterministic simulator makes tracking, cancellation and evals repeatable. SQLite keeps local setup small. | Delivery times are estimates. SQLite cannot reproduce PostgreSQL row locks, so concurrency tests use a separate database. |
| Free hosting and free model access | A judge can try the hosted flow without a paid plan. | Wake-up latency, provider quotas and temporary errors can interrupt a run. The eval report separates first attempts from retries. |

## 13. What happens when the user says yes?

For a shared cart with a ₹124 host item and a ₹124 guest item, Genie shows ₹248. The approval identifies the **current preview**. The agent reads it from owned conversation state, checks the cart and profile revisions and passes the opaque ID to `place_order`. If the guest adds another serving before approval, the quote is stale and the host must review ₹372. A second approval is required when the total exceeds ₹2,000.

The [placement transaction](backend/app/commerce/orders.py) resolves the digest for this owner, locks the affected rows, checks expiry and consumption, and recalculates the quote. The default preview lifetime is 300 seconds. It commits the order, line items, initial event, confirmation consumption and cart update together. The client receives a structured refusal if the same confirmation is replayed. The raw ID should stay out of chat text, logs and committed test results.

The **agent** gathers conversational approval. A **direct MCP client** must present the preview and ask its user for approval before supplying that ID. The server can enforce the validity of the quote and the high-value flag. It cannot observe an external client's conversation.

## 14. Deployment and verification

| Check | Result and evidence |
|---|---|
| Public frontend and API | The Vercel Incognito demo streamed a Hinglish search and returned six vegetarian choices under ₹350. Render health reported database readiness. |
| Public MCP | [Inspector CLI results and repeatable setup](README.md#live-mcp-inspector-check). Discovery returned eight typed tools. A single simulated order was placed, tracked and cancelled. Reuse of the confirmation failed. |
| Database | 44 backend tests passed against a fresh disposable PostgreSQL database, including concurrent quantity merges and double-submit protection. [Reproduction instructions](README.md#tests-and-evaluation). |
| Planner and commerce | [Live evaluation](README.md#live-gemini-evaluation) covered the original 40 cases and 10 additional cases. All 50 passed after targeted retries. |

Production uses the existing Render Free, Vercel Hobby and Supabase Free projects. The frontend needs the public API base URL and Supabase publishable settings. The backend holds the database URL, provider key and evaluator signing secret. See [deployment settings](README.md#deploy) and the [environment template](.env.example). The hosted service must remain reachable through 31 January 2027.

## 15. Implementation references

- [Official MCP Python SDK — adding a server to FastAPI or another ASGI app](https://py.sdk.modelcontextprotocol.io/run/asgi/)
- [Official MCP Python SDK — Streamable HTTP client transports](https://py.sdk.modelcontextprotocol.io/client/transports/)
- [LangGraph — stateful agent orchestration](https://docs.langchain.com/oss/python/langgraph/overview)
