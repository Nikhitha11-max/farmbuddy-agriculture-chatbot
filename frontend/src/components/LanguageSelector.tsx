import { ChevronDown, Languages } from "lucide-react";
import type { Language } from "../types/chat";

export const languageNames: Record<Language, string> = {
  auto: "Auto Detect",
  en: "English",
  te: "Telugu",
  hi: "Hindi",
};

export function LanguageSelector({
  value,
  onChange,
  disabled,
}: {
  value: Language;
  onChange: (language: Language) => void;
  disabled: boolean;
}) {
  return (
    <div className="language-control">
      <Languages size={16} aria-hidden="true" />
      <label className="sr-only" htmlFor="response-language">
        Response language
      </label>
      <select
        id="response-language"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value as Language)}
      >
        <option value="auto">Auto Detect</option>
        <option value="en">English</option>
        <option value="te">తెలుగు · Telugu</option>
        <option value="hi">हिन्दी · Hindi</option>
      </select>
      <ChevronDown size={14} className="language-chevron" aria-hidden="true" />
    </div>
  );
}
