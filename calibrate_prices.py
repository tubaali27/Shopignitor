"""
Calibrate catalog prices against real marketplace listings.

WHY THIS EXISTS

The USD price bands come from MARKET_FACTOR estimates in src/catalog/pricing.py.
They were written from judgement, not measured. They are internally consistent --
a kurti always costs less than a sofa, every price sits inside its band -- but
nobody has verified that $44.99 is the right median for Clothing in the target
market.

Wrong prices are the one thing every customer sees, so this is worth an hour.

HOW TO USE IT

1. Pick a category. Open whichever marketplace you are targeting.
2. Search for a few product types from that category and note the prices of
   ordinary listings -- not the cheapest, not the luxury outliers.
3. Add them to REAL_PRICES below. Twenty per category is plenty; ten is enough
   to catch a factor that is badly wrong.
4. Run this file. It prints the corrected factor for each category.

    python calibrate_prices.py

5. Copy the corrected values into MARKET_FACTOR in src/catalog/pricing.py and
   regenerate:

    python src/catalog/generate_catalog.py
    python src/catalog/validate_catalog.py

WHAT IT COMPARES

Medians, not means. One $2,000 sofa in a sample of twenty would drag a mean
badly; the median ignores it. Categories with fewer than five samples are
reported but not acted on, because a factor derived from three listings is
guesswork wearing a number.
"""

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src", "catalog"))

from pricing import MARKET_FACTOR  # noqa: E402

CATALOG = os.path.join(HERE, "data", "product_catalog.csv")

# Sampling guidance:
#   - Take the price a normal buyer would actually pay, not a clearance price
#     and not a designer piece.
#   - Spread across the category. Five kurtis tells you about kurtis, not about
#     Clothing.
#   - Sale prices are fine -- that is what people pay.
#   - Note the source so the numbers can be re-checked later.
REAL_PRICES = {
    # "Clothing": [24.99, 39.99, 18.50, 45.00, 32.00, 28.99, 55.00, 22.00],
    # "Electronics": [89.00, 249.99, 45.00, 129.00, 599.00, 35.99],
    # "Beauty": [12.99, 24.00, 8.50, 32.00, 15.99],
}

MIN_SAMPLES = 5


def main():
    if not REAL_PRICES:
        print(__doc__)
        print("\nREAL_PRICES is empty. Add some listings and re-run.\n")
        print("Current catalog medians, for reference while you sample:\n")
        df = pd.read_csv(CATALOG)
        print(f"{'category':<24}{'factor':>8}{'p25':>9}{'median':>9}{'p75':>9}")
        print("-" * 60)
        for c in sorted(df.category.unique()):
            s = df[df.category == c].price_typical_usd
            print(f"{c:<24}{MARKET_FACTOR.get(c, 1.0):>8.2f}"
                  f"{s.quantile(.25):>9.2f}{s.median():>9.2f}{s.quantile(.75):>9.2f}")
        return

    df = pd.read_csv(CATALOG)

    print(f"{'category':<24}{'catalog':>9}{'real':>9}{'ratio':>8}"
          f"{'factor':>9}{'->':>4}{'new':>8}  n")
    print("-" * 78)

    changes = {}
    for category in sorted(REAL_PRICES):
        samples = [p for p in REAL_PRICES[category] if p and p > 0]
        if category not in set(df.category):
            print(f"{category:<24}  unknown category, skipped")
            continue

        catalog_median = float(df[df.category == category].price_typical_usd.median())
        real_median = float(pd.Series(samples).median())
        ratio = real_median / catalog_median if catalog_median else 0
        current = MARKET_FACTOR.get(category, 1.0)
        corrected = round(current * ratio, 2)

        flag = "" if len(samples) >= MIN_SAMPLES else "  (too few samples to act on)"
        print(f"{category:<24}{catalog_median:>9.2f}{real_median:>9.2f}{ratio:>8.2f}"
              f"{current:>9.2f}{'->':>4}{corrected:>8.2f}  {len(samples)}{flag}")

        if len(samples) >= MIN_SAMPLES and abs(ratio - 1) > 0.15:
            changes[category] = corrected

    if not changes:
        print("\nNo category is off by more than 15%. The current factors hold up.")
        return

    print(f"\n{len(changes)} categor{'y' if len(changes) == 1 else 'ies'} "
          f"off by more than 15%. Update MARKET_FACTOR in src/catalog/pricing.py:\n")
    for category, value in sorted(changes.items()):
        pad = " " * max(1, 24 - len(category))
        print(f'    "{category}":{pad}{value},')

    print("\nThen regenerate:")
    print("    python src/catalog/generate_catalog.py")
    print("    python src/catalog/validate_catalog.py")
    print("\nNote that changing a factor shifts every price in that category "
          "proportionally.\nThe shape of the band is preserved -- only the level moves.")


if __name__ == "__main__":
    main()
