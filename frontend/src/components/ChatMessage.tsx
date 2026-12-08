import { Sprout, UserRound } from "lucide-react";
import Markdown from "react-markdown";
import type { Message } from "../types/chat";
export function ChatMessage({ message }: { message: Message }) {
  const assistant = message.role === "assistant";
  return (
    <article
      className={`message ${assistant ? "assistant" : "user"}`}
      lang={assistant ? message.language : undefined}
      aria-label={assistant ? "FarmBuddy message" : "Your message"}
    >
      <span className="avatar" aria-hidden="true">
        {assistant ? <Sprout size={19} /> : <UserRound size={19} />}
      </span>
      <div className="message-body">
        <p className="message-label">{assistant ? "FarmBuddy" : "You"}</p>
        <div className={`bubble ${assistant ? "markdown" : ""}`}>
          {assistant ? (
            <Markdown
              skipHtml
              disallowedElements={["img"]}
              components={{
                h1: ({ children }) => <h3>{children}</h3>,
                h2: ({ children }) => <h3>{children}</h3>,
                a: ({ href, children }) =>
                  href ? (
                    <a href={href} target="_blank" rel="noopener noreferrer">
                      {children}
                    </a>
                  ) : (
                    <span>{children}</span>
                  ),
              }}
            >
              {message.content}
            </Markdown>
          ) : (
            message.content
          )}
        </div>
      </div>
    </article>
  );
}
