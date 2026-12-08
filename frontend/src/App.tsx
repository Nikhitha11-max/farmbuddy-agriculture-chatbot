import { useEffect, useRef, useState } from "react";
import { ShieldCheck, AlertCircle } from "lucide-react";
import { ChatHeader } from "./components/ChatHeader";
import { ChatWindow } from "./components/ChatWindow";
import { LanguageSelector, languageNames } from "./components/LanguageSelector";
import { ChatInput } from "./components/ChatInput";
import { sendQuestion, CHAT_TIMEOUT_MS } from "./services/chatApi";
import { recentHistory, MAX_MESSAGE, type Message, type Language } from "./types/chat";

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [language, setLanguage] = useState<Language>(() => {
    try {
      const saved = sessionStorage.getItem("farmbuddy-language");
      return saved === "en" || saved === "te" || saved === "hi" ? saved : "auto";
    } catch { return "auto"; }
  });
  const active = useRef<AbortController | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  useEffect(() => () => active.current?.abort(), []);
  function clear() {
    active.current?.abort();
    active.current = null;
    setMessages([]);
    setNotice("Chat cleared. Start fresh.");
    setDraft("");
    setError("");
    setLoading(false);
    input.current?.focus({ preventScroll: true });
  }
  async function send(text = draft) {
    const question = text.trim();
    if (!question || question.length > MAX_MESSAGE || active.current) return;
    setNotice("");
    const controller = new AbortController();
    active.current = controller;
    const previous = messages;
    setMessages([...previous, { role: "user", content: question }]);
    setDraft("");
    setError("");
    setLoading(true);
    let timedOut = false;
    const timeout = window.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, CHAT_TIMEOUT_MS);
    try {
      const answer = await sendQuestion(
        question,
        recentHistory(previous),
        controller.signal,
        language,
      );
      if (active.current === controller)
        setMessages([
          ...previous,
          { role: "user", content: question },
          { role: "assistant", content: answer.response, language: answer.language },
        ]);
    } catch (cause) {
      if (active.current !== controller) return;
      setMessages(previous);
      setDraft(question);
      setError(
        timedOut
          ? "The request took too long. Your question is ready to try again."
          : cause instanceof Error && cause.name !== "TypeError"
            ? cause.message
            : "Could not connect to FarmBuddy. Check your connection and try again.",
      );
    } finally {
      window.clearTimeout(timeout);
      if (active.current === controller) {
        active.current = null;
        setLoading(false);
        input.current?.focus({ preventScroll: true });
      }
    }
  }
  return (
    <div className="app-shell">
      <ChatHeader onClear={clear} />
      <main className="main-layout">
        <div className="conversation-heading">
          <span>
            <span className="small-leaf" aria-hidden="true">✦</span> <span aria-live="polite">{notice || "Your farming companion"}</span>
          </span>
          <LanguageSelector value={language} disabled={loading} onChange={next => {
            setLanguage(next);
            try { sessionStorage.setItem("farmbuddy-language", next); } catch { /* Storage is optional. */ }
            setNotice(next === "auto" ? "Replies will follow your question’s language." : `Replies will be in ${languageNames[next]}.`);
          }} />
        </div>
        <ChatWindow
          messages={messages}
          loading={loading}
          onSuggest={(text) => {
            setDraft(text);
            input.current?.focus({ preventScroll: true });
          }}
        />
        <div className="composer-area">
          {error && (
            <div role="alert" className="error">
              <AlertCircle size={19} aria-hidden="true" />
              <span>{error} Your question has been kept below.</span>
            </div>
          )}
          <ChatInput
            value={draft}
            onChange={setDraft}
            onSend={() => void send()}
            loading={loading}
            inputRef={input}
          />
          <p className="disclaimer">
            <ShieldCheck size={16} aria-hidden="true" />
            <span>
              AI guidance can be mistaken. Verify important farming decisions
              with a qualified agricultural professional.
            </span>
          </p>
        </div>
      </main>
      <footer className="page-footer">
        <span>Rooted in curiosity. Growing together.</span>
        <span>FarmBuddy · AI-powered agricultural guidance</span>
      </footer>
    </div>
  );
}
