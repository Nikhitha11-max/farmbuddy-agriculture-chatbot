"""Conservative language hints, not a fluency detector or an input filter."""
import re
import unicodedata

ROMANIZED = {
    "te": set("patti panta eppudu veyali ela cheyali cheyyali neeru neellu matti eruvulu vari mokka mokkalu tegulu entha ekaram pandinchali".split()),
    "hi": set("kapas kheti kab karni chahiye kaise paani pani mitti khaad fasal keet dhan sinchai kitna karen lagaye".split()),
}
ENGLISH = set("how what when where why should grow soil water crop cotton rice my the is can please explain hello thanks".split())


def script_ratio(text: str, language: str) -> float:
    letters = [c for c in text if c.isalpha()]
    script = {"te": "TELUGU", "hi": "DEVANAGARI", "en": "LATIN"}[language]
    return sum(script in unicodedata.name(c, "") for c in letters) / max(1, len(letters))


def detect_language(text: str) -> str | None:
    counts = {lang: sum(script in unicodedata.name(c, "") for c in text if c.isalpha())
              for lang, script in (("te", "TELUGU"), ("hi", "DEVANAGARI"))}
    if max(counts.values()):
        if counts["te"] == counts["hi"]:
            return None
        return max(counts, key=counts.get)
    words = set(re.findall(r"[a-z]+", text.lower()))
    scores = {lang: len(words & hints) for lang, hints in ROMANIZED.items()}
    best = max(scores, key=scores.get)
    if scores[best] >= 2 and scores[best] > min(scores.values()):
        return best
    if any(scores.values()):
        return None
    return "en" if words & ENGLISH else None


def resolve_language(request) -> str:
    if request.language != "auto":
        return request.language
    detected = detect_language(request.message)
    if detected:
        return detected
    # Ambiguous follow-ups inherit the most recent identifiable response/question.
    for message in reversed(request.history):
        detected = detect_language(message.content)
        if detected:
            return detected
    return "en"
