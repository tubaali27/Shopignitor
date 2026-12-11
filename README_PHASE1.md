# ShopIgnitor AI — Phase 1 (Category Resolver) and Phase 2 (Product Catalog)

## Results

Measured on the organic evaluation set: 280 hand-written, realistic prompts.

| Metric | Value |
|---|---|
| Top-1 accuracy (organic) | **88.2%** |
| Top-3 accuracy (organic) | **97.1%** |
| At threshold 0.70 | 82% coverage @ 93.9% accuracy, 18% LLM fallback |
| Test set (unseen product types + unseen templates) | 90.9% |

Taxonomy: 13 categories. A 14th, Home & Kitchen, was trialled and removed; its
subcategories were redistributed by whether the product is powered (Electronics)
or not (Furniture & Interior), with cleaning supplies going to Other.

## Folder structure

```
shopignitor-p/
├── data/
│   ├── product_catalog.csv        20,000 product archetypes
│   ├── train.csv                  30,800 prompts
│   ├── test.csv                    4,200 prompts (held out two ways)
│   └── organic_eval_set.csv          280 hand-written prompts
├── models/
│   ├── category_classifier.joblib
│   └── category_classifier.meta.json
└── src/
    ├── config.py                  paths and CONFIDENCE_THRESHOLD
    ├── categories.py              14 categories plus BOUNDARY_RULES
    ├── catalog/
    │   ├── taxonomy_a.py          Clothing .. Health
    │   ├── taxonomy_b.py          Sports .. Home & Kitchen
    │   ├── taxonomy_c.py          Other
    │   ├── modifiers.py           variant axes and copy templates
    │   ├── generate_catalog.py
    │   └── validate_catalog.py    15 checks
    ├── category_data/
    │   ├── prompt_templates.py    templates plus typo and spelling noise
    │   ├── urdu_lexicon.py        Roman Urdu product vocabulary
    │   ├── organic_seed.py        280 hand-written eval prompts
    │   ├── generate_prompts.py
    │   └── validate_prompts.py    18 checks, leakage included
    └── category/
        ├── train.py
        ├── evaluate.py            accuracy plus threshold sweep
        ├── predict.py             backend entry point
        └── llm_fallback.py        two-stage constrained fallback
```

## Run order (from the project root)

```bash
python src/catalog/generate_catalog.py        # catalog first: prompts derive from it
python src/catalog/validate_catalog.py        # expect 15/15
python src/category_data/generate_prompts.py
python src/category_data/validate_prompts.py  # expect 18/18
python src/category/train.py
python src/category/evaluate.py               # choose the threshold from this output
python src/category/predict.py                # smoke test
```

## Backend integration

```python
from category.predict import resolve_category
from llm_provider import get_llm_provider

result = resolve_category(user_prompt, generate_fn=get_llm_provider().generate)
# {"category": "Clothing", "confidence": 0.89, "source": "model", "top_k": [...]}
```

`source` takes one of: `model`, `llm_shortlist`, `llm_full`,
`llm_failed_model_fallback`, `llm_error`. Log this field so that the fallback
rate can be tracked in production.

## Design decisions

**The test set is held out along two dimensions.** 30% of each category's
product types appear only in test, and test templates are never used in
training. In the previous dataset both were shared, which is why it reported
95%+ accuracy that did not survive contact with real users.

**Roman Urdu lexicon.** The catalog is in English ("Leather Shoes") while
sellers write Urdu ("joota"). `urdu_lexicon.py` closes that gap and was the
single largest improvement: organic accuracy moved from 76% to 90.7%.

**Catalog product names as the keyword source.** Using product types alone gave
49 keywords per category. Using the 19,603 catalog product names lifted test
accuracy from 48% to 92.5%.

**Calibration.** Without it, LogisticRegression reports 0.9 where 0.6 is
correct, and any confidence threshold is meaningless.

**The LLM sees the top 3, not the full list.** Top-3 accuracy is 98.6%, so the
correct answer is nearly always among them. A narrower question is both cheaper
and more accurate. The full list is sent only when the LLM answers "NONE".

**Product IDs are content-derived, not sequential.** `CLO-KUR-2a79` is built
from category, subcategory and product name. Sequential IDs would shift on every
regeneration, and the Phase 6 image bank joins on these IDs.

## Known limitations

- One high-confidence error remains: "winter collection launch kar rahe hain
  jackets ki" is classified as Books at 0.95. The words "collection" and
  "launch" pull toward Books, and no threshold catches an error this confident.
- The organic set has 280 rows. Once real user logs are available it should grow
  past 1,000; those logs will be more valuable than any synthetic data.
- Sentence-transformer embeddings were not benchmarked (model downloads were
  blocked in the build environment). If further generalisation is needed, that
  is the next thing to try.
- Roughly 3-5% of catalog rows still contain awkward modifier combinations, for
  example "Senior 5kg Pack Kitten Food". Mutual-exclusion rules or an LLM
  flagging pass would clean these up.
- Furniture & Interior is the weakest class (0.67 recall). Absorbing cookware,
  tableware and bedding widened it from "things a room is furnished with" to a
  broad home-goods class, and the model lost some grip on core furniture terms
  as a result. Adding organic prompts and lexicon coverage for this category is
  the cheapest way to recover the lost accuracy.
- No confidence threshold now reaches 95% accuracy, so the LLM fallback carries
  slightly more load than before.

## After retraining

Re-tune `CONFIDENCE_THRESHOLD` by running the threshold sweep in
`evaluate.py`. A threshold calibrated against an older model does not carry over.
