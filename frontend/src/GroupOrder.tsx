import { DishIcon } from "./Food";
import { useEffect, useState } from "react";
import { Copy, Plus, Users, Check, Link2Off } from "lucide-react";
import { api } from "./api";
import { money, type Dish } from "./types";

type Invite = { invite: string; expires_at: string };
type Choice = Pick<Dish, "id" | "name" | "price" | "veg_type" | "allergens">;
type Menu = { restaurant: string; dishes: Choice[]; expires_at: string };

export function InviteFriends({
  token,
  until,
  refresh,
  disabled,
}: {
  token: string;
  until?: string | null;
  refresh: () => Promise<void>;
  disabled: boolean;
}) {
  const [invite, setInvite] = useState<Invite | null>(null);
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const link =
    invite && until && Date.parse(until) === Date.parse(invite.expires_at)
      ? window.location.origin + "/#group=" + invite.invite
      : "";
  async function change(start: boolean) {
    setBusy(true);
    setFeedback("");
    try {
      const result = await api<Invite>("/api/cart/invite", token, {
        method: start ? "POST" : "DELETE",
      });
      setInvite(start ? result : null);
      await refresh();
    } catch (e) {
      setFeedback((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      setFeedback("Link copied");
    } catch {
      setFeedback("Select and copy the link above.");
    }
  }
  return (
    <details className="group-box" open={Boolean(until)}>
      <summary>
        <Users size={16} />
        {until ? "Group order open" : "Invite friends"}
      </summary>
      <p>
        {until
          ? "Anyone with this link can add dishes until " +
            new Date(until).toLocaleTimeString("en-IN", {
              hour: "2-digit",
              minute: "2-digit",
            }) +
            ". Only you can check out."
          : "Share this restaurant for 30 minutes. Friends can add dishes. You review and confirm."}
      </p>
      {link && (
        <input
          aria-label="Group invite link"
          readOnly
          onFocus={(e) => e.target.select()}
          value={link}
        />
      )}
      <div className="invite-actions">
        {link ? (
          <button className="chip" onClick={copy}>
            <Copy size={13} />
            Copy link
          </button>
        ) : (
          <button
            className="chip"
            disabled={busy || disabled}
            onClick={() => change(true)}
          >
            {until ? "Replace link" : "Create link"}
          </button>
        )}
        {until && (
          <button
            className="chip"
            disabled={busy || disabled}
            onClick={() => change(false)}
          >
            <Link2Off size={13} />
            Close link
          </button>
        )}
      </div>
      <span role="status">{feedback}</span>
    </details>
  );
}

function loadMenu(invite: string) {
  return api<Menu>("/api/group/menu", undefined, {
    method: "POST",
    body: JSON.stringify({ invite }),
  });
}

export function GroupOrder({ invite }: { invite: string }) {
  const [menu, setMenu] = useState<Menu | null>(null),
    [busy, setBusy] = useState(false),
    [info, setInfo] = useState("Loading the menu…"),
    [closed, setClosed] = useState(false),
    [added, setAdded] = useState<Record<string, number>>({});
  useEffect(() => {
    let live = true;
    loadMenu(invite)
      .then((m) => {
        if (live) {
          setMenu(m);
          setInfo("");
        }
      })
      .catch((e) => {
        if (live) {
          setInfo(e.message);
          setClosed(true);
        }
      });
    return () => {
      live = false;
    };
  }, [invite]);
  useEffect(() => {
    if (!menu) return;
    const id = setTimeout(
      () => {
        setClosed(true);
        setInfo("This invitation has expired.");
      },
      Math.max(0, Date.parse(menu.expires_at) - Date.now()),
    );
    return () => clearTimeout(id);
  }, [menu]);
  async function pick(dish: Choice) {
    if (busy || closed) return;
    setBusy(true);
    setInfo("Adding " + dish.name + "…");
    try {
      await api("/api/group/add", undefined, {
        method: "POST",
        body: JSON.stringify({ invite, dish_id: dish.id }),
      });
      setAdded((a) => ({ ...a, [dish.id]: (a[dish.id] || 0) + 1 }));
      setInfo(dish.name + " added. The host will review your pick.");
    } catch (e) {
      setInfo((e as Error).message);
      if ((e as { code?: string }).code === "INVITE_CLOSED") {
        setClosed(true);
        setBusy(false);
        return;
      }
    }
    // Other guests can change the remaining budget. Never replay the add.
    try {
      setMenu(await loadMenu(invite));
    } catch (e) {
      if ((e as { code?: string }).code === "INVITE_CLOSED") {
        setClosed(true);
        setInfo((e as Error).message);
      }
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="shared-menu">
      <a href="/">Twiggy Genie</a>
      <p className="eyebrow">GROUP ORDER</p>
      <h1>{menu?.restaurant || "Join a cart"}</h1>
      {menu && !closed && (
        <p>
          Choose from the host’s menu. Check the listed allergens for yourself.
          Only the host can change quantities or place the simulated order.
        </p>
      )}
      <div className="guest-status" role="status">
        {info || "Tap + to add one serving."}
      </div>
      {menu &&
        !closed &&
        menu.dishes.map((d) => (
          <div className="shared-item" key={d.id}>
            <DishIcon {...d} />
            <div>
              <strong>{d.name}</strong>{" "}
              {added[d.id] > 0 && (
                <span>
                  <Check size={13} /> {added[d.id]} added
                </span>
              )}
              <p>
                {d.veg_type} ·{" "}
                {d.allergens.length
                  ? "Contains " + d.allergens.join(", ").replaceAll("_", " ")
                  : "No allergens listed"}
              </p>
            </div>
            <strong>{money(d.price)}</strong>
            <button
              disabled={busy}
              className="chip"
              onClick={() => pick(d)}
              aria-label={"Add " + d.name}
            >
              <Plus size={16} />
            </button>
          </div>
        ))}
      {menu && !closed && !menu.dishes.length && (
        <p>
          No more dishes fit the current cart. Ask the host to check the budget
          and dietary preferences.
        </p>
      )}
    </main>
  );
}
