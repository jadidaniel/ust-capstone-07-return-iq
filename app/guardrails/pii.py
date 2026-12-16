"""Control 4: PII & secret redaction. Applies to uploads, chat, embeddings and anything sent to an LLM.

Emails, phone numbers, ID-like patterns and API keys become tokens such as [EMAIL_1].
Card-like numbers (Luhn-valid) are DROPPED, never stored.
"""
import re

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")
SECRET_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"hf_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{20,}"),
]
# Generic government-ID shaped patterns (masked only; never validated or stored)
ID_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b"),
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
]
CARD_CANDIDATE = re.compile(r"(?<![\w])(?:\d[ \-]?){13,19}(?![\w])")
PHONE_CANDIDATE = re.compile(r"(?<![\w.])\+?\(?\d[\d\-\s().]{5,18}\d(?![\w])")
DATE_LIKE = re.compile(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}$|^\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}$")


def luhn_ok(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total, alt = 0, False
    for d in reversed(digits):
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def mask_text(text: str | None) -> tuple[str, dict]:
    """Return (masked_text, counts). counts keys: emails, phones, cards, secrets, ids."""
    counts = {"emails": 0, "phones": 0, "cards": 0, "secrets": 0, "ids": 0}
    if not text:
        return "" if text is None else text, counts
    out = str(text)

    for pat in SECRET_PATTERNS:
        def _s(m):
            counts["secrets"] += 1
            return f"[SECRET_{counts['secrets']}]"
        out = pat.sub(_s, out)

    def _card(m):
        if luhn_ok(m.group(0)):
            counts["cards"] += 1
            return "[CARD_REMOVED]"
        return m.group(0)
    out = CARD_CANDIDATE.sub(_card, out)

    def _email(m):
        counts["emails"] += 1
        return f"[EMAIL_{counts['emails']}]"
    out = EMAIL.sub(_email, out)

    for pat in ID_PATTERNS:
        def _id(m):
            counts["ids"] += 1
            return f"[ID_{counts['ids']}]"
        out = pat.sub(_id, out)

    def _phone(m):
        raw = m.group(0)
        digits = re.sub(r"\D", "", raw)
        if not 7 <= len(digits) <= 15 or DATE_LIKE.match(raw.strip()):
            return raw
        counts["phones"] += 1
        return f"[PHONE_{counts['phones']}]"
    out = PHONE_CANDIDATE.sub(_phone, out)
    return out, counts


def add_counts(a: dict, b: dict) -> dict:
    for k, v in b.items():
        a[k] = a.get(k, 0) + v
    return a


def has_pii(text: str) -> bool:
    _, c = mask_text(text)
    return any(c.values())
