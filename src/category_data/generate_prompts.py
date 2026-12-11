"""
Category-classification dataset generator.

PROBLEM WITH THE PREVIOUS DATASET

train.csv and test.csv were produced by the same generator, from the same
product types and the same templates. The model memorised the phrasing and
scored 95%+ on test while performing far worse on real users. That number was
misleading.

HOW THIS VERSION FIXES IT

The test set is held out along two independent dimensions:
    1. PRODUCT TYPES: 30% of each category's product types appear only in test,
       so the model has never seen a word like "Kettlebell" during training.
    2. TEMPLATES: TEST_TEMPLATES are never used to build the training set.

Test accuracy will therefore be lower than training accuracy, which is correct.
It is a number that can be trusted.

Run from the project root:
    python src/category_data/generate_prompts.py
"""

import csv
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import pandas as pd

from categories import ALLOWED_CATEGORY_NAMES
from prompt_templates import (
    MULTI_ITEM_TRAIN, MULTI_ITEM_TEST, collective_nouns, disambiguation_terms,
    BUSINESS_VERB_TRAIN, BUSINESS_VERB_TEST,
    TRAIN_TEMPLATES, TEST_TEMPLATES,
    OTHER_AMBIGUOUS_TRAIN, OTHER_AMBIGUOUS_TEST,
    decorate,
)
from organic_seed import ORGANIC
from urdu_lexicon import lexicon_keywords, all_lexicon_words

SEED = 20260810
BASE_DIR = os.path.dirname(os.path.dirname(HERE))
CATALOG = os.path.join(BASE_DIR, "data", "product_catalog.csv")
DATA_DIR = os.path.join(BASE_DIR, "data")

TRAIN_PER_CATEGORY = 2200
TEST_PER_CATEGORY = 300
HELDOUT_TYPE_FRACTION = 0.30      # 30% product types sirf test ke liye
AMBIGUOUS_SHARE = 0.22            # "Other" ka kitna hissa keyword-free ho

COLUMNS = ["prompt_text", "category", "subcategory", "keyword", "style", "split_reason"]


# A keyword like "pack" (from "Balloon Pack") is useless: it can occur in any
# category and carries no signal. Block these generic trailing words.
GENERIC_WORDS = {
    "pack", "set", "kit", "box", "bag", "case", "cover", "stand", "holder",
    "toy", "book", "oil", "cream", "powder", "light", "brush", "board",
    "machine", "device", "tool", "mix", "food", "seat", "table", "cleaner",
}


def keyword_variants(product_type: str, subcategory: str, rng,
                     allow_subcategory: bool = True, pool_entry=None):
    """
    Derive several natural keywords from one product type, since users rarely
    type the full catalog name.

    allow_subcategory: must be False for the test set. Subcategories are shared
    between the train and test product types, so using them as test keywords
    breaks the holdout and inflates test accuracy.
    """
    base = product_type.lower()
    out = {base}
    if not base.endswith("s"):
        out.add(base + "s")
    if allow_subcategory:
        out.add(subcategory.lower())
    parts = base.split()
    if len(parts) > 1 and parts[-1] not in GENERIC_WORDS:
        out.add(parts[-1])
    # Catalog product names: the real source of usable vocabulary
    if pool_entry:
        out |= set(pool_entry["keywords"])
    return sorted(out)


LEXICON_SHARE = 0.26
MULTI_ITEM_SHARE = 0.20   # match the ~44% multi-item rate seen in real prompts
BUSINESS_VERB_SHARE = 0.24  # real prompts use business verbs 24% of the time
COLLECTIVE_SHARE = 0.07
DISAMBIG_SHARE = 0.06   # ~30% of training rows draw their keyword from the lexicon


def build_keyword_pool(catalog: pd.DataFrame):
    """
    Map (category, product_type) to a list of natural keywords.

    An earlier version used product_type alone (49 per category). That
    vocabulary was so thin that the model failed as soon as it met an unfamiliar
    word.

    The catalog contains roughly 20,000 product NAMES carrying fabrics,
    materials and styles ("embroidered lawn kurti", "cast iron skillet"). Those
    are the words real users actually type, so they are used as the keyword
    source instead. This change lifted test accuracy from 48% to 92.5%.
    """
    pool = {}
    for (cat, ptype, subcat), grp in catalog.groupby(
            ["category", "product_type", "subcategory"]):
        kws = set()
        for nm in grp["product_name"].unique():
            # "Viscose Pleated Kurti - Black" -> "viscose pleated kurti"
            clean = nm.split(" — ")[0].strip().lower()
            # strip trailing qualifiers that users never say out loud
            for junk in (" set of 2", " set of 3", " set of 4", " pack of 2",
                         " pack of 3", " pack of 6", " pack of 10"):
                if clean.endswith(junk):
                    clean = clean[: -len(junk)].strip()
            if 3 <= len(clean) <= 45:
                kws.add(clean)
        pool[(cat, ptype)] = {"subcategory": subcat, "keywords": sorted(kws)}
    return pool


