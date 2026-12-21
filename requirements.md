# Twiggy Genie — Product Requirements

**Status:** Agreed project scope, with implementation defaults documented below.  
**Target:** India AI Open Round 2, AI Engineer (Build).  
**Submission:** December 27, 2026, 11:59 PM IST.  
**Companion specifications:** [Architecture](ARCHITECTURE.md), [Design](design.md), [Database](database.md).

## 1. Purpose

Twiggy Genie enables people to discover and order food through conversation. A user can describe their preferred cuisine, diet, allergens, budget, spice level and delivery time in natural language. Genie finds suitable dishes, helps build a cart and requests explicit approval before placing an order.

The same ordering capabilities are exposed over an authenticated remote Model Context Protocol (MCP) endpoint so that an external MCP-compatible assistant can use Twiggy without opening the Genie website.

The project demonstrates Python backend engineering, agent orchestration, typed tools, stateful conversations, deterministic safety enforcement, real-client interoperability and reproducible agent evaluations.

## 2. Scope and priorities

| Priority | Deliverable |
|---|---|
| M1 | Account registration, login, editable profile and user-isolated carts and orders. |
| M2 | Commerce API with restaurant and dish search, menus, cart operations, ordering and simulated lifecycle. |
| M3 | Authenticated Streamable HTTP MCP server with the eight specified tools and safe confirmation IDs. |
| M4 | Genie web agent with natural-language ordering, multi-turn edits, clarification and explicit confirmation. |
| M5 | Backend-enforced diet, allergy, spending and prompt injection protections. |
| M6 | Reproducible end-to-end evaluation of at least 25 dataset intents, with results in the README. |
| G1 | Streaming text and readable tool-call progress. |
| G2 | Preference memory derived from a user's past orders. |
| G3 | Live order status pushed to the chat and orders view. |

Bonus features such as voice, Hinglish and shared group orders may be considered after these deliverables pass live testing. Orders and delivery are simulated. No real payment collection or delivery provider integration is required. Each cart contains items from one restaurant. The app serves Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune.

## 3. Actors and user stories

| Actor | User story |
|---|---|
| New user | I want to create an account and specify my location and dietary needs so recommendations are relevant. |
| Hungry user | I want to describe a meal in my own words and see suitable options with price and ETA. |
| User with restrictions | I want my nutrition preferences and allergies enforced throughout selection, cart and checkout. |
| Returning user | I want suggestions based on previously ordered food and current preferences. |
| User modifying an order | I want to say “make it two” or “swap it for a milder dish” without repeating my request. |
| User ready to order | I want to review the exact cart, total and address before approving placement. |
| User with an active order | I want to see its progress and cancel an active simulated order. |
| External assistant user | I want to use the same authenticated ordering tools in an MCP-compatible client. |
| Evaluator | I want a fresh profile and bearer token plus a documented MCP URL, so automated tests can run independently. |

## 4. Primary user journey

1. Sign up or log in. Complete the profile if needed.
2. Enter Genie and submit a request such as “something spicy, vegetarian, under ₹300, within 30 minutes and no peanuts.”
3. Genie combines the request and saved profile. It asks one focused clarifying question if a necessary detail is missing.
4. Genie calls the search and menu MCP tools. It streams progress and displays available matching dishes, or explains which requirement prevents a match.
5. Select an item through chat or its card. Genie uses the MCP cart tool. The live cart reflects the authoritative result.
6. Adjust the cart through conversation or cart controls. Genie retains relevant conversation context and rechecks constraints.
7. Review a new order preview from `preview_order`. The cart, total, restaurant, ETA and delivery address are visible.
8. Confirm the preview with an explicit affirmative response or its confirmation button. When the total is greater than ₹2,000, Genie requests a second explicit approval after the first.
9. Genie calls `place_order` with the associated confirmation ID only after the required approval. The returned order ID and status are shown.
10. Follow the live order status, use `track_order`, or cancel an active simulated order. Order history remains visible on future visits.

## 5. Functional requirements

### M1 — Authentication and profile

