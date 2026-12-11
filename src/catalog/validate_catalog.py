"""
Catalog validator. Run after every generation.

If any check fails, the catalog must not be promoted to production.

Run from the project root:
    python src/catalog/validate_catalog.py
"""

import os
import sys
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CSV = os.path.join(BASE_DIR, "data", "product_catalog.csv")

REQUIRED = [
    "product_id", "category", "subcategory", "product_type", "product_name",
    "price_min_pkr", "price_typical_pkr", "price_max_pkr",
    "image_query_primary", "negative_terms", "color_tone", "bg_compat",
    "price_min_usd", "price_typical_usd", "price_max_usd", "currency",
]

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))


def main():
    df = pd.read_csv(CSV)
    print(f"Loaded {len(df):,} rows x {len(df.columns)} cols\n")

    # 1. schema
    missing = [c for c in REQUIRED if c not in df.columns]
    check("required columns present", not missing, f"missing={missing}")

    # 2. nulls
    nulls = df[REQUIRED].isna().sum().sum()
    check("no nulls in required cols", nulls == 0, f"{nulls} nulls")

    # 3. unique ids
    dup_ids = len(df) - df["product_id"].nunique()
    check("product_id unique", dup_ids == 0, f"{dup_ids} duplicates")

    # 3b. IDs must be readable and stable
    fmt_ok = df["product_id"].str.match(r"^[A-Z]{3}-[A-Z]{3}-[0-9a-f]{4,8}$").all()
    check("product_id format CAT-TYP-hash", fmt_ok, "")

    # 4. duplicate names inside same subcategory
    dup_names = df.duplicated(subset=["category", "subcategory", "product_name"]).sum()
    check("no duplicate names per subcategory", dup_names == 0, f"{dup_names} dupes")

    # 4b. USD is the primary currency and must be internally consistent
    from pricing import CATEGORY_FLOOR_USD, FLOOR_USD
    bad_usd = df[(df.price_min_usd >= df.price_max_usd) |
                 (df.price_typical_usd < df.price_min_usd) |
                 (df.price_typical_usd > df.price_max_usd)]
    check("USD min < typical < max", len(bad_usd) == 0, f"{len(bad_usd)} bad rows")

    floors = df["category"].map(lambda c: CATEGORY_FLOOR_USD.get(c, FLOOR_USD))
    below = (df.price_min_usd < floors).sum()
    check("USD min respects category floor", below == 0, f"{below} below floor")

    check("currency column is USD", (df.currency == "USD").all(), "")

    ends99 = ((df.price_typical_usd * 100).round() % 100).isin([99, 0]).mean()
    check("USD uses retail price points", ends99 > 0.99, f"{ends99:.1%} conform")

    # 5. price ordering
    bad = df[(df.price_min_pkr >= df.price_max_pkr) |
             (df.price_typical_pkr < df.price_min_pkr) |
             (df.price_typical_pkr > df.price_max_pkr)]
    check("price_min < typical < max", len(bad) == 0, f"{len(bad)} bad rows")

    # 6. positive prices
    check("all prices > 0", (df.price_min_pkr > 0).all(), "")

    # 7. reject absurdly wide price bands
    ratio = df.price_max_pkr / df.price_min_pkr
    check("price band ratio <= 15x", (ratio <= 15).all(), f"max ratio {ratio.max():.1f}")

    # 8. bg_compat valid
    valid_bg = {"dark_bg_only", "light_bg_only", "any_bg"}
    check("bg_compat values valid", set(df.bg_compat.unique()) <= valid_bg, "")

    # 9. image query not empty / not just the product name
    empty_q = (df.image_query_primary.astype(str).str.strip() == "").sum()
    check("image_query non-empty", empty_q == 0, f"{empty_q} empty")
    same_as_name = (df.image_query_primary.str.lower() ==
                    df.product_name.str.lower()).sum()
    check("image_query differs from name", same_as_name == 0, f"{same_as_name} identical")

    # 10. sane query length (2-8 words performs best on Pexels)
    wc = df.image_query_primary.str.split().str.len()
    check("query 2-8 words", ((wc >= 2) & (wc <= 8)).mean() > 0.98,
          f"in-range {((wc>=2)&(wc<=8)).mean():.1%}, max={wc.max()}")

    # 11. category balance
    # Catalog balance need not be strict. Categories genuinely differ in breadth
    # (Furniture & Interior absorbed cookware, tableware and bedding), and the
    # classifier's training set is balanced separately. What matters here is that
    # every subcategory has a large enough retrieval pool -- see check 12.
    counts = df.category.value_counts()
    spread = counts.max() / counts.min()
    check("category balance <= 1.8x", spread <= 1.8, f"spread {spread:.2f}x")

    # 12. every subcategory needs a usable pool.
    # Retrieval filters by CATEGORY, then caps how many rows may come from any
    # one subcategory (3 normally, 7 when the user's wording points there). So
    # the number that matters is rows per category, not per subcategory. 25 is
    # comfortably above the 7-row ceiling.
    sub_counts = df.groupby(["category", "subcategory"]).size()
    check("every subcategory >= 25 rows", sub_counts.min() >= 25,
          f"min={sub_counts.min()}")

    cat_counts = df.groupby("category").size()
    check("every category >= 250 rows", cat_counts.min() >= 250,
          f"min={cat_counts.min()}")

    # 13. text length limits
    check("short_desc <= 160 chars", df.short_desc.str.len().max() <= 160,
          f"max={df.short_desc.str.len().max()}")

    # ---------- report
    print(f"{'CHECK':<42}{'RESULT':<8}DETAIL")
    print("-" * 78)
    failed = 0
    for name, ok, detail in results:
        status = "PASS" if ok else "FAIL"
        failed += 0 if ok else 1
        print(f"{name:<42}{status:<8}{detail}")
    print("-" * 78)
    print(f"{len(results) - failed}/{len(results)} passed\n")

    # ---------- distribution summary
    print("Rows per category:")
    print(counts.to_string())
    print(f"\nUnique product types : {df.product_type.nunique()}")
    print(f"Unique subcategories : {df.subcategory.nunique()}")
    print(f"Unique product names : {df.product_name.nunique():,}")
    print("\nbg_compat distribution:")
    print(df.bg_compat.value_counts().to_string())
    print(f"\nPrice (USD typical): median=${df.price_typical_usd.median():,.2f}  "
          f"p05=${df.price_typical_usd.quantile(.05):,.2f}  "
          f"p95=${df.price_typical_usd.quantile(.95):,.2f}")

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
