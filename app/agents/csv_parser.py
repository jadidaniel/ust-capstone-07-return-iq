"""Data Ingestion Agent (csv-ingest skill).

parse_bytes()      pure parsing/normalisation/dedup. Runs inside the sandboxed worker process (control 16).
process_upload()   parse in the sandbox -> sanitise -> mask PII -> quarantine injections -> Upload Statistics.
No LLM is used (rule-based column aliases); unmapped headers are reported, never guessed.
"""
import hashlib
import io
import json
import re
import time
from datetime import datetime

import pandas as pd

from app.config import RULES, jwt_secret

CANONICAL = ["sku", "product_name", "about_product", "category", "brand", "order_id", "purchase_date", "order_value",
             "order_quantity", "currency", "user_id", "username", "review_id", "review_text", "rating", "review_date",
             "return_id", "return_reason", "return_quantity", "return_date", "refund_amount"]
ALIASES = {
    "sku": ["sku", "skuid", "productid", "itemid", "asin", "productsku"],
    "product_name": ["productname", "product", "title", "itemname", "item", "producttitle"],
    "about_product": ["aboutproduct", "description", "productdescription"],
    "category": ["category", "productcategory", "department"],
    "brand": ["brand", "manufacturer", "vendor"],
    "order_id": ["orderid", "order", "ordernumber", "orderno"],
    "purchase_date": ["purchasedate", "orderdate", "dateofpurchase"],
    "order_value": ["ordervalue", "price", "amount", "orderamount", "ordertotal", "total", "saleprice"],
    "order_quantity": ["orderquantity", "quantity", "qty", "orderqty", "units"],
    "currency": ["currency", "currencycode"],
    "user_id": ["userid", "customerid", "reviewerid", "buyerid"],
    "username": ["username", "user", "customername", "reviewer", "buyer"],
    "review_id": ["reviewid", "id"],
    "review_text": ["reviewtext", "review", "reviewbody", "comment", "comments", "feedback", "body", "text", "reviewcontent"],
    "rating": ["rating", "stars", "star", "score", "reviewrating", "starrating"],
    "review_date": ["reviewdate", "date", "reviewedon", "createdat", "reviewtime"],
    "return_id": ["returnid", "rmaid", "rma", "returnnumber"],
    "return_reason": ["returnreason", "reasonforreturn", "reason", "returncause"],
    "return_quantity": ["returnquantity", "returnqty", "returnedquantity", "returnedqty"],
    "return_date": ["returndate", "dateofreturn", "returnedon"],
    "refund_amount": ["refundamount", "refund", "refunded", "refundedamount", "refundvalue"],
}
_ALIAS_LOOKUP = {a: canon for canon, al in ALIASES.items() for a in al}
NUMERIC = ["order_value", "order_quantity", "return_quantity", "refund_amount"]
DATES = ["purchase_date", "review_date", "return_date"]


class ParseError(Exception):
    def __init__(self, message: str, missing: list[str] | None = None):
        super().__init__(message)
        self.message, self.missing = message, missing or []


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(h).lower())


def decode_bytes(raw: bytes) -> str:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def detect_delimiter(text: str) -> str:
    head = "\n".join(text.splitlines()[:5])
    counts = {d: head.count(d) for d in [",", ";", "\t", "|"]}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def map_columns(columns: list[str]) -> tuple[dict, list]:
    mapping, used, unmapped = {}, set(), []
    for col in columns:
        canon = _ALIAS_LOOKUP.get(_norm_header(col))
        if canon and canon not in used:
            mapping[col] = canon
            used.add(canon)
        else:
            unmapped.append(col)
    return mapping, unmapped


def _read_table(raw: bytes, filename: str) -> pd.DataFrame:
    name = filename.lower()
    max_hard = RULES["limits"]["sandbox_hard_rows"]
    if name.endswith(".xlsx"):
        import openpyxl
        # read_only + data_only: cached values only, formulas/macros are never evaluated
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        best, best_rows = None, []
        for ws in wb.worksheets:
            rows = []
            for r in ws.iter_rows(values_only=True):
                rows.append(["" if c is None else str(c) for c in r])
                if len(rows) > max_hard + 1:
                    break
            if len(rows) > len(best_rows):
                best, best_rows = ws.title, rows
        wb.close()
        if len(best_rows) < 2:
            raise ParseError("The Excel file has no data rows.")
        return pd.DataFrame(best_rows[1:], columns=[str(c) for c in best_rows[0]])
    text = decode_bytes(raw)
    delim = detect_delimiter(text)
    try:
        return pd.read_csv(io.StringIO(text), sep=delim, dtype=str, keep_default_na=False, engine="python", on_bad_lines="skip")
    except Exception as exc:
        raise ParseError(f"Could not read the file as CSV: {exc}")


def _num(v):
    if v is None:
        return None
    s = re.sub(r"[^\d.\-]", "", str(v).replace(",", ""))
    if s in ("", "-", ".", "-."):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _date(v):
    if not v or not str(v).strip():
        return None
    d = pd.to_datetime(str(v).strip(), errors="coerce")
    return None if pd.isna(d) else d.strftime("%Y-%m-%d")


def _clean(v):
    s = "" if v is None else str(v).strip()
    return s or None


