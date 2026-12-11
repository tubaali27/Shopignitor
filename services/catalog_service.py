"""
Product catalog retrieval and pricing.

REPLACES TWO THINGS

1. Asking the LLM to invent products. It produced different products every run,
   with no price field at all.

2. woocommerce_service.py line 242:

       base_price = random.randint(30, 150)

   Price was unrelated to the product. A sofa and a lip balm both landed
   somewhere between $30 and $150.

HOW RETRIEVAL WORKS

The LLM no longer decides WHICH products exist. It only rewrites the copy for
products this module retrieves. That keeps names sensible, prices inside a real
band, and image queries usable, while still letting each store sound different.

Diversity matters more than it looks. Filtering by category alone tends to
return ten near-identical rows, because the catalog holds many variants of the
same product type. The retrieval below caps repeats per product_type and spreads
across subcategories, so a clothing store gets kurtis AND trousers AND jackets
rather than ten kurtis.
"""

import os
import random
import re
from typing import Optional

import pandas as pd

CATALOG_PATH = os.environ.get(
    "PRODUCT_CATALOG_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 "..", "ml", "data", "product_catalog.csv"),
)

MAX_PER_PRODUCT_TYPE = 2      # stops ten variants of the same thing
HINT_WEIGHT = 6.0             # how strongly the user's wording biases retrieval
MAX_PER_SUBCATEGORY = 3       # default spread across a category
MAX_PER_SUBCATEGORY_HINTED = 7  # relaxed when the user named this area

# Bridges seller vocabulary to catalog vocabulary. Roman Urdu and casual
# English terms map to the words actually present in subcategory, product_type
# and search_keywords.
_HINT_SYNONYMS = {
    "ladies": ("women", "womens"), "lady": ("women", "womens"),
    "female": ("women", "womens"), "girls": ("women", "womens", "kids"),
    "gents": ("men", "mens"), "gent": ("men", "mens"),
    "male": ("men", "mens"), "boys": ("men", "mens", "kids"),
    "mardana": ("men", "mens"), "zanana": ("women", "womens"),
    "bachon": ("kids", "children", "baby"), "bachay": ("kids", "children"),
    "bacho": ("kids", "children"), "children": ("kids",),
    "kapre": ("clothing", "shirt", "kurti"), "kapray": ("clothing",),
    "joota": ("shoes", "footwear"), "joote": ("shoes", "footwear"),
    "jutay": ("shoes", "footwear"), "chappal": ("sandals", "slippers"),
    "bartan": ("cookware", "tableware", "pot", "pan"),
    "khilonay": ("toys", "toy"), "khilona": ("toys", "toy"),
    "kitab": ("books", "book"), "kitaben": ("books", "book"),
    "dawai": ("supplements", "medical"), "zewar": ("jewelry",),
    "ghadi": ("watch", "watches"), "chashma": ("sunglasses",),
    "laptop": ("laptop", "computers"), "laptops": ("laptop", "computers"),
    "gaming": ("gaming",), "makeup": ("makeup", "cosmetics"),
    "skincare": ("skincare",), "gym": ("fitness", "sports"),
    "furniture": ("furniture", "living", "bedroom"),
}

# Words that appear in almost every store prompt and carry no product signal.
_STOPWORDS = {
    "the", "and", "for", "with", "want", "need", "make", "build", "create",
    "sell", "selling", "online", "store", "shop", "website", "site", "business",
    "ecommerce", "please", "chahiye", "chahye", "banana", "bnana", "karna",
    "krna", "mujhe", "mujy", "hai", "wali", "wala", "bechni", "bechna", "liye",
}
SALE_PRICE_SHARE = 0.40       # fraction of products shown with a discount
SALE_DISCOUNT_RANGE = (0.70, 0.85)

_catalog: Optional[pd.DataFrame] = None


def load_catalog() -> pd.DataFrame:
    """Load once and keep in memory. About 19MB, roughly 40MB as a DataFrame."""
    global _catalog
    if _catalog is None:
        if not os.path.exists(CATALOG_PATH):
            raise FileNotFoundError(
                f"product_catalog.csv not found at {CATALOG_PATH}. "
                f"Set PRODUCT_CATALOG_PATH or place the file there."
            )
        _catalog = pd.read_csv(CATALOG_PATH)
    return _catalog


