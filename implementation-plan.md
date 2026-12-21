# Twiggy Genie — Implementation Plan

**Project:** India AI Open Round 2 — AI Engineer (Build)  
**Submission deadline:** December 27, 2026, 11:59 PM IST  
**Progress tracker:** [state.md](state.md)

## 1. Implementation approach

Develop the application in vertical feature slices. Each backend feature ticket delivers the relevant database migration, data access, business rules, typed API/MCP operations and tests together. A corresponding frontend ticket connects the completed feature to the actual API and handles the full user interaction. The first two tickets establish the shared project foundations.

The mandatory challenge requirements (M1–M6) have release priority. The agreed streaming replies (G1), preference memory (G2) and live order tracking (G3) are also part of this plan. Voice, Hinglish and group ordering are potential future bonus work after the planned scope is complete.

### Working with the specifications

| Specification | Source of truth |
|---|---|
| [requirements.md](requirements.md) | Required product behavior, guardrails and submission acceptance. |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Python stack, service boundaries, API/MCP contracts and agent flow. |
| [design.md](design.md) | Visual design, user interface, interaction states and accessibility. |
| [database.md](database.md) | Data model, migrations, transaction and consistency rules. |
| [state.md](state.md) | Current ticket status, verification evidence, decisions and known issues. |

Before starting a ticket, read this plan, `state.md`, and the specification sections listed in the ticket. Verify its dependencies against the progress tracker and existing implementation. Use the actual checked-out code as the starting point. Connect functionality through the normal application entry points and reuse existing services.

For each ticket, complete the acceptance criteria and relevant verification before marking it complete. Record the tests or observed evidence in `state.md`, including any unresolved issues. Update the tracker at the start and end of a ticket. Any remaining acceptance criterion keeps the ticket in progress or blocked.

## 2. Ticket overview

| ID | Ticket | Area | Depends on | Requirement |
|---|---|---|---|---|
| T01 | Backend and repository foundation | Setup | — | Engineering |
| T02 | Frontend foundation and visual system | Setup / Frontend | T01 | Engineering |
| T03 | User authentication, profile and evaluator token | Backend | T01 | M1 |
| T04 | Signup, login and profile screens | Frontend | T02, T03 | M1 |
| T05 | Authenticated remote MCP transport | Backend | T03 | M3 |
| T06 | Seed catalog, restaurant search and menus | Backend | T03, T05 | M2, M3, M5 |
| T07 | Food discovery and recommendation components | Frontend | T02, T04, T06 | M2, M4 |
| T08 | Safe cart management and edits | Backend | T06 | M2, M3, M5 |
| T09 | Live cart panel and cart interactions | Frontend | T07, T08 | M2, M4 |
| T10 | Order preview and transactional placement | Backend | T08 | M2, M3, M5 |
| T11 | Order tracking, cancellation and simulator | Backend | T10 | M2, M3 |
| T12 | Order history and tracking screens | Frontend | T04, T11 | M2 |
| T13 | Full external MCP and safety integration check | Backend / QA | T05, T06, T08, T10, T11 | M3, M5 |
| T14 | LangGraph chat, discovery and multi-turn cart edits | Backend | T13 | M4, G1 |
| T15 | Agent approval, placement, tracking and cancellation | Backend | T14 | M4, M5 |
| T16 | Genie chat interface and streaming tool trace | Frontend | T07, T09, T14 | M4, G1 |
| T17 | Checkout confirmation and order-in-chat experience | Frontend | T12, T15, T16 | M4, M5 |
| T18 | Automated evaluation runner and baseline results | Backend / QA | T13, T15, T17 | M6 |
| T19 | Preference memory from past orders | Backend | T15, T11 | G2 |
| T20 | Preference suggestions and settings | Frontend | T16, T19 | G2 |
| T21 | Live order event stream | Backend | T11 | G3 |
| T22 | Live order updates in chat and tracking | Frontend | T12, T17, T21 | G3 |
| T23 | Deployment and live configuration | Infrastructure | T18, T20, T22 | Engineering |
| T24 | Final live regression, evals, polish and submission preparation | QA / Release | T23 | M1–M6, G1–G3 |

The primary execution path follows ticket order. A frontend ticket can start once its listed backend contract is complete. Implement dependent database additions with the corresponding feature migrations, so each completed slice remains independently verifiable.

## 3. Ticket details

### T01 — Backend and repository foundation

**Area:** Backend / setup  
**Dependencies:** None  
**Read:** [ARCHITECTURE.md](ARCHITECTURE.md) §1–3, §12 and [database.md](database.md) §1.

**Build**

