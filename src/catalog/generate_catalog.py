"""
Product catalog generator: expands the seed taxonomy into ~20,000 archetypes.

The generator is deterministic (SEED is fixed), so repeated runs produce
identical output and re-running leaves a clean git diff.

Run from the project root:
    python src/catalog/generate_catalog.py
"""

import csv
import hashlib
import itertools
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from taxonomy_a import TAXONOMY_A
from taxonomy_b import TAXONOMY_B
from taxonomy_c import TAXONOMY_C
from pricing import pkr_to_usd_band
from modifiers import (
    TIERS, COLOR_POOL, CATEGORY_AXES, SHORT_DESC, LONG_DESC,
    BENEFITS, MATERIAL_LINE, USE_LINE, CARE_LINE,
    BASE_NEGATIVES, CATEGORY_NEGATIVES, SUBCATEGORY_AXES,
)

SEED = 20260810
# 5,000 rather than 20,000. Only 10 products are used per store, so the catalog
# is a variety pool, not a training set. Each category still holds 300-500
# archetypes, which is far more than enough for two stores never to look alike,
# while a smaller pool means fewer modifier combinations are sampled and the
# awkward ones ("Metal Rechargeable Rechargeable Battery Pack") largely
# disappear. It also cuts the file from 19MB to about 5MB.
TARGET_ROWS = 5000
PKR_PER_USD = 280.0

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_PATH = os.path.join(BASE_DIR, "data", "product_catalog.csv")

TAXONOMY = {**TAXONOMY_A, **TAXONOMY_B, **TAXONOMY_C}

COLUMNS = [
    "product_id", "category", "subcategory", "product_type", "product_name",
    "variant_axis_1", "variant_axis_2", "tier",
    "short_desc", "long_desc",
    "bullet_1", "bullet_2", "bullet_3", "bullet_4", "bullet_5",
    "tags",
    "price_min_usd", "price_typical_usd", "price_max_usd", "currency",
    "price_min_pkr", "price_typical_pkr", "price_max_pkr",
    "image_query_primary", "image_query_alt1", "image_query_alt2",
    "negative_terms", "color_tone", "bg_compat", "accent_hint", "color_source",
    "search_keywords", "quality_flag",
]

TONE_TO_BG = {
    "L": "dark_bg_only",   # light product -> white bg pe ghul jayega
    "D": "light_bg_only",  # dark product  -> dark bg pe ghul jayega
    "M": "any_bg",
    "C": "any_bg",
}

ACCENT_HINT = {
    "L": "#1F2937",  # light product ke saath dark accent
    "D": "#F3F4F6",  # dark product ke saath light accent
    "M": "#0F766E",
    "C": "#111827",
}