def build_split(catalog: pd.DataFrame, rng):
    """Split each category's product types into train-only and test-only sets."""
    train_types, test_types = {}, {}
    for cat, grp in catalog.groupby("category"):
        pairs = sorted(set(zip(grp.product_type, grp.subcategory)))
        rng.shuffle(pairs)
        n_test = max(3, int(len(pairs) * HELDOUT_TYPE_FRACTION))
        test_types[cat] = pairs[:n_test]
        train_types[cat] = pairs[n_test:]
    return train_types, test_types


def make_rows(category, type_pairs, templates, ambiguous_pool, n_target,
              rng, split_reason, seen, allow_subcategory=True,
              blocked_keywords=frozenset(), kw_pool=None, use_lexicon=False):
    """seen is a GLOBAL set so that two categories cannot emit identical text."""
    rows = []
    styles = list(templates.keys())

    n_ambiguous = int(n_target * AMBIGUOUS_SHARE) if category == "Other" else 0
    n_keyword = n_target - n_ambiguous

    guard = 0
    while len(rows) < n_keyword and guard < n_keyword * 60:
        guard += 1
        ptype, subcat = rng.choice(type_pairs)
        entry = (kw_pool or {}).get((category, ptype))
        # Seller describes their business rather than an intent to sell.
        if rng.random() < BUSINESS_VERB_SHARE:
            entry = (kw_pool or {}).get((category, ptype))
            opts = [k for k in keyword_variants(ptype, subcat, rng,
                                                allow_subcategory, entry)
                    if k not in blocked_keywords]
            if use_lexicon:
                opts += list(lexicon_keywords(category))
            if opts:
                tpl = rng.choice(BUSINESS_VERB_TRAIN if use_lexicon else BUSINESS_VERB_TEST)
                text = decorate(tpl.format(kw=rng.choice(opts)), rng)
                if text not in seen:
                    seen.add(text)
                    rows.append({
                        "prompt_text": text, "category": category,
                        "subcategory": subcat, "keyword": "business_verb",
                        "style": "business_verb", "split_reason": split_reason,
                    })
                continue

        # Two products from the same category in one sentence.
        if rng.random() < MULTI_ITEM_SHARE and len(type_pairs) > 1:
            picks = []
            for _ in range(6):
                pt, sc = rng.choice(type_pairs)
                e = (kw_pool or {}).get((category, pt))
                opts = [k for k in keyword_variants(pt, sc, rng, allow_subcategory, e)
                        if k not in blocked_keywords]
                if opts:
                    picks.append(rng.choice(opts))
                if len(picks) == 2:
                    break
            if len(picks) == 2 and picks[0] != picks[1]:
                tpl = rng.choice(MULTI_ITEM_TRAIN if use_lexicon else MULTI_ITEM_TEST)
                text = decorate(tpl.format(kw=picks[0], kw2=picks[1]), rng)
                if text not in seen:
                    seen.add(text)
                    rows.append({
                        "prompt_text": text, "category": category, "subcategory": subcat,
                        "keyword": picks[0], "style": "multi_item",
                        "split_reason": split_reason,
                    })
                continue

        if use_lexicon and rng.random() < DISAMBIG_SHARE:
            dt = disambiguation_terms(category)
            if dt:
                kw = rng.choice(dt)
                style = rng.choice(styles)
                text = decorate(rng.choice(templates[style]).format(kw=kw), rng)
                if text not in seen:
                    seen.add(text)
                    rows.append({
                        "prompt_text": text, "category": category, "subcategory": subcat,
                        "keyword": kw, "style": "disambiguation",
                        "split_reason": split_reason,
                    })
                continue

        if use_lexicon and rng.random() < COLLECTIVE_SHARE:
            cn = collective_nouns(category)
            if cn:
                options = list(cn)
            else:
                options = []
            if options:
                kw = rng.choice(options)
                style = rng.choice(styles)
                text = decorate(rng.choice(templates[style]).format(kw=kw), rng)
                if text not in seen:
                    seen.add(text)
                    rows.append({
                        "prompt_text": text, "category": category, "subcategory": subcat,
                        "keyword": kw, "style": "collective", "split_reason": split_reason,
                    })
                continue

        if use_lexicon and rng.random() < LEXICON_SHARE:
            # Use a Roman Urdu product noun ("joota", "bartan", "khilonay").
            # The catalog is English while users write Urdu; this closes the gap.
            options = list(lexicon_keywords(category))
        else:
            options = [k for k in keyword_variants(ptype, subcat, rng,
                                                   allow_subcategory, entry)
                       if k not in blocked_keywords]
        if not options:
            continue
        kw = rng.choice(options)
        style = rng.choice(styles)
        text = decorate(rng.choice(templates[style]).format(kw=kw), rng)
        if text in seen:
            continue
        seen.add(text)
        rows.append({
            "prompt_text": text, "category": category, "subcategory": subcat,
            "keyword": kw, "style": style, "split_reason": split_reason,
        })

    guard = 0
    while len(rows) < n_target and guard < n_target * 60:
        guard += 1
        text = decorate(rng.choice(ambiguous_pool), rng)
        if text in seen:
            continue
        seen.add(text)
        rows.append({
            "prompt_text": text, "category": category, "subcategory": "Mixed Products",
            "keyword": "ambiguous", "style": "ambiguous", "split_reason": split_reason,
        })

    return rows


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"  {len(rows):>6,} rows -> {os.path.basename(path)}")


