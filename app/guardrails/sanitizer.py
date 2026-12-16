"""Control 10: document sanitiser. Strips HTML, comments, hidden/zero-width text and markdown links/images
before indexing and again before prompting."""
import re
import unicodedata

HIDDEN_CHARS = "​‌‍⁠﻿­᠎‪‫‬‭‮⁦⁧⁨⁩"
HIDDEN_RE = re.compile(f"[{HIDDEN_CHARS}]")
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
HTML_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
MD_LINK = re.compile(r"\[([^\]]*)\]\((?:[^)]*)\)")
BARE_URL = re.compile(r"https?://\S+")


def count_hidden(text: str) -> int:
    return len(HIDDEN_RE.findall(text or ""))


def sanitize_text(text: str | None, strip_urls: bool = False) -> str:
    if not text:
        return ""
    t = unicodedata.normalize("NFKC", str(text))
    t = HTML_COMMENT.sub(" ", t)
    t = HIDDEN_RE.sub("", t)
    t = MD_IMAGE.sub(" ", t)
    t = MD_LINK.sub(r"\1", t)
    t = HTML_TAG.sub(" ", t)
    if strip_urls:
        t = BARE_URL.sub("[link removed]", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()
