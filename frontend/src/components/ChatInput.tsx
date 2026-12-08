import { Send, LoaderCircle } from "lucide-react";
import type { RefObject } from "react";
import { MAX_MESSAGE } from "../types/chat";
export function ChatInput({
  value,
  onChange,
  onSend,
  loading,
  inputRef,
}: {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  loading: boolean;
  inputRef: RefObject<HTMLTextAreaElement | null>;
}) {
  return (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        onSend();
      }}
    >
      <label htmlFor="question" className="sr-only">
        Your farming question
      </label>
      <div className="input-row">
        <textarea
          ref={inputRef}
          id="question"
          placeholder="Ask a farming question…"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          maxLength={MAX_MESSAGE}
          rows={2}
          readOnly={loading}
          aria-describedby="input-help"
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              onSend();
            }
          }}
        />
        <button
          className="send-button"
          type="submit"
          disabled={loading || !value.trim()}
          aria-label="Send question"
        >
          {loading ? (
            <LoaderCircle
              className="animate-spin"
              size={19}
              aria-hidden="true"
            />
          ) : (
            <Send className="send-icon" size={19} aria-hidden="true" />
          )}
          <span>Send</span>
        </button>
      </div>
      <div className="input-footer" id="input-help">
        <span>Enter to send · Shift + Enter for a new line</span>
        <span>{value.length.toLocaleString()} / 4,000</span>
      </div>
    </form>
  );
}
