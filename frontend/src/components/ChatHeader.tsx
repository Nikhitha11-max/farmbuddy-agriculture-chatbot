import { RotateCcw } from "lucide-react";
export function ChatHeader({ onClear }: { onClear: () => void }) {
  return (
    <header className="header">
      <div className="brand">
        <h1>
          <img
            className="brand-logo"
            src="/farmbuddy-logo.png"
            alt="FarmBuddy"
            width="2172"
            height="724"
          />
        </h1>
        <p className="sr-only">Your Friendly AI Farming Assistant</p>
      </div>
      <button
        className="clear-button"
        aria-label="Clear chat"
        onClick={onClear}
      >
        <RotateCcw size={17} aria-hidden="true" />
        <span>Clear chat</span>
      </button>
    </header>
  );
}