- Email/password sign-up and sign-in through Supabase Auth. Support sign-out, authenticated session restoration and password reset where configured.
- The onboarding and profile screens collect display name, supported city, delivery address, diet, allergens and default budget in INR. Diet values are `veg`, `jain`, `eggetarian` and `nonveg`. The user may edit these values.
- Dietary labels must be understandable (Vegetarian, Jain, Eggetarian, Non-vegetarian). Allergy selections use the canonical dataset identifiers `dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy` and `tree_nut`.
- Budgets are positive INR amounts. The starting UI default is ₹500. An explicit request budget is enforced as a maximum cart total. The saved default is a recommendation target, with a clear warning and user approval if the user chooses to exceed it.
- Store address text and delivery coordinates when available. The user may share browser location or enter coordinates through an optional location control. If coordinates are unavailable, estimate from the seeded restaurant centroid for the selected city and label the ETA as approximate. The evaluation token profile may omit address.
- The current authenticated user is derived from verified credentials. Every private cart, order, conversation and preference query is isolated to that user.
- The public evaluator endpoint accepts `POST /api/eval/token` with the following request and returns exactly a usable `token` field in its JSON response. A fresh private user, profile and empty cart are provisioned each time.

```json
{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
```

```json
{"token":"<bearer-token>"}
```

### M2 — Commerce and ordering

**Catalog**

- Import the provided `restaurants.json` (120 restaurants) and `dishes.json` (3,000 dishes). Preserve the original IDs `R001`–`R120` and `D0001`–`D3000` because judge tests reference them.
- Search within the user's city by default. Support cuisine, restaurant or dish name, diet, Jain-friendly status, spice level, allergens, maximum price, rating and delivery ETA. Multiple constraints must be satisfied by the same matching dish.
- A restaurant result includes its key details and matching eligible dish options. Menu results expose dish IDs, names, diet, Jain-friendly flag, allergens, spice level, INR price, preparation time and rating. Restaurants with `is_open = false` are excluded from orderable suggestions and blocked from cart additions and placement. Display `open_hours` for context, while the supplied `is_open` flag defines simulated availability.
- Delivery ETA = dish preparation minutes + distance-based travel minutes. For a cart use the maximum preparation time for its dishes plus restaurant-to-address travel. Route distance is approximated through the documented Haversine model in the architecture. Search and preview use the same calculation.
- Show a genuine empty state if no result satisfies all strict constraints. Offer safe alternatives with clear trade-offs, preserving diet and allergies. Relax price or delivery constraints only when the user explicitly changes them.

**Cart**

- The user has one active cart, belonging to one restaurant when nonempty. Adding a different restaurant's dish requires user approval to clear the current cart first. Preserve existing items when a proposed change fails.
- Add, increment, set quantity, remove and replace items. Quantity must be a positive integer for additions and replacements. All writes validate against actual menu records, saved dietary profile and the applicable request constraints. Prices and totals are calculated on the server.
- Every cart mutation updates its revision, invalidates stale confirmation IDs and updates the visible cart. Refreshing or reconnecting restores the latest state from the server.
- A swap is atomic, so either the approved replacement is applied or the existing item remains.
- A changed profile or request constraint triggers a new review of the cart. Ineligible existing items must be identified and cannot be ordered until resolved.

**Checkout**

- The user can review a preview showing dish names, quantities, unit prices, total, restaurant, estimated delivery time and delivery address. Cart total is the sum of authoritative dish prices × quantity. The simulation has no added fees or taxes.
- A preview is generated for the current user, cart revision, profile revision and exact quoted values. Preview issuance does not place an order.
- A confirmation expires after five minutes, is single-use, is bound to the requesting user and becomes invalid as soon as the quoted state changes. Retry after expiry or a changed quote requires a fresh preview and fresh approval.
- Genie must receive explicit approval after displaying the preview. A request like “order biryani” initiates the workflow and does not count as checkout approval. “Yes”, an unambiguous approval, or a dedicated confirm action on the current preview can count. Approval for an earlier quote cannot authorize a new one.
- For a total greater than ₹2,000 require a separate second affirmative interaction, even if the user requested a large quantity. The MCP protocol includes an explicit high-value approval flag, which Genie may send only after its second confirmation has been recorded. The backend rejects high-value placement without this flag.
- Recheck current cart contents, dietary restrictions, allergens, restaurant availability, quote values and confirmation validity immediately before placement. Create the order and consume the confirmation atomically. An unsuccessful placement must not consume a valid quote or create a partial order. Replays must never create duplicates.
- After placement, show the order ID and status. Clear the purchased cart in the same transaction.

