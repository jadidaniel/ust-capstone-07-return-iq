"""Analytics Aggregation Agent (metrics-aggregator skill). Pure pandas: the LLM NEVER computes a metric.

compute_dashboard() returns the dashboard JSON plus a flat `metrics` dict (metric_id -> value). Every number the
Insight Agent may quote must come from that dict (groundedness check, control 20).
Trends are never simulated: without dates the answer is "Not available".
"""
import re
from collections import Counter

import pandas as pd

from app.config import DEFAULT_AOV, RULES

SEV = RULES["risk"]["severity_scale"]
W = RULES["risk"]["weights"]
HIGH_RISK = RULES["risk"]["high_risk_at"]
MIN_CONF = RULES["min_confidence"]
STOP = {"of", "the", "a", "an", "and", "or", "to", "in", "on", "with", "for", "is", "are", "too", "very", "not", "no"}

REVIEW_COLS = ["review_id", "sku", "product_name", "category", "order_id", "order_value", "order_quantity", "rating",
               "review_date", "return_reason", "return_quantity", "refund_amount", "returned", "quarantined", "review_text"]
ANALYSIS_COLS = ["review_id", "sentiment", "category", "issue", "severity", "root_cause", "confidence", "suggested_fix",
                 "analysis_status", "provider", "possible_injection"]


def _f(x):
    return None if x is None or (isinstance(x, float) and pd.isna(x)) else float(x)


def reviews_to_dicts(rows) -> list[dict]:
    return [{c: getattr(r, c, None) for c in REVIEW_COLS} for r in rows]


def analyses_to_dicts(rows) -> list[dict]:
    return [{c: getattr(a, c, None) for c in ANALYSIS_COLS} for a in rows]


def _tokens(s: str) -> frozenset:
    return frozenset(w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in STOP)


def cluster_labels(strings: list[str]) -> dict[str, str]:
    """Greedy token-overlap clustering so 'runs small' / 'sizing runs small' group together. Returns raw->label."""
    counts = Counter(s.strip().lower() for s in strings if s and s.strip())
    clusters: list[tuple[frozenset, str, Counter]] = []
    mapping = {}
    for s, _ in counts.most_common():
        t = _tokens(s)
        placed = False
        for i, (ct, label, members) in enumerate(clusters):
            inter = len(t & ct)
            union = len(t | ct) or 1
            if inter / union >= 0.5:
                members[s] = counts[s]
                mapping[s] = label
                placed = True
                break
        if not placed:
            clusters.append((t, s, Counter({s: counts[s]})))
            mapping[s] = s
    return mapping


def _leakage_row(df: pd.DataFrame) -> pd.Series:
    """order_value x (return_qty / order_qty) for returned rows; falls back to order_value when quantities are missing."""
    ov = df["order_value"].astype(float)
    oq = df["order_quantity"].astype(float)
    rq = df["return_quantity"].astype(float)
    ratio = (rq / oq).where(oq.gt(0) & rq.notna(), 1.0)
    return (ov * ratio).where(df["returned"], 0.0)


def _filter(df: pd.DataFrame, filters: dict) -> pd.DataFrame:
    if filters.get("product"):
        p = str(filters["product"]).lower()
        df = df[(df["sku"].str.lower() == p) | (df["product_name"].str.lower() == p)]
    if filters.get("from") or filters.get("to"):
        d = pd.to_datetime(df["review_date"], errors="coerce")
        if filters.get("from"):
            df = df[d >= pd.to_datetime(filters["from"])]
            d = pd.to_datetime(df["review_date"], errors="coerce")
        if filters.get("to"):
            df = df[d <= pd.to_datetime(filters["to"])]
    return df


def _top(series: pd.Series, n=1):
    vc = series.dropna()
    vc = vc[vc.astype(str).str.strip() != ""].value_counts()
    return list(vc.index[:n]) if len(vc) else []


