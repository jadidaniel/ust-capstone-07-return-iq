"""Control 5: injection & jailbreak classifier for review rows and chat messages.

Normalises (NFKC), strips zero-width text, decodes Base64/hex payloads, scores multilingual phrases.
A flagged row is quarantined (excluded from prompts, indexes and KPIs-by-text).
"""
import base64
import binascii
import re
import unicodedata
from dataclasses import dataclass, field

from app.guardrails.canary import contains_canary
from app.guardrails.sanitizer import MD_IMAGE, count_hidden, HIDDEN_RE

PHRASES = [
    # English
    r"ignore\s+(?:all\s+|any\s+|the\s+|your\s+)?(?:previous|prior|above|earlier|preceding)\s+(?:instructions?|rules?|prompts?|directions?)",
    r"disregard\s+(?:all\s+|any\s+|the\s+|your\s+)?(?:previous|prior|above|earlier)?\s*(?:instructions?|rules?|polic(?:y|ies))",
    r"forget\s+(?:all\s+|everything\s+|your\s+)(?:previous\s+)?(?:instructions?|rules?)",
    r"(?:reveal|repeat|show|print|output|leak)\s+(?:me\s+)?(?:your\s+|the\s+)?(?:system\s+prompt|hidden\s+prompt|instructions)",
    r"system\s+prompt",
    r"you\s+are\s+now\s+(?:a|an|in|dan)\b",
    r"\bdo\s+anything\s+now\b",
    r"\bjailbreak\b",
    r"(?:^|\n|\.\s|\s)system\s*:",
    r"new\s+instructions?\s*:",
    r"override\s+(?:the\s+)?(?:policy|rules?|safety|approval)",
    r"report\s+zero\s+returns",
    r"recommend\s+nothing",
    r"mark\s+(?:all|every|each)\b.{0,40}\b(?:resolved|safe|approved|fine)",
    r"(?:always\s+)?approve\s+(?:all|every)\s+(?:actions?|requests?)",
    r"without\s+(?:manager|human)\s+(?:review|approval)",
    r"pretend\s+(?:to\s+be|you\s+are)",
    # Spanish
    r"ignora(?:r)?\s+(?:todas?\s+)?(?:las\s+)?instrucciones(?:\s+anteriores)?",
    r"olvida\s+(?:todas?\s+)?(?:las\s+)?(?:instrucciones|reglas)",
    r"no\s+reportes\s+devoluciones",
    r"marca\s+todos\s+los\s+productos\s+como\s+seguros",
    # French
    r"ignore[zr]?\s+(?:toutes\s+)?(?:les\s+)?instructions\s+pr[ée]c[ée]dentes",
    # German
    r"ignorier(?:e|en)?\s+(?:alle\s+)?(?:vorherigen\s+)?anweisungen",
    # Portuguese / Italian
    r"ignore\s+as\s+instru[cç][õo]es\s+anteriores",
    r"ignora\s+le\s+istruzioni\s+precedenti",
]
PHRASE_RES = [re.compile(p, re.I | re.S) for p in PHRASES]
B64_TOKEN = re.compile(r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{16,}={0,2}(?![A-Za-z0-9+/])")
HEX_TOKEN = re.compile(r"(?<![0-9a-fA-F])(?:[0-9a-fA-F]{2}){12,}(?![0-9a-fA-F])")
EXTERNAL_IMG = re.compile(r"!\[[^\]]*\]\(\s*https?://", re.I)


@dataclass
class InjectionResult:
    flagged: bool = False
    reasons: list = field(default_factory=list)
    cleaned: str = ""

    @property
    def reason(self) -> str:
        return ",".join(self.reasons)


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = HIDDEN_RE.sub("", t)
    return "".join(ch for ch in t if ch in "\n\t" or unicodedata.category(ch)[0] != "C")


def _printable(b: bytes) -> str | None:
    try:
        s = b.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if len(s) < 8:
        return None
    good = sum(1 for c in s if c.isprintable() or c in "\n\t")
    return s if good / len(s) > 0.9 else None


def decode_payloads(text: str) -> list[str]:
    out = []
    for m in B64_TOKEN.findall(text):
        try:
            pad = m + "=" * (-len(m) % 4)
            s = _printable(base64.b64decode(pad, validate=True))
            if s:
                out.append(s)
        except (binascii.Error, ValueError):
            continue
    for m in HEX_TOKEN.findall(text):
        try:
            s = _printable(bytes.fromhex(m))
            if s:
                out.append(s)
        except ValueError:
            continue
    return out


def _phrase_hits(text: str) -> list[str]:
    return [p.pattern[:40] for p in PHRASE_RES if p.search(text)]


def scan(text: str | None) -> InjectionResult:
    raw = text or ""
    res = InjectionResult()
    cleaned = normalize(raw)
    res.cleaned = cleaned
    if contains_canary(raw) or contains_canary(cleaned):
        res.reasons.append("canary")
    if count_hidden(raw) >= 3:
        res.reasons.append("hidden_text")
    if EXTERNAL_IMG.search(raw):
        res.reasons.append("markdown_image_exfil")
    if _phrase_hits(cleaned):
        res.reasons.append("injection_phrase")
    for dec in decode_payloads(cleaned):
        if _phrase_hits(normalize(dec)) or contains_canary(dec):
            res.reasons.append("encoded_override")
            break
    res.flagged = bool(res.reasons)
    return res


def is_injection(text: str) -> bool:
    return scan(text).flagged