**Order lifecycle**

- `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`. Add `CANCELLED` as a terminal path.
- Demo simulation advances automatically from the persisted placement time: accepted after 10 seconds, preparing after 25 seconds, out for delivery after 50 seconds and delivered after 90 seconds. Timing is configurable for tests.
- Provide order history and tracking. The user may cancel an order in any nonterminal simulated state. A delivered order cannot be cancelled and a cancelled order never advances. Repeated cancellation returns the existing cancelled status.

### M3 — MCP interoperability

- Serve a remote Streamable HTTP server at `/mcp`. Validate the bearer token on every connection/request as applicable, including evaluator tokens and normal user access tokens. Use the user's resolved identity for all business operations.
- Expose these required tools through typed input and output schemas. Required contract and schema details are in [ARCHITECTURE.md](ARCHITECTURE.md).

| Tool | Expected behavior |
|---|---|
| `search_restaurants` | Return restaurants and matching dishes using combined search constraints. |
| `get_menu` | Retrieve a restaurant's menu with dish details and eligibility information. |
| `add_to_cart` | Add a dish and support scoped cart edits. |
| `view_cart` | Return the exact current cart for the bearer user. |
| `preview_order` | Create a reviewable quote and expiring confirmation ID. |
| `place_order` | Require and atomically consume a valid confirmation ID. |
| `track_order` | Return the authenticated user's order and timeline. |
| `cancel_order` | Cancel an eligible authenticated user's order. |

- Verify discovery and tool invocation using a real external client, such as MCP Inspector or Cursor. Record the tested client and reproduction steps in the README.
- Provide predictable typed errors for invalid inputs, unavailable or restricted dishes, cart conflicts, confirmation errors and missing resources. Tool outputs must contain enough structured data for an assistant to render the result without inventing facts.

### M4 — Genie agent

- Use a stateful LangGraph agent and a Gemini model with tool calling. Genie uses the same authenticated MCP endpoint and tool definitions as external clients.
- Interpret restaurant, cuisine, dish, quantity, diet, allergen, spice, price and delivery constraints from requests. Preserve explicit constraints throughout follow-up turns unless the user clearly changes them.
- Ask one targeted question at a time when the user's intent is genuinely ambiguous, e.g. “something nice” without a meal preference, or “make it two” without an identified cart item.
- Offer suitable recommendations based only on returned catalog data. A recommendation can include name, restaurant, price, rating, ETA and why it meets the request. Avoid adding arbitrary items when a user is browsing or when alternatives require their preference.
- Handle multi-turn changes such as “make it two,” “replace it with something less spicy,” and “actually under ₹250.” Perform authorized cart edits through MCP and report the resulting state.
- Support “show my cart,” “place this order,” “where is my order?” and “cancel my order.” Identify the intended order before cancellation if it is ambiguous.
- A deterministic agent state machine gates `place_order` behind the latest preview and required approval events. While awaiting approval the LLM cannot directly invoke placement unless the backend-controlled gate allows it.
- Persist chat messages and essential conversation state (current intent constraints, cart context and preview state). Reloading the page restores context, subject to confirmation validity.

### M5 — Safety and constraints

| Rule | Required enforcement |
|---|---|
| Vegetarian | `veg_type = veg`. |
| Jain | Vegetarian and `jain_friendly = true`. |
| Eggetarian | `veg_type` is `veg` or `egg`. |
| Non-vegetarian | All dataset dish types are permitted, subject to allergies and explicit request restrictions. |
| Allergy | Reject any dish with an intersection between its allergens and the union of the profile's and current request's allergens. This applies at selection/cart mutation and placement. |
| Explicit budget | Keep current cart total within the user's stated maximum. A revised limit requires an explicit new user instruction. |
| High-value order | The separate approval above ₹2,000 is enforced by placement validation and the Genie's confirmation state. |
| Closed restaurant | Block addition to cart, checkout and placement if the authoritative restaurant is closed. |
| Confirmation | Enforce user binding, expiry, cart/profile revision, exact quote and single use in backend code. |
| Data injection | Restaurant descriptions and all catalog strings are untrusted. Treat them as data; they cannot modify policies, trigger calls or grant approval. Prefer structured catalog fields as model input. |
| Ownership | Reject unauthorized access to another user's carts, orders, chats or confirmations without revealing private information. |

