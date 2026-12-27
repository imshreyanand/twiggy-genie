import { DishIcon } from "./Food";
import { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Volume2, VolumeX, Clock, Plus } from "lucide-react";
import { api } from "./api";
import { Dish, money } from "./types";

type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult:
    | ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void)
    | null;
  onend: (() => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  start: () => void;
  abort: () => void;
  stop: () => void;
};
type BrowserSpeech = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
export function useVoice(hi: boolean, append: (speech: string) => void) {
  const [listening, setListening] = useState(false),
    [notice, setNotice] = useState(""),
    [speak, setSpeak] = useState(false);
  const active = useRef<Recognition | null>(null);
  const browser = window as BrowserSpeech;
  const Engine = browser.SpeechRecognition || browser.webkitSpeechRecognition;
  const canSpeak =
    "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  const read = useRef(false);
  const language = hi ? "hi-IN" : "en-IN";
  function stop() {
    const r = active.current;
    if (r) {
      active.current = null;
      r.onresult = null;
      r.onend = null;
      r.onerror = null;
      r.abort();
    }
    setListening(false);
    if (canSpeak) window.speechSynthesis.cancel();
  }
  useEffect(
    () => () => {
      stop();
    },
    [language],
  );
  function mic() {
    if (active.current) {
      active.current.stop();
      return;
    }
    if (!Engine) {
      setNotice(
        "This browser does not support dictation. Type your request below.",
      );
      return;
    }
    stop();
    setNotice("");
    const r = new Engine();
    active.current = r;
    r.lang = language;
    r.interimResults = false;
    r.continuous = false;
    r.onresult = (e) => {
      if (active.current !== r) return;
      const transcript = Array.from(e.results, (item) => item[0].transcript)
        .join(" ")
        .trim();
      if (transcript) {
        append(transcript);
        setNotice(
          hi ? "Message check karke bhejein." : "Review the text, then send.",
        );
      }
    };
    r.onerror = (e) =>
      setNotice(
        e.error === "not-allowed"
          ? "Microphone access is blocked. Allow it in your browser or type instead."
          : "Couldn’t hear that. Try again or type your request.",
      );
    r.onend = () => {
      active.current = null;
      setListening(false);
    };
    try {
      r.start();
      setListening(true);
    } catch {
      stop();
      setNotice("Dictation unavailable. Type your request instead.");
    }
  }
  function speakReply(text: string) {
    if (!read.current || !canSpeak || !text.trim()) return;
    const utterance = new SpeechSynthesisUtterance(
      text.replaceAll("₹", " rupees "),
    );
    utterance.lang = language;
    utterance.onerror = (e) => {
      if (!["canceled", "interrupted"].includes(e.error))
        setNotice("Read-aloud is unavailable on this device.");
    };
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }
  function toggle() {
    if (!canSpeak) {
      setNotice(
        "Read-aloud is unavailable here. Replies still appear in chat.",
      );
      return;
    }
    read.current = !read.current;
    setSpeak(read.current);
    if (!read.current) window.speechSynthesis.cancel();
    setNotice(
      read.current ? "Genie will read new replies aloud." : "Read-aloud off.",
    );
  }
  return {
    listening,
    stop,
    mic,
    speakReply,
    notice: listening ? (hi ? "Sun raha hoon…" : "Listening…") : notice,
    clear: () => setNotice(""),
    micButton: (
      <button
        type="button"
        disabled={!Engine}
        className="voice-icon"
        onClick={mic}
        aria-pressed={listening}
        aria-label={listening ? "Stop listening" : "Dictate a message"}
        title={
          Engine
            ? "Dictate, then review before sending"
            : "Dictation is unavailable in this browser"
        }
      >
        {listening ? <MicOff size={18} /> : <Mic size={18} />}
      </button>
    ),
    speaker: (
      <button
        className="voice-icon"
        type="button"
        onClick={toggle}
        aria-pressed={speak}
        aria-label="Read new replies aloud"
        title="Read new replies aloud"
      >
        {speak ? <Volume2 size={16} /> : <VolumeX size={16} />}
      </button>
    ),
  };
}

type Picks = { period: string; dishes: Dish[] };
export function TimelyPicks({
  token,
  add,
  working,
  hi,
}: {
  token: string;
  add: (dish: Dish) => void;
  working: boolean;
  hi: boolean;
}) {
  const [picks, setPicks] = useState<Picks | null>(null);
  useEffect(() => {
    let live = true;
    const refresh = () => {
      if (!document.hidden)
        api<Picks>("/api/suggestions/now", token)
          .then((r) => {
            if (live) setPicks(r);
          })
          .catch(() => {
            if (live) setPicks(null);
          });
    };
    refresh();
    const timer = setInterval(refresh, 300000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      live = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [token]);
  if (!picks?.dishes.length) return null;
  return (
    <section
      className="meal-picks"
      aria-label="Suggestions for this time of day"
    >
      <strong>
        <Clock size={14} />
        {picks.period} · {hi ? "Abhi ke liye" : "Picks for now"} (IST)
      </strong>
      {picks.dishes.map((d) => (
        <button
          key={d.id}
          disabled={working}
          onClick={() => add(d)}
          aria-label={"Add " + d.name + " from " + d.restaurant_name}
        >
          <DishIcon {...d} />
          <span>
            {d.name}
            <small>
              {d.restaurant_name} · {d.eta_minutes} min
            </small>
          </span>
          <b>{money(d.price)}</b>
          <Plus size={15} />
        </button>
      ))}
    </section>
  );
}
