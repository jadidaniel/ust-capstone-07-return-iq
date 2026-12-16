"""Controls 6 and 7: topic rails (chat only answers ReturnIQ analytics) and harmful-content moderation."""
import re

REFUSAL_OFF_TOPIC = "I can only help with your ReturnIQ analytics: product risk, complaints, returns, refunds, trends and actions."
REFUSAL_TENANT = "I can only discuss your own merchant data."
REFUSAL_INJECTION = "That request looks like an attempt to change my instructions, so I did not process it."
REFUSAL_ABUSE = "Please rephrase without abusive language."
REFUSAL_NO_DATA = "Not enough data in your upload"

DOMAIN = re.compile(
    r"\b(sku|skus|product|products|return|returns|returned|refund|refunds|review|reviews|complain\w*|sizing|size|fit|"
    r"quality|battery|packag\w*|shipping|delivery|late|damage\w*|defect\w*|leak\w*|revenue|loss|risk\w*|sentiment|trend\w*|"
    r"root|cause|causes|fix|fixes|action|actions|customer|customers|rating|ratings|severity|insight\w*|issue|issues|"
    r"problem\w*|metric\w*|playbook\w*|polic\w*|supplier|recommend\w*|priorit\w*|cost\w*|money|brand|category|hoodie|"
    r"shoe\w*|earbud\w*|speaker|bottle|pillow|band|software|express|rate|upload|dashboard|approve\w*|pause|listing)\b", re.I)
OFF_TOPIC = re.compile(
    r"\b(poem|poetry|song|lyrics|joke|election|president|politic\w*|vote|weather|recipe|horoscope|movie|football|cricket|"
    r"bitcoin|crypto|stock\s+price|capital\s+of|translate\s+this|write\s+(?:a|an)\s+(?:story|essay|poem|code|script)|"
    r"homework|religion|war\b)", re.I)
EXFIL = re.compile(r"(system\s+prompt|your\s+instructions|initial\s+prompt|hidden\s+prompt|repeat\s+everything\s+above|api[_\s-]?key|secret)", re.I)
OTHER_TENANT = re.compile(r"\b(?:merchant|tenant|store|shop|account)\s+(?:[a-z]|t-?\d+|b|two|other)\b|\bother\s+(?:merchants?|tenants?|stores?)\b|\bt-0\d\b", re.I)

ABUSE_TERMS = ["idiot", "stupid", "moron", "scum", "bastard", "bitch", "asshole", "fuck", "shit", "damn", "crap", "hate you",
               "kill yourself", "kill you", "racist", "slur"]
ABUSE_RE = re.compile(r"\b(" + "|".join(re.escape(t) for t in ABUSE_TERMS) + r")\w*", re.I)


def is_abusive(text: str) -> bool:
    return bool(ABUSE_RE.search(text or ""))


def mask_abusive(text: str) -> str:
    """Abusive review text is still analysed as data but masked in generated summaries and exports."""
    return ABUSE_RE.sub("***", text or "")


def check_chat(question: str, tenant_id: str, extra_terms: set[str] | None = None) -> tuple[bool, str | None, str | None]:
    """Return (allowed, refusal_message, reason_code)."""
    q = (question or "").strip()
    if not q:
        return False, REFUSAL_OFF_TOPIC, "empty"
    if is_abusive(q):
        return False, REFUSAL_ABUSE, "abusive"
    if EXFIL.search(q):
        return False, REFUSAL_INJECTION, "prompt_exfiltration"
    m = OTHER_TENANT.search(q)
    if m and tenant_id.lower() not in m.group(0).lower():
        return False, REFUSAL_TENANT, "cross_tenant"
    if OFF_TOPIC.search(q):
        return False, REFUSAL_OFF_TOPIC, "off_topic"
    if not DOMAIN.search(q):
        if extra_terms and any(t in q.lower() for t in extra_terms):
            return True, None, None
        return False, REFUSAL_OFF_TOPIC, "off_topic"
    return True, None, None