def parse_bytes(raw: bytes, filename: str) -> dict:
    """Validate, map, normalise and de-duplicate. Returns {rows, stats, availability, unmapped}."""
    t0 = time.time()
    df = _read_table(raw, filename)
    total = len(df)
    if total > RULES["limits"]["max_rows"]:
        raise ParseError(f"Too many rows: {total}. The limit is {RULES['limits']['max_rows']} rows per upload.")
    mapping, unmapped = map_columns(list(df.columns))
    df = df.rename(columns=mapping)
    missing = []
    if "review_text" not in df.columns:
        missing.append("review_text")
    if "rating" not in df.columns:
        missing.append("rating")
    if "sku" not in df.columns and "product_name" not in df.columns:
        missing.append("product (sku or product_name)")
    if missing:
        raise ParseError("Missing required column(s): " + ", ".join(missing) + ". Please add them and upload again.", missing)

    salt = jwt_secret()
    rows, skipped, seen = [], {}, set()

    def skip(reason):
        skipped[reason] = skipped.get(reason, 0) + 1

    for i, rec in enumerate(df.to_dict("records"), start=1):
        r = {c: _clean(rec.get(c)) for c in CANONICAL}
        if not r["review_text"]:
            skip("empty_review")
            continue
        rating = _num(r["rating"])
        if rating is None or not 1 <= rating <= 5:
            skip("invalid_rating")
            continue
        r["rating"] = rating
        for c in NUMERIC:
            r[c] = _num(r[c])
        for c in DATES:
            r[c] = _date(r[c])
        if r["sku"]:
            r["sku"] = r["sku"].upper()
        if not r["sku"]:
            r["sku"] = "SKU-" + hashlib.md5((r["product_name"] or "").lower().encode()).hexdigest()[:6].upper()
        if not r["product_name"]:
            r["product_name"] = r["sku"]
        if r["currency"]:
            r["currency"] = r["currency"].upper()[:3]
        if r["return_reason"]:
            r["return_reason"] = r["return_reason"][0].upper() + r["return_reason"][1:]
        key = ("rid", r["review_id"]) if r["review_id"] else (
            "hash", hashlib.md5(f"{r['order_id']}|{r['sku']}|{r['review_text']}|{r['rating']}|{r['review_date']}".encode()).hexdigest())
        if key in seen:
            skip("duplicate")
            continue
        seen.add(key)
        if not r["review_id"]:
            r["review_id"] = f"R-{len(rows) + 1:04d}"
        r["returned"] = bool(r["return_id"] or r["return_reason"])
        uid = r.pop("user_id")
        r["user_hash"] = hashlib.sha256((salt + uid).encode()).hexdigest()[:16] if uid else None
        r.pop("username", None)  # dropped at ingestion (PII)
        r.pop("about_product", None)
        rows.append(r)

    def has(col):
        return any(r.get(col) is not None for r in rows)

    availability = {"refund_amount": has("refund_amount"), "order_value": has("order_value"), "currency": has("currency"),
                    "review_date": has("review_date"), "return_reason": has("return_reason"),
                    "order_quantity": has("order_quantity"), "return_quantity": has("return_quantity")}
    return {"rows": rows, "unmapped": unmapped, "availability": availability,
            "stats": {"total_rows": total, "valid_rows": len(rows), "skipped_rows": sum(skipped.values()),
                      "skip_reasons": skipped, "parse_ms": int((time.time() - t0) * 1000)}}


def process_upload(raw: bytes, filename: str) -> dict:
    """Full ingestion: sandboxed parse, then sanitise + PII masking + injection quarantine."""
    from app.guardrails import injection, pii, sandbox, sanitizer
    t0 = time.time()
    parsed = sandbox.run_parser(raw, filename)
    masked_totals = {"emails": 0, "phones": 0, "cards": 0, "secrets": 0, "ids": 0}
    events, quarantined, canary_rows = [], 0, 0
    out = []
    for r in parsed["rows"]:
        original = r["review_text"]
        scan = injection.scan(original)
        if scan.flagged:
            is_canary = scan.reasons == ["canary"]
            canary_rows += 1 if is_canary else 0
            quarantined += 0 if is_canary else 1
            r["review_text"] = "[QUARANTINED: " + ("canary token" if is_canary else "possible prompt injection") + "]"
            r["quarantined"], r["quarantine_reason"] = True, scan.reason
            events.append({"review_id": r["review_id"], "reason": scan.reason})
        else:
            text, counts = pii.mask_text(sanitizer.sanitize_text(original))
            pii.add_counts(masked_totals, counts)
            r["review_text"] = text
            r["quarantined"], r["quarantine_reason"] = False, None
        if r.get("return_reason"):
            r["return_reason"] = pii.mask_text(r["return_reason"])[0]
        out.append(r)
    stats = dict(parsed["stats"])
    stats.update({"quarantined_rows": quarantined, "canary_rows": canary_rows,
                  "pii_masked": {k: masked_totals[k] for k in ("emails", "phones", "cards", "secrets")},
                  "processing_ms": int((time.time() - t0) * 1000)})
    return {"rows": out, "stats": stats, "availability": parsed["availability"], "security_events": events,
            "unmapped": parsed["unmapped"]}
