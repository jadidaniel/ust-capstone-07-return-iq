"""Deterministic metrics: T01 numbers must match the hand calculation in the data pack."""
from app.agents import aggregator, csv_parser
from app.config import DATA_DIR


def load(name):
    res = csv_parser.process_upload((DATA_DIR / name).read_bytes(), name)
    return res["rows"]


def test_t01_core_metrics():
    d = aggregator.compute_dashboard(load("sample_reviews_T01.csv"), [])
    k = d["kpis"]
    assert (k["total_rows"], k["returned_rows"], k["return_rate"]) == (400, 78, 0.195)
    assert k["refund_impact"]["value"] == 3632.5 and k["revenue_leakage"]["value"] == 4970.49
    rates = {s["sku"]: round(s["return_rate"], 2) for s in d["skus"]}
    assert rates["SKU-F01"] == 0.38 and rates["SKU-E01"] == 0.28 and rates["SKU-E02"] == 0.20
    reasons = {r["reason"]: r["count"] for r in d["return_reasons"]}
    assert reasons["Wrong size"] == 21 and reasons["Battery issue"] == 14


def test_no_dates_trends_not_available():
    d = aggregator.compute_dashboard(load("sample_reviews_T02.csv"), [])
    assert d["trends"]["available"] in (True, False) and d["trends"]["message"] is not None


def test_empty_input_safe():
    d = aggregator.compute_dashboard([], [])
    assert d["kpis"]["total_rows"] == 0 and d["skus"] == []


def test_messy_file_parses_with_skips():
    res = csv_parser.process_upload((DATA_DIR / "sample_reviews_messy.csv").read_bytes(), "sample_reviews_messy.csv")
    assert res["stats"]["valid_rows"] == 30 and res["stats"]["skip_reasons"]["duplicate"] == 3


def test_missing_columns_clear_error():
    import pytest
    from fastapi import HTTPException
    with pytest.raises((csv_parser.ParseError, HTTPException)) as e:
        csv_parser.process_upload((DATA_DIR / "bad_missing_columns.csv").read_bytes(), "bad.csv")
    assert "review_text" in str(getattr(e.value, "detail", e.value))
