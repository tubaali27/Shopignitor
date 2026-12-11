"""
Prompt dataset validator. The leakage checks are the important ones.

If train and test share text or keywords, the reported test accuracy is not
real. This script catches exactly that, plus the usual balance and formatting
checks.

Run from the project root:
    python src/category_data/validate_prompts.py
"""

import os
import sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from categories import ALLOWED_CATEGORY_NAMES

BASE_DIR = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(BASE_DIR, "data")

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))


def main():
    tr = pd.read_csv(os.path.join(DATA, "train.csv"))
    te = pd.read_csv(os.path.join(DATA, "test.csv"))
    og = pd.read_csv(os.path.join(DATA, "organic_eval_set.csv"))
    print(f"train={len(tr):,}  test={len(te):,}  organic={len(og):,}\n")

    # ---- taxonomy
    allowed = set(ALLOWED_CATEGORY_NAMES)
    for df, n in [(tr, "train"), (te, "test"), (og, "organic")]:
        check(f"{n}: labels within 14 categories", set(df.category) <= allowed,
              f"extra={sorted(set(df.category)-allowed)}")
    check("all 14 categories present in train", set(tr.category) == allowed,
          f"missing={sorted(allowed-set(tr.category))}")
    check("all 14 categories present in organic", set(og.category) == allowed,
          f"missing={sorted(allowed-set(og.category))}")

    # ---- LEAKAGE (the checks that matter most)
    overlap = set(tr.prompt_text) & set(te.prompt_text)
    check("no exact text overlap train<->test", len(overlap) == 0,
          f"{len(overlap)} shared")
    og_overlap = set(tr.prompt_text) & set(og.prompt_text)
    check("no exact text overlap train<->organic", len(og_overlap) == 0,
          f"{len(og_overlap)} shared")

    # "ambiguous" and "business_verb" are style markers written into the keyword
    # column, not product keywords, so their appearance in both splits is not
    # leakage. The real product keywords are what must stay disjoint.
    STYLE_MARKERS = {"ambiguous", "business_verb"}
    kw_overlap = (set(tr.keyword.dropna()) & set(te.keyword.dropna())) - STYLE_MARKERS
    check("keyword holdout respected", len(kw_overlap) == 0,
          f"{len(kw_overlap)} shared keywords")

    style_overlap = set(tr["style"]) & set(te["style"])
    check("styles shared by design (informational)", True,
          f"shared styles={sorted(style_overlap)}")

    # ---- balance
    for df, n in [(tr, "train"), (te, "test")]:
        vc = df.category.value_counts()
        check(f"{n}: category balance <= 1.2x", vc.max() / vc.min() <= 1.2,
              f"{vc.min()}-{vc.max()}")

    # The organic set is deliberately unbalanced: Furniture & Interior and
    # Electronics absorbed the old Home & Kitchen prompts. Real traffic is not
    # balanced either, so this only needs to stay within a readable range.
    vc = og.category.value_counts()
    check("organic: category balance <= 2.0x", vc.max() / vc.min() <= 2.0,
          f"{vc.min()}-{vc.max()}")

    # ---- dupes
    for df, n in [(tr, "train"), (te, "test"), (og, "organic")]:
        d = df.prompt_text.duplicated().sum()
        check(f"{n}: no duplicate prompts", d == 0, f"{d} dupes")

    # ---- text sanity
    check("no empty prompts", (tr.prompt_text.str.strip().str.len() > 0).all(), "")
    check("no unfilled {kw} placeholder",
          ~tr.prompt_text.str.contains(r"\{", regex=True).any(), "")
    check("prompt length 3-140 chars",
          tr.prompt_text.str.len().between(3, 140).mean() > 0.99,
          f"max={tr.prompt_text.str.len().max()}")

    # ---- report
    print(f"{'CHECK':<48}{'RESULT':<8}DETAIL")
    print("-" * 88)
    failed = 0
    for name, ok, detail in results:
        failed += 0 if ok else 1
        print(f"{name:<48}{'PASS' if ok else 'FAIL':<8}{detail}")
    print("-" * 88)
    print(f"{len(results)-failed}/{len(results)} passed\n")

    print("train style mix:")
    print((tr["style"].value_counts(normalize=True) * 100).round(1).to_string())
    print("\nSample train rows:")
    print(tr.sample(8, random_state=3)[["prompt_text", "category", "style"]].to_string(index=False))

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