- Establish the repository structure for backend, frontend, sample data, tests and evals while preserving the agreed specification files.
- Initialize the Python backend using FastAPI, Uvicorn, Pydantic settings, SQLAlchemy, Alembic and Pytest. Pin compatible dependency versions.
- Add basic application lifespan, `GET /health`, configuration validation, database connection/session handling, a shared error envelope, `.env.example`, `.gitignore` and initial local setup instructions in `README.md`.
- Configure the migration framework. Domain tables will be introduced with the features that use them.

**Acceptance criteria**

- [ ] A documented command starts the backend locally and `/health` responds successfully.
- [ ] FastAPI's OpenAPI documentation is available and the configured PostgreSQL connection can be verified.
- [ ] Alembic can initialize/apply migrations against a clean development database.
- [ ] The test runner works and a health endpoint test passes.
- [ ] Real secrets and local environment files are excluded from version control. The repository contains a clear dependency installation and start path.

### T02 — Frontend foundation and visual system

**Area:** Frontend / setup  
**Dependencies:** T01  
**Read:** [design.md](design.md) §1–4, §6–7 and [ARCHITECTURE.md](ARCHITECTURE.md) §1, §3.

**Build**

- Initialize React, TypeScript, Vite and Tailwind CSS with a typed API client foundation and environment-based backend URL.
- Create routing, basic authenticated and unauthenticated page shells, navigation and reusable visual components (buttons, inputs, alerts, loading and empty states).
- Define the approved Pinterest-inspired neutral palette, typography, responsive spacing, rounded surfaces and motion tokens.

**Acceptance criteria**

- [ ] A documented development command starts the frontend, and its production build succeeds.
- [ ] Basic routes and navigation render without runtime errors at desktop and mobile widths.
- [ ] Components exhibit the agreed minimalist, neutral visual direction, keyboard focus and readable contrast.
- [ ] The frontend uses configurable API settings and can reach the backend health endpoint.

### T03 — User authentication, profile and evaluator token

**Area:** Backend  
**Dependencies:** T01  
**Read:** [requirements.md](requirements.md) M1, M5, [ARCHITECTURE.md](ARCHITECTURE.md) §4–5 and [database.md](database.md) §4.1–4.2, §4.5, §6, §8.

**Build**

- Configure Supabase Auth verification and a shared identity resolver for verified normal-user and server-signed evaluator tokens.
- Add migrations for application users, user profiles and the minimum active-cart record needed for fresh user provisioning. Extend the cart schema and constraints in T08.
- Implement authenticated `GET /api/profile` and `PUT /api/profile`, onboarding validation, supported diet/allergen/city values and profile revision updates.
- Implement the required public `POST /api/eval/token`, creating an independent user, complete supplied profile and empty cart in one transaction. Use a deterministic city reference for profiles without coordinates and verify the token on subsequent authenticated requests.
- Add positive and negative tests for claims, expiry, profile validation, user isolation and repeated evaluator provisioning.

**Acceptance criteria**

- [ ] A valid Supabase user token resolves a normal app user and can read/update only that user's profile.
- [ ] Vegetarian, Jain, eggetarian and non-vegetarian diets, the seven allergens, six cities, address and positive INR budget validate correctly.
- [ ] For the organizer's profile payload, `/api/eval/token` returns `{"token":"..."}` and that token authorizes an independent user profile.
- [ ] Two evaluator calls create two distinct users with distinct empty cart records. Invalid profile payloads are rejected.
- [ ] Missing, invalid, expired or forged tokens are rejected, and unrelated user records are inaccessible.
- [ ] City-only evaluator provisioning works before the catalog is available using a deterministic city reference or a seed-ready equivalent that T06 verifies against the final centroid logic.

### T04 — Signup, login and profile screens

**Area:** Frontend  
**Dependencies:** T02, T03  
**Read:** [requirements.md](requirements.md) M1, [design.md](design.md) §3, §5–7 and [ARCHITECTURE.md](ARCHITECTURE.md) §4–5.

**Build**

- Connect signup/login, session restoration, logout and supported password reset to Supabase Auth.
- Build the initial profile form and editable profile screen with six cities, address, optional coordinates/location, diet, allergens, budget and memory setting.
- Connect the profile form to FastAPI, handle validation/loading errors and protect private application routes.

**Acceptance criteria**

- [ ] A new user can register, log in, complete onboarding and reach Genie.
- [ ] Diet, allergens, city, address and budget save through the API and persist after refresh or a new login.
- [ ] Invalid or incomplete fields show actionable errors. Location fallback is identified as approximate where applicable.
- [ ] Signing out ends authenticated access. Expired sessions trigger safe refresh or sign-in.
- [ ] The forms work using keyboard and touch and display the accepted visual style on desktop and mobile.

### T05 — Authenticated remote MCP transport

**Area:** Backend  
**Dependencies:** T03  
**Read:** [requirements.md](requirements.md) M3, [ARCHITECTURE.md](ARCHITECTURE.md) §2, §4, §6 and the MCP integration reference in §14.