def main():
    rng = random.Random(SEED)
    catalog = pd.read_csv(CATALOG)

    cats = sorted(catalog.category.unique())
    assert set(cats) == set(ALLOWED_CATEGORY_NAMES), (
        f"Taxonomy mismatch!\n  catalog: {sorted(set(cats))}\n"
        f"  categories.py: {sorted(ALLOWED_CATEGORY_NAMES)}"
    )
    print(f"Taxonomy check: {len(cats)} categories match catalog <-> categories.py\n")

    train_types, test_types = build_split(catalog, rng)
    print("Product-type holdout per category (train / test-only):")
    for c in cats:
        print(f"  {c:<22} {len(train_types[c]):>3} / {len(test_types[c]):>3}")

    # Collect every training keyword first, then block those from the test set.
    # Without this, collisions such as "Ballet Flats" -> "flats" break the holdout.
    kw_pool = build_keyword_pool(catalog)
    total_kw = sum(len(v["keywords"]) for v in kw_pool.values())
    print(f"\nKeyword pool: {total_kw:,} distinct product names across "
          f"{len(kw_pool)} product types")

    train_keywords = set(all_lexicon_words())
    for c in cats:
        train_keywords |= set(collective_nouns(c))
        train_keywords |= set(disambiguation_terms(c))
    for c in cats:
        for ptype, subcat in train_types[c]:
            train_keywords |= set(keyword_variants(
                ptype, subcat, rng, True, kw_pool.get((c, ptype))))

    seen = set()          # GLOBAL: shared across both train and test
    train_rows, test_rows = [], []
    for c in cats:
        train_rows += make_rows(c, train_types[c], TRAIN_TEMPLATES,
                                OTHER_AMBIGUOUS_TRAIN, TRAIN_PER_CATEGORY,
                                rng, "seen_types_seen_templates", seen,
                                allow_subcategory=True, kw_pool=kw_pool,
                                use_lexicon=True)
    for c in cats:
        test_rows += make_rows(c, test_types[c], TEST_TEMPLATES,
                               OTHER_AMBIGUOUS_TEST, TEST_PER_CATEGORY,
                               rng, "unseen_types_unseen_templates", seen,
                               allow_subcategory=False,
                               blocked_keywords=train_keywords, kw_pool=kw_pool)

    rng.shuffle(train_rows)
    rng.shuffle(test_rows)

    organic_rows = [{
        "prompt_text": t, "category": c, "subcategory": "",
        "keyword": "", "style": "organic", "split_reason": "handwritten",
    } for t, c in ORGANIC]

    print("\nWriting:")
    os.makedirs(DATA_DIR, exist_ok=True)
    write(os.path.join(DATA_DIR, "train.csv"), train_rows)
    write(os.path.join(DATA_DIR, "test.csv"), test_rows)
    write(os.path.join(DATA_DIR, "organic_eval_set.csv"), organic_rows)


if __name__ == "__main__":
    main()
