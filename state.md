# Twiggy Genie — Project Progress

**Last updated:** December 22, 2026  
**Current milestone:** Local implementation and full demo regression verified.  
**Implementation tickets completed locally:** 18 / 24  
**Remaining:** Six tickets have implementation in place and await provider-backed or deployed verification.  
**Repository:** [imshreyanand/twiggy-genie](https://github.com/imshreyanand/twiggy-genie)  
**Local preview:** [http://127.0.0.1:5173](http://127.0.0.1:5173) while development services are running.

## Completed locally

- Implemented FastAPI commerce APIs, Supabase token verification, dedicated evaluator token issuance, PostgreSQL/SQLite persistence, migrations and idempotent catalog seeding.
- Implemented authenticated MCP Streamable HTTP with eight typed tools, guarded cart/checkout services, ownership, confirmation expiry/replay protection, second high-value approval and persisted simulated order lifecycle.
- Built the original responsive React interface with generated illustrative food photography, chat and tool trace, menu/eligibility details, live cart, confirmation, order history, preferences and live order updates.
- Ran the PostgreSQL suite with **18 passed**, including concurrent additions and confirmation placement. The SQLite suite had **16 passed, 2 skipped** (PostgreSQL-only row-lock tests). Verified the 12 app tables have row-level security, migrations match models, and PostgreSQL seeding is idempotent. The backend wheel builds successfully.
- Ran the actual local MCP SDK client through all eight tools and verified SSE status advancement and reconnection after cancellation.
- Browser-tested desktop/mobile ordering, profile persistence, disabled ineligible menu items, normal and high-value approval, history, cancellation, session restoration and favorite suggestions.
- Ran 40/40 organizer intents using the explicitly labeled deterministic local planner, with 0 observed constraint violations, 3.33 mean tool calls and 0.09 seconds mean latency. Real Gemini evaluation remains pending. [Demo report](evals/results/demo-baseline.json).

## Ticket status

| Ticket | Task | Status / evidence |
|---|---|---|
| T01 | Backend and repository foundation | Complete locally — health, database, Alembic, dependency/test setup. |
| T02 | Frontend foundation and visual system | Complete locally — responsive browser check and production build. |
| T03 | User authentication, profile and evaluator token | Complete locally — fresh test tokens and normal-user signature/claim verification using test Supabase settings. |
| T04 | Signup, login and profile screens | In progress — implemented; demo/profile tested. Actual Supabase signup/login/reset needs provider configuration. |
| T05 | Authenticated remote MCP transport | Complete locally — official MCP SDK HTTP client and invalid bearer checks. |
| T06 | Seed catalog, restaurant search and menus | Complete locally — 120/3,000 original IDs, idempotent PG seed, search/ETA tests. |
| T07 | Food discovery and recommendation components | Complete locally — browser-tested menu, images, discovery and ineligible dish display. |
| T08 | Safe cart management and edits | Complete locally — exact totals, isolation, restrictions, rollback and concurrent add tests. |
| T09 | Live cart panel and cart interactions | Complete locally — real cart and checkout state in browser; edits backed by tested API. |
| T10 | Order preview and transactional placement | Complete locally — expiry, staleness, ownership, replay, high-value and concurrent placement tests. |
| T11 | Order tracking, cancellation and simulator | Complete locally — transitions, cancellation, isolation and persistence checks. |
| T12 | Order history and tracking screens | Complete locally — browser history, details, cancellation and live status verified. |
| T13 | Full external MCP and safety integration check | Complete locally — all eight tools through the actual SDK at /mcp. |
| T14 | LangGraph chat, discovery and multi-turn cart edits | In progress — implemented and observed in local demo; Gemini adapter mock tested. Real LLM invocation needs API key. |
| T15 | Agent approval, placement, tracking and cancellation | In progress — implemented and demo approval/placement tests passed. Gemini-backed conversational verification remains. |
| T16 | Genie chat interface and streaming tool trace | Complete locally — browser streaming and restored traces. |
| T17 | Checkout confirmation and order-in-chat experience | Complete locally — visible exact preview, both approval stages, order card and emptied cart. |
| T18 | Automated evaluation runner and baseline results | In progress — all 40 demo intents passed; required real LLM run still needs key. |
| T19 | Preference memory from past orders | Complete locally — completed-order suggestion and opt-out/isolation tests. |
| T20 | Preference suggestions and settings | Complete locally — browser showed eligible prior-order favorite. |
| T21 | Live order event stream | Complete locally — HTTP SSE smoke delivered PLACED → ACCEPTED and reconnect returned CANCELLED. |
| T22 | Live order updates in chat and tracking | Complete locally — browser order statuses updated without manual refresh. |
| T23 | Deployment and live configuration | In progress — Docker/Render and Vercel configuration, public GitHub repo created and source pushed; cloud deployment needs provider accounts/settings. |
| T24 | Final live regression, evals, polish and submission preparation | In progress — local regression, lint, build, redacted demo report and README complete; public HTTPS verification, real model numbers and final links pending. |

## Known issues / external prerequisites

- Configure GOOGLE_API_KEY and a supported LLM_MODEL in backend .env for real Gemini behavior, then run the model evaluation without --allow-demo.
- Configure the real Supabase URL, database connection and frontend public Supabase credentials. Verify actual signup/login/reset as well as JWT verification, migrations and table permissions on the hosted database.
- Connect the public repository to a Python backend host (Render) and Vite frontend host (Vercel). Configure actual URLs, allowed origins, secrets and auth settings. Choose an uptime-compatible plan and verify the hosted app and MCP endpoint through January 31, 2027. The backend package builds successfully. Docker Desktop was not running during local checks, so a container build was not verified. Supabase, Google AI Studio, Render and Vercel showed sign-in screens during access checks.
- The local demo planner is intentionally deterministic and has no real LLM latency/cost. It is labeled in the UI and eval report. Hosted submission results must identify the actual model and measured metrics.
- Original dataset has 430 zero-spice dishes and nine closed restaurants; these cases are supported and used as validation fixtures.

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

## Next actions

1. Complete T04, T14 and T15 with configured Supabase and Gemini accounts.
2. Run T18's real-model evaluation and publish the actual results.
3. Complete T23's hosted deployment and T24's final live regression, verify links and prepare submission before December 27, 2026, 11:59 PM IST.

## Reference files

- [Implementation plan and acceptance criteria](implementation-plan.md)
- [Product requirements](requirements.md)
- [Technical architecture](ARCHITECTURE.md)
- [Experience and design](design.md)
- [Database specification](database.md)

## Handoff instructions

Read this progress file and the corresponding ticket specifications before continuing. Implement or verify only a scoped ticket, exercise the real entry points, record evidence and update the status. Move a ticket to Complete only after its remaining acceptance criteria pass.
