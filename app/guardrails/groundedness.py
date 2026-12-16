"""Control 20: groundedness. Every number in AI text must match a computed metric; every cited id must exist."""
import re

_ID_LIKE = re.compile(r"\b[A-Za-z]+(?:-[A-Za-z0-9]+)+\b|\b\w+(?::[\w\-.%]+)+|\b(?:19|20)\d{2}(?:-\d{2}){0,2}\b|\bQ[1-4]\b|\bv\d+\b")
_NUM = re.compile(r"(?<![\w.])[-+]?\$?\d[\d,]*(?:\.\d+)?\s?(?:%|k\b|K\b)?")
_COUNTING = re.compile(r"^\s*(?:key|top|main|major|critical|operational|priority|recommended|next|more|further)?\s*(?:risks?|insights?|actions?|steps?|"
                       r"priorit(?:y|ies)|issues?|products?|skus?|categories|causes?|drivers?|areas?|items?|things|fixes?|reasons?|months?|weeks?|days?)\b", re.I)


def numbers_in(text: str) -> list[float]:
    t = _ID_LIKE.sub(" ", text or "")
    t = re.sub(r"(?m)^\s*\d+[.)]\s", " ", t)  # list markers
    out = []
    for m in _NUM.finditer(t):
        raw = m.group(0)
        s = re.sub(r"[^\d.\-]", "", raw.replace(",", ""))
        if s in ("", "-", "."):
            continue
        try:
            v = float(s)
        except ValueError:
            continue
        if raw.strip().lower().endswith("k"):
            v *= 1000
        plain_int = v.is_integer() and 1 <= v <= 5 and not re.search(r"[%$]", raw) and "." not in raw
        if plain_int and _COUNTING.match(t[m.end():m.end() + 30]):
            continue
        out.append(v)
    return out


def allowed_numbers(metrics: dict, extra_texts: list[str] | None = None) -> list[float]:
    vals = []
    for v in metrics.values():
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        vals.append(float(v))
        if 0 <= v <= 1:
            vals.append(float(v) * 100)
    for t in extra_texts or []:
        vals.extend(numbers_in(t))
    return vals


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.011, 0.0015 * abs(b))


def check_numbers(text: str, metrics: dict, extra_texts: list[str] | None = None) -> tuple[bool, list[float]]:
    allowed = allowed_numbers(metrics, extra_texts)
    bad = [n for n in numbers_in(text) if not any(_close(n, a) for a in allowed)]
    return (not bad), bad


def check_ids(cited: list[str], existing: set[str]) -> tuple[bool, list[str]]:
    missing = [c for c in cited if c not in existing]
    return (not missing), missing
