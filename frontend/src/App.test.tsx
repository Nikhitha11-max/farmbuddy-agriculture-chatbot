import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi, test, expect, beforeEach } from "vitest";
import App from "./App";
import { CHAT_TIMEOUT_MS } from "./services/chatApi";
import { recentHistory, type Message } from "./types/chat";
beforeEach(() => sessionStorage.clear());
function mockFetch(answer = "Test answer") {
  return vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ response: answer }),
    }),
  );
}
function input() {
  return screen.getByRole("textbox", { name: "Your farming question" });
}
function send() {
  return screen.getByRole("button", { name: "Send question" });
}

test("welcomes the user and prevents empty submissions", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  expect(screen.getByText(/Hi, I’m FarmBuddy/)).toBeInTheDocument();
  expect(send()).toBeDisabled();
  await userEvent.type(input(), "   {Enter}");
  expect(fetch).not.toHaveBeenCalled();
});

test("sends questions and preserves ordered follow-up context", async () => {
  mockFetch();
  render(<App />);
  await userEvent.type(input(), "How do I grow tomatoes?{Enter}");
  expect(await screen.findByText("Test answer")).toBeInTheDocument();
  await userEvent.type(input(), "What about soil?");
  await userEvent.click(send());
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
  const options = vi.mocked(fetch).mock.calls[1][1]!;
  expect(JSON.parse(options.body as string)).toEqual({
    message: "What about soil?",
    language: "auto",
    history: [
      { role: "user", content: "How do I grow tomatoes?" },
      { role: "assistant", content: "Test answer" },
    ],
  });
});

test("shows loading and blocks duplicate submissions", async () => {
  let finish!: (value: unknown) => void;
  vi.stubGlobal(
    "fetch",
    vi.fn(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    ),
  );
  render(<App />);
  await userEvent.type(input(), "Tomatoes{Enter}");
  expect(screen.getByRole("status")).toHaveTextContent("thinking");
  expect(send()).toBeDisabled();
  fireEvent.keyDown(input(), { key: "Enter" });
  expect(fetch).toHaveBeenCalledTimes(1);
  await act(async () =>
    finish({ ok: true, json: async () => ({ response: "Done" }) }),
  );
  expect(await screen.findByText("Done")).toBeInTheDocument();
});

test("clear resets the conversation and ignores a stale response", async () => {
  let finish!: (value: unknown) => void;
  vi.stubGlobal(
    "fetch",
    vi.fn(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    ),
  );
  render(<App />);
  await userEvent.type(input(), "Tomatoes{Enter}");
  const signal = vi.mocked(fetch).mock.calls[0][1]!.signal!;
  await userEvent.click(screen.getByRole("button", { name: /Clear chat/ }));
  expect(signal.aborted).toBe(true);
  await act(async () =>
    finish({ ok: true, json: async () => ({ response: "Stale answer" }) }),
  );
  expect(screen.queryByText("Stale answer")).not.toBeInTheDocument();
  expect(screen.getByText(/Hi, I’m FarmBuddy/)).toBeInTheDocument();
  expect(input()).toHaveValue("");
  expect(screen.getByText("Chat cleared. Start fresh.")).toBeInTheDocument();
});

test("safe errors keep the question ready to retry", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 502 }));
  render(<App />);
  await userEvent.type(input(), "Tomatoes{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Please try again",
  );
  expect(input()).toHaveValue("Tomatoes");
  mockFetch("Recovered");
  await userEvent.click(send());
  expect(await screen.findByText("Recovered")).toBeInTheDocument();
  expect(
    JSON.parse(vi.mocked(fetch).mock.calls[0][1]!.body as string).history,
  ).toEqual([]);
});

test("Shift+Enter inserts a newline without sending", async () => {
  vi.stubGlobal("fetch", vi.fn());
  render(<App />);
  await userEvent.type(input(), "First{Shift>}{Enter}{/Shift}Second");
  expect(input()).toHaveValue("First\nSecond");
  expect(fetch).not.toHaveBeenCalled();
});

test("suggested questions populate the composer", async () => {
  render(<App />);
  await userEvent.click(
    screen.getByRole("button", { name: /Grow with confidence/ }),
  );
  expect(input()).toHaveValue("How do I grow tomatoes?");
  expect(input()).toHaveFocus();
});

test("history keeps complete pairs within count and character bounds", () => {
  const messages: Message[] = Array.from({ length: 20 }, (_, i) => ({
    role: i % 2 ? "assistant" : "user",
    content: "x".repeat(3000),
  }));
  const history = recentHistory(messages);
  expect(history).toHaveLength(8);
  expect(history[0].role).toBe("user");
  expect(history.at(-1)?.role).toBe("assistant");
});

test("network failures display a connection error", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
  );
  render(<App />);
  await userEvent.type(input(), "Tomatoes{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Check your connection",
  );
});

