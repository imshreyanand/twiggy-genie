# Twiggy Genie — Experience and Visual Design

**Visual direction:** An original smart-kitchen-inspired interface.  
**Reference:** [Smart Kitchen app/web design UI by Rafikul Islam, shared by the user on Pinterest](https://in.pinterest.com/pin/667799451014009070/).  
**Related:** [Requirements](requirements.md), [Architecture](ARCHITECTURE.md), [Database](database.md).

## 1. Design intent

The reference has a quiet, minimalist kitchen aesthetic: a prominent overhead photograph of a plated dish, a large neutral background with soft curved color shapes, a compact row of round dish thumbnails, a floating information panel and smooth transitions between dishes. Bring those visual qualities into an original interface built for conversational food discovery and responsible ordering.

Genie should feel like a calm, intelligent personal dining assistant. The key interaction is a broad composition of beautiful food, helpful chat and a practical cart. Keep essential status, price, dietary information, allergy constraints and confirmation actions clear. Use original typography, layout, graphics, photography and a Twiggy Genie visual identity.

## 2. Visual system

The following tokens are implementation defaults informed by the reference. Validate contrast on the actual components and adjust during implementation if needed.

| Token | Suggested value | Use |
|---|---|---|
| Background | `#F3F3F0` | Airy, light-neutral workspace. |
| Surface | `#FFFFFF` | Cart, chat bubbles, menus and forms. |
| Surface muted | `#E8E9E5` | Quiet section backgrounds, skeletons. |
| Ink | `#212722` | Headlines and essential primary text. |
| Muted ink | `#626A62` | Metadata, timestamps and secondary text. |
| Primary | `#28483E` | Deep forest-teal actions and focus. |
| Accent sage | `#DCE6D8` | Food stage curves, chips and selected backgrounds. |
| Accent sand | `#E9DDCF` | Soft neutral shapes and occasional image accents. |
| Accent lilac | `#E6E2EC` | Optional contextual variation in discovery. |
| Border | `#DDE0DA` | Dividers and subtle surface boundaries. |
| Success | `#275D3D` | Compatible dishes, successful updates and status. |
| Danger | `#9D382F` | Allergy conflicts, unavailable items and errors. |

- **Type:** Use a clean, legible contemporary sans such as DM Sans or Instrument Sans. Choose one family for clear app-wide hierarchy. Section titles 24–34 px desktop, main discovery headline 32–44 px, body 14–16 px, metadata 12–13 px. Use tabular numerals for totals and ETAs where possible.
- **Spacing:** Use a consistent 4/8 px scale, generous 24–32 px desktop surface padding and 16 px mobile padding. Leave breathing room around the dish stage.
- **Surfaces:** Favor low-contrast borders, 16–24 px rounded corners and subtle shadows. The primary cart surface may feel like a floating panel. Use frosted-style translucency selectively where legibility is maintained.
- **Imagery:** Use realistic overhead food photography with consistent crop, scale, lighting and subtle shadows. Circular plate crops and abstract curves are key visual cues. Match the image to the dish or honestly represent its cuisine/category. The challenge data has no photos, so use curated properly licensed or generated illustrative images and a polished fallback for dishes without appropriate photography. All catalog facts come from the dataset, even when a photo is illustrative.
- **Icons:** Keep the style consistent with simple recognizable navigation, send, cart, plus/minus, close, location and tracking icons. Give icon-only controls accessible names.
- **Motion:** Food selection changes use a subtle slide/crossfade and scale transition, approximately 200–350 ms. A cart update is immediate with restrained feedback. Preserve stable controls and avoid motion that causes layout shifts. Respect reduced-motion preferences.

## 3. Key screens and navigation

| Screen | Route | Purpose |
|---|---|---|
| Sign in / sign up | `/auth` | Authenticate and access the experience. |
| Profile onboarding | `/onboarding` | Capture city, address and safety/preferences. |
| Genie | `/` or `/chat/:id` | Food discovery, conversation, structured results and live cart. |
| Order history | `/orders` | Previous and active orders. |
| Order detail | `/orders/:id` | Status, items, ETA, timeline and cancellation. |
| Settings / profile | `/profile` | Update location, preferences, budget and account state. |

Authenticated navigation uses a compact rail or top-level menu with Genie, Orders and Profile. Show the user's delivery city/address label and a clear cart entry point. Chat history/new conversation controls are available within the Genie workspace. An external MCP experience is documented in README; the main consumer UI does not need technical configuration controls.

## 4. Genie desktop workspace

On wide screens use a three-part layout with a slim navigation area, a generous central conversation and food discovery area, and a right-hand cart/preview surface. A typical layout at 1440 px is a 64–76 px navigation rail, a flexible center column, and a 340–380 px side panel. The header carries location and profile. All primary controls remain visible without relying on hover.

```text
+---------------------------------------------------------------------+
| Twiggy Genie                     Deliver to Bengaluru     Profile   |
+------+--------------------------------------+-----------------------+
|      | Discover                             | Your cart             |
| Genie|       soft curved backdrop           |                       |
|      |      [ prominent photographed        | Restaurant            |
| Orders     plate of recommended dish ]      | Dish       − 1 +      |
|      |                                      | Price                 |
|Profile     Dish name · ₹ · ETA · diet       |                       |
|      |       [Choose this dish]             | Estimated delivery    |
|      |   (dish) (dish) (dish) (dish)         | Total                 |
|      |--------------------------------------|                       |
|      | Conversation                         | [Review order]        |
|      | You: Something spicy under ₹300      |                       |
|      | Genie: Matching results ...          |                       |
|      | [Searching ✓] [Checked menu ✓]       |                       |
|      |                                      |                       |
|      | [ Ask Genie about your meal...  Send]|                       |
+------+--------------------------------------+-----------------------+
```

The illustration describes the information hierarchy, not fixed art dimensions. Before the first message, show an inviting dish-stage visual and a concise conversational prompt, optionally two or three meaningful quick-start actions that submit useful requests. After a conversation begins, allow structured recommendation cards to appear inside the relevant assistant turn. The selected recommendation can populate a compact feature stage. The composer stays within reach and scrolling preserves the user's reading position.

### Food stage and dish discovery

- Use one outstanding overhead dish image at a time, resting on a neutral canvas with a large offset curved shape or arc. Pair it with the matching dish name, restaurant, price, ETA and key dietary badges. A compact horizontal strip of thumbnails provides alternative matching dishes.
- Clicking a thumbnail changes the selected image and associated facts. Smoothly transition between states while maintaining an accessible selected label and keyboard control. A reachable card action adds the selected eligible item or sends the equivalent action to Genie.
- When more results exist, present scrollable horizontally arranged cards or a responsive grid without obscuring the conversation. Ratings, allergens, spice and ETA must be succinct and derived from the catalog. An available dish card includes an explicit action. Mark ineligible menu dishes with a reason and a disabled add action.
- Use a weathered or photographic kitchen mood only as atmosphere if additional imagery is needed, keeping the primary workspace uncluttered. Do not add decorative fake ratings, price claims or filler labels.

### Conversation

- User messages align differently from Genie responses. Avoid overly dense bubble decoration. Genie may stream text accompanied by expandable tool progress and structured dish or order components.
- Accessible composer supports Enter to send and Shift+Enter for a newline. The send action is disabled for an empty draft or concurrent turn where required. Display a stop/retry affordance only if supported by actual backend behavior and reconcile state after uncertain mutations.
- Present meaningful labels such as “Searching restaurants,” “Checking menu,” “Updating cart,” and “Preparing order preview.” Tool error status includes a useful short explanation and recovery where possible. Show a compact, optionally expandable trace to satisfy the hackathon's visibility requirement. The interface never exposes model internals or bearer credentials.
- Show clarification as a focused question. Suggestions may be selectable buttons if appropriate, but the user can always type an answer. If no safe dish is available, explain the applicable constraint and provide only compatible alternatives or ask whether a flexible preference can change.

### Live cart and confirmation panel

- Present the current restaurant, cart rows with small visual identifiers, dish names, prices, quantity plus/minus controls, remove controls, live total and estimated delivery.
- Clear and replace actions must explain any cart conflict and request approval before deleting an existing restaurant's cart. Show the authoritative updated total after every mutation. Changing quantities or the profile resets stale review controls.
- Empty cart state has an understandable heading and a next action to choose food. It does not imply an order exists.
- The “Review order” action initiates `preview_order`. Show the actual returned item list, quantities, subtotal (= total), INR currency, delivery address, ETA and expiration indicator. If the saved default budget is exceeded, show a visible warning with the exact amount.
- An explicit confirmation button and chat approval both reference the same currently displayed quote. Label the button “Confirm order · ₹{total}”. For a high-value order show a separate follow-up review with the required second action, clearly indicating the total above ₹2,000. If a quote expires, show “Preview expired” and a review-again action; disable stale confirmation controls.
- The panel reflects request state: loading, mutation completed, error, preview active, extra approval required, placement in progress and placed order. Do not optimistically show a completed order before the authoritative `order_placed` response arrives.

## 5. Other screen details

### Authentication

Use a visually balanced, narrow form with sign-in/sign-up controls, email and password fields, appropriate validation, password visibility and account-mode switch. Use a supporting original food image or curved neutral visual on larger screens if helpful. Display backend auth errors clearly and avoid leaking which accounts exist where the auth provider restricts that information. A successful new login leads to profile onboarding if the profile is incomplete.

### Profile and onboarding

Organize into location, dietary preferences, allergies and budget. Present diet choices as accessible mutually exclusive options; allergy choices as multi-select chips with readable labels; city selection limited to the supported six cities. Use an actual address field, and offer optional location permission or coordinate selection. Clearly mark approximate ETA if only a city reference is available. Show a default budget in rupees and a preference memory toggle. Save changes through validated profile endpoints and flag any unsuitable current cart items. Profile edits are deliberate, including dietary or allergy changes.

### Order history and tracking

Show the most recent order first, with order ID, restaurant, item summary, total, placed timestamp and status. Active orders show a chronological timeline from Placed to Delivered and update as server events arrive. Cancelled orders show their terminal status clearly. A cancellation action confirms the intended active order and shows the resulting status after the service succeeds. The demo tracker indicates simulated delivery status and uses an estimated ETA, without a fabricated GPS map.

Within a chat, insert a compact order tracking card after successful placement. It links to the order detail and updates when the authenticated order stream advances. If the user reconnects, render the latest snapshot and timeline from the backend. Completed-order history can inform an unobtrusive “Order your usual?” suggestion, subject to current safety and availability.

## 6. Responsive layout

| Viewport | Behavior |
|---|---|
| Desktop, 1200 px and wider | Persistent navigation rail, broad discovery/chat region and right-side live cart. |
| Medium, 768–1199 px | Header navigation, full main chat region, collapsible or narrower cart panel. Use an accessible drawer if width is tight. |
| Mobile, below 768 px | Single column, compact location header, responsive food stage, chat and persistent composer. Cart opens as an accessible sheet or full-screen view. Bottom navigation may provide Genie, Cart, Orders and Profile. |

Support touch and keyboard interaction. Make tap targets at least approximately 44 px for critical controls. Do not hide order approval or mandatory warnings behind hover. Avoid horizontal scrolling except an intentional dish-thumbnail carousel. Ensure the composer and cart controls remain reachable when the mobile keyboard is open.

## 7. State, accessibility and data integrity

| State | Required treatment |
|---|---|
| Initial profile | Focus on the first incomplete section. Provide descriptive validation attached to the corresponding field. |
| Loading catalog / thinking | Skeleton or quiet progress, with real status labels during tool calls. |
| Empty results | Clear explanation of active constraints and an appropriate recovery action. |
| Allergy/diet conflict | Explicit reason with text and icon and an unavailable add/checkout action. |
| Cart revalidation | Highlight the changed or unsafe item and invite a safe replacement or removal. |
| Authentication expired | Prompt session refresh/sign-in without losing the draft where practical. |
| Network interruption | Show a retry/restore affordance; fetch authoritative state before retrying writes. |
| MCP/LLM failure | Show a concise service message. The user must not see a fabricated action result. |
| Confirmation pending | Display exact cart and total with the current approval stage. |
| Confirmation expired/stale | Remove stale approval action and offer fresh review. |
| Order placed | Show confirmed order ID and active timeline. |
| Cancellation | Show terminal status only after cancellation is returned by the server. |

Use semantic headings, predictable focus order, a visible focus ring, label/input associations and screen-reader names for icon controls. Announce critical cart and order state changes through appropriate live regions without flooding the screen reader with every streamed token. Use text and icons in addition to color to convey diet or errors. Modal/dialog focus is trapped and restored on close. Honor reduced motion and verify text/background contrast.

The UI displays values from the server (item IDs, food metadata, eligibility, prices, quantities, totals, ETA, quote and order status). Client state supports presentation and responsiveness. Server responses determine final outcomes and policy decisions.

## 8. Design acceptance checklist

- The experience visually evokes the Pinterest reference through original overhead food imagery, muted colors, an expressive curved food stage, dish thumbnails, restrained panels and smooth dish transitions.
- Chat, real MCP tool traces, dish selections, safety messages and live cart are easy to locate and operate.
- Every checkout requires a readable preview with explicit approval, and any additional high-value approval is visibly distinct.
- Profile, search, cart, order history and tracking remain usable on desktop and mobile, with an accessible responsive layout and no clipped controls.
- The visual identity is consistent across screens and images are appropriate and legally usable. Missing photos have intentional fallbacks.
- Loading, empty, conflict, expired quote and network recovery states preserve clarity. The displayed data matches the authoritative backend response.
