import { useLayoutEffect, useRef } from "react";
import { Sprout, Droplets, Leaf, Bug } from "lucide-react";
import type { Message } from "../types/chat";
import { ChatMessage } from "./ChatMessage";
import { LoadingIndicator } from "./LoadingIndicator";
const suggestions = [
  {
    icon: Sprout,
    title: "Grow with confidence",
    question: "How do I grow tomatoes?",
  },
  {
    icon: Droplets,
    title: "Make every drop count",
    question: "How can I reduce water usage in farming?",
  },
  {
    icon: Leaf,
    title: "Build healthier soil",
    question: "How can I improve soil fertility?",
  },
  {
    icon: Bug,
    title: "Understand plant problems",
    question: "Why are my tomato leaves turning yellow?",
  },
];
export function ChatWindow({
  messages,
  loading,
  onSuggest,
}: {
  messages: Message[];
  loading: boolean;
  onSuggest: (text: string) => void;
}) {
  const viewport = useRef<HTMLElement>(null);
  const followLatest = useRef(true);
  const previousCount = useRef(0);
  useLayoutEffect(() => {
    const element = viewport.current;
    if (!element) return;
    const userJustSent =
      messages.length > previousCount.current &&
      messages.at(-1)?.role === "user";
    if (messages.length === 0) {
      element.scrollTop = 0;
      followLatest.current = true;
    } else if (followLatest.current || userJustSent) {
      element.scrollTop = element.scrollHeight;
      followLatest.current = true;
    }
    previousCount.current = messages.length;
  }, [messages, loading]);
  return (
    <section
      ref={viewport}
      className="chat-window"
      aria-label="Conversation"
      tabIndex={0}
      onScroll={() => {
        const element = viewport.current;
        if (element)
          followLatest.current =
            element.scrollHeight - element.scrollTop - element.clientHeight <
            64;
      }}
    >
      <div className="chat-content">
        {messages.length === 0 && (
          <div className="welcome">
            <div className="welcome-icon">
              <Sprout size={38} strokeWidth={1.5} aria-hidden="true" />
            </div>
            <p className="eyebrow">A LITTLE GUIDANCE. A LOT OF GROWTH.</p>
            <h2>
              What’s growing
              <br />
              <span className="heading-accent">on your mind?</span>
            </h2>
            <p className="welcome-copy">
              Hi, I’m FarmBuddy. Ask about your crops, soil, water, or plant
              health. Let’s figure it out together.
            </p>
            <div className="suggestions">
              {suggestions.map(({ icon: Icon, title, question }) => (
                <button key={title} onClick={() => onSuggest(question)}>
                  <span className="suggestion-icon">
                    <Icon size={22} aria-hidden="true" />
                  </span>
                  <span>
                    <strong>{title}</strong>
                    <span>{question}</span>
                  </span>
                </button>
              ))}
            </div>
            <p className="welcome-note">
              Choose a question above, or ask your own below.
            </p>
          </div>
        )}
        <div
          role="log"
          aria-label="Chat messages"
          aria-live="polite"
          aria-relevant="additions"
        >
          {messages.map((message, index) => (
            <ChatMessage key={index} message={message} />
          ))}
        </div>
        {loading && <LoadingIndicator />}
      </div>
    </section>
  );
}
