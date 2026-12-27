import { useState, FormEvent } from "react";
import { Sparkles, MapPin, Leaf, ArrowRight } from "lucide-react";
import { useAuth, supabase } from "./auth";
import { api } from "./api";
export const cities = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Chennai",
  "Pune",
];
export const allergens = [
  "peanut",
  "tree_nut",
  "dairy",
  "egg",
  "gluten",
  "soy",
  "shellfish",
];
export type Profile = {
  user_id: string;
  display_name: string | null;
  city: string | null;
  address: string | null;
  diet: string | null;
  allergens: string[];
  budget: number;
  latitude: number | null;
  longitude: number | null;
  location_source: string;
  preference_memory_enabled: boolean;
  profile_revision: number;
  complete: boolean;
  user_type: string;
};
export function AuthScreen() {
  const { demo } = useAuth();
  const [enteringDemo, setEnteringDemo] = useState(false);
  const [mode, setMode] = useState<"login" | "signup" | "reset">("login"),
    [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [loading, setLoading] = useState(false);
  const [confirmationEmail, setConfirmationEmail] = useState("");
  async function resendConfirmation() {
    if (!supabase || !confirmationEmail) return;
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const { error } = await supabase.auth.resend({
        type: "signup",
        email: confirmationEmail,
        options: { emailRedirectTo: window.location.origin + "/" },
      });
      if (error) throw error;
      setNotice(
        "Confirmation requested. Check your inbox and spam folder for the latest link.",
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  function switchMode(next: typeof mode) {
    setConfirmationEmail("");
    setMode(next);
    setPassword("");
    setError("");
    setNotice("");
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!supabase) return;
    setLoading(true);
    setError("");
    setNotice("");
    try {
      setConfirmationEmail("");
      if (mode === "reset") {
        const { error } = await supabase.auth.resetPasswordForEmail(email, {
          redirectTo: window.location.origin + "/",
        });
        if (error) throw error;
        setNotice("Check your email for the reset link.");
      } else if (mode === "signup") {
        const { error, data } = await supabase.auth.signUp({
          email,
          password,
          options: { emailRedirectTo: window.location.origin + "/" },
        });
        if (error) throw error;
        if (!data.session) {
          setPassword("");
          setConfirmationEmail(email.trim());
          setNotice(
            "Check your inbox and spam folder for the confirmation link. Already registered? Sign in or reset your password.",
          );
        }
      } else {
        const { error } = await supabase.auth.signInWithPassword({
          email,
          password,
        });
        if (error) throw error;
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  return (
    <div className="auth-page">
      <section className="auth-brand">
        <div className="brand-icon">
          <Sparkles />
        </div>
        <p className="eyebrow">TWIGGY GENIE</p>
        <h1>
          Good food.
          <br />
          Simply ask.
        </h1>
        <p>
          Discover your next meal with a thoughtful AI assistant that remembers
          what matters to you.
        </p>
        <div className="auth-orbit">
          <Leaf size={100} strokeWidth={1} />
        </div>
      </section>
      <section className="auth-form">
        <h2>
          {mode === "signup"
            ? "Create account"
            : mode === "reset"
              ? "Reset password"
              : "Welcome"}
        </h2>
        {supabase ? (
          <form onSubmit={submit}>
            {mode === "signup" && (
              <p className="muted small">
                Open the link in your email to confirm your account. You can
                also explore with a demo profile.
              </p>
            )}
            <label>
              Email
              <input
                type="email"
                autoComplete="email"
                value={email}
                required
                onChange={(e) => {
                  setConfirmationEmail("");
                  setNotice("");
                  setEmail(e.target.value.trim());
                }}
              />
            </label>
            {mode !== "reset" && (
              <label>
                Password
                <input
                  type="password"
                  autoComplete={
                    mode === "signup" ? "new-password" : "current-password"
                  }
                  value={password}
                  required
                  minLength={6}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </label>
            )}
            <button className="primary" disabled={loading}>
              {mode === "signup"
                ? "Sign up"
                : mode === "reset"
                  ? "Send reset link"
                  : "Sign in"}{" "}
              <ArrowRight size={18} />
            </button>
          </form>
        ) : (
          <p className="muted">
            Account sign-in will be available when Supabase is configured.
          </p>
        )}
        {notice && (
          <p className="auth-success" role="status">
            {notice}
          </p>
        )}
        {confirmationEmail && (
          <button
            type="button"
            className="text-button"
            disabled={loading}
            onClick={resendConfirmation}
          >
            Resend confirmation
          </button>
        )}
        {error && (
          <p role="alert" className="notice">
            {error}
          </p>
        )}
        {supabase && (
          <div className="switches">
            <button
              className="text-button"
              disabled={loading}
              onClick={() => switchMode(mode === "login" ? "signup" : "login")}
            >
              {mode === "login" ? "Create an account" : "Back to sign in"}
            </button>
            <button
              className="text-button"
              disabled={loading}
              onClick={() => switchMode("reset")}
            >
              Forgot password?
            </button>
          </div>
        )}
        <button
          className="secondary"
          disabled={loading}
          onClick={async () => {
            setLoading(true);
            setError("");
            try {
              setEnteringDemo(true);
              await demo();
            } catch (e) {
              setError((e as Error).message);
            } finally {
              setEnteringDemo(false);
              setLoading(false);
            }
          }}
        >
          {enteringDemo
            ? "Preparing your demo menu…"
            : "Explore with a demo profile"}
        </button>
      </section>
    </div>
  );
}
export function ProfileForm({
  profile,
  token,
  onSaved,
}: {
  profile: Profile;
  token: string;
  onSaved: (p: Profile) => void;
}) {
  const [name, setName] = useState(profile.display_name || ""),
    [city, setCity] = useState(profile.city || cities[0]),
    [address, setAddress] = useState(profile.address || ""),
    [diet, setDiet] = useState(profile.diet || "veg"),
    [selected, setSelected] = useState(profile.allergens),
    [budget, setBudget] = useState(profile.budget || 500),
    [memory, setMemory] = useState(profile.preference_memory_enabled),
    [coords, setCoords] = useState<[number, number] | null>(
      profile.location_source === "provided" &&
        profile.latitude !== null &&
        profile.longitude !== null
        ? [profile.latitude, profile.longitude]
        : null,
    ),
    [error, setError] = useState(""),
    [saving, setSaving] = useState(false);
  async function save(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      onSaved(
        await api<Profile>("/api/profile", token, {
          method: "PUT",
          body: JSON.stringify({
            display_name: name,
            city,
            address,
            diet,
            allergens: selected,
            budget,
            latitude: coords?.[0] ?? null,
            longitude: coords?.[1] ?? null,
            preference_memory_enabled: memory,
          }),
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <section className="profile-panel">
      <p className="eyebrow">YOUR PREFERENCES</p>
      <h1>Make it yours.</h1>
      <p className="muted">Tell Genie where you are and what food suits you.</p>
      <form onSubmit={save}>
        <label>
          Name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Your name"
          />
        </label>
        <div className="form-grid">
          <label>
            City
            <select
              value={city}
              onChange={(e) => {
                setCity(e.target.value);
                setCoords(null);
              }}
            >
              {cities.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            Default budget (₹)
            <input
              type="number"
              min="1"
              step=".01"
              required
              value={budget}
              onChange={(e) => setBudget(+e.target.value)}
            />
          </label>
        </div>
        <label>
          Delivery address
          <input
            required
            value={address}
            onChange={(e) => {
              setAddress(e.target.value);
              setCoords(null);
            }}
            placeholder="Home or office"
          />
        </label>
        <button
          type="button"
          className="secondary"
          onClick={() =>
            navigator.geolocation
              ? navigator.geolocation.getCurrentPosition(
                  (p) => setCoords([p.coords.latitude, p.coords.longitude]),
                  () =>
                    setError(
                      "Location unavailable. We will use an approximate city estimate.",
                    ),
                )
              : setError("Location unavailable.")
          }
        >
          <MapPin size={16} />
          {coords ? "Location selected" : "Use current location"}
        </button>
        <p className="muted small">
          {coords
            ? "Coordinates used for ETA."
            : "City-centre ETA estimate when no coordinates are provided."}
        </p>
        <fieldset>
          <legend>Diet</legend>
          <div className="chips">
            {[
              ["veg", "Vegetarian"],
              ["jain", "Jain"],
              ["eggetarian", "Eggetarian"],
              ["nonveg", "Non-vegetarian"],
            ].map(([v, l]) => (
              <button
                key={v}
                type="button"
                aria-pressed={diet === v}
                className={diet === v ? "chip active" : "chip"}
                onClick={() => setDiet(v)}
              >
                {l}
              </button>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend>Allergens to avoid</legend>
          <div className="chips">
            {allergens.map((a) => (
              <button
                key={a}
                type="button"
                aria-pressed={selected.includes(a)}
                className={"chip " + (selected.includes(a) ? "active" : "")}
                onClick={() =>
                  setSelected((old) =>
                    old.includes(a) ? old.filter((x) => x !== a) : [...old, a],
                  )
                }
              >
                {a.replace("_", " ")}
              </button>
            ))}
          </div>
        </fieldset>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={memory}
            onChange={(e) => setMemory(e.target.checked)}
          />
          Suggest favorites from my orders
        </label>
        {error && (
          <p role="alert" className="notice">
            {error}
          </p>
        )}
        <button className="primary" disabled={saving}>
          {saving ? "Saving…" : "Save preferences"}
        </button>
      </form>
    </section>
  );
}

export function RecoveryScreen() {
  const { finishRecovery } = useAuth();
  const [password, setPassword] = useState(""),
    [error, setError] = useState(""),
    [saving, setSaving] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      await finishRecovery(password);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <main className="foundation">
      <section className="profile-panel">
        <h1>Set a new password</h1>
        <form onSubmit={submit}>
          <label>
            New password
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {error && (
            <p role="alert" className="notice">
              {error}
            </p>
          )}
          <button className="primary" disabled={saving}>
            Update password
          </button>
        </form>
      </section>
    </main>
  );
}
