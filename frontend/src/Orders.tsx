import { useCallback, useEffect, useState } from "react";
import { Clock, CheckCircle2, Package, ShoppingBag } from "lucide-react";
import { api } from "./api";
import { Order, money } from "./types";
const stages = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];
const pretty = (s: string) =>
  s
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/^./, (c) => c.toUpperCase());
export function OrderCard({
  order,
  onOpen,
  onCancel,
}: {
  order: Order;
  onOpen?: () => void;
  onCancel?: () => void;
}) {
  const terminal = ["DELIVERED", "CANCELLED"].includes(order.status);
  return (
    <article className="order-card">
      <div className="order-head">
        <div className="order-icon">
          <Package />
        </div>
        <div>
          <strong>{order.restaurant_name}</strong>
          <p className="muted small">
            Order {order.order_id.slice(0, 8)} ·{" "}
            {new Date(order.placed_at).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}
          </p>
        </div>
        <span className="status-badge">{pretty(order.status)}</span>
      </div>
      <p>{order.items.map((i) => i.quantity + " × " + i.name).join(" · ")}</p>
      <div className="order-meta">
        <span>
          <Clock size={15} /> {order.eta_minutes} min estimate
        </span>
        <strong>{money(order.total)}</strong>
      </div>
      <div className="timeline">
        {stages.map((stage, index) => (
          <div
            key={stage}
            className={
              order.status !== "CANCELLED" &&
              stages.indexOf(order.status) >= index
                ? "reached"
                : ""
            }
          >
            <span>
              <CheckCircle2 size={14} />
            </span>
            <small>{pretty(stage)}</small>
          </div>
        ))}
      </div>
      {order.status === "CANCELLED" && (
        <p className="notice small">Order cancelled.</p>
      )}
      <div className="order-actions">
        {onOpen && (
          <button className="secondary" onClick={onOpen}>
            View order
          </button>
        )}
        {onCancel && !terminal && (
          <button className="text-button" onClick={onCancel}>
            Cancel order
          </button>
        )}
      </div>
    </article>
  );
}
export function Orders({
  token,
  updates,
  selectedId,
}: {
  token: string;
  updates: Record<string, Order>;
  selectedId?: string;
}) {
  const [orders, setOrders] = useState<Order[]>([]),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(true),
    [selected, setSelected] = useState<string | undefined>(selectedId);
  const refresh = useCallback(async () => {
    try {
      const data = await api<{ orders: Order[] }>("/api/orders", token);
      setOrders(data.orders);
      setError("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [token]);
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 5000);
    return () => clearInterval(timer);
  }, [refresh]);
  useEffect(() => {
    if (selectedId) setSelected(selectedId);
  }, [selectedId]);
  const combined = [
    ...orders.map((o) => {
      const pushed = updates[o.order_id];
      return pushed &&
        (pushed.timeline.at(-1)?.id || 0) >= (o.timeline.at(-1)?.id || 0)
        ? pushed
        : o;
    }),
    ...Object.values(updates).filter(
      (o) => !orders.some((x) => x.order_id === o.order_id),
    ),
  ];
  const data = selected
    ? combined.filter((o) => o.order_id === selected)
    : combined;
  async function cancel(o: Order) {
    if (!confirm("Cancel this simulated order?")) return;
    try {
      await api("/api/orders/" + o.order_id + "/cancel", token, {
        method: "POST",
      });
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <section className="orders-page">
      <p className="eyebrow">YOUR ORDERS</p>
      <h1>{selected ? "Order tracking" : "Your food journey"}</h1>
      {selected && (
        <button className="text-button" onClick={() => setSelected(undefined)}>
          ← All orders
        </button>
      )}
      {error && (
        <p role="alert" className="notice">
          {error}
        </p>
      )}
      {loading ? (
        <p className="muted">Loading orders…</p>
      ) : data.length ? (
        data.map((o) => (
          <OrderCard
            key={o.order_id}
            order={o}
            onOpen={selected ? undefined : () => setSelected(o.order_id)}
            onCancel={() => cancel(o)}
          />
        ))
      ) : (
        <div className="empty-cart">
          <ShoppingBag size={40} />
          <h3>No orders yet</h3>
          <p className="muted">Your confirmed meals will appear here.</p>
        </div>
      )}
    </section>
  );
}