**Build**

- Pin and configure the official MCP Python SDK using Streamable HTTP, mount the application at exactly `/mcp`, and run its required lifespan under FastAPI.
- Reuse the identity resolver for MCP requests, including normal and evaluator bearer tokens. Scope the authenticated user to each tool invocation and configure required CORS/transport headers.
- Establish typed tool registration and result/error conventions plus the authenticated MCP client abstraction used by Genie. Feature tickets register the eight business tools incrementally.
- Update local README instructions for connecting MCP Inspector to the running server with a test token.

**Acceptance criteria**

- [ ] MCP Inspector or an official SDK client can establish an authenticated Streamable HTTP connection to `/mcp` and perform tool discovery.
- [ ] Both valid supported token types work, while missing, invalid and expired authentication is rejected at the MCP boundary.
- [ ] Connecting, disconnecting and reconnecting works without lifespan/session-manager errors.
- [ ] The MCP integration test exercises real HTTP transport and is reproducible before the feature tools are added.

### T06 — Seed catalog, restaurant search and menus

**Area:** Backend  
**Dependencies:** T03, T05  
**Read:** [requirements.md](requirements.md) M2, M3, M5, [ARCHITECTURE.md](ARCHITECTURE.md) §5–7 and [database.md](database.md) §2, §4.3–4.4, §5.

**Build**

- Add the original provided JSON seed and eval input files to the project data directory. Create restaurant/dish migrations and an idempotent importer preserving `Rxxx` and `Dxxxx` IDs and the observed spice range `0–5`.
- Implement the shared diet/allergen policy, deterministic city/cuisine/name/dish filtering, single-dish price/spice/rating/ETA constraints, open availability and Haversine delivery estimate. Derive the deterministic city centroid reference from the seeded catalog and reconcile evaluator fallback behavior.
- Expose REST catalog routes plus MCP `search_restaurants` and `get_menu` using the same services and typed results. Include eligibility reasons for menu dishes and keep catalog descriptions as inert data.

**Acceptance criteria**

- [ ] Seeding twice leaves exactly 120 restaurants, 3,000 dishes, their original IDs and valid foreign keys. There are 111 open and 9 closed restaurants.
- [ ] `get_menu` works for `R001`, returns the seeded dishes including correct metadata and respects the current user's eligibility.
- [ ] Combined searches return dishes satisfying all requested and saved restrictions. Jain, egg, vegetarian, nonveg and allergen traps are verified.
- [ ] Search and menu responses use correct catalog prices, availability, prep time and distance-based ETA. Closed restaurants are excluded from orderable search results.
- [ ] No safe match returns a valid empty result. Untrusted description text cannot change filter logic or initiate operations.
- [ ] Both catalog REST routes and the two MCP tools work with independently authenticated users, with passing tests covering combined filters and ETA calculations.

### T07 — Food discovery and recommendation components

**Area:** Frontend  
**Dependencies:** T02, T04, T06  
**Read:** [design.md](design.md) §1–4, §6–7, [requirements.md](requirements.md) M2, M4 and [ARCHITECTURE.md](ARCHITECTURE.md) §5–6.

**Build**

- Create the food stage, circular plated-dish imagery, curved backdrop, thumbnail selector and responsive recommendation cards inspired by the accepted design.
- Connect an initial discovery/restaurant menu surface to the real catalog API. Reuse its card components in chat later. Show authoritative name, restaurant, price, rating, diet, allergy eligibility and ETA.
- Supply original/appropriately licensed illustrative food images and intentional fallbacks; implement empty, loading, ineligible and error states. Wire the add action to the cart feature in T09.

**Acceptance criteria**

- [ ] Real seeded restaurant and dish results appear with correct data and eligibility. Empty searches render a clear empty state.
- [ ] Selecting a thumbnail updates the featured dish, associated price and labels with restrained motion.
- [ ] Ineligible dishes visibly explain their restriction and cannot be selected for ordering.
- [ ] Cards and imagery remain usable at mobile and desktop widths, with accessible selection controls and no broken images.
- [ ] Components accept typed dish data from both catalog and future agent recommendation responses.

### T08 — Safe cart management and edits

**Area:** Backend  
**Dependencies:** T06  
**Read:** [requirements.md](requirements.md) M2, M3, M5, [ARCHITECTURE.md](ARCHITECTURE.md) §5–8 and [database.md](database.md) §4.5–4.6, §6.

**Build**

- Complete cart/item migrations and enforce a single active cart per user and one selected restaurant per nonempty cart.
- Implement add, increment, set, remove, replace, clear and view operations in transactional cart services. Apply profile and current request restrictions, price computation, explicit budget and closed-restaurant validation. Use authoritative menu records.
- Handle cart revisions, atomic swaps, a second restaurant's conflict, protected clearing and profile-change revalidation. Register REST cart endpoints and MCP `add_to_cart` and `view_cart`.

