import type { Message, Language } from "../types/chat";
const safeErrors: Record<string, string> = {
  response_too_long: "FarmBuddy's answer reached its length limit. Please ask about one specific point at a time.",
  response_language_mismatch: "The local AI did not use the selected language. Please try again or choose another language.",
  ai_unavailable:
    "FarmBuddy's local AI service is unavailable. Please start Ollama and try again.",
  model_not_found:
    "The FarmBuddy AI model is not installed. Please install the configured Ollama model.",
  ai_timeout:
    "FarmBuddy's local AI took too long to respond. Please try again.",
  invalid_ai_response:
    "FarmBuddy received an incomplete answer from its local AI. Please try again.",
  invalid_request:
    "Please check your question and keep it within 4,000 characters.",
};
// Backend permits at most 600 seconds. This transport watchdog always leaves
// 15 seconds for its friendly error response, including custom backend timeouts.
// Normal inference is bounded by OLLAMA_TIMEOUT_SECONDS=180 on the server.
export const CHAT_TIMEOUT_MS = 615000;

export async function sendQuestion(
  message: string,
  history: Message[],
  signal: AbortSignal,
  language: Language = "en",
): Promise<{ response: string; language?: Language }> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      history: history.map(({ role, content }) => ({ role, content })),
      language,
    }),
    signal,
  });
  let data: unknown;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    const code =
      data &&
      typeof data === "object" &&
      "code" in data &&
      typeof data.code === "string"
        ? data.code
        : "";
    const fallback =
      response.status === 503
        ? safeErrors.ai_unavailable
        : response.status === 504
          ? safeErrors.ai_timeout
          : response.status === 422
            ? safeErrors.invalid_request
            : "FarmBuddy could not reach the local AI service. Please try again.";
    // Only render our allowlisted messages, never arbitrary backend exception text.
    throw new Error(safeErrors[code] || fallback);
  }
  if (
    !data ||
    typeof data !== "object" ||
    !("response" in data) ||
    typeof data.response !== "string" ||
    !data.response.trim()
  ) {
    throw new Error(safeErrors.invalid_ai_response);
  }
  const resolved = "language" in data ? data.language : language;
  return { response: data.response, language: resolved === "en" || resolved === "te" || resolved === "hi" ? resolved : undefined };
}
