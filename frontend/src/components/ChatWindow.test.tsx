import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { ChatWindow } from "./ChatWindow";
import type { Message } from "../types/chat";

test("preserves reading position for an incoming answer, and follows a new user question", () => {
  const messages: Message[] = [
    { role: "user", content: "Soil?" },
    { role: "assistant", content: "Check drainage." },
  ];
  const { rerender } = render(
    <ChatWindow messages={messages} loading={false} onSuggest={vi.fn()} />,
  );
  const viewport = screen.getByRole("region", { name: "Conversation" });
  Object.defineProperties(viewport, {
    scrollHeight: { value: 1200, configurable: true },
    clientHeight: { value: 400, configurable: true },
  });
  viewport.scrollTop = 100;
  fireEvent.scroll(viewport);
  const incoming: Message[] = [
    ...messages,
    { role: "assistant", content: "More details." },
  ];
  rerender(
    <ChatWindow messages={incoming} loading={false} onSuggest={vi.fn()} />,
  );
  expect(viewport.scrollTop).toBe(100);
  rerender(
    <ChatWindow
      messages={[...incoming, { role: "user", content: "And watering?" }]}
      loading={true}
      onSuggest={vi.fn()}
    />,
  );
  expect(viewport.scrollTop).toBe(1200);
  rerender(<ChatWindow messages={[]} loading={false} onSuggest={vi.fn()} />);
  expect(viewport.scrollTop).toBe(0);
});

test("follows an incoming answer when already near the bottom", () => {
  const messages: Message[] = [{ role: "user", content: "Soil?" }];
  const { rerender } = render(
    <ChatWindow messages={messages} loading={true} onSuggest={vi.fn()} />,
  );
  const viewport = screen.getByRole("region", { name: "Conversation" });
  Object.defineProperties(viewport, {
    scrollHeight: { value: 1000, configurable: true },
    clientHeight: { value: 400, configurable: true },
  });
  viewport.scrollTop = 580;
  fireEvent.scroll(viewport);
  rerender(
    <ChatWindow
      messages={[
        ...messages,
        { role: "assistant", content: "Check drainage." },
      ]}
      loading={false}
      onSuggest={vi.fn()}
    />,
  );
  expect(viewport.scrollTop).toBe(1000);
});