def _relevance_scores(pool: pd.DataFrame, hint: str) -> pd.Series:
    """
    Score rows by overlap with the user's own words.

    Category filtering alone is too coarse. A user asking for "ladies kurti"
    resolves to Clothing, and Clothing contains mens polo shirts and kids
    hoodies -- so a category-only query returns a store the user did not ask
    for. This biases retrieval toward the words they actually used, without
    hard-filtering, so an unusual phrasing still returns a full store.
    """
    tokens = {t for t in re.findall(r"[a-z]{3,}", hint.lower())
              if t not in _STOPWORDS}

    # Expand the user's words into catalog vocabulary. The catalog says
    # "Women's Clothing" while sellers say "ladies"; without this the hint
    # matches nothing and retrieval silently falls back to random.
    for token in list(tokens):
        tokens.update(_HINT_SYNONYMS.get(token, ()))
    if not tokens:
        return pd.Series(0.0, index=pool.index)

    haystack = (pool["subcategory"].str.lower() + " "
                + pool["product_type"].str.lower() + " "
                + pool["search_keywords"].fillna("").str.lower())

    score = pd.Series(0.0, index=pool.index)
    for token in tokens:
        score += haystack.str.contains(token, regex=False).astype(float)
    return score


def retrieve_archetypes(category: str, count: int = 10,
                        bg_compat_allowed: Optional[list] = None,
                        hint: str = "",
                        seed: Optional[int] = None) -> list:
    """
    Retrieve `count` diverse product archetypes for a category.

    hint: the raw user prompt. Used to bias selection toward what they asked
        for ("ladies kurti" should not return mens polo shirts). Biasing only,
        never filtering -- an unrecognised phrase must still yield a full store.

    bg_compat_allowed: pass the demo's accepts_bg_compat list from
        template_profiles.json to pre-filter products that would disappear
        against the demo's background. This is a cheap prior applied before any
        image is fetched; the real colour check still happens on actual pixels.

    Never returns fewer than `count` rows while the category has enough stock:
    the diversity cap is relaxed rather than returning a short list.
    """
    df = load_catalog()
    pool = df[df["category"] == category]

    if pool.empty:
        raise ValueError(f"No catalog rows for category {category!r}. "
                         f"Known categories: {sorted(df.category.unique())}")

    # Colour pre-filter, but only if it leaves a workable pool. A demo with a
    # mid-tone background can legitimately exclude most of a category, and an
    # empty store is worse than an imperfect colour match.
    if bg_compat_allowed:
        filtered = pool[pool["bg_compat"].isin(bg_compat_allowed)]
        if len(filtered) >= count * 3:
            pool = filtered

    rng = random.Random(seed)

    # Shuffle first so ties break randomly, then sort by hint relevance. This
    # gives variety between runs while still honouring the user's wording.
    pool = pool.sample(frac=1, random_state=seed)
    if hint:
        pool = pool.assign(_hint=_relevance_scores(pool, hint) * HINT_WEIGHT)
        pool = pool.sort_values("_hint", ascending=False, kind="mergesort")
    rows = pool.to_dict("records")

    selected, type_counts, subcat_counts = [], {}, {}

    # Pass 1: enforce diversity strictly.
    #
    # The subcategory cap is relaxed for rows the user's own wording matched.
    # Without this, "ladies kurti" returns two kurtis and then falls through to
    # mens polo shirts, because the cap fires before the intent is satisfied.
    # Diversity should shape what the user did NOT specify, not override what
    # they did.
    for row in rows:
        if len(selected) >= count:
            break
        ptype = row["product_type"]
        if type_counts.get(ptype, 0) >= MAX_PER_PRODUCT_TYPE:
            continue
        matched_hint = bool(hint) and row.get("_hint", 0) > 0
        subcat_cap = MAX_PER_SUBCATEGORY_HINTED if matched_hint else MAX_PER_SUBCATEGORY
        if subcat_counts.get(row["subcategory"], 0) >= subcat_cap:
            continue
        selected.append(row)
        type_counts[ptype] = type_counts.get(ptype, 0) + 1
        subcat_counts[row["subcategory"]] = subcat_counts.get(row["subcategory"], 0) + 1

    # Pass 2: relax the caps rather than return a short list.
    if len(selected) < count:
        chosen_ids = {r["product_id"] for r in selected}
        for row in rows:
            if len(selected) >= count:
                break
            if row["product_id"] not in chosen_ids:
                selected.append(row)
                chosen_ids.add(row["product_id"])

    for row in selected:
        row["_pricing"] = price_archetype(row, rng)

    return selected[:count]


