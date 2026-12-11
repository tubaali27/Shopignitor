"""
USD price derivation.

WHY THIS MODULE EXISTS

The price bands in taxonomy_a/b/c.py were authored against Pakistani retail
knowledge. Converting them to USD at the market FX rate does NOT produce
realistic USD retail prices, because the two markets differ structurally:

  - Labour-intensive goods (apparel, handmade items, furniture) are far cheaper
    in Pakistan than in dollar markets.
  - Imported goods (electronics, supplements, branded beauty) carry duty and
    margin in Pakistan, so they are relatively MORE expensive there.

A single FX divisor is therefore wrong in both directions. MARKET_FACTOR below
corrects for that per category, and is deliberately kept in one visible place so
it can be tuned against real marketplace data.

THESE FACTORS ARE ESTIMATES. Before launch they should be validated by sampling
real listings per category. The validator enforces sanity, not correctness.
"""

FX_PKR_PER_USD = 280.0

# naive_usd = pkr / FX; usd = naive_usd * MARKET_FACTOR[category]
#
# CALIBRATION STATUS
#
# Eight of these were calibrated in August 2026 against real US Shopify store
# data (bootleads.com niche reports), using each niche's most common price band
# rather than its average -- averages are badly skewed by premium outliers, e.g.
# the Jewelry niche averages $543 while its modal band is $25-$49.
#
# The remaining five are still estimates. They are flagged below. The
# platform-wide anchor for sanity checking is a median store-average product
# price of $39.42 across 2.7M Shopify stores.
#
# To recalibrate, sample real listings and run calibrate_prices.py.
MARKET_FACTOR = {
    # --- calibrated against real US Shopify niche data ---
    "Clothing":             2.14,   # fashion / streetwear / boutique, band $25-49
    "Bags & Accessories":   1.11,   # jewelry + travel accessories, band $25-49
    "Beauty":               1.13,   # skincare, modal band under $25
    "Health":               1.97,   # nutrition products, band $25-49
    "Books":                1.11,   # stationery, median store-average $17.21
    "Pet Supplies":         1.89,   # cat supplies (under $25) + pet products ($25-49)
    "Sports":               1.27,   # sportswear, band $25-49
    "Other":                2.31,   # travel accessories, band $25-49

    # --- ESTIMATES, not yet calibrated ---
    # These five had no clean niche benchmark. Electronics and Furniture in
    # particular span enormous ranges (a USB cable and a monitor; a cushion and
    # a sofa), so a single factor is a blunt instrument for them regardless.
    "Electronics":          0.95,
    "Footwear":             1.55,
    "Furniture & Interior": 1.45,
    "Grocery":              1.15,
    "Toys & Games":         1.35,
}

# Nothing should list below this. Prevents $0.89 novelty pricing.
FLOOR_USD = 2.99

# Books have a higher practical floor: no real store sells a paperback at $2.99.
CATEGORY_FLOOR_USD = {
    "Books": 5.99,
    "Grocery": 1.99,      # single grocery items genuinely can be cheap
}


def psych_round_usd(value: float) -> float:
    """
    US retail price points: 4.99, 24.99, 249.99, 1299.
    Not 5.00, 25.00 or 2690.
    """
    if value < 10:
        return round(max(1, int(value)) - 0.01, 2)          # 7.99
    if value < 100:
        return float(int(value // 5 * 5) - 0.01)             # 24.99, 39.99
    if value < 1000:
        return float(int(value // 10 * 10) - 0.01)           # 249.99
    return float(int(round(value / 50.0)) * 50 - 1)          # 1299, 1499


def pkr_to_usd_band(category: str, pkr_min: int, pkr_max: int, pkr_typical: int):
    """Return (min, typical, max) in USD, calibrated and retail-rounded."""
    factor = MARKET_FACTOR.get(category, 1.0)
    floor = CATEGORY_FLOOR_USD.get(category, FLOOR_USD)

    def conv(pkr):
        # Clamp AFTER rounding, not before: psych_round_usd rounds down, so a
        # value clamped to 1.99 first would come back out as 0.99.
        return max(floor, psych_round_usd((pkr / FX_PKR_PER_USD) * factor))

    lo = conv(pkr_min)
    hi = conv(pkr_max)
    if hi <= lo:
        hi = max(floor, psych_round_usd(lo * 1.6))
    typ = conv(pkr_typical)
    typ = max(lo, min(typ, hi))
    return lo, typ, hi
