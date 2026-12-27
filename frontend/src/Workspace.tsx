import { DeliveryCity, MenuSearch } from "./Discovery";
import { withPhotos, type PicturedDish } from "./dishPhotos";
import { useVoice, TimelyPicks } from "./GenieExtras";
import { useCallback, useEffect, useRef, useState, FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Sparkles,
  MessageCircle,
  ShoppingBag,
  Clock,
  UserRound,
  LogOut,
  Plus,
  Send,
  ChevronDown,
  ChevronRight,
  History,
  Check,
  AlertCircle,
  Menu,
  X,
} from "lucide-react";
import { api, ApiError, API, readEvents } from "./api";
import { Profile, ProfileForm } from "./Account";
import { Cart, Dish, Edit, Order, Preview, Restaurant, money } from "./types";
import { FoodStage, DishCard } from "./Food";
import { CartPanel } from "./CartPanel";
import { OrderCard, Orders } from "./Orders";

type ChatEvent = { type: string; data: any };
type Entry = { role: string; text?: string | null; event?: ChatEvent | null };
type Conversation = {
  id: string;
  title: string;
  updated_at: string;
  preview?: Preview | null;
};
type Action = "review" | "confirm" | "decline" | "add";

function normalizeEntries(entries: Entry[]): Entry[] {
  const result: Entry[] = [];
  for (const entry of entries) {
    if (entry.event?.type === "tool_finished") {
      const index = result
        .map(
          (item) =>
            item.event?.type === "tool_started" &&
            item.event.data.call_id === entry.event?.data.call_id,
        )
        .lastIndexOf(true);
      if (index >= 0) {
        result[index] = entry;
        continue;
      }
    }
    result.push(entry);
  }
  return result;
}
function EntryView({
  item,
  onSelect,
  onAdd,
  orders,
  onOrder,
  working,
}: {
  item: Entry;
  onSelect: (dish: Dish) => void;
  onAdd: (d: Dish) => void;
  orders: Record<string, Order>;
  onOrder: (id: string) => void;
  working: boolean;
}) {
  if (item.role === "user")
    return <div className="message user-message">{item.text}</div>;
  if (item.role === "assistant")
    return (
      <div className="assistant-wrap">
        <div className="mini-genie">
          <Sparkles size={16} />
        </div>
        <div className="message assistant-message">{item.text}</div>
      </div>
    );
  if (!item.event) return null;
  const { type, data } = item.event;
  if (type === "tool_started")
    return (
      <div className="tool-line">
        <span className="tool-pulse" />
        {data.label}…
      </div>
    );
  if (type === "tool_finished")
    return (
      <details className="tool-line">
        <summary>
          {data.ok ? <Check size={13} /> : <AlertCircle size={13} />}{" "}
          {data.label} {data.ok ? "completed" : "could not complete"}{" "}
          <ChevronDown size={12} />
        </summary>
        <p className="small muted">{data.tool}</p>
        {!data.ok && <p className="small">{data.result?.error?.message}</p>}
      </details>
    );
  if (type === "recommendations")
    return (
      <div className="recommendations">
        {withPhotos((data.dishes as Dish[]).slice(0, 6)).map((d) => (
          <DishCard
            key={d.id}
            dish={d}
            onSelect={onSelect}
            disabled={working}
            onAdd={onAdd}
          />
        ))}
      </div>
    );
  if (type === "order_preview")
    return (
      <div className="quote-note">
        <ShoppingBag size={17} />
        <span>
          {data.stage === "second"
            ? "Additional approval needed"
            : "Order preview ready"}
        </span>
        <strong>{money(data.total)}</strong>
      </div>
    );
  if (type === "order_placed" || type === "order_status") {
    const order: Order = orders[data.order_id] || data;
    return <OrderCard order={order} onOpen={() => onOrder(order.order_id)} />;
  }
  return null;
}
export default function Workspace({
  profile,
  token,
  onSaved,
  onSignOut,
}: {
  profile: Profile;
  token: string;
  onSaved: (p: Profile) => void;
  onSignOut: () => void;
}) {
  const navigate = useNavigate(),
    location = useLocation();
  const page = location.pathname.startsWith("/orders")
    ? "orders"
    : location.pathname === "/profile"
      ? "profile"
      : "genie";
  const [cart, setCart] = useState<Cart | null>(null),
    [loadingMenu, setLoadingMenu] = useState(true),
    [dishes, setDishes] = useState<Dish[]>([]),
    [selection, setSelection] = useState<PicturedDish | null>(null),
    [recommendations, setRecommendations] = useState<Dish[]>([]),
    [favorites, setFavorites] = useState<Dish[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]),
    [active, setActive] = useState<string | null>(null),
    [messages, setMessages] = useState<Entry[]>([]);
  const [draft, setDraft] = useState(""),
    [working, setWorking] = useState(false),
    [error, setError] = useState(""),
    [preview, setPreview] = useState<Preview | null>(null),
    [orders, setOrders] = useState<Record<string, Order>>({});
  const [showCart, setShowCart] = useState(false),
    [showHistory, setShowHistory] = useState(false),
    [aiMode, setAiMode] = useState("");
  const chatBottom = useRef<HTMLDivElement>(null),
    initial = useRef(true);
  const [hinglish, setHinglish] = useState(
    () => localStorage.getItem("genie-language") === "hi",
  );
  const voice = useVoice(hinglish, (text) =>
    setDraft((old) => [old.trim(), text].filter(Boolean).join(" ")),
  );
  const sharing = cart?.sharing_until;
  const [groupNotice, setGroupNotice] = useState("");
  const refreshCart = useCallback(async () => {
    const result = await api<Cart>("/api/cart", token);
    setCart(result);
    setPreview((old) => (old && old.revision === result.revision ? old : null));
  }, [token]);
  useEffect(() => {
    if (!sharing) {
      setGroupNotice("");
      return;
    }
    if (working) return;
    let live = true,
      fetching = false;
    async function poll() {
      if (fetching || document.hidden) return;
      fetching = true;
      try {
        const next = await api<Cart>("/api/cart", token);
        if (!live) return;
        if (next.revision !== cart?.revision) {
          setPreview(null);
          setGroupNotice(
            "Cart changed. Review the updated total before confirming.",
          );
        }
        if (next.revision !== cart?.revision || next.sharing_until !== sharing)
          setCart(next);
      } catch {
        if (live)
          setGroupNotice("Group updates paused. Refresh to check the cart.");
      } finally {
        fetching = false;
      }
    }
    const timer = setInterval(poll, 5000);
    document.addEventListener("visibilitychange", poll);
    return () => {
      live = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", poll);
    };
  }, [cart?.revision, sharing, token, working]);
  const refreshConversations = useCallback(async () => {
    const r = await api<{ conversations: Conversation[] }>(
      "/api/conversations",
      token,
    );
    setConversations(r.conversations);
  }, [token]);
  const refreshPreferences = useCallback(async () => {
    try {
      const r = await api<{ dishes: Dish[] }>("/api/preferences", token);
      setFavorites(r.dishes);
    } catch {
      /* Optional suggestions can be omitted during a transient failure. */
    }
  }, [token]);
  const restore = useCallback(
    async (id: string) => {
      try {
        setError("");
        const data = await api<Conversation & { messages: Entry[] }>(
          "/api/conversations/" + id,
          token,
        );
        setActive(id);
        setMessages(normalizeEntries(data.messages));
        setSelection(null);
        setRecommendations(
          data.messages
            .filter((e) => e.event?.type === "recommendations")
            .at(-1)?.event?.data.dishes || [],
        );
        setPreview(data.preview || null);
        setShowHistory(false);
        navigate("/chat/" + id);
      } catch (e) {
        // A saved link may belong to a previous account or an expired demo.
        if (e instanceof ApiError && e.code === "NOT_FOUND" && !active) {
          navigate("/", { replace: true });
          return;
        }
        setError((e as Error).message);
      }
    },
    [token, navigate, active],
  );
  useEffect(() => {
    api<{ ai_mode: string }>("/api/config")
      .then((r) => setAiMode(r.ai_mode))
      .catch(() => {});
  }, []);
  useEffect(() => {
    let live = true;
    refreshCart().catch((e) => setError(e.message));
    refreshConversations().catch((e) => setError(e.message));
    refreshPreferences();
    setSelection(null);
    const menuRequest = new AbortController();
    setLoadingMenu(true);
    setDishes([]);
    api<{ restaurants: Restaurant[] }>(
      "/api/restaurants?max_price=" + profile.budget + "&limit=5",
      token,
      { signal: menuRequest.signal },
    )
      .then((data) => {
        if (live) setDishes(data.restaurants.flatMap((r) => r.dishes));
      })
      .catch((e) => {
        if (live) setError(e.message);
      })
      .finally(() => {
        if (live) setLoadingMenu(false);
      });
    return () => {
      live = false;
      menuRequest.abort();
    };
  }, [
    refreshCart,
    refreshConversations,
    refreshPreferences,
    token,
    profile.profile_revision,
    profile.budget,
    profile.preference_memory_enabled,
  ]);
  useEffect(() => {
    if (initial.current) {
      initial.current = false;
      const match = location.pathname.match(/^\/chat\/([^/]+)$/);
      if (match) restore(match[1]);
    }
  }, [location.pathname, restore]);
  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;
    async function subscribe() {
      while (!cancelled) {
        try {
          const response = await fetch(API + "/api/orders/events", {
            headers: { Authorization: "Bearer " + token },
            signal: controller.signal,
          });
          await readEvents(response, (type, data) => {
            if (type === "order_status") {
              setOrders((old) => ({ ...old, [data.order_id]: data }));
              if (data.status === "DELIVERED") refreshPreferences();
            }
          });
        } catch {
          if (cancelled) return;
        }
        if (!cancelled) await new Promise((r) => setTimeout(r, 3000));
      }
    }
    subscribe();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [token, refreshPreferences]);
  useEffect(() => {
    if (messages.length > 0)
      chatBottom.current?.scrollIntoView({
        block: "nearest",
        behavior: "smooth",
      });
  }, [messages.length]);
  useEffect(() => {
    if (
      preview &&
      ((cart && preview.revision < cart.revision) ||
        preview.profile_revision !== profile.profile_revision)
    )
      setPreview(null);
  }, [cart?.revision, profile.profile_revision, preview]);
  function newChat() {
    if (working) return;
    setActive(null);
    setMessages([]);
    setPreview(null);
    setSelection(null);
    setRecommendations([]);
    setError("");
    navigate("/");
    setShowHistory(false);
  }
  function handleEvent(type: string, data: any) {
    if (type === "conversation") {
      setActive(data.conversation_id);
      navigate("/chat/" + data.conversation_id, { replace: true });
      return;
    }
    if (type === "assistant_delta") {
      setMessages((old) => {
        const last = old[old.length - 1];
        return last?.role === "assistant"
          ? [
              ...old.slice(0, -1),
              { ...last, text: (last.text || "") + data.text },
            ]
          : [...old, { role: "assistant", text: data.text }];
      });
      return;
    }
    if (type === "cart_updated") {
      setCart(data);
      setPreview((old) => (old && old.revision === data.revision ? old : null));
      return;
    }
    if (type === "order_preview") {
      setPreview(data);
    }
    if (type === "order_placed") {
      setPreview(null);
      setOrders((old) => ({ ...old, [data.order_id]: data }));
    }
    if (type === "order_status")
      setOrders((old) => ({ ...old, [data.order_id]: data }));
    if (type === "recommendations") {
      setSelection(null);
      setRecommendations(data.dishes);
    }
    if (type === "error") {
      setError(data.message);
      return;
    }
    if (type === "done") return;
    if (type === "tool_finished") {
      setMessages((old) => {
        const index = old
          .map(
            (item) =>
              item.event?.type === "tool_started" &&
              item.event.data.call_id === data.call_id,
          )
          .lastIndexOf(true);
        if (index < 0)
          return [...old, { role: "event", event: { type, data } }];
        return old.map((e, i) =>
          i === index ? { role: "event", event: { type, data } } : e,
        );
      });
      return;
    }
    setMessages((old) => [...old, { role: "event", event: { type, data } }]);
  }
  async function send(message: string, action?: Action, dish?: Dish) {
    if (working || voice.listening || (!message.trim() && !action)) return;
    voice.stop();
    voice.clear();
    setWorking(true);
    setError("");
    setDraft("");
    if (page !== "genie") navigate(active ? "/chat/" + active : "/");
    const label =
      message ||
      {
        add: "Add " + (dish?.name || "dish"),
        review: "Review order",
        confirm: "Confirm order",
        decline: "Cancel review",
      }[action!];
    setMessages((old) => [...old, { role: "user", text: label }]);
    try {
      const response = await fetch(API + "/api/chat", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + token,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          conversation_id: active,
          message,
          language: hinglish ? "hi" : undefined,
          action,
          dish_id: dish?.id,
        }),
      });
      let spoken = "";
      await readEvents(response, (kind, data) => {
        if (kind === "assistant_delta") spoken += data.text;
        handleEvent(kind, data);
      });
      voice.speakReply(spoken);
      await refreshCart();
      await refreshConversations();
    } catch (e) {
      setError((e as Error).message);
      await refreshCart().catch(() => {});
    } finally {
      setWorking(false);
    }
  }
  async function edit(body: Edit) {
    if (working) return;
    setWorking(true);
    setError("");
    try {
      const result = await api<Cart>("/api/cart/items", token, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setCart(result);
      setPreview(null);
    } catch (e) {
      // The server may have committed a quantity change before the network failed.
      if (e instanceof TypeError) {
        setPreview(null);
        setError(
          "Connection lost. Check the cart before trying the edit again.",
        );
        await refreshCart().catch(() =>
          setError("Reconnect and reload to verify your cart before ordering."),
        );
      } else setError((e as Error).message);
    } finally {
      setWorking(false);
    }
  }
  function previewDish(dish: Dish) {
    setSelection(dish);
    requestAnimationFrame(() =>
      document
        .querySelector(".food-stage")
        ?.scrollIntoView({ block: "nearest" }),
    );
  }
  function add(dish: Dish) {
    setSelection(dish);
    send("", "add", dish);
  }
  useEffect(() => {
    if (!showCart) return;
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowCart(false);
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [showCart]);
  function submit(e: FormEvent) {
    e.preventDefault();
    send(draft);
  }
  function openOrder(id: string) {
    navigate("/orders/" + id);
  }
  return (
    <div className="app-shell">
      <nav className="rail" aria-label="Main navigation">
        <button
          className="rail-brand"
          title="Twiggy Genie"
          onClick={() => navigate(active ? "/chat/" + active : "/")}
        >
          <Sparkles size={24} />
        </button>
        <div className="rail-links">
          <button
            title="Genie"
            aria-label="Genie"
            className={page === "genie" ? "rail-active" : ""}
            onClick={() => navigate(active ? "/chat/" + active : "/")}
          >
            <MessageCircle size={21} />
            <span>Genie</span>
          </button>
          <button
            title="Orders"
            aria-label="Orders"
            className={page === "orders" ? "rail-active" : ""}
            onClick={() => navigate("/orders")}
          >
            <Clock size={21} />
            <span>Orders</span>
          </button>
          <button
            title="Profile"
            aria-label="Profile"
            className={page === "profile" ? "rail-active" : ""}
            onClick={() => navigate("/profile")}
          >
            <UserRound size={21} />
            <span>Profile</span>
          </button>
        </div>
        <button
          className="rail-bottom"
          title="Sign out"
          aria-label="Sign out"
          onClick={onSignOut}
        >
          <LogOut size={20} />
        </button>
      </nav>
      <div className="main-shell">
        <header className="topbar">
          <div className="wordmark">
            <span>twiggy</span>
            <span className="wordmark-accent">genie</span>
          </div>
          <DeliveryCity
            profile={profile}
            token={token}
            cart={cart}
            busy={working}
            onSaved={(next) => {
              navigate("/", { replace: true });
              onSaved(next);
            }}
          />
          <div className="header-actions">
            {aiMode === "demo" && <span className="demo-label">Demo mode</span>}
            <button
              className="round-button"
              onClick={() => setShowHistory(!showHistory)}
              aria-label="Conversation history"
            >
              <History size={19} />
            </button>
            <button
              className="round-button mobile-cart"
              onClick={() => setShowCart(!showCart)}
              aria-label="Open cart"
            >
              <ShoppingBag size={19} />
              {cart?.items.length ? (
                <span className="cart-count">{cart.items.length}</span>
              ) : null}
            </button>
            <button
              className="avatar"
              title="Profile"
              onClick={() => navigate("/profile")}
            >
              {(profile.display_name || "G")[0].toUpperCase()}
            </button>
          </div>
        </header>
        {error && (
          <div className="app-alert" role="alert">
            {error}
            <button aria-label="Dismiss error" onClick={() => setError("")}>
              <X size={16} />
            </button>
          </div>
        )}
        {showHistory && (
          <div className="history-menu">
            <header>
              <strong>Conversations</strong>
              <button
                className="icon-add"
                aria-label="New conversation"
                onClick={newChat}
              >
                <Plus size={18} />
              </button>
            </header>
            {conversations.length === 0 ? (
              <p className="muted small">No conversations yet.</p>
            ) : (
              conversations.map((c) => (
                <button
                  key={c.id}
                  className={
                    "history-item " + (active === c.id ? "selected" : "")
                  }
                  onClick={() => restore(c.id)}
                  disabled={working}
                >
                  {c.title}
                  <ChevronRight size={14} />
                </button>
              ))
            )}
          </div>
        )}
        {page === "profile" ? (
          <div className="page-body">
            <ProfileForm
              profile={profile}
              token={token}
              onSaved={(p) => {
                onSaved(p);
                setPreview(null);
                setError("");
                navigate(active ? "/chat/" + active : "/");
              }}
            />
          </div>
        ) : page === "orders" ? (
          <div className="page-body">
            <Orders
              token={token}
              updates={orders}
              selectedId={location.pathname.split("/")[2]}
            />
          </div>
        ) : (
          <div className="workspace">
            <main className="chat-column">
              <div className="conversation-top">
                <div>
                  <p className="eyebrow">DISCOVER · ORDER · ENJOY</p>
                  <h2>
                    Hi
                    {profile.display_name
                      ? " " + profile.display_name
                      : " there"}
                    .
                  </h2>
                </div>
                <button
                  className="secondary new-chat"
                  onClick={newChat}
                  disabled={working}
                >
                  <Plus size={16} /> New chat
                </button>
              </div>
              <MenuSearch
                key={profile.profile_revision}
                city={profile.city || ""}
                token={token}
                busy={working}
                onSelect={previewDish}
                onAdd={add}
              >
                <FoodStage
                  loading={loadingMenu}
                  selection={selection}
                  onSelect={setSelection}
                  token={token}
                  dishes={recommendations.length ? recommendations : dishes}
                  onAdd={add}
                  onQuick={(q) => send(q)}
                />
              </MenuSearch>
              {favorites.length > 0 && messages.length === 0 && (
                <section className="favorite-strip">
                  <h3>Your usual?</h3>
                  {withPhotos(favorites.slice(0, 2)).map((d) => (
                    <DishCard
                      key={d.id}
                      dish={d}
                      onSelect={previewDish}
                      onAdd={add}
                      disabled={working}
                    />
                  ))}
                </section>
              )}
              <section className="conversation">
                <div className="conversation-label">
                  <Sparkles size={14} />
                  <span>GENIE CHAT</span>
                </div>
                {messages.length === 0 ? (
                  <div className="welcome-msg">
                    <p>
                      {hinglish
                        ? "Namaste! Aaj kya khane ka mann hai? Apna budget aur pasand batao."
                        : "Hi! I'm Genie. Tell me what you feel like eating, or pick a dish below."}
                    </p>
                    <TimelyPicks
                      key={profile.profile_revision}
                      token={token}
                      hi={hinglish}
                      working={working}
                      add={add}
                    />
                    <div className="quick-pills">
                      {(hinglish
                        ? [
                            "₹300 ke andar veg dikhao",
                            "Kuch kam teekha dikhao",
                            "Jain khana chahiye",
                          ]
                        : [
                            "Spicy under ₹300",
                            "Something Jain-friendly",
                            "A quick vegetarian meal",
                          ]
                      ).map((q) => (
                        <button
                          className="chip"
                          disabled={working}
                          key={q}
                          onClick={() => send(q)}
                        >
                          {q}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  messages.map((entry, index) => (
                    <EntryView
                      key={index}
                      item={entry}
                      onSelect={previewDish}
                      onAdd={add}
                      orders={orders}
                      onOrder={openOrder}
                      working={working}
                    />
                  ))
                )}
                {working && (
                  <div className="working">
                    <span className="tool-pulse" /> Genie is working on it…
                  </div>
                )}
                <div ref={chatBottom} />
              </section>
              <div className="voice-controls">
                <button
                  type="button"
                  className="language-switch"
                  aria-label="Hinglish mode"
                  aria-pressed={hinglish}
                  disabled={working || voice.listening}
                  onClick={() => {
                    localStorage.setItem(
                      "genie-language",
                      hinglish ? "en" : "hi",
                    );
                    setHinglish(!hinglish);
                    voice.clear();
                  }}
                >
                  English · <strong>Hinglish</strong>
                </button>
                {voice.speaker}
                <span role="status">{voice.notice}</span>
              </div>
              <form className="composer" onSubmit={submit}>
                {voice.micButton}
                <textarea
                  rows={1}
                  aria-label="Message Genie"
                  placeholder={
                    hinglish
                      ? "Jaise, ₹300 ke andar veg dikhao…"
                      : "Ask for a meal, change quantity, or track an order…"
                  }
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      send(draft);
                    }
                  }}
                />
                <button
                  className="send"
                  disabled={!draft.trim() || working || voice.listening}
                  aria-label="Send message"
                >
                  <Send size={20} />
                </button>
              </form>
              <p className="composer-note">
                Genie checks your preferences and always asks before ordering.
              </p>
            </main>
            <div className={"cart-column " + (showCart ? "show-cart" : "")}>
              <button
                className="mobile-close"
                onClick={() => setShowCart(false)}
                aria-label="Close cart"
              >
                <X size={20} />
              </button>
              {groupNotice && (
                <p className="notice small" role="status">
                  {groupNotice}
                </p>
              )}
              <CartPanel
                token={token}
                refresh={refreshCart}
                cart={cart}
                onEdit={edit}
                onReview={() => send("", "review")}
                loading={working}
                preview={preview}
                onApprove={() => send("", "confirm")}
                onDecline={() => send("", "decline")}
                approvalStage={preview?.stage || "first"}
              />
              {cart?.items.length ? (
                <button
                  className="text-button clear-cart"
                  onClick={() => {
                    if (confirm("Clear all items in your cart?"))
                      edit({ operation: "clear" });
                  }}
                >
                  Clear cart
                </button>
              ) : null}
              <div className="safety-note">
                <Check size={14} /> Diet and allergies checked on every cart
                update
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
