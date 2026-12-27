import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  Search,
  SlidersHorizontal,
  X,
  Clock,
  Star,
  MapPin,
  ChevronDown,
  Plus,
  ChevronRight,
} from "lucide-react";
import { api } from "./api";
import { cities, type Profile } from "./Account";
import { type Dish, type Restaurant, type Cart, money } from "./types";
import { DishIcon, MenuDialog } from "./Food";
import { withPhotos } from "./dishPhotos";

export function DeliveryCity({
  profile,
  token,
  cart,
  busy,
  onSaved,
}: {
  profile: Profile;
  token: string;
  cart: Cart | null;
  busy: boolean;
  onSaved: (p: Profile) => void;
}) {
  const [saving, setSaving] = useState(false),
    [error, setError] = useState("");
  const [pendingCity, setPendingCity] = useState("");
  const [reviewedRevision, setReviewedRevision] = useState<number>();
  const warning = useRef<HTMLDialogElement>(null);
  const hasItems = Boolean(cart?.items.length);
  const hasAddress =
    Boolean(
      profile.address && profile.address !== "City centre, " + profile.city,
    ) || profile.location_source === "provided";
  function selectCity(city: string) {
    if (city === profile.city || saving) return;
    if (hasItems || hasAddress) {
      setReviewedRevision(cart?.revision);
      setPendingCity(city);
      warning.current?.showModal();
      return;
    }
    change(city);
  }
  async function change(city: string) {
    warning.current?.close();
    setPendingCity("");
    setSaving(true);
    setError("");
    try {
      const next = await api<Profile>("/api/profile/city", token, {
        method: "PATCH",
        body: JSON.stringify({
          city,
          profile_revision: profile.profile_revision,
          clear_cart_revision: hasItems ? reviewedRevision : undefined,
        }),
      });
      onSaved(next);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <div className="city-picker">
      <label className="location">
        <MapPin size={17} aria-hidden />
        <span>
          <small>{saving ? "Updating…" : "Deliver to"}</small>
          <select
            aria-label="Delivery city"
            disabled={busy || saving}
            value={profile.city ?? ""}
            onChange={(e) => selectCity(e.target.value)}
          >
            {cities.map((c) => (
              <option value={c} key={c}>
                {c}
              </option>
            ))}
          </select>
        </span>
        <ChevronDown size={14} aria-hidden />
      </label>
      <dialog
        ref={warning}
        className="change-destination"
        aria-labelledby="confirm-city"
      >
        <h2 id="confirm-city">Switch to {pendingCity}?</h2>
        {hasItems && (
          <p>
            Your current cart will be cleared and any guest link will close.
          </p>
        )}
        {hasAddress && (
          <p>
            This replaces your current delivery address with the city centre.
            You can set an exact address in Profile.
          </p>
        )}
        {pendingCity && reviewedRevision !== cart?.revision && (
          <p role="alert">
            Your cart changed. Review it and select the city again.
          </p>
        )}
        <footer>
          <button
            className="secondary"
            onClick={() => warning.current?.close()}
          >
            Keep {profile.city}
          </button>
          <button
            className="primary"
            disabled={
              busy || !pendingCity || reviewedRevision !== cart?.revision
            }
            onClick={() => change(pendingCity)}
          >
            Switch city
          </button>
        </footer>
      </dialog>
      {error && (
        <button
          type="button"
          className="city-error"
          aria-label={error + " Dismiss"}
          onClick={() => setError("")}
        >
          {error} ×
        </button>
      )}
    </div>
  );
}
const cuisines = [
  "Biryani",
  "Chinese",
  "Desserts",
  "Healthy",
  "North Indian",
  "Seafood",
  "South Indian",
  "Street Food",
];
const defaults = {
  cuisine: "",
  veg_only: false,
  min_price: "",
  max_price: "",
  min_rating: "",
  max_eta_minutes: "",
};
type FilterState = typeof defaults;
const ratings = [3.5, 4, 4.5];
export function MenuSearch({
  city,
  token,
  busy,
  onSelect,
  onAdd,
  children,
}: {
  city: string;
  token: string;
  busy: boolean;
  onSelect: (d: Dish) => void;
  onAdd: (d: Dish) => void;
  children: ReactNode;
}) {
  const [query, setQuery] = useState(""),
    [filters, setFilters] = useState(defaults),
    [showFilters, setShowFilters] = useState(false),
    [browsing, setBrowsing] = useState(false),
    [menu, setMenu] = useState(""),
    [error, setError] = useState(""),
    [results, setResults] = useState<Restaurant[] | null>(null),
    [retry, setRetry] = useState(0);
  const params = new URLSearchParams({ city, limit: "25" });
  if (query.trim()) params.set("query", query.trim());
  for (const [name, value] of Object.entries(filters))
    if (value) params.set(name, String(value));
  const url = "/api/restaurants?" + params.toString();
  const count = Object.values(filters).filter(Boolean).length;
  const issue =
    Number(filters.min_price) < 0 ||
    (filters.max_price && Number(filters.max_price) <= 0)
      ? "Enter a valid price in rupees."
      : filters.min_price &&
          filters.max_price &&
          Number(filters.min_price) > Number(filters.max_price)
        ? "Minimum price exceeds maximum."
        : filters.max_eta_minutes &&
            (!Number.isInteger(Number(filters.max_eta_minutes)) ||
              Number(filters.max_eta_minutes) < 1)
          ? "Enter whole minutes starting from 1."
          : "";
  const invalid = Boolean(issue);
  const active = browsing && (!!query.trim() || count > 0 || showFilters);
  function update(patch: Partial<FilterState>) {
    setBrowsing(true);
    setFilters((prev) => ({ ...prev, ...patch }));
  }
  function reset() {
    setFilters(defaults);
    setQuery("");
    setBrowsing(false);
    setShowFilters(false);
    setError("");
  }
  function choose(d: Dish) {
    setMenu("");
    setBrowsing(false);
    setShowFilters(false);
    onSelect(d);
  }
  useEffect(() => {
    if (!active || invalid) return;
    const controller = new AbortController();
    let current = true;
    setResults(null);
    setError("");
    const delay = window.setTimeout(() => {
      api<{ restaurants: Restaurant[] }>(url, token, {
        signal: controller.signal,
      })
        .then((data) => {
          if (current) setResults(data.restaurants);
        })
        .catch((e) => {
          if (current)
            setError(
              controller.signal.aborted
                ? "Search timed out. Please try again."
                : e.message,
            );
        });
    }, 240);
    const timeout = window.setTimeout(() => controller.abort(), 30000);
    return () => {
      current = false;
      clearTimeout(delay);
      clearTimeout(timeout);
      controller.abort();
    };
  }, [url, token, active, invalid, retry]);
  return (
    <>
      <section className="menu-search" aria-label="Search the menu">
        <form
          noValidate
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
            setBrowsing(true);
            if (!count && !query.trim()) setShowFilters(true);
          }}
          onKeyDown={(e) => {
            if (e.key === "Escape") reset();
          }}
        >
          <div className="find-row">
            <label className="find-input">
              <Search size={19} />
              <input
                aria-label="Search dishes or restaurants"
                enterKeyHint="search"
                autoComplete="off"
                type="search"
                maxLength={200}
                placeholder="Search dishes, restaurants or cuisines"
                value={query}
                onFocus={() => setBrowsing(true)}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setBrowsing(true);
                }}
              />
            </label>
            {(query || count > 0) && (
              <button
                aria-label="Clear search and filters"
                type="button"
                onClick={reset}
              >
                <X size={17} />
              </button>
            )}
            <button
              className="filter-link"
              type="button"
              aria-expanded={showFilters}
              onClick={() => {
                setShowFilters(!showFilters);
                setBrowsing(true);
              }}
            >
              <SlidersHorizontal size={16} /> Filters
              {count > 0 ? " · " + count : ""}
            </button>
          </div>
          {showFilters && (
            <div className="find-controls">
              <label>
                Cuisine
                <select
                  value={filters.cuisine}
                  onChange={(e) => update({ cuisine: e.target.value })}
                >
                  <option value="">All cuisines</option>
                  {cuisines.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <label>
                Min price (₹)
                <input
                  inputMode="decimal"
                  type="number"
                  min={0}
                  step="0.01"
                  placeholder="0"
                  value={filters.min_price}
                  onChange={(e) => update({ min_price: e.target.value })}
                />
              </label>
              <label>
                Max price (₹)
                <input
                  inputMode="decimal"
                  type="number"
                  min="0.01"
                  step="0.01"
                  placeholder="Any"
                  value={filters.max_price}
                  onChange={(e) => update({ max_price: e.target.value })}
                />
              </label>
              <label>
                Restaurant rating
                <select
                  value={filters.min_rating}
                  onChange={(e) => update({ min_rating: e.target.value })}
                >
                  <option value="">All ratings</option>
                  {ratings.map((x) => (
                    <option key={x} value={x}>
                      {x}+ stars
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Max ETA (min)
                <input
                  inputMode="numeric"
                  type="number"
                  min={1}
                  placeholder="Any"
                  value={filters.max_eta_minutes}
                  onChange={(e) => update({ max_eta_minutes: e.target.value })}
                />
              </label>
              <button
                type="button"
                className="veg-filter"
                aria-pressed={filters.veg_only}
                onClick={() => update({ veg_only: !filters.veg_only })}
              >
                <i className="veg-dot" /> Veg only
              </button>
            </div>
          )}
        </form>
        {active && (
          <div className="find-view">
            <div className="find-state">
              <span role="status">
                {invalid
                  ? issue
                  : error
                    ? "Search unavailable."
                    : results === null
                      ? "Finding open restaurants…"
                      : results.length
                        ? results.length +
                          " restaurant" +
                          (results.length === 1 ? "" : "s") +
                          " in " +
                          city
                        : "No matching dishes in " + city}
              </span>
              <button type="button" onClick={reset}>
                Clear all
              </button>
            </div>
            {!invalid &&
              (error ? (
                <div role="alert">
                  {error}{" "}
                  <button type="button" onClick={() => setRetry((x) => x + 1)}>
                    Retry
                  </button>
                </div>
              ) : (
                results !== null &&
                (!results.length ? (
                  <p className="muted small">
                    Try a different dish or remove a filter. Your saved diet and
                    allergies always apply.
                  </p>
                ) : (
                  <div className="find-results">
                    {results.map((r) => (
                      <article key={r.id} className="find-place">
                        <button
                          type="button"
                          onClick={() => setMenu(r.id)}
                          className="find-restaurant"
                        >
                          <span>
                            <strong>{r.name}</strong>
                            <small>
                              {r.cuisine} · {r.city}
                            </small>
                          </span>
                          <span>
                            <Star size={14} />
                            {r.rating.toFixed(1)} · Menu{" "}
                            <ChevronRight size={15} />
                          </span>
                        </button>
                        {withPhotos(r.dishes).map((d) => (
                          <div className="find-dish" key={d.id}>
                            <button
                              type="button"
                              className="find-preview"
                              aria-label={
                                "Preview " +
                                d.name +
                                " from " +
                                r.name +
                                ", " +
                                d.eta_minutes +
                                " minutes, " +
                                money(d.price)
                              }
                              onClick={() => choose(d)}
                            >
                              <DishIcon {...d} />
                              <span>
                                <strong>{d.name}</strong>
                                <small>
                                  <i
                                    className={
                                      d.veg_type === "veg"
                                        ? "veg-dot"
                                        : "nonveg-dot"
                                    }
                                  />
                                  {d.veg_type} · <Clock size={12} />
                                  {d.eta_minutes} min{" "}
                                  <span className="eta-info">
                                    ({d.prep_minutes} prep +{" "}
                                    {d.eta_minutes - d.prep_minutes} travel)
                                  </span>
                                </small>
                              </span>
                            </button>
                            <strong>{money(d.price)}</strong>
                            <button
                              type="button"
                              className="icon-add"
                              aria-label={
                                "Add " +
                                d.name +
                                " from " +
                                r.name +
                                " to cart, " +
                                money(d.price)
                              }
                              disabled={busy || !d.eligible}
                              onClick={() => onAdd(d)}
                            >
                              <Plus size={16} />
                            </button>
                          </div>
                        ))}
                      </article>
                    ))}
                  </div>
                ))
              ))}
          </div>
        )}
      </section>
      {!active && children}
      {menu && (
        <MenuDialog
          restaurantId={menu}
          token={token}
          onClose={() => setMenu("")}
          onSelect={choose}
          onAdd={(d) => {
            setMenu("");
            onAdd(d);
          }}
        />
      )}
    </>
  );
}
