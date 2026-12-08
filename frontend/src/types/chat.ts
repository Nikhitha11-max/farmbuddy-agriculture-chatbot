export type Language = "auto" | "en" | "te" | "hi";
export type Message = {
  role: "user" | "assistant";
  content: string;
  language?: Language;
};
export const MAX_MESSAGE = 4000;
export function recentHistory(messages: Message[]): Message[] {
  const history = messages.slice(-10);
  while (
    history.reduce((total, item) => total + item.content.length, 0) > 24000
  )
    history.splice(0, 2);
  return history;
}