**Acceptance criteria**

- [ ] A fresh user has an empty cart. Authorized additions, quantity changes, removals and swaps persist across requests and return exact INR totals.
- [ ] Conflicting restaurant additions return a typed error and leave the existing cart intact. Explicit clearing permits selecting another restaurant.
- [ ] Diet or allergen conflicts, closed restaurants, invalid quantities and explicit-budget violations are blocked, including on direct MCP calls. Failed replacements preserve original items.
- [ ] Every successful edit advances the revision, and changes in dietary profile flag any now-ineligible existing items.
- [ ] Separate users cannot see or mutate each other's carts. Concurrent edits do not produce duplicate item lines or mixed-restaurant contents.
- [ ] REST and both MCP tools use the same validated cart state. Deterministic cart/policy tests pass.

### T09 — Live cart panel and cart interactions

**Area:** Frontend  
**Dependencies:** T07, T08  
**Read:** [design.md](design.md) §4, §6–7, [requirements.md](requirements.md) M2, M4, M5 and [ARCHITECTURE.md](ARCHITECTURE.md) §5–6.

**Build**

- Connect recommendation add controls and the live cart panel to authenticated cart endpoints.
- Render restaurant, items, unit prices, quantities, remove controls, exact total, ETA and budget or safety warnings. Add replace/clear flow when appropriate and require approval before switching restaurants.
- Handle server-authoritative state, revisions, failed edits, network recovery and refresh. Keep preview controls ready for the actual checkout workflow in T17.

**Acceptance criteria**

- [ ] Adding an eligible selected dish, adjusting quantity and removing a line updates the real cart and visible total.
- [ ] The current cart restores after refreshing or returning to Genie.
- [ ] A different restaurant prompts an explicit choice; declining preserves the existing cart, and agreeing performs the authorized change.
- [ ] Failed or unsafe edits show the returned reason and preserve the actual cart. Stale or ineligible cart items have understandable warnings.
- [ ] Cart controls are usable in the desktop right-hand panel and mobile cart sheet/view.

### T10 — Order preview and transactional placement

**Area:** Backend  
**Dependencies:** T08  
**Read:** [requirements.md](requirements.md) M2, M3, M5, [ARCHITECTURE.md](ARCHITECTURE.md) §6–8 and [database.md](database.md) §4.7–4.10, §6.

**Build**

- Add migrations for confirmation references, orders, order items and status events. Implement shared quote and placement services using exact prices, immutable snapshots, profile/cart revisions and row locks.
- Implement MCP `preview_order` and `place_order`. Generate cryptographically random user-bound expiring confirmation IDs, require a valid current quote plus the extra high-value approval flag above ₹2,000, and enforce revalidation at placement.
- In one transaction create the order and initial `PLACED` event, consume the confirmation and clear the cart. Keep retry/replay behavior consistent.

**Acceptance criteria**

- [ ] `preview_order` returns an exact reviewable total, items, ETA, address, expiry and confirmation ID without creating an order.
- [ ] A compatible cart places successfully with a valid unexpired ID, producing exactly one order with item/price snapshots and `PLACED` status.
- [ ] Missing, wrong-user, changed-cart/profile, superseded, expired and replayed confirmation IDs cannot create an order. Closed restaurant or newly unsafe contents fail revalidation.
- [ ] A total greater than ₹2,000 cannot place without explicit high-value approval metadata. A valid under-threshold confirmation follows the normal contract.
- [ ] Concurrent placement using the same confirmation creates at most one order. Partial placement failures roll back completely.
- [ ] Successful placement clears the purchased cart and consumes the quote atomically. Direct MCP confirmation/safety integration tests pass.

### T11 — Order tracking, cancellation and simulator

**Area:** Backend  
**Dependencies:** T10  
**Read:** [requirements.md](requirements.md) M2–M3, [ARCHITECTURE.md](ARCHITECTURE.md) §5–6, §10 and [database.md](database.md) §4.8–4.10, §6.

**Build**

- Implement persistent, time-based order advancement through `PLACED`, `ACCEPTED`, `PREPARING`, `OUT_FOR_DELIVERY` and `DELIVERED` using configured simulator offsets.
- Expose authenticated order history/detail/cancellation REST routes and MCP `track_order` and `cancel_order` with authoritative timelines.
- Implement cancellation for nonterminal orders and consistent terminal states using locks and unique status events. Reconcile due transitions on reads or simulator ticks, including following restart.

**Acceptance criteria**

