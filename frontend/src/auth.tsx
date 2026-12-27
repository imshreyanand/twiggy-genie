import { createClient } from "@supabase/supabase-js";
import {
  createContext,
  useContext,
  useEffect,
  useState,
  ReactNode,
} from "react";
import { api } from "./api";

const url = import.meta.env.VITE_SUPABASE_URL,
  key = import.meta.env.VITE_SUPABASE_ANON_KEY;
export const supabase = url && key ? createClient(url, key) : null;
type Auth = {
  token: string | null;
  ready: boolean;
  recovering: boolean;
  finishRecovery: (password: string) => Promise<void>;
  demo: () => Promise<void>;
  signOut: () => Promise<void>;
};
const Context = createContext<Auth>({
  token: null,
  ready: false,
  recovering: false,
  finishRecovery: async () => {},
  demo: async () => {},
  signOut: async () => {},
});
export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() =>
      sessionStorage.getItem("twiggy-demo"),
    ),
    [ready, setReady] = useState(!supabase),
    [recovering, setRecovering] = useState(false);
  useEffect(() => {
    if (!supabase) return;
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      // A password login in a different tab must not replace an active demo cart.
      const demoToken = sessionStorage.getItem("twiggy-demo");
      setToken(demoToken || session?.access_token || null);
      if (_event === "PASSWORD_RECOVERY") {
        sessionStorage.removeItem("twiggy-demo");
        setToken(session?.access_token ?? null);
        setRecovering(true);
      }
      setReady(true);
    });
    return () => subscription.unsubscribe();
  }, []);
  const demo = async () => {
    const r = await api<{ token: string }>("/api/eval/token", undefined, {
      method: "POST",
      body: JSON.stringify({
        city: "Bengaluru",
        diet: "veg",
        allergens: [],
        budget: 500,
      }),
    });
    sessionStorage.setItem("twiggy-demo", r.token);
    setToken(r.token);
  };
  const finishRecovery = async (password: string) => {
    if (!supabase) throw new Error("Authentication is unavailable.");
    const { error } = await supabase.auth.updateUser({ password });
    if (error) throw error;
    setRecovering(false);
  };
  const signOut = async () => {
    setRecovering(false);
    const wasDemo = Boolean(sessionStorage.getItem("twiggy-demo"));
    sessionStorage.removeItem("twiggy-demo");
    setToken(null);
    if (supabase && !wasDemo) await supabase.auth.signOut({ scope: "local" });
  };
  return (
    <Context.Provider
      value={{ token, ready, recovering, finishRecovery, demo, signOut }}
    >
      {children}
    </Context.Provider>
  );
}
export const useAuth = () => useContext(Context);
