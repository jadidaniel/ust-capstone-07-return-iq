"""Evaluation gate (KPI): >= 85% category agreement on gold_50 and 100 reviews analysed in < 60 s.
Needs a real model: runs when Claude is reachable (or RUN_EVAL=1 to force it, e.g. with Ollama). Skipped otherwise.
A key alone is not enough: with a key but an unreachable Claude the analyser falls back to CPU Ollama, which takes
many minutes, saturates the machine (starving the 30 s parser sandbox in later tests) and reports a meaningless 0%."""
import asyncio
import os
import time

import pandas as pd
import pytest

from app import config

FORCED = os.getenv("RUN_EVAL") == "1"
pytestmark = pytest.mark.skipif(not (FORCED or config.anthropic_key()),
                                reason="needs a real model: set ANTHROPIC_API_KEY in .env or RUN_EVAL=1")


@pytest.fixture(scope="module", autouse=True)
def _claude_reachable():
    """Ping Claude once before the gate runs; skip with the reason instead of failing on an outage."""
    if FORCED:
        return
    from app import llm_router
    res = asyncio.run(llm_router.ping_claude())
    if not res["ok"]:
        pytest.skip(f"Claude is not reachable ({res.get('error', 'unknown')[:80]}); fix the connection or set RUN_EVAL=1")


def _rows(df):
    return [{"review_id": r.review_id, "review_text": r.review_text, "rating": r.rating, "product_name": "item"} for r in df.itertuples()]


def test_category_agreement_at_least_85_percent(env):
    from app.agents import ai_analyzer
    gold = pd.read_csv(config.DATA_DIR / "gold_50.csv")
    out, _ = asyncio.run(ai_analyzer.analyze_reviews(_rows(gold), "T-01"))
    pred = {o["review_id"]: o["category"] for o in out}
    agree = sum(pred.get(r.review_id) == r.gold_category for r in gold.itertuples()) / len(gold)
    assert agree >= 0.85, f"category agreement {agree:.0%}"


def test_100_reviews_under_60_seconds(env):
    from app.agents import ai_analyzer
    df = pd.read_csv(config.DATA_DIR / "sample_reviews_T02.csv").head(100)
    t0 = time.time()
    asyncio.run(ai_analyzer.analyze_reviews(_rows(df), "T-02"))
    assert time.time() - t0 < 60
