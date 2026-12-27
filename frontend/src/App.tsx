import { GroupOrder } from "./GroupOrder";
import { useEffect, useState } from "react";
import { AuthProvider, useAuth } from "./auth";
import { AuthScreen, ProfileForm, Profile, RecoveryScreen } from "./Account";
import { api } from "./api";
import Workspace from "./Workspace";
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
    const timer = window.setTimeout(() => controller.abort(), 45000);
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
                ? "The free server is taking longer than usual. Retry to load your profile."
                : e.message,
            );
        });
    return () => {
      live = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, [token, attempt]);
  if (!ready) return <main className="foundation">Loading…</main>;
  if (recovering) return <RecoveryScreen />;
  if (!token) return <AuthScreen />;
  if (error)
    return (
      <main className="foundation">
        <p role="alert">{error}</p>
        <button
          onClick={() => {
            setError("");
            setAttempt((n) => n + 1);
          }}
        >
          Retry
        </button>
        <button onClick={signOut}>Sign out</button>
      </main>
    );
  if (!profile || loadedToken !== token)
    return <main className="foundation">Loading profile…</main>;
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
