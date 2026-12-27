import { LoaderCircle, Utensils, RefreshCw } from "lucide-react";
import { GroupOrder } from "./GroupOrder";
import { useEffect, useState } from "react";
import { AuthProvider, useAuth } from "./auth";
import { AuthScreen, ProfileForm, Profile, RecoveryScreen } from "./Account";
import { api } from "./api";
import Workspace from "./Workspace";
export function LoadingScreen({
  connection = false,
  error = "",
  onRetry,
  onSignOut,
}: {
  connection?: boolean;
  error?: string;
  onRetry?: () => void;
  onSignOut?: () => void;
}) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const id = window.setTimeout(() => setSlow(true), 8000);
    return () => clearTimeout(id);
  }, []);
  return (
    <main className="starting">
      <section aria-busy={!error}>
        <div className="startup-icon">
          <Utensils size={30} />
        </div>
        <div className="wordmark">
          twiggy<span className="wordmark-accent">genie</span>
        </div>
        <h1 role={error ? "alert" : "status"}>
          {error
            ? "Couldn’t connect"
            : connection
              ? "Getting your menu ready…"
              : "Opening Genie…"}
        </h1>
        {error ? (
          <p>{error}</p>
        ) : (
          <>
            <div className="loading-line" aria-hidden />
            <p>
              {slow
                ? "The server is waking up. This can take about a minute."
                : connection
                  ? "Loading your delivery preferences."
                  : "Checking your session."}
            </p>
          </>
        )}
        {error || slow ? (
          <div className="start-actions">
            <button className="primary" onClick={onRetry}>
              <RefreshCw size={15} /> Retry
            </button>
            {onSignOut && (
              <button type="button" className="text-button" onClick={onSignOut}>
                Sign out
              </button>
            )}
          </div>
        ) : (
          <LoaderCircle className="pending-spinner" size={20} aria-hidden />
        )}
      </section>
    </main>
  );
}
function Application() {
  const { token, ready, signOut, recovering } = useAuth();
  const [profile, setProfile] = useState<Profile | null>(null),
    [error, setError] = useState(""),
    [attempt, setAttempt] = useState(0),
    [loadedToken, setLoadedToken] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setProfile(null);
    setError("");
    const controller = new AbortController();
    const timer = token
      ? window.setTimeout(() => controller.abort(), 70000)
      : undefined;
    if (token)
      api<Profile>("/api/profile", token, { signal: controller.signal })
        .then((p) => {
          if (live) {
            setProfile(p);
            setLoadedToken(token);
          }
        })
        .catch((e) => {
          if (live)
            setError(
              e.name === "AbortError" || e instanceof TypeError
                ? "The connection timed out. Please retry to load your profile."
                : e.message,
            );
        });
    return () => {
      live = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, [token, attempt]);
  if (!ready) return <LoadingScreen onRetry={() => window.location.reload()} />;
  if (recovering) return <RecoveryScreen />;
  if (!token) return <AuthScreen />;
  if (error || !profile || loadedToken !== token)
    return (
      <LoadingScreen
        connection
        error={error}
        onRetry={() => {
          setError("");
          setAttempt((n) => n + 1);
        }}
        onSignOut={signOut}
      />
    );
  if (!profile.complete)
    return (
      <main className="foundation">
        <button className="text-button" onClick={signOut}>
          Sign out
        </button>
        <ProfileForm profile={profile} token={token} onSaved={setProfile} />
      </main>
    );
  return (
    <Workspace
      key={profile.user_id + ":" + profile.city}
      profile={profile}
      token={token}
      onSaved={setProfile}
      onSignOut={signOut}
    />
  );
}
export default function App() {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const changed = () => setHash(window.location.hash);
    window.addEventListener("hashchange", changed);
    return () => window.removeEventListener("hashchange", changed);
  }, []);
  const invite = new URLSearchParams(hash.slice(1)).get("group");
  if (invite) return <GroupOrder key={invite} invite={invite} />;
  return (
    <AuthProvider>
      <Application />
    </AuthProvider>
  );
}