def psych_round(value: float) -> int:
    """Retail-style pricing: 1990, 2499, 349 rather than flat 2000/2500/350."""
    v = int(round(value))
    if v < 100:
        return max(49, v // 10 * 10 + 9)
    if v < 1000:
        return v // 50 * 50 + 49 if v % 50 else v - 1
    if v < 10000:
        return v // 100 * 100 + 90 if v % 100 else v - 10
    return v // 500 * 500 + 490 if v % 500 else v - 10


CATEGORY_CODE = {
    "Clothing": "CLO", "Footwear": "FTW", "Bags & Accessories": "BAG",
    "Beauty": "BTY", "Electronics": "ELC", "Furniture & Interior": "FUR",
    "Health": "HLT", "Sports": "SPT", "Grocery": "GRO", "Books": "BOK",
    "Pet Supplies": "PET", "Toys & Games": "TOY", "Home & Kitchen": "HMK",
    "Other": "OTH",
}

_used_ids = set()


def type_code(product_type: str) -> str:
    """'Maxi Dress' -> MAX, 'Kurti' -> KUR. Letters only, always 3 characters."""
    letters = "".join(ch for ch in product_type if ch.isalpha()).upper()
    return (letters + "XXX")[:3]


def make_id(category: str, subcategory: str, product_name: str) -> str:
    """
    Format: CLO-KUR-a3f2

    The suffix is a hash so that the ID derives from content rather than row
    position. Sequential IDs shift on every regeneration (add one category and
    half the IDs change), and the Phase 6 image bank joins on these IDs. The
    prefix stays human-readable; the suffix stays stable.
    """
    prefix = CATEGORY_CODE.get(category, "GEN")
    # product_type is already embedded in product_name, so passing it separately
    # would add nothing to the hash input.
    body = "::".join([category, subcategory, product_name])
    h = hashlib.sha1(body.encode()).hexdigest()

    for width in (4, 5, 6, 8):          # lengthen the suffix on collision
        candidate = f"{prefix}-{h[:width]}"
        if candidate not in _used_ids:
            _used_ids.add(candidate)
            return candidate
    raise RuntimeError(f"ID collision could not be resolved for {product_name}")


# Life-stage and age modifiers that contradict the base product.
CONTRADICTIONS = [
    ("senior", ("kitten", "puppy", "baby", "toddler")),
    ("teens", ("ages 1-3", "ages 3-6", "baby", "toddler", "rattle")),
    ("family", ("ages 1-3",)),
    ("kitten", ("senior", "adult")),
    ("puppy", ("senior", "adult")),
]


def is_incoherent(base_name, mods):
    """
    Reject combinations that read as nonsense.

    Two failure modes, both cheap to detect:

      1. A modifier repeating a word already in the base type, which produces
         "Slip-On Slip-On Shoes" and "Embroidered Embroidered Shawl". 560 rows
         hit this in the 20,000-row version.

      2. Contradictory life stages, e.g. "Senior 5kg Pack Kitten Food".

    Material mismatches ("Bamboo Microwave Oven") are not caught here. Those
    need a per-subcategory blocklist, and the runtime LLM copy rewrite already
    smooths most of them over.
    """
    base_words = set(base_name.lower().split())
    combined = " ".join(mods).lower()

    for mod in mods:
        for word in mod.lower().split():
            if word in base_words:
                return True

    for trigger, conflicts in CONTRADICTIONS:
        if trigger in combined or trigger in base_name.lower():
            haystack = combined + " " + base_name.lower()
            if any(conflict in haystack for conflict in conflicts):
                if trigger not in base_name.lower() or any(
                        c in combined for c in conflicts):
                    return True
    return False


def build_name(base, mods_in_name, tier):
    """Build e.g. 'Embroidered Cotton Kurti': modifiers first, base type last."""
    prefix = " ".join(m for m in mods_in_name if not m.startswith(("for ", "Ages ", "Set of ")))
    suffix = " ".join(m for m in mods_in_name if m.startswith(("for ", "Ages ", "Set of ")))
    name = f"{prefix} {base}".strip()
    if suffix:
        name = f"{name} {suffix}"
    return " ".join(name.split())


def build_query(base_query, mods_in_query):
    """Only visually meaningful modifiers reach the query. This drives Pexels relevance."""
    q = " ".join(list(mods_in_query) + [base_query])
    return " ".join(dict.fromkeys(q.lower().split()))  # dedupe words, keep order


def resolve_tone(base_tone, mods, color_name):
    """An explicit colour in the variant always overrides the base tone."""
    if color_name:
        for c, t in COLOR_POOL:
            if c == color_name:
                return t
    for m in mods:
        low = m.lower()
        if low in ("black", "charcoal", "navy", "maroon"):
            return "D"
        if low in ("white", "ivory", "beige"):
            return "L"
    return base_tone


def gen_bullets(rng, name, cat, sub, mods, tier):
    pool = BENEFITS.get(cat, ["good quality", "reliable build", "everyday use"])
    picks = rng.sample(pool, k=min(3, len(pool)))
    bullets = [f"{p[0].upper()}{p[1:]}" for p in picks]
    if mods:
        bullets.append(f"{mods[0]} construction")
    bullets.append(f"{tier} tier — {sub.lower()} range")
    while len(bullets) < 5:
        bullets.append("Quality-checked before dispatch")
    return bullets[:5]


def generate():
    rng = random.Random(SEED)

    # Step 1: how many variants does each base type need?
    total_bases = sum(len(types) for cat in TAXONOMY.values() for types in cat.values())
    per_base = TARGET_ROWS // total_bases
    remainder = TARGET_ROWS - per_base * total_bases
    print(f"Base product types: {total_bases}")
    print(f"Variants per base : {per_base} (+{remainder} extra distributed)")

    rows = []
    seen_names = set()
    base_index = 0

    for category, subcats in TAXONOMY.items():
        neg = f"{BASE_NEGATIVES}, {CATEGORY_NEGATIVES.get(category, '')}".strip(", ")

        for subcategory, types in subcats.items():
            # Subcategory-specific axes, where defined, take precedence.
            axes = SUBCATEGORY_AXES.get((category, subcategory), CATEGORY_AXES[category])
            axis_names = list(axes.keys())
            for (base_name, pmin, pmax, base_query, base_tone) in types:
                n_variants = per_base + (1 if base_index < remainder else 0)
                base_index += 1

                # Build every combination, shuffle, then draw without repeats.
                combos = list(itertools.product(
                    axes[axis_names[0]], axes[axis_names[1]], TIERS
                ))
                rng.shuffle(combos)

                made = 0
                for (a1, a2, tier) in combos:
                    if made >= n_variants:
                        break

                    a1_val, a1_name, a1_query, a1_mult = a1
                    a2_val, a2_name, a2_query, a2_mult = a2
                    tier_name, tier_mult, tier_tone = tier

                    mods_in_name = [v for v, inn in ((a1_val, a1_name), (a2_val, a2_name)) if inn]

                    if is_incoherent(base_name, mods_in_name):
                        continue
                    mods_in_query = [v for v, inq in ((a1_val, a1_query), (a2_val, a2_query)) if inq]

                    name = build_name(base_name, mods_in_name, tier_name)
                    key = (category, subcategory, name.lower())
                    if key in seen_names:
                        continue
                    seen_names.add(key)

                    # ---- price band
                    mult = a1_mult * a2_mult * tier_mult
                    lo = psych_round(pmin * mult)
                    hi = psych_round(pmax * mult)
                    if hi <= lo:
                        hi = psych_round(lo * 1.6)
                    # Cap the band ratio: a spread wider than 12x is useless
                    # because the price validator loses all discriminating power.
                    if hi / lo > 12:
                        hi = psych_round(lo * 12)
                    typ = psych_round(lo + (hi - lo) * 0.38)
                    typ = max(lo, min(typ, hi))

                    # USD is the primary currency. It is calibrated per category
                    # rather than FX-converted -- see pricing.py for why.
                    usd_lo, usd_typ, usd_hi = pkr_to_usd_band(category, lo, hi, typ)

                    # ---- color / background
                    color_name = None
                    if category in ("Clothing", "Footwear", "Bags & Accessories",
                                    "Home & Kitchen", "Furniture & Interior"):
                        color_name, _ = rng.choice(COLOR_POOL)
                        name = f"{name} — {color_name}"
                    tone = resolve_tone(base_tone, mods_in_name, color_name)

                    q_primary = build_query(base_query, mods_in_query +
                                            ([color_name] if color_name else []))
                    q_alt1 = build_query(base_query, mods_in_query)
                    q_alt2 = f"{base_query} product photography"

                    # The query must never equal the product name, otherwise we
                    # search Pexels for a brand-style string and get poor results.
                    if q_primary.strip().lower() == name.strip().lower():
                        q_primary = f"{q_primary} product photo"
                    if q_alt1.strip().lower() == name.strip().lower():
                        q_alt1 = f"{base_query} closeup"

                    # ---- copy
                    benefits = rng.sample(BENEFITS.get(category, ["good quality", "reliable build"]), k=2)
                    short = rng.choice(SHORT_DESC).format(
                        name=name.split(" — ")[0], sub=subcategory,
                        benefit1=benefits[0], benefit2=benefits[1],
                    )
                    long = rng.choice(LONG_DESC).format(
                        name=name.split(" — ")[0], sub=subcategory,
                        benefit1=benefits[0],
                        material_line=rng.choice(MATERIAL_LINE),
                        use_line=rng.choice(USE_LINE),
                        care_line=rng.choice(CARE_LINE),
                    )
                    bullets = gen_bullets(rng, name, category, subcategory, mods_in_name, tier_name)

                    tags = [category, subcategory, base_name] + mods_in_name + [tier_name]
                    if color_name:
                        tags.append(color_name)

                    rows.append({
                        "product_id": f"{CATEGORY_CODE.get(category, 'GEN')}-{type_code(base_name)}-"
                                      f"{make_id(category, subcategory, name).split(chr(45))[-1]}",
                        "category": category,
                        "subcategory": subcategory,
                        "product_type": base_name,
                        "product_name": name,
                        "variant_axis_1": a1_val,
                        "variant_axis_2": a2_val,
                        "tier": tier_name,
                        "short_desc": short,
                        "long_desc": long,
                        "bullet_1": bullets[0], "bullet_2": bullets[1],
                        "bullet_3": bullets[2], "bullet_4": bullets[3],
                        "bullet_5": bullets[4],
                        "tags": "|".join(tags),
                        "price_min_usd": usd_lo,
                        "price_typical_usd": usd_typ,
                        "price_max_usd": usd_hi,
                        "currency": "USD",
                        "price_min_pkr": lo,
                        "price_typical_pkr": typ,
                        "price_max_pkr": hi,
                        "image_query_primary": q_primary,
                        "image_query_alt1": q_alt1,
                        "image_query_alt2": q_alt2,
                        "negative_terms": neg,
                        "color_tone": tone,
                        "bg_compat": TONE_TO_BG[tone],
                        "accent_hint": ACCENT_HINT[tone],
                        # This is a prior, not a measurement. Phase 6 overrides
                        # it with values derived from the actual image pixels.
                        "color_source": "archetype_prior",
                        "search_keywords": " ".join(dict.fromkeys(
                            (base_name + " " + " ".join(mods_in_name) + " " +
                             subcategory + " " + category).lower().split())),
                        "quality_flag": "ok",
                    })
                    made += 1

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)

    print(f"\nWrote {len(rows):,} rows -> {OUT_PATH}")
    return rows


if __name__ == "__main__":
    generate()