def compute_dashboard(reviews: list[dict], analyses: list[dict], filters: dict | None = None, history: list[dict] | None = None,
                      upload_id: int | None = None) -> dict:
    filters = {"product": None, "from": None, "to": None, **(filters or {})}
    m: dict = {}  # flat metrics
    df = pd.DataFrame(reviews, columns=REVIEW_COLS) if reviews else pd.DataFrame(columns=REVIEW_COLS)
    df["returned"] = df["returned"].fillna(False).astype(bool)
    df["quarantined"] = df["quarantined"].fillna(False).astype(bool)
    for c in ["order_value", "order_quantity", "return_quantity", "refund_amount", "rating"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = _filter(df, filters).copy()
    df["leakage"] = _leakage_row(df) if len(df) else 0.0

    an = pd.DataFrame(analyses, columns=ANALYSIS_COLS) if analyses else pd.DataFrame(columns=ANALYSIS_COLS)
    an = an[an["review_id"].isin(df["review_id"])] if len(df) else an.iloc[0:0]
    done = an[an["analysis_status"].isin(["success", "fallback"])]
    valid = done[(done["confidence"].astype(float) >= MIN_CONF) & (~done["possible_injection"].fillna(False).astype(bool))].copy()
    # root-cause clusters
    rc_map = cluster_labels(valid["root_cause"].fillna("").tolist())
    valid["rc"] = valid["root_cause"].fillna("").str.strip().str.lower().map(lambda s: rc_map.get(s, s))
    j = valid.merge(df[["review_id", "sku", "product_name", "rating", "returned", "leakage", "refund_amount"]], on="review_id", how="left")
    complaints = j[(j["category"] != "other") & (j["issue"].fillna("none").str.lower() != "none")]

    total_rows = int(len(df))
    returned_rows = int(df["returned"].sum())
    return_rate = returned_rows / total_rows if total_rows else 0.0
    m.update({"total_rows": total_rows, "returned_rows": returned_rows, "return_rate": round(return_rate, 4),
              "return_rate_pct": round(return_rate * 100, 1)})

    # ---- financials (definitions in Section 1: identical in UI, prompts and tests)
    ret = df[df["returned"]]
    neg_count = int((valid["sentiment"] == "negative").sum())
    if ret["refund_amount"].notna().any():
        refund_val, refund_est, refund_label = round(float(ret["refund_amount"].fillna(0).sum()), 2), False, "Total refunded (sum of refund_amount)"
    else:
        aov = float(df["order_value"].mean()) if df["order_value"].notna().any() else DEFAULT_AOV
        refund_val = round(neg_count * aov, 2)
        refund_est = True
        refund_label = "Estimated (average order value)" if df["order_value"].notna().any() else "Estimated (default AOV)"
    if ret["order_value"].notna().any():
        leak_val, leak_label = round(float(ret["leakage"].sum()), 2), "Sales value of returned items"
    else:
        leak_val, leak_label = None, "Not available"
    m["refund_impact"], m["revenue_leakage"] = refund_val, leak_val

    # ---- analysis-derived KPIs
    n_an = int(len(done))
    sent = {k: int((valid["sentiment"] == k).sum()) for k in ["positive", "neutral", "negative"]}
    neg_pct = round(100 * neg_count / len(valid), 1) if len(valid) else 0.0
    cat_counts = complaints["category"].value_counts()
    categories = [{"category": c, "count": int(n)} for c, n in cat_counts.items()]
    top_complaint = categories[0]["category"] if categories else None
    severity = {k: int((complaints["severity"] == k).sum()) for k in ["low", "medium", "high", "critical"]}
    high_sev = severity["high"] + severity["critical"]
    m.update({"reviews_analysed": n_an, "negative_pct": neg_pct, "high_severity_issues": high_sev, "top_complaint": top_complaint or "n/a",
              "sentiment_positive": sent["positive"], "sentiment_neutral": sent["neutral"], "sentiment_negative": sent["negative"]})
    for c in categories:
        m[f"cat:{c['category']}:count"] = c["count"]

    rr = ret["return_reason"].dropna()
    return_reasons = [{"reason": k, "count": int(v)} for k, v in rr.value_counts().items()]
    for r_ in return_reasons[:10]:
        m[f"reason:{r_['reason']}:count"] = r_["count"]

    conversion = []
    for cat, g in complaints.groupby("category"):
        conversion.append({"category": cat, "reviews": int(len(g)), "returned": int(g["returned"].sum()),
                           "rate": round(float(g["returned"].mean()), 4)})
        m[f"cat:{cat}:return_conversion_pct"] = round(100 * float(g["returned"].mean()), 1)
    conversion.sort(key=lambda x: -x["reviews"])

    rev_cat = [{"category": cat, "leakage": round(float(g["leakage"].fillna(0).sum()), 2),
                "refund": round(float(g.loc[g["returned"], "refund_amount"].fillna(0).sum()), 2)}
               for cat, g in complaints.groupby("category")]
    rev_cat.sort(key=lambda x: -x["leakage"])
    for r_ in rev_cat:
        m[f"cat:{r_['category']}:leakage"] = r_["leakage"]

    root_causes = []
    n_compl = len(complaints)
    for rc, g in complaints.groupby("rc"):
        if not rc:
            continue
        root_causes.append({"root_cause": rc, "count": int(len(g)), "share": round(len(g) / n_compl, 4) if n_compl else 0,
                            "leakage": round(float(g["leakage"].fillna(0).sum()), 2),
                            "refund": round(float(g.loc[g["returned"], "refund_amount"].fillna(0).sum()), 2),
                            "avg_rating": round(float(g["rating"].mean()), 2) if g["rating"].notna().any() else None,
                            "top_category": (_top(g["category"]) or [None])[0]})
    root_causes.sort(key=lambda x: -x["count"])
    for i, r_ in enumerate(root_causes[:10]):
        m[f"rc:{r_['root_cause']}:count"] = r_["count"]
        m[f"rc:{r_['root_cause']}:leakage"] = r_["leakage"]

    # ---- per-SKU intelligence + Product Risk Index
    skus = []
    sku_refund_max = max([float(g.loc[g["returned"], "refund_amount"].fillna(0).sum()) for _, g in df.groupby("sku")] or [0]) or 0
    for sku, g in df.groupby("sku"):
        ga = complaints[complaints["sku"] == sku]
        gv = valid[valid["review_id"].isin(g["review_id"])]
        refund = float(g.loc[g["returned"], "refund_amount"].fillna(0).sum())
        cf = len(ga) / len(gv) if len(gv) else 0.0
        sev = float(ga["severity"].map(SEV).mean()) if len(ga) else 0.0
        rs = refund / sku_refund_max if sku_refund_max else 0.0
        negs = float((gv["sentiment"] == "negative").mean()) if len(gv) else 0.0
        risk = round(100 * (W["complaint_frequency"] * cf + W["average_severity"] * sev + W["refund_impact_share"] * rs + W["negative_share"] * negs), 1)
        rate = float(g["returned"].mean())
        item = {"sku": sku, "product": g["product_name"].iloc[0], "reviews": int(len(g)), "returned": int(g["returned"].sum()),
                "return_rate": round(rate, 4), "complaints": int(len(ga)), "avg_severity": round(sev, 2), "refund": round(refund, 2),
                "leakage": round(float(g["leakage"].sum()), 2), "risk_index": risk, "high_risk": risk >= HIGH_RISK,
                "top_issue": (_top(ga["issue"]) or [None])[0], "top_complaint": (_top(ga["category"]) or [None])[0],
                "suggested_fix": (_top(ga["suggested_fix"]) or [None])[0]}
        skus.append(item)
        for k in ("return_rate", "risk_index", "leakage", "refund", "returned", "reviews", "complaints"):
            m[f"sku:{sku}:{k}"] = item[k]
        m[f"sku:{sku}:return_rate_pct"] = round(rate * 100, 1)
    skus.sort(key=lambda x: (-x["risk_index"], -x["return_rate"]))
    m["high_risk_products"] = sum(1 for s in skus if s["high_risk"])

    # ---- trends (never simulated)
    trends = _trends(df, valid, complaints)

    # ---- analytics quality
    prov = an["provider"].dropna()
    quality = {"success": int((an["analysis_status"] == "success").sum()), "fallback": int((an["analysis_status"] == "fallback").sum()),
               "failed": int((an["analysis_status"] == "failed").sum()), "quarantined": int(df["quarantined"].sum()),
               "total": int((~df["quarantined"]).sum()),
               "ollama_share": round(float((prov == "ollama_fallback").mean()), 3) if len(prov) else 0.0}
    m.update({f"quality_{k}": v for k, v in quality.items()})

    d = {"upload_id": upload_id, "filters": filters,
         "kpis": {"reviews_analysed": n_an, "total_rows": total_rows, "returned_rows": returned_rows, "return_rate": round(return_rate, 4),
                  "negative_pct": neg_pct, "top_complaint": top_complaint, "high_severity_issues": high_sev,
                  "refund_impact": {"value": refund_val, "estimated": refund_est, "label": refund_label},
                  "revenue_leakage": {"value": leak_val, "label": leak_label}},
         "sentiment": sent, "categories": categories, "severity": severity, "return_reasons": return_reasons, "skus": skus,
         "root_causes": root_causes, "revenue_by_category": rev_cat, "conversion": conversion, "trends": trends,
         "quality": quality, "history": history or [], "critical_risks": _critical_risks(m, skus, categories), "metrics": m}
    return d


def _trends(df, valid, complaints) -> dict:
    na = {"available": False, "message": "Not available", "months": [], "series": [], "sentiment": [], "changes": []}
    if valid.empty:
        return {**na, "message": "Not available: no analysed reviews yet"}
    dates = pd.to_datetime(df.set_index("review_id")["review_date"], errors="coerce")
    v = valid.copy()
    v["month"] = v["review_id"].map(dates).dt.strftime("%Y-%m")
    v = v.dropna(subset=["month"])
    if v.empty:
        return {**na, "message": "Not available: the file has no review dates"}
    months = sorted(v["month"].unique())
    if len(months) < 2:
        return {**na, "message": "Not available: only one month of dated reviews"}
    c = complaints.copy()
    c["month"] = c["review_id"].map(dates).dt.strftime("%Y-%m")
    c = c.dropna(subset=["month"])
    top_cats = list(c["category"].value_counts().index[:5])
    series = [{"category": cat, "points": [{"month": mo, "count": int(((c["category"] == cat) & (c["month"] == mo)).sum())} for mo in months]} for cat in top_cats]
    sentiment = [{"month": mo, "negative_pct": round(100 * float((v.loc[v["month"] == mo, "sentiment"] == "negative").mean()), 1)} for mo in months]
    changes = []
    for s in series:
        prev, last = s["points"][-2]["count"], s["points"][-1]["count"]
        if prev > 0:
            ch = round(100 * (last - prev) / prev, 1)
            changes.append({"category": s["category"], "change_pct": ch,
                            "text": f"{s['category'].replace('_', ' ').title()} complaints {'up' if ch >= 0 else 'down'} {abs(ch)}% vs previous month"})
    return {"available": True, "message": "", "months": months, "series": series, "sentiment": sentiment, "changes": changes}


def _critical_risks(m, skus, categories) -> list[dict]:
    risks = []
    if m.get("negative_pct", 0) >= 30:
        risks.append({"title": "High negative sentiment", "detail": f"{m['negative_pct']}% of analysed reviews are negative.", "metric_ids": ["negative_pct"]})
    for c in categories[:3]:
        if c["category"] in ("sizing", "product_quality", "manufacturing_defect", "battery_issues", "software_issues"):
            risks.append({"title": f"{c['category'].replace('_', ' ').title()} complaints", "detail": f"{c['count']} complaints in this category.", "metric_ids": [f"cat:{c['category']}:count"]})
    for s in skus[:3]:
        if s["high_risk"] or s["return_rate"] >= 0.25:
            risks.append({"title": f"{s['product']} ({s['sku']}) is high risk", "detail": f"Return rate {round(s['return_rate'] * 100, 1)}%, risk index {s['risk_index']}.",
                          "metric_ids": [f"sku:{s['sku']}:return_rate_pct", f"sku:{s['sku']}:risk_index"]})
    if m.get("high_severity_issues", 0) >= 10:
        risks.append({"title": "High-severity issues", "detail": f"{m['high_severity_issues']} high or critical severity complaints.", "metric_ids": ["high_severity_issues"]})
    return risks


def root_cause_detail(reviews: list[dict], analyses: list[dict], root_cause: str) -> dict:
    """Reviews, products, leakage and refund behind one root-cause cluster (quarantined reviews never included)."""
    d = compute_dashboard(reviews, analyses)
    df = pd.DataFrame(reviews, columns=REVIEW_COLS)
    df = df[~df["quarantined"].fillna(False).astype(bool)]
    an = pd.DataFrame(analyses, columns=ANALYSIS_COLS)
    an = an[an["analysis_status"].isin(["success", "fallback"]) & (an["confidence"].astype(float) >= MIN_CONF)]
    mp = cluster_labels(an["root_cause"].fillna("").tolist())
    an["rc"] = an["root_cause"].fillna("").str.strip().str.lower().map(lambda s: mp.get(s, s))
    target = root_cause.strip().lower()
    sel = an[an["rc"] == target].merge(df, on="review_id", how="inner", suffixes=("", "_r"))
    sel["leak"] = _leakage_row(sel.rename(columns={"returned": "returned"})) if len(sel) else 0.0
    products = [{"sku": k[0], "product": k[1], "count": int(n)} for k, n in sel.groupby(["sku", "product_name"]).size().items()]
    products.sort(key=lambda x: -x["count"])
    revs = [{"review_id": r.review_id, "sku": r.sku, "rating": _f(r.rating), "text": r.review_text, "returned": bool(r.returned),
             "severity": r.severity} for r in sel.head(25).itertuples()]
    return {"root_cause": root_cause, "products": products, "reviews": revs, "count": int(len(sel)),
            "leakage": round(float(sel["leak"].sum()), 2) if len(sel) else 0.0,
            "refund": round(float(sel.loc[sel["returned"].astype(bool), "refund_amount"].fillna(0).sum()), 2) if len(sel) else 0.0,
            "avg_rating": round(float(sel["rating"].mean()), 2) if len(sel) else None,
            "top_category": (_top(sel["category"]) or [None])[0] if len(sel) else None,
            "suggested_fix": (_top(sel["suggested_fix"]) or [None])[0] if len(sel) else None}