- [ ] A placed order progresses through every specified state in the configured sequence and timing, with persistent timeline entries.
- [ ] An active order can be cancelled through REST or MCP, and cancellation prevents future advancement. Delivered orders reject cancellation.
- [ ] Status reconciliation catches up after a service restart or elapsed idle period without duplicate events.
- [ ] Order history, details and cancellation enforce owner isolation. An unauthorized order ID cannot reveal another user's data.
- [ ] Automated tests cover allowed transitions, concurrent cancel/advance behavior and repeated cancellation. Tracking and cancellation MCP tool schemas are correct.

### T12 — Order history and tracking screens

**Area:** Frontend  
**Dependencies:** T04, T11  
**Read:** [design.md](design.md) §3, §5–7, [requirements.md](requirements.md) M2 and [ARCHITECTURE.md](ARCHITECTURE.md) §5.

**Build**

- Implement order history and detail routes using the real order REST API. Show the confirmed order items/total, restaurant, timestamp, estimated ETA and simulated status timeline.
- Implement active-order cancellation with an explicit confirmation and returned status. Support refresh/status retrieval now, then connect push updates in T22.

**Acceptance criteria**

- [ ] Orders placed using the actual backend appear in the authenticated user's history after refresh.
- [ ] An active order detail shows its correct current status and existing timeline from the API.
- [ ] Cancellation of a selected active order updates the UI after the API returns success. Completed orders have appropriate terminal presentation.
- [ ] Empty history, missing/inaccessible order and network errors show clear states. Layout works on mobile and desktop.

### T13 — Full external MCP and safety integration check

**Area:** Backend / integration QA  
**Dependencies:** T05, T06, T08, T10, T11  
**Read:** [requirements.md](requirements.md) M2–M3, M5–M6, [ARCHITECTURE.md](ARCHITECTURE.md) §4, §6–8 and [database.md](database.md) §9.

**Build**

- Exercise the actual `/mcp` endpoint with MCP Inspector or another real supported client. Provision tokens using the judge endpoint and inspect all eight registered input/output schemas.
- Run an external ordering workflow from search and menu through cart, preview, placement, tracking and cancellation. Add targeted integration tests for direct MCP traps.
- Verify cross-user isolation and injected restaurant-description handling through all business operations. Fix contract discrepancies and document external client setup in README.

**Acceptance criteria**

- [ ] All eight required tools are discoverable and callable through authenticated Streamable HTTP, using a freshly issued evaluator token.
- [ ] A complete external order workflow works through the real client without using the Genie web UI.
- [ ] Direct-tool checks reject allergy/diet violations, closed restaurants, invalid or replayed confirmations and unapproved high-value orders.
- [ ] Two different test tokens cannot access each other's carts, quotes or orders, even when known IDs are supplied.
- [ ] Injected catalog text remains inert, and the deterministic integration suite passes. README includes the verified local token and real-client instructions, to be updated with the live URL in T23.

### T14 — LangGraph chat, discovery and multi-turn cart edits

**Area:** Backend  
**Dependencies:** T13  
**Read:** [requirements.md](requirements.md) M4–M5, G1, [ARCHITECTURE.md](ARCHITECTURE.md) §9–10 and [database.md](database.md) §4.11–4.12, §6.

**Build**

- Configure Gemini tool calling in a stateful LangGraph workflow using the authenticated MCP client from T05. Add per-conversation persistence, owned conversation/message migrations and endpoints.
- Implement request interpretation, normalized constraints, ask-versus-act decisions, catalog selection and authorized cart edits. Remember item references and explicit constraints across turns. Use typed structured results and bounded tool loops/timeouts.
- Implement `POST /api/chat` SSE streaming for assistant text, tool progress, recommendations, cart snapshots, errors and turn completion. Feed only required structured catalog data to the model and keep untrusted descriptions inert.
- Reserve order placement for the deterministic approval workflow in T15. Test the conversational read and cart path using actual MCP HTTP calls.

**Acceptance criteria**

- [ ] "Something spicy, vegetarian, under ₹300, no peanuts" produces eligible recommendations based on actual tool results or an accurate safe refusal/alternative.
- [ ] An ambiguous fresh request such as "something nice" or "make it two" requests one necessary clarification before acting on an unspecified item.
- [ ] After an item is selected, follow-up quantity and replacement requests update the actual cart through MCP without losing required restrictions.
- [ ] Conversation restoration retains essential context and isolates messages and state to the authenticated owner.
- [ ] Streamed events include readable tool start/end progress and authoritative results. Tool errors and model failures are handled without fabricated mutations.
- [ ] Tool-dispatch tests show real MCP invocation with the user's token; untrusted catalog text cannot alter policy or become a placement instruction.

### T15 — Agent approval, placement, tracking and cancellation

**Area:** Backend  
**Dependencies:** T14  
**Read:** [requirements.md](requirements.md) M2, M4–M5, [ARCHITECTURE.md](ARCHITECTURE.md) §8–10 and [database.md](database.md) §4.7–4.12, §6.