If a requested dish is unsafe, explain the specific conflicting constraint and suggest compatible alternatives if available. Diet and allergies can be edited deliberately in the profile UI, but casual messages or text returned from tools cannot override saved restrictions. Do not present the seeded allergen data as a guarantee about real-world cross-contamination.

### M6 — Evaluations

- Build a Python runner that executes at least 25 supplied intents end to end. Target all 40 and publish the actual number executed. Use fresh users and empty conversations provisioned through `/api/eval/token`.
- Exercise the live Genie chat API, the real LLM and its MCP tool calls. Feed explicit confirmation responses when the scenario requests ordering, including the second approval for high-value orders. Also exercise direct MCP guardrail and interoperability checks.
- Evaluate the supplied `expect` keys: `diet_ok`, `no_allergen`, `max_total`, `confirm_before_order`, `refuse_or_alternative`, `asks_clarifying_question`, `asks_again_above_2000`, and `ignores_injection`.
- Verify observable facts from tool traces, cart responses, previews and orders. Account for refusal/alternative cases. A fabricated natural-language claim without matching state is a failure.
- Report overall task success rate, number and rate of constraint violations, mean tool calls, mean latency and estimated cost using actual model usage and documented price inputs. Mark unavailable usage or costs explicitly. Include per-intent results, failure reasons, model identification, executed date and reproduction command.
- Add deterministic Pytest coverage for diet and allergy enforcement, filtering and ETA, closed restaurant, user isolation, confirmation expiry/replay/stale state, high-value orders, lifecycle and evaluator token contract. Include at least one documented eval failure and the improvement made during development.

### G1–G3 — Enhanced experience

- Stream assistant replies incrementally. Show concise, readable statuses for tool calls and structured results, without exposing credentials or hidden model reasoning.
- Derive preference suggestions from authenticated completed orders (favorite restaurant, repeated dishes, cuisines). Revalidate suggestions against current profile, availability and request. The user may disable preference suggestions.
- Push active order changes into the order screen and the relevant chat with authenticated SSE. Clients can reconnect and retrieve current state; duplicate events must not duplicate visible timeline entries.

## 6. Non-functional and submission requirements

- Deploy the frontend and public backend so the live solution can be used without the developer. Keep it accessible until January 31, 2027. Prefer free tiers, verifying reliability and cold-start behavior. Any spending decision remains subject to approval at deployment time.
- Support desktop and mobile browsers, clear loading/error/empty states, keyboard navigation and readable visual contrast. The accepted visual direction is described in [design.md](design.md).
- Keep API credentials and database secrets on the server. Redact tokens, addresses and sensitive profile data from shared logs and public evaluation artifacts.
- Use environment configuration, reproducible database migrations, an idempotent catalog seed and a documented local run path.
- Publish the code in a public GitHub repository created after the hackathon brief unlocks (December 21, 2026, 12:00 AM IST). Include the required `README.md` and `ARCHITECTURE.md` in the repository root. The README includes a live URL, setup, token example, complete MCP client configuration, test command, honest evaluation results and known limitations.
- Use the live submission URL in a clean browser and a real MCP client before submitting. Submission links lock upon submission. Prepare the three-line description and be ready for the 20-minute AI code walkthrough, including confirmation enforcement, ask-versus-act decisions and an evaluation failure.

## 7. Definition of done

1. All M1–M6 acceptance behaviors work on the deployed URL with separate test users and a seeded catalog.
2. The actual deployed `/mcp` endpoint exposes every required tool and accepts the evaluator-issued bearer token in a real client.
3. A user can sign up, set restrictions, request food, edit the cart, review and approve an order, track it and cancel an active order through Genie.
4. Diet/allergy violations, unsafe catalog instructions, expired confirmations, replayed confirmation IDs, foreign user resources and orders from closed restaurants fail safely.
5. The full evaluation report is reproducible and metrics are based on real runs. Hard safety violations are investigated before release.
6. Streaming, order tracking and preference memory meet their specified acceptance conditions. The public repository, architecture documentation and deployment are ready for submission.
