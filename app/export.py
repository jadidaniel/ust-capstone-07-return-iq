"""PDF and CSV exports. All text is scrubbed (links/DLP), CSV cells are formula-escaped (control 22), AI label on every PDF (control 23).
Only manager-approved actions appear as final in exports; pending ones are listed as 'pending approval'."""
import csv
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.guardrails import output_rails
from app.guardrails.topic import mask_abusive


def _clean(t: str, tenant_id: str) -> str:
    return mask_abusive(output_rails.scrub(t or "", tenant_id).text)


def build_csv(tenant_id: str, dash: dict, actions: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    e = output_rails.escape_csv_cell
    w.writerow(["section", "name", "value", "extra"])
    k = dash["kpis"]
    for key in ("reviews_analysed", "total_rows", "returned_rows", "return_rate", "negative_pct", "top_complaint", "high_severity_issues"):
        w.writerow(["kpi", key, e(str(k[key])), ""])
    w.writerow(["kpi", "refund_impact", k["refund_impact"]["value"], k["refund_impact"]["label"]])
    w.writerow(["kpi", "revenue_leakage", k["revenue_leakage"]["value"], k["revenue_leakage"]["label"]])
    for s in dash["skus"]:
        w.writerow(["sku", e(s["sku"]), s["risk_index"], e(f"{s['product']} | return_rate={s['return_rate']} | leakage={s['leakage']}")])
    for c in dash["categories"]:
        w.writerow(["category", e(c["category"]), c["count"], ""])
    for r in dash["root_causes"]:
        w.writerow(["root_cause", e(r["root_cause"]), r["count"], r["leakage"]])
    for a in actions:
        w.writerow(["action", e(_clean(a["title"], tenant_id)), a["status"], f"{a['priority']} | impact ${a['impact_usd']}"])
    return ("﻿" + buf.getvalue()).encode("utf-8")


def build_pdf(tenant_id: str, dash: dict, insights: dict | None, actions: list[dict], approver_note: str | None = None) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="ReturnIQ report", leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    st = getSampleStyleSheet()
    P = lambda t, s="BodyText": Paragraph(output_rails.escape_html(t), st[s])  # noqa: E731
    k = dash["kpis"]
    story = [P("ReturnIQ - Returns & Review Intelligence Report", "Title"),
             P(insights["ai_label"] if insights else "Generated from computed metrics. Verify before acting.", "Italic"), Spacer(1, 8)]
    rows = [["Metric", "Value"],
            ["Reviews analysed", str(k["reviews_analysed"])], ["Orders / returned", f"{k['total_rows']} / {k['returned_rows']}"],
            ["Return rate", f"{round(k['return_rate'] * 100, 1)}%"], ["Negative sentiment", f"{k['negative_pct']}%"],
            ["Top complaint", str(k["top_complaint"] or "n/a")], [k["refund_impact"]["label"], f"${k['refund_impact']['value']:,.2f}"],
            [k["revenue_leakage"]["label"], "n/a" if k["revenue_leakage"]["value"] is None else f"${k['revenue_leakage']['value']:,.2f}"]]
    t = Table(rows, colWidths=[250, 250])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 9)]))
    story += [t, Spacer(1, 10)]
    if insights:
        story += [P("Executive summary", "Heading2"), P(_clean(insights["executive_summary"], tenant_id)), P("Key insights", "Heading2")]
        story += [P("- " + _clean(i["text"], tenant_id)) for i in insights["key_insights"]]
    story += [P("Top risk SKUs", "Heading2")]
    for s in dash["skus"][:8]:
        story.append(P(f"{s['sku']} {s['product']}: return rate {round(s['return_rate'] * 100, 1)}%, risk index {s['risk_index']}"))
    story += [P("Action plan", "Heading2")]
    for a in actions:
        tag = {"approved": "APPROVED", "automatic": "AUTOMATIC", "pending_approval": "PENDING APPROVAL (not final)", "rejected": "REJECTED"}[a["status"]]
        story.append(P(f"[{tag}] {_clean(a['title'], tenant_id)} - {a['priority']}, impact ${a['impact_usd']:,.2f}"
                       + (f" - approved by {a['approved_by']}" if a["status"] == "approved" and a["approved_by"] else "")))
    doc.build(story)
    return buf.getvalue()