def _snap_price(value: float, lo: float, hi: float) -> float:
    """
    Snap a price to a retail price point: 7.99, 24.99, 249.99, 1299.

    Clamped to [lo, hi] afterwards, because snapping can push a value just
    outside the band and the validator would then reject its own output.
    """
    if value < 10:
        snapped = max(1, int(value)) - 0.01
    elif value < 100:
        snapped = int(value // 5 * 5) - 0.01
    elif value < 1000:
        snapped = int(value // 10 * 10) - 0.01
    else:
        snapped = int(round(value / 50.0)) * 50 - 1.0
    return round(max(lo, min(snapped, hi)), 2)


def price_archetype(row: dict, rng: Optional[random.Random] = None) -> dict:
    """
    Produce a WooCommerce-ready price pair from an archetype's band.

    Sampling is triangular around price_typical_usd rather than uniform, so a
    store's prices cluster where real prices cluster instead of spreading evenly
    across the band.

    The sampled value is snapped back to a retail price point. The band
    endpoints are already .99 values, but a value drawn from between them is
    not: without snapping, a store shows 27.23 and 38.29 next to 24.99, which
    reads as a bug to anyone looking at the storefront.
    """
    rng = rng or random.Random()

    lo = float(row["price_min_usd"])
    hi = float(row["price_max_usd"])
    typical = float(row["price_typical_usd"])
    typical = max(lo, min(typical, hi))

    regular = _snap_price(rng.triangular(lo, hi, typical), lo, hi)

    sale = ""
    if rng.random() < SALE_PRICE_SHARE:
        candidate = _snap_price(regular * rng.uniform(*SALE_DISCOUNT_RANGE),
                                lo * 0.6, regular)
        # A sale price must be strictly lower, and must not fall through the
        # floor of the band into implausible territory.
        if candidate < regular and candidate >= lo * 0.6:
            sale = f"{candidate:.2f}"

    return {
        "regular_price": f"{regular:.2f}",
        "sale_price": sale,
        "band_min": f"{lo:.2f}",
        "band_max": f"{hi:.2f}",
        "currency": row.get("currency", "USD"),
    }


def validate_pricing(product: dict, archetype: dict) -> list:
    """
    Check a priced product before it is saved. Returns a list of problems.

    Run this in the QA gate. A silently mispriced store is worse than a failed
    build, because nobody notices until a customer does.
    """
    problems = []
    try:
        regular = float(product.get("regular_price", 0))
    except (TypeError, ValueError):
        return ["regular_price is not a number"]

    lo, hi = float(archetype["price_min_usd"]), float(archetype["price_max_usd"])

    if regular <= 0:
        problems.append("regular_price is zero or negative")
    if not (lo <= regular <= hi):
        problems.append(f"regular_price {regular} outside band {lo}-{hi}")

    sale_raw = product.get("sale_price") or ""
    if sale_raw:
        try:
            sale = float(sale_raw)
            if sale >= regular:
                problems.append(f"sale_price {sale} not below regular_price {regular}")
            if sale <= 0:
                problems.append("sale_price is zero or negative")
        except (TypeError, ValueError):
            problems.append("sale_price is not a number")

    return problems


def archetypes_to_llm_payload(archetypes: list) -> list:
    """
    Trim archetypes to just what the LLM needs to rewrite copy.

    Prices and image queries are deliberately withheld. If the LLM sees a price
    it will sometimes echo a different one into the description text, and if it
    sees the image query it will sometimes rewrite that too.
    """
    return [{
        "ref": a["product_id"],
        "name": a["product_name"],
        "type": a["product_type"],
        "subcategory": a["subcategory"],
        "tags": a.get("tags", ""),
        "seed_short": a.get("short_desc", ""),
    } for a in archetypes]


if __name__ == "__main__":
    import sys
    category = sys.argv[1] if len(sys.argv) > 1 else "Clothing"

    print(f"Retrieving 10 archetypes for {category!r}\n")
    picks = retrieve_archetypes(category, count=10, seed=42)

    print(f"{'product_id':<14}{'name':<44}{'price':>10}{'sale':>10}  {'band':<18}subcategory")
    print("-" * 118)
    for p in picks:
        pr = p["_pricing"]
        print(f"{p['product_id']:<14}{p['product_name'][:42]:<44}"
              f"{pr['regular_price']:>10}{pr['sale_price'] or '-':>10}  "
              f"{pr['band_min']}-{pr['band_max']:<10} {p['subcategory']}")

    types = {p["product_type"] for p in picks}
    subs = {p["subcategory"] for p in picks}
    print(f"\nDiversity: {len(types)} distinct product types, {len(subs)} subcategories")

    bad = 0
    for p in picks:
        problems = validate_pricing(p["_pricing"], p)
        if problems:
            bad += 1
            print("FAIL", p["product_id"], problems)
    print(f"Pricing validation: {len(picks) - bad}/{len(picks)} passed")