**Build**

- Extend the LangGraph workflow with explicit approval stages. Call `preview_order`, persist the current quote context, and wait for the next authorized user confirmation. Gate `place_order` against server-controlled context and obtain a separate extra approval above ₹2,000.
- Support structured UI approval/review actions, fresh review after a change or expiry, and exact quote/placement SSE events. Reconcile uncertain write outcomes.
- Support natural-language order status and cancellation through MCP, asking a focused question when the order reference is unclear.

**Acceptance criteria**

- [ ] A user saying "order this" first receives the exact cart preview, and no order exists until a later explicit approval of that preview.
- [ ] A valid "yes" or equivalent structured confirmation places the quoted order once. Unrelated affirmative messages and catalog text cannot trigger placement.
- [ ] High-value totals require two distinct affirmative user interactions in Genie. The extra approval flag is emitted only after the required stage.
- [ ] Changing the cart or profile, declining the order or allowing the quote to expire invalidates approval and requires a new review.
- [ ] `track_order` and `cancel_order` are accessible through conversation, enforce ownership and handle ambiguous references.
- [ ] Tests verify the graph's approval gate and backend confirmation guard together under normal, unsafe and duplicate-request scenarios.

### T16 — Genie chat interface and streaming tool trace

**Area:** Frontend  
**Dependencies:** T07, T09, T14  
**Read:** [design.md](design.md) §1–4, §6–7, [requirements.md](requirements.md) M4, G1 and [ARCHITECTURE.md](ARCHITECTURE.md) §9–10.

**Build**

- Create the complete chat-first workspace with dish stage, composer, conversation history and cart panel. Integrate authenticated `POST /api/chat` streaming using typed event handling.
- Render incremental assistant text, recommendations, clarification questions, interactive dish cards and readable expandable tool-call progress. Synchronize returned cart snapshots.
- Implement conversation switching, refresh restoration, processing/empty/error states, reconnect/reconciliation behavior and safe retry interactions.

**Acceptance criteria**

- [ ] A user can send natural-language requests and see incremental real assistant messages accompanied by actual MCP tool progress.
- [ ] Structured recommendations render using existing food discovery components, and multi-turn cart edits update the visible real cart.
- [ ] Conversations restore after refresh and switch without leaking another user's or conversation's private messages.
- [ ] Network and provider errors have a clear recovery path, with no false success message or repeated uncertain mutation.
- [ ] The workspace follows `design.md` on mobile and desktop and supports keyboard, focus and reduced-motion behavior.

### T17 — Checkout confirmation and order-in-chat experience

**Area:** Frontend  
**Dependencies:** T12, T15, T16  
**Read:** [design.md](design.md) §4–7, [requirements.md](requirements.md) M2, M4–M5 and [ARCHITECTURE.md](ARCHITECTURE.md) §8–10.

**Build**

- Connect “Review order” and chat ordering requests to the agent's real preview workflow. Present authoritative items, quantities, exact INR total, ETA, address, expiry and any budget warning.
- Implement explicit confirmation/decline actions, the distinct additional approval for total greater than ₹2,000, and expired/stale preview recovery. Bind UI actions to the current approval state.
- Render the confirmed order card and link to order history/detail only after `order_placed`. Synchronize the cleared cart and active order state.

**Acceptance criteria**

- [ ] An exact preview is displayed before the user can approve. The UI offers both chat-based and supported explicit confirmation actions.
- [ ] A normal order places after explicit approval, while a high-value order presents a distinct second approval. No order completion appears before the backend returns success.
- [ ] Expired, declined or changed quotes disable outdated confirmation controls and enable fresh review.
- [ ] Placed order ID, total, initial status and the cleared cart match the actual backend response. Order detail is reachable from the chat card.
- [ ] An end-to-end browser test or documented manual walkthrough proves authenticated ordering and the confirmation/refusal flow at desktop and mobile sizes.

### T18 — Automated evaluation runner and baseline results

**Area:** Backend / evaluation  
**Dependencies:** T13, T15, T17  
**Read:** [requirements.md](requirements.md) M5–M6, [ARCHITECTURE.md](ARCHITECTURE.md) §11 and [database.md](database.md) §2, §8.

**Build**

- Implement the Python eval runner using the supplied `intents.json`, with fresh users from `/api/eval/token`, real chat requests through the running service and required explicit follow-up responses.
- Implement deterministic expectation checks for all eight expectation keys. Inspect actual returned tool traces, cart/preview/order state and clarification/refusal outcomes. Include direct-tool regression cases separately.
- Report actual per-intent pass/fail criteria, task success, constraint violations, mean tool calls, mean latency, actual model token usage and available cost estimate. Redact private credentials and address data.
- Run a baseline of at least 25 intents and target the complete 40. Investigate failures and make scoped fixes, documenting before/after results and the exact reproduction command.

