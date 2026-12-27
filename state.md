# Twiggy Genie — Project Progress

**Last updated:** December 27, 2026<br>
**Current milestone:** Production deployment verified. Final submission checks in progress.<br>
**Remaining:** T04 (password session), T15 (chat tracking and cancellation), T24 (final regression and submission).<br>
**Repository:** [imshreyanand/twiggy-genie](https://github.com/imshreyanand/twiggy-genie)  
**Local preview:** [http://127.0.0.1:5173](http://127.0.0.1:5173) while development services are running.

## Completed locally

- Implemented FastAPI commerce APIs, Supabase token verification, dedicated evaluator token issuance, PostgreSQL/SQLite persistence, migrations and idempotent catalog seeding.
- Implemented authenticated MCP Streamable HTTP with eight typed tools, guarded cart/checkout services, ownership, confirmation expiry/replay protection, second high-value approval and persisted simulated order lifecycle.
- Built the original responsive React interface with generated illustrative food photography, chat and tool trace, menu/eligibility details, live cart, confirmation, order history, preferences and live order updates.
- Ran the PostgreSQL suite with **18 passed**, including concurrent additions and confirmation placement. The SQLite suite had **16 passed, 2 skipped** (PostgreSQL-only row-lock tests). Verified the 12 app tables have row-level security, migrations match models, and PostgreSQL seeding is idempotent. The backend wheel builds successfully.
- Ran the actual local MCP SDK client through all eight tools and verified SSE status advancement and reconnection after cancellation.
- Browser-tested desktop/mobile ordering, profile persistence, disabled ineligible menu items, normal and high-value approval, history, cancellation, session restoration and favorite suggestions.
- Ran 40/40 organizer intents using the explicitly labeled deterministic local planner, with 0 observed constraint violations, 3.33 mean tool calls and 0.09 seconds mean latency. [Demo report](evals/results/demo-baseline.json).
- Ran all 40 intents on gemini-3.5-flash-lite. The first run had 30 valid passes, two failed checks and eight service errors. The runner counted errors 16, 20 and 34 as passes. Retrying only service errors brought the verified result to 38/40. Intent 4 offered dishes before clarification. Intent 5 lost the requested quantity of ten when selecting a substitute, so the ₹228 preview never triggered the second confirmation. [First run](evals/results/model-baseline.json) · [Retries](evals/results/model-retries.json)
- Fixed vague-meal clarification, explicit quantities and the distinction between saved budget and explicit spending limits. [Live Gemini retest](evals/results/gemini-clarification-quantity-retest.json) passed 4 and 5. The simulated alternative retained ten servings at ₹2,280 and required a second confirmation. The updated runner rejects service errors, missing initial model usage, incomplete streams and empty replies. All 40 demo intents passed with the revised runner.

## Ticket status

| Ticket | Task | Status / evidence |
|---|---|---|
| T01 | Backend and repository foundation | Complete locally — health, database, Alembic, dependency/test setup. |
| T02 | Frontend foundation and visual system | Complete locally — responsive browser check and production build. |
| T03 | User authentication, profile and evaluator token | Complete locally — fresh test tokens and normal-user signature/claim verification using test Supabase settings. |
| T04 | Signup, login and profile screens | In progress — implemented; demo/profile tested. The dedicated Supabase project is configured for hosted Auth. Hosted signup, email verification, first sign-in and saved profile verified. Fresh password sign-in, session restoration and logout pending. |
| T05 | Authenticated remote MCP transport | Complete locally — official MCP SDK HTTP client and invalid bearer checks. |
| T06 | Seed catalog, restaurant search and menus | Complete locally — 120/3,000 original IDs, idempotent PG seed, search/ETA tests. |
| T07 | Food discovery and recommendation components | Complete locally — browser-tested menu, images, discovery and ineligible dish display. |
| T08 | Safe cart management and edits | Complete locally — exact totals, isolation, restrictions, rollback and concurrent add tests. |
| T09 | Live cart panel and cart interactions | Complete locally — real cart and checkout state in browser; edits backed by tested API. |
| T10 | Order preview and transactional placement | Complete locally — expiry, staleness, ownership, replay, high-value and concurrent placement tests. |
| T11 | Order tracking, cancellation and simulator | Complete locally — transitions, cancellation, isolation and persistence checks. |
| T12 | Order history and tracking screens | Complete locally — browser history, details, cancellation and live status verified. |
| T13 | Full external MCP and safety integration check | Verified locally and on [public MCP](https://twiggy-genie-api-qeyu.onrender.com/mcp) with the official SDK. All eight tools passed. |
| T14 | LangGraph chat, discovery and multi-turn cart edits | Live verified — vague request clarified, serving count changed to two and retained on a milder replacement. |
| T15 | Agent approval, placement, tracking and cancellation | Production approval verified above ₹2,000. Keep conversational tracking and cancellation on the final regression checklist. |
| T16 | Genie chat interface and streaming tool trace | Complete locally — browser streaming and restored traces. |
| T17 | Checkout confirmation and order-in-chat experience | Complete locally — visible exact preview, both approval stages, order card and emptied cart. |
| T18 | Automated evaluation runner and baseline results | Verified live — [39/40 on the first attempt](evals/results/gemini-public-first.json), [40/40 after one retry](evals/results/gemini-public-retries.json). No observed constraint violations. |
| T19 | Preference memory from past orders | Complete locally — completed-order suggestion and opt-out/isolation tests. |
| T20 | Preference suggestions and settings | Complete locally — browser showed eligible prior-order favorite. |
| T21 | Live order event stream | Complete locally — HTTP SSE smoke delivered PLACED → ACCEPTED and reconnect returned CANCELLED. |
| T22 | Live order updates in chat and tracking | Complete locally — browser order statuses updated without manual refresh. |
| T23 | Deployment and live configuration | Verified on Render Free, Supabase Free (private schema, TLS session pooler) and Vercel Hobby. |
| T24 | Final live regression, evals, polish and submission preparation | In progress — local regression, lint, build, redacted demo report and README complete; public app and API verified. Final submission pending. |

## Known issues / external prerequisites

- Migrated all 12 app tables and the event sequence to a private Supabase schema. Verified 4,115 original rows, PostgreSQL regression tests (45 passed), new hosted writes, database readiness, MCP (8 tools), Gemini chat and SSE cancellation/reconnect. The original Render database expires January 25, 2027. Keep DATABASE_URL in Render secrets and preserve the database role search path.

- Verify a separate password sign-in after the confirmation-link session and check session restoration and sign-out.
- Keep the free Supabase project active through January 31, 2027. Free projects can pause after seven days of low activity. Check availability weekly. The Render source is a pre-migration snapshot only. Vercel uses direct uploads.
- The local demo planner is intentionally deterministic and has no real LLM latency/cost. It is labeled in the UI and eval report. Hosted submission results must identify the actual model and measured metrics.
- Original dataset has 430 zero-spice dishes and nine closed restaurants; these cases are supported and used as validation fixtures.

## Supabase Auth verification

- Hosted email/password Auth is enabled. The app uses the project URL and publishable key from ignored local environment files. Email confirmation is required.
- Verified public Auth settings and ES256 JWKS connectivity, real invalid-login rejection, and FastAPI rejection of missing and incorrectly signed bearer tokens. Tests with a generated ES256 key cover expiry, audience, issuer, key ID, per-account isolation and repeat login identity.
- Verified the provider’s signup, email confirmation and first sign-in timestamps. The local app has one normal user with a completed profile and its own cart. A fresh password login still needs verification in the app. Email confirmation stays enabled.

## Verification log

| Date (IST) | Milestone | Evidence / result |
|---|---|---|
| 2026-12-21 | Planning | Four specs, 24-ticket plan and progress tracker created. |
| 2026-12-22 | Dataset preflight | All 11 archive/data integrity checks passed. |
| 2026-12-22 | Backend | PostgreSQL migrations, idempotent seed, 18 tests passed. SQLite 16 passed, 2 expected skips. All 12 application tables enable RLS on PostgreSQL. Ruff lint passes. |
| 2026-12-22 | MCP + ordering | Official SDK client exercised all eight tools over actual HTTP. SSE delivered PLACED → ACCEPTED, and reconnection returned CANCELLED. |
| 2026-12-22 | Agent + evals | Demo-mode end-to-end flow passed 40/40 original intents with zero observed violations. Corrected missing named dish fallback in the 10-paneer-biryani Pune scenario. Actual provider eval remains pending. |
| 2026-12-22 | Frontend | Type check and production build passed. Desktop/mobile browser verified core flows and a separate ₹10,290 second-approval scenario, then cancellation. |
| 2026-12-22 | Release | Public repository created after challenge unlock and main branch pushed and verified. Initial source commit f618bbe. Deployment configuration and README ready for provider setup; provider dashboards require sign-in. |
| 2026-12-26 | Gemini | AI Studio showed Free tier with billing disabled. One live gemini-3.5-flash-lite planner request used 779 input and 41 output tokens. FastAPI reported gemini mode and a ready database after restart. |
| 2026-12-26 | Named dish regression | Reproduced missing and partial queries offline. After the fix, one live Gemini request through /api/chat for “Find vegetarian paneer tikka under ₹300.” sent “paneer tikka”, veg and ₹300 to MCP. The Mumbai test profile received six eligible Paneer Tikka Salad options at ₹270 each. Backend tests passed with 26 passes and two PostgreSQL-only skips. |
| 2026-12-26 | Public MCP | Official Streamable HTTP SDK discovered and executed all eight tools with a fresh evaluator profile. Missing token returned 401. Search returned seven restaurants. A ₹272 simulated Masala Dosa order was placed, tracked and cancelled. Follow-up checks confirmed CANCELLED and an empty cart. |
| 2026-12-26 | Hosted Gemini | gemini-3.5-flash-lite passed 39/40 on Render. Only intent 7 returned AGENT_ERROR. One retry passed. Both 4 and 5 passed first try. First-pass mean latency 5.426 s and mean tool calls 3.70. |
| 2026-12-27 | Gemini service recovery | Render deployed the bounded planner retries on Free. Reproduced a transient 503 with the SDK mock transport and verified a single cart edit and no premature placement. All 40 tests passed with PostgreSQL. Live intents 4, 5 and 7 passed, including the second approval. A milder substitute kept both servings. |
| 2026-12-27 | Dish photos | Matched 3,000 catalog entries to local WebP images and verified distinct dosa images within each restaurant. Live checks covered all six plate thumbnails, restaurant-menu previews and recommendations. |

## Next actions

1. Verify signup with an external email address, password login, refresh, and logout on the hosted app. Check the Supabase email sender and redirect settings.
2. Verify conversational order tracking and cancellation, then test a bonus feature on the public link.
3. Submit the public GitHub URL, live frontend URL and three-line summary by December 27, 2026, 11:59 PM IST.

## Reference files

- [Implementation plan and acceptance criteria](implementation-plan.md)
- [Product requirements](requirements.md)
- [Technical architecture](ARCHITECTURE.md)
- [Experience and design](design.md)
- [Database specification](database.md)

## Handoff instructions

Read this progress file and the corresponding ticket specifications before continuing. Implement or verify only a scoped ticket, exercise the real entry points, record evidence and update the status. Move a ticket to Complete only after its remaining acceptance criteria pass.
