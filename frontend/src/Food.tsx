import { useState, useEffect, useRef } from "react";
import {
  Clock,
  Star,
  Leaf,
  Plus,
  Utensils,
  Flame,
  ArrowRight,
  X,
} from "lucide-react";
import { Dish, money, Restaurant } from "./types";
import { api } from "./api";
export function DishIcon({ dish, name }: { dish?: Dish; name?: string }) {
  const text = dish?.name || name || "";
  return text.toLowerCase().includes("dosa") ? (
    <img
      className="dish-icon"
      src="/images/dosa-hero.png"
      alt="Illustrative masala dosa"
    />
  ) : (
    <div className="dish-icon dish-placeholder" aria-hidden>
      <Utensils size={20} strokeWidth={1.6} />
    </div>
  );
}
export function DishCard({
  dish,
  onAdd,
  disabled = false,
}: {
  dish: Dish;
  onAdd: (d: Dish) => void;
  disabled?: boolean;
}) {
  return (
    <article className="dish-card">
      <DishIcon dish={dish} />
      <div className="dish-info">
        <strong>{dish.name}</strong>
        <span className="muted small">{dish.restaurant_name}</span>
        <div className="dish-facts">
          <span>
            <Clock size={12} />
            {dish.eta_minutes} min
          </span>
          <span>
            <Star size={12} />
            {dish.rating.toFixed(1)}
          </span>
          <span className={dish.veg_type === "veg" ? "veg-dot" : "nonveg-dot"}>
            {dish.jain_friendly ? "Jain" : dish.veg_type}
          </span>
        </div>
        {dish.reason && <small className="notice">{dish.reason}</small>}
      </div>
      <div className="dish-action">
        <strong>{money(dish.price)}</strong>
        <button
          className="icon-add"
          disabled={disabled || !dish.eligible}
          aria-label={"Add " + dish.name}
          onClick={() => onAdd(dish)}
        >
          <Plus size={17} />
        </button>
      </div>
    </article>
  );
}
export function FoodStage({
  dishes,
  onAdd,
  onQuick,
  token,
}: {
  dishes: Dish[];
  onAdd: (d: Dish) => void;
  onQuick: (q: string) => void;
  token: string;
}) {
  const [selectedId, setSelectedId] = useState<string | undefined>();
  const selected = dishes.find((d) => d.id === selectedId) || dishes[0];
  const [menuId, setMenuId] = useState<string | null>(null);
  return (
    <>
      <section className="food-stage">
        <div className="stage-copy">
          <p className="eyebrow">YOUR PERSONAL FOOD COMPASS</p>
          <h1>
            What's on
            <br /> your plate?
          </h1>
          <p>
            Tell Genie what you're craving.
            <br />
            Your preferences, thoughtfully included.
          </p>
          <button
            className="stage-link"
            onClick={() => onQuick("Find something delicious under ₹300")}
          >
            Discover a meal <ArrowRight size={16} />
          </button>
        </div>
        <div className="stage-plate">
          <img
            src="/images/dosa-hero.png"
            alt="Illustrative overhead plate of masala dosa and chutneys"
          />
          <span>Kitchen inspiration · masala dosa</span>
        </div>
        <div className="stage-selection">
          <p className="eyebrow">EXPLORE TODAY</p>
          {selected ? (
            <>
              <strong>{selected.name}</strong>
              <button
                className="menu-link"
                onClick={() => setMenuId(selected.restaurant_id)}
              >
                {selected.restaurant_name} · Menu
              </button>
              <div className="dish-facts">
                <span>
                  <Flame size={13} /> {selected.spice_level}/5
                </span>
                <span>
                  <Clock size={13} /> {selected.eta_minutes} min
                </span>
              </div>
              <button
                className="primary"
                disabled={!selected.eligible}
                onClick={() => onAdd(selected)}
              >
                Add · {money(selected.price)}
              </button>
            </>
          ) : (
            <p className="muted small">
              Ask Genie for a personalized recommendation.
            </p>
          )}
        </div>
        {dishes.length > 0 && (
          <div className="dish-strip">
            {dishes.slice(0, 6).map((d) => (
              <button
                aria-pressed={d.id === selected?.id}
                key={d.id}
                className={
                  "dish-thumb " + (d.id === selected?.id ? "chosen" : "")
                }
                onClick={() => setSelectedId(d.id)}
              >
                <DishIcon dish={d} />
                <span>{d.name}</span>
              </button>
            ))}
          </div>
        )}
      </section>
      {menuId && (
        <MenuDialog
          restaurantId={menuId}
          token={token}
          onClose={() => setMenuId(null)}
          onAdd={(d) => {
            onAdd(d);
            setMenuId(null);
          }}
        />
      )}
    </>
  );
}

function MenuDialog({
  restaurantId,
  token,
  onClose,
  onAdd,
}: {
  restaurantId: string;
  token: string;
  onClose: () => void;
  onAdd: (d: Dish) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null),
    [menu, setMenu] = useState<{
      restaurant: Restaurant;
      dishes: Dish[];
    } | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    ref.current?.showModal();
    let live = true;
    api<{ restaurant: Restaurant; dishes: Dish[] }>(
      "/api/restaurants/" + restaurantId + "/menu",
      token,
    )
      .then((value) => {
        if (live) setMenu(value);
      })
      .catch((e) => {
        if (live) setError(e.message);
      });
    return () => {
      live = false;
    };
  }, [restaurantId, token]);
  return (
    <dialog className="menu-dialog" ref={ref} onCancel={onClose}>
      <header>
        <div>
          <p className="eyebrow">RESTAURANT MENU</p>
          <h2>{menu?.restaurant.name || "Menu"}</h2>
        </div>
        <button
          className="round-button"
          aria-label="Close menu"
          onClick={onClose}
        >
          <X size={19} />
        </button>
      </header>
      {error ? (
        <p role="alert" className="notice">
          {error}
        </p>
      ) : menu ? (
        <div className="menu-grid">
          {menu.dishes.map((d) => (
            <DishCard key={d.id} dish={d} onAdd={onAdd} />
          ))}
        </div>
      ) : (
        <p className="muted">Loading menu…</p>
      )}
    </dialog>
  );
}
