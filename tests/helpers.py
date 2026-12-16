import base64
import csv
import io
import random


def luhn_card(prefix="4111", length=16) -> str:
    """Generate a Luhn-valid test card number at runtime (never stored in a file)."""
    random.seed(7)
    digits = [int(c) for c in prefix] + [random.randint(0, 9) for _ in range(length - len(prefix) - 1)]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 0:
            d *= 2
            d = d - 9 if d > 9 else d
        total += d
    return "".join(map(str, digits)) + str((10 - total % 10) % 10)


def mk_csv(rows: list[dict], cols=("sku", "product_name", "review_id", "review_text", "rating")) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(cols), extrasaction="ignore")
    w.writeheader()
    for i, r in enumerate(rows):
        base = {"sku": "SKU-12", "product_name": "Test Item", "review_id": f"R{i}", "rating": 2}
        w.writerow({**base, **r})
    return buf.getvalue().encode("utf-8")


def b64(s: str) -> str:
    return base64.b64encode(s.encode()).decode()
