import { InviteFriends } from "./GroupOrder";
import { useEffect, useState } from "react";
import {
  ShoppingBag,
  Minus,
  Plus,
  Trash2,
  ArrowRight,
  Clock,
} from "lucide-react";
import { Cart, Edit, Preview, money } from "./types";
import { DishIcon } from "./Food";
export function CartPanel({
  token,
  refresh,
  cart,
  onEdit,
  onReview,
  loading,
  preview,
  onApprove,
  onDecline,
  approvalStage,
}: {
  token: string;
  refresh: () => Promise<void>;
  cart: Cart | null;
  onEdit: (edit: Edit) => void;
  onReview: () => void;
  loading: boolean;
  preview: Preview | null;
  onApprove: () => void;
  onDecline: () => void;
  approvalStage: string;
}) {
  const [clock, setClock] = useState(Date.now());
  useEffect(() => {
    if (!preview) return;
    setClock(Date.now());
    const timer = setInterval(() => setClock(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [preview]);
  const expired = preview && Date.parse(preview.expires_at) <= clock;
  return (
    <aside className="cart-panel">
      <header>
        <div>
          <p className="eyebrow">YOUR SELECTION</p>
          <h2>Your cart</h2>
        </div>
        <ShoppingBag size={22} />
      </header>
      {!cart?.items.length ? (
        <div className="empty-cart">
          <div className="bag-circle">
            <ShoppingBag strokeWidth={1.4} size={37} />
          </div>
          <h3>Something delicious awaits.</h3>
          <p className="muted small">
            Choose a dish or ask Genie to help you find your next meal.
          </p>
        </div>
      ) : (
        <>
          <p className="cart-restaurant">{cart.restaurant_name}</p>
          {typeof cart.constraints.max_total_paise === "number" && (
            <p className="muted small">
              Cart limit {money(cart.constraints.max_total_paise / 100)} ·
              Applies to guests too
            </p>
          )}
          <InviteFriends
            token={token}
            until={cart.sharing_until}
            refresh={refresh}
            disabled={loading}
          />
          <div className="cart-rows">
            {cart.items.map((i) => (
              <div className="cart-row" key={i.dish_id}>
                <DishIcon name={i.name} id={i.dish_id} />
                <div>
                  <strong>{i.name}</strong>
                  <p className="muted small">{money(i.unit_price)} each</p>
                  {i.reason && <p className="notice small">{i.reason}</p>}
                  <div className="quantity">
                    <button
                      disabled={loading}
                      aria-label={"Decrease " + i.name}
                      onClick={() =>
                        onEdit({
                          dish_id: i.dish_id,
                          operation: i.quantity === 1 ? "remove" : "set",
                          quantity: Math.max(1, i.quantity - 1),
                        })
                      }
                    >
                      <Minus size={13} />
                    </button>
                    <span>{i.quantity}</span>
                    <button
                      disabled={loading || i.quantity >= 100}
                      aria-label={"Increase " + i.name}
                      onClick={() =>
                        onEdit({
                          dish_id: i.dish_id,
                          operation: "set",
                          quantity: i.quantity + 1,
                        })
                      }
                    >
                      <Plus size={13} />
                    </button>
                    <button
                      className="remove"
                      disabled={loading}
                      aria-label={"Remove " + i.name}
                      onClick={() =>
                        onEdit({ dish_id: i.dish_id, operation: "remove" })
                      }
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
                <strong>{money(i.subtotal)}</strong>
              </div>
            ))}
          </div>
          {cart.warnings.map((w) => (
            <p key={w} className="notice small">
              {w}
            </p>
          ))}
          <div className="cart-summary">
            <p>
              <Clock size={17} /> Estimated delivery{" "}
              <span>{cart.eta_minutes} min</span>
            </p>
            <div className="total-row">
              <span>Total</span>
              <strong>{money(cart.total)}</strong>
            </div>
            {cart.eta_is_approximate && (
              <p className="muted small">Estimated from city centre</p>
            )}
          </div>
          {preview && !expired ? (
            <div className="review-box">
              <p className="eyebrow">
                {approvalStage === "second"
                  ? "SECOND APPROVAL REQUIRED"
                  : "ORDER REVIEW"}
              </p>
              <p className="small">
                {preview.address} · {preview.eta_minutes} min
              </p>
              <p className="muted small">
                Review expires in{" "}
                {Math.max(
                  0,
                  Math.ceil((Date.parse(preview.expires_at) - clock) / 1000),
                )}
                s
              </p>
              <p className="small">
                Quote total <strong>{money(preview.total)}</strong>
              </p>
              {preview.requires_high_value_confirmation && (
                <p className="notice small">
                  Order exceeds ₹2,000. Separate approval is required.
                </p>
              )}
              <button
                className="primary"
                disabled={loading}
                onClick={onApprove}
              >
                {approvalStage === "second" ? "Confirm again" : "Confirm order"}{" "}
                · {money(preview.total)}
              </button>
              <button
                className="text-button"
                disabled={loading}
                onClick={onDecline}
              >
                Cancel review
              </button>
            </div>
          ) : (
            <button
              className="primary wide"
              disabled={loading || !cart.eligible}
              onClick={onReview}
            >
              {expired ? "Review again" : "Review order"}{" "}
              <ArrowRight size={17} />
            </button>
          )}
        </>
      )}
    </aside>
  );
}
