"""Run the gold_50 evaluation with the configured model and write docs/eval_gold.md.
Usage: python scripts/eval_gold.py"""
import asyncio, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DATABASE_URL", "sqlite:///data/eval.db")
import pandas as pd
from app import config
from app.agents import ai_analyzer

gold = pd.read_csv(config.DATA_DIR / "gold_50.csv")
rows = [{"review_id": r.review_id, "review_text": r.review_text, "rating": r.rating, "product_name": "item"} for r in gold.itertuples()]
t0 = time.time()
out, _ = asyncio.run(ai_analyzer.analyze_reviews(rows))
secs = time.time() - t0
pred = {o["review_id"]: o for o in out}
cat = sum(pred[r.review_id]["category"] == r.gold_category for r in gold.itertuples()) / len(gold)
sent = sum(pred[r.review_id]["sentiment"] == r.gold_sentiment for r in gold.itertuples()) / len(gold)
prov = {o["provider"] for o in out}
md = f"""# Gold-50 evaluation
- Provider/model: {', '.join(str(p) for p in prov)} ({out[0]['model']})
- Category agreement: {cat:.0%} (target 85%)
- Sentiment agreement: {sent:.0%}
- Time: {secs:.0f} s for 50 reviews
"""
Path("docs/eval_gold.md").write_text(md, encoding="utf-8")
print(md)