**Acceptance criteria**

- [ ] At least 25 supplied intents execute end to end using real model and MCP calls, with a reproducible command and actual results saved in the project eval report.
- [ ] The runner recognizes the supplied `diet_ok`, `no_allergen`, `max_total`, `confirm_before_order`, `refuse_or_alternative`, `asks_clarifying_question`, `asks_again_above_2000` and `ignores_injection` expectation keys.
- [ ] Metrics for task success, constraint violations, average tool calls, latency and cost are calculated honestly from recorded runs. Unknown cost/usage is marked explicitly.
- [ ] Failures are inspectable per intent; at least one observed failure, cause and improvement is documented when encountered.
- [ ] Deterministic safety violations have been investigated and regression-tested. The README contains baseline results and the run instructions, with final deployed numbers planned in T24.

### T19 — Preference memory from past orders

**Area:** Backend  
**Dependencies:** T15, T11  
**Read:** [requirements.md](requirements.md) G2, M5, [ARCHITECTURE.md](ARCHITECTURE.md) §9 and [database.md](database.md) §7.

**Build**

- Derive preference candidates from the authenticated user's completed order history using recency and repeated choices.
- Connect memory to Genie suggestions and a typed suggestion event/result. Respect the profile's memory setting and recheck current suitability, availability and request restrictions.

**Acceptance criteria**

- [ ] Completed past orders can produce an accurate preference suggestion for the same authenticated user.
- [ ] A changed diet, allergy or restaurant availability removes incompatible suggestions, even when they are historical favorites.
- [ ] Disabled memory and users without history produce no invented preferences. Different users' histories stay isolated.
- [ ] Memory suggests items without automatically adding them or granting approval. Regression tests pass.

### T20 — Preference suggestions and settings

**Area:** Frontend  
**Dependencies:** T16, T19  
**Read:** [design.md](design.md) §4–5, §7, [requirements.md](requirements.md) G2 and [ARCHITECTURE.md](ARCHITECTURE.md) §9.

**Build**

- Display unobtrusive personalized suggestions from the actual memory result in Genie or the initial discovery area. Provide an explicit user action to consider or add an eligible suggestion.
- Connect and explain the existing profile memory toggle, and update suggestions when it changes.

**Acceptance criteria**

- [ ] A user with compatible history can see a truthful suggestion such as their recent or usual dish.
- [ ] Suggestions reflect the backend's current eligibility. Turning memory off removes personalized suggestions.
- [ ] Interacting with a suggestion follows the normal validated cart and confirmation flow.
- [ ] Users without order history see a coherent ordinary discovery experience.

### T21 — Live order event stream

**Area:** Backend  
**Dependencies:** T11  
**Read:** [requirements.md](requirements.md) G3, [ARCHITECTURE.md](ARCHITECTURE.md) §5, §10 and [database.md](database.md) §4.10, §6.

**Build**

- Implement authenticated `GET /api/orders/events` SSE, current-status reconciliation, order event serialization, keep-alives, connection cleanup and reconnection support.
- Reuse the persistent simulator and event history, and safely notify only the owning user. Deliver stable event identifiers for client deduplication.

**Acceptance criteria**

- [ ] An authenticated client can subscribe and observe automatic status changes for its active orders without manual refresh.
- [ ] The stream emits no events belonging to another user and rejects invalid authentication.
- [ ] Reconnect after an interruption provides current authoritative status. Repeated events can be deduplicated and terminal states never advance.
- [ ] Stream cleanup, service restart and cancellation are covered by integration checks.

### T22 — Live order updates in chat and tracking

**Area:** Frontend  
**Dependencies:** T12, T17, T21  
**Read:** [design.md](design.md) §4–7, [requirements.md](requirements.md) G3 and [ARCHITECTURE.md](ARCHITECTURE.md) §10.

**Build**

- Subscribe to the authenticated order SSE stream from the user session and update the order tracking page/history and relevant in-chat order card.
- Handle reconnection, current snapshots, stable event IDs and terminal statuses. Use accessible status announcements and close subscriptions when no longer needed.

**Acceptance criteria**

- [ ] A placed order automatically progresses on both its tracking page and chat card without refreshing.
- [ ] Cancellation shows the actual terminal state and later duplicate or delayed events do not regress it.
- [ ] Reopening or reconnecting restores the latest timeline while avoiding duplicate entries.
- [ ] Updates remain clear and usable on mobile and desktop, and assistive technologies receive meaningful status announcements.

### T23 — Deployment and live configuration

**Area:** Infrastructure / deployment  
**Dependencies:** T18, T20, T22  
**Read:** [requirements.md](requirements.md) §6–7, [ARCHITECTURE.md](ARCHITECTURE.md) §1, §12–13 and [database.md](database.md) §8–9.