test("times out a stalled request and restores the draft", async () => {
  vi.useFakeTimers();
  vi.stubGlobal(
    "fetch",
    vi.fn(
      (_url, options: RequestInit) =>
        new Promise((_resolve, reject) => {
          options.signal?.addEventListener("abort", () =>
            reject(new DOMException("Aborted", "AbortError")),
          );
        }),
    ),
  );
  try {
    render(<App />);
    fireEvent.change(input(), { target: { value: "Tomatoes" } });
    fireEvent.click(send());
    await act(async () => {
      await vi.advanceTimersByTimeAsync(CHAT_TIMEOUT_MS);
    });
    expect(screen.getByRole("alert")).toHaveTextContent("took too long");
    expect(input()).toHaveValue("Tomatoes");
    expect(send()).toBeEnabled();
  } finally {
    vi.useRealTimers();
  }
});

test.each([
  ["response_too_long", "FarmBuddy's answer reached its length limit. Please ask about one specific point at a time."],
  [
    "ai_unavailable",
    "FarmBuddy's local AI service is unavailable. Please start Ollama and try again.",
  ],
  [
    "model_not_found",
    "The FarmBuddy AI model is not installed. Please install the configured Ollama model.",
  ],
])("shows the actionable local AI error %s", async (code, message) => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 503,
      json: async () => ({ code, detail: "private stack trace" }),
    }),
  );
  render(<App />);
  await userEvent.type(input(), "Tomatoes{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
  expect(screen.getByRole("alert")).not.toHaveTextContent(
    "private stack trace",
  );
});

test("uses the supplied logo and the 4,000-character input limit", () => {
  render(<App />);
  expect(screen.getByRole("img", { name: "FarmBuddy" })).toHaveAttribute(
    "src",
    "/farmbuddy-logo.png",
  );
  expect(input()).toHaveAttribute("maxlength", "4000");
  expect(
    screen.getByRole("combobox", { name: "Response language" }),
  ).toHaveValue("auto");
});

test("history retains only the latest five complete exchanges", () => {
  const messages: Message[] = Array.from({ length: 14 }, (_, i) => ({
    role: i % 2 ? "assistant" : "user",
    content: String(i),
  }));
  expect(recentHistory(messages)).toEqual(messages.slice(4));
});

test("sends the selected language and preserves history when switching languages", async () => {
  mockFetch("A first reply");
  render(<App />);
  const selector = screen.getByRole("combobox", { name: "Response language" });
  await userEvent.selectOptions(selector, "te");
  await userEvent.type(input(), "Tomatoes{Enter}");
  expect(await screen.findByText("A first reply")).toBeInTheDocument();
  expect(screen.getByLabelText("FarmBuddy message")).toHaveAttribute(
    "lang",
    "te",
  );
  await userEvent.selectOptions(selector, "hi");
  await userEvent.type(input(), "What about water?{Enter}");
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
  const payload = JSON.parse(vi.mocked(fetch).mock.calls[1][1]!.body as string);
  expect(payload.language).toBe("hi");
  expect(payload.history).toEqual([
    { role: "user", content: "Tomatoes" },
    { role: "assistant", content: "A first reply" },
  ]);
  await waitFor(() => expect(send()).toBeDisabled());
  await userEvent.click(screen.getByRole("button", { name: "Clear chat" }));
  expect(selector).toHaveValue("hi");
});


test("keeps a question ready to retry when the model uses the wrong language", async () => {
 vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ok:false,status:502,json:async()=>({code:'response_language_mismatch'})}));
 render(<App/>);
 await userEvent.selectOptions(screen.getByRole('combobox',{name:'Response language'}),'te');
 await userEvent.type(input(),'Tomatoes{Enter}');
 expect(await screen.findByRole('alert')).toHaveTextContent('did not use the selected language');
 expect(input()).toHaveValue('Tomatoes');
});


test("restores session preference and displays the auto-resolved response language", async () => {
  sessionStorage.setItem("farmbuddy-language", "auto");
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ok: true, json: async () => ({response: "మీ జిల్లా ఏది?", language: "te"})}));
  const view = render(<App />);
  await userEvent.type(input(), "Patti panta eppudu veyali?{Enter}");
  expect(await screen.findByText("మీ జిల్లా ఏది?")).toBeInTheDocument();
  expect(screen.getByLabelText("FarmBuddy message")).toHaveAttribute("lang", "te");
  await userEvent.selectOptions(screen.getByRole("combobox"), "hi");
  view.unmount();
  render(<App />);
  expect(screen.getByRole("combobox")).toHaveValue("hi");
});

test("browser watchdog leaves room for every supported backend timeout", () => {
  expect(CHAT_TIMEOUT_MS).toBeGreaterThan(600000);
});