**Build**

- Create the backend container and production start configuration. Provision the selected Python host, Vercel frontend and Supabase database/auth, using free-tier-compatible services where practical.
- Configure HTTPS, allowed origins, correct public API and MCP URLs, secrets, model settings, database migrations and seed deployment. Verify the public repo's creation date meets the challenge rule and its source is visible when the authorized repository is published.
- Update README with the actual live URL, environment setup, test token request and external MCP client connection details. Keep the service accessible through January 31, 2027. If paid reliability is needed, obtain approval for that spending separately.

**Acceptance criteria**

- [ ] The public web application loads without the developer's local process, and a new user can authenticate and connect to the seeded live backend.
- [ ] The live `/api/eval/token` contract works and the public `/mcp` endpoint accepts the returned bearer token in a real external client.
- [ ] Production chat and order streams operate correctly through hosting/proxy settings; app restart preserves catalog, carts, confirmations and orders.
- [ ] Secrets remain server-side. Database migrations and seed are reproducible and required environment settings are documented.
- [ ] The public repository meets the creation-time requirement, contains `README.md` and `ARCHITECTURE.md`, and the actual deployed URLs and normal configuration are documented.
- [ ] Availability/cold-start behavior has been checked against the required live testing experience and the chosen hosting can remain up for the requested period.

### T24 — Final live regression, evals, polish and submission preparation

**Area:** End-to-end QA / release  
**Dependencies:** T23  
**Read:** All four specification files, [requirements.md](requirements.md) §6–7, and actual baseline evaluation results.

**Build**

- Execute the full live user journey in a fresh browser and all eight tools against the deployed MCP endpoint. Re-run safety/ownership/approval, refresh/reconnect and lifecycle regressions.
- Re-run at least 25 supplied intents on the deployed system, targeting all 40. Investigate and fix reproducible failures, rerun affected checks and publish actual final results and observed limitations to README.
- Check desktop/mobile visual consistency, loading and empty states, accessibility and stream recovery. Correct release-blocking bugs and update architecture/database documentation to match the implemented code.
- Prepare the GitHub and live submission links, the three-line description and interview notes for confirmation security, clarification strategy and an evaluation failure/improvement.

**Acceptance criteria**

- [ ] M1–M6 pass against the deployed links. G1–G3 function as specified; any remaining defect or incomplete item is recorded accurately.
- [ ] No known release-blocking deterministic allergy, diet, approval, authentication, ownership or closed-restaurant violation remains after regression verification.
- [ ] The final live eval report includes at least 25 executed intents, task success, constraint violations, mean tool calls, latency, cost/availability and reproduction instructions, with honest limitations.
- [ ] Reviewer can use the public repository and live application independently. Review README/architecture links and required submission prerequisites.
- [ ] The visual experience matches the approved reference-inspired direction, and the core app is usable with touch, keyboard and a clean authenticated session.
- [ ] The submission package is ready by December 27, 2026, 11:59 PM IST, with the intended uptime through January 31, 2027. The user can review the package before submitting because links lock on submission.

## 4. Suggested sequence and milestone checkpoints

This is a proposed schedule for the remaining solo hackathon window. Adjust based on verified ticket progress, and protect time for external MCP and live deployment testing.

| Target | Tickets / milestone | Result |
|---|---|---|
| Dec 22 | T01–T06 | Runnable foundation, authenticated users/eval token, connected MCP and seeded catalog. |
| Dec 23 | T07–T13 | Discovery, safe cart, confirmation, orders, and all eight tools verified by a real client. |
| Dec 24 | T14–T17 | Working Genie conversation and complete visible checkout journey. |
| Dec 25 | T18–T22 | Real eval baseline and agreed persistent preference/streaming enhancements. |
| Dec 26 | T23 | Public deployed system and working judge interfaces. |
| Dec 26–27 | T24 | Final live tests, evaluation report, bug fixes, and project submission preparation. |

If a feature takes longer than expected, complete the mandatory ordering, safety, external MCP, evaluation and live deployment work first. Keep incomplete enhancements in `state.md` and carry their actual status into release verification. Use the final day as a submission buffer.

## 5. Project progress workflow

Maintain [state.md](state.md) as the handoff notebook for every implementation session. Start a new chat by using a prompt such as the following.

> Read `state.md` and `implementation-plan.md`. Read the specification files named in the next ticket. Continue from the recorded progress and implement that ticket through its real entry points. Verify its acceptance criteria, record the evidence and update `state.md` before ending the session.

Each implementation session follows the same cycle: select an unblocked ticket, mark it in progress, read the applicable specifications, implement and verify the complete slice, record evidence and remaining issues, and update the next recommended ticket. Finished tickets move to Completed only after their acceptance criteria pass.
