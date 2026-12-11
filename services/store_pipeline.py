"""
Store build pipeline: user prompt -> category -> demo -> products -> images.

This is the glue module. It owns the ORDER of operations and the QA gate, and
delegates each step to the service that does the work.

    prompt
      |-- category_service      classifier + constrained LLM fallback
      |-- demo filtering        narrow 60 demos to the resolved category
      |-- catalog_service       retrieve 10 archetypes, price them
      |-- ai_service            LLM rewrites copy for those archetypes
      |-- image_selector        per-product images, colour gated
      `-- qa gate               validate before anything is saved

WHY AN ORCHESTRATOR RATHER THAN CHANGES SPREAD ACROSS THE SERVICES

The order matters and is easy to get wrong. Images cannot be selected until the
demo is known, because the colour gate needs the demo's background. Products
cannot be priced until the category is resolved, because the price band lives on
the archetype. Keeping the sequence in one file makes those dependencies
visible instead of implicit.

The QA gate lives here for the same reason: it is the last point where the whole
store is visible at once, which is the only place a store-wide check such as
price coherence can run.
"""

import json
import os
import random
from typing import Callable, Optional

import catalog_service  # noqa: F401  (re-exported for callers)
from catalog_service import (
    archetypes_to_llm_payload, retrieve_archetypes, validate_pricing,
)
from image_selector import ImageSelector

BACKEND_ROOT = os.environ.get("SHOPIGNITOR_ROOT", os.getcwd())
TEMPLATE_PROFILES = os.path.join(BACKEND_ROOT, "template_profiles.json")
DEMO_CATEGORIES = os.path.join(BACKEND_ROOT, "demo_categories.json")

PRODUCT_COUNT = 10          # was 5
MIN_DEMOS_PER_CATEGORY = 3


# ---------------------------------------------------------------------------
# Demo selection
# ---------------------------------------------------------------------------

_profiles = None
_demo_cats = None


def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def get_profile(demo_id: str) -> dict:
    global _profiles
    if _profiles is None:
        _profiles = _load_json(TEMPLATE_PROFILES)["profiles"]
    return _profiles.get(str(demo_id), {})


def demos_for_category(category: str) -> list:
    """
    Return demo ids matching a category.

    Falls back to all demos when a category has too few. Showing three
    off-category demos beats showing one on-category demo, because the user
    picks from what they are given.
    """
    global _demo_cats
    if _demo_cats is None:
        _demo_cats = _load_json(DEMO_CATEGORIES)["demos"]

    matches = [d["id"] for d in _demo_cats
               if d.get("confirmed_category", d["suggested_category"]) == category]

    if len(matches) < MIN_DEMOS_PER_CATEGORY:
        return [d["id"] for d in _demo_cats]
    return matches


# ---------------------------------------------------------------------------
# QA gate
# ---------------------------------------------------------------------------

def qa_gate(products: list, archetypes: list, profile: dict) -> dict:
    """
    Validate the whole store before it is saved.

    Returns {"passed": bool, "score": 0-100, "problems": [...]}.

    A store that fails should be regenerated rather than shipped. A silently
    broken store is worse than a failed build: nobody notices until a customer
    does.
    """
    problems = []
    by_ref = {a["product_id"]: a for a in archetypes}

    for product in products:
        ref = product.get("_ref")
        archetype = by_ref.get(ref)
        if archetype is None:
            problems.append(f"{product.get('name')}: no matching archetype")
            continue

        for issue in validate_pricing(product, archetype):
            problems.append(f"{product.get('name')}: {issue}")

        if not product.get("images"):
            problems.append(f"{product.get('name')}: no images passed the gate")

        name = (product.get("name") or "").strip()
        if not name:
            problems.append("a product has an empty name")
        if len(product.get("description") or "") < 20:
            problems.append(f"{name}: description too short")
        for placeholder in ("lorem", "[insert", "todo", "xxx"):
            if placeholder in (product.get("description") or "").lower():
                problems.append(f"{name}: description contains a placeholder")

    # Store-wide price coherence. Ten products spanning 200x in price look like
    # a data error even when each individual price is inside its own band.
    prices = []
    for product in products:
        try:
            prices.append(float(product.get("regular_price", 0)))
        except (TypeError, ValueError):
            pass
    if len(prices) >= 2 and min(prices) > 0:
        spread = max(prices) / min(prices)
        if spread > 60:
            problems.append(f"store price spread is {spread:.0f}x, which looks wrong")

    # Image reuse across the store.
    urls = [img.get("url") for p in products for img in p.get("images", [])]
    if urls and len(set(urls)) < len(urls):
        problems.append("the same image is used on more than one product")

    total_checks = max(len(products) * 4, 1)
    score = max(0, round(100 * (1 - len(problems) / total_checks)))

    return {"passed": not problems, "score": score, "problems": problems}


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def build_store(user_prompt: str,
                resolve_category_fn: Callable,
                rewrite_copy_fn: Optional[Callable],
                fetch_photos_fn: Callable,
                selected_category: Optional[str] = None,
                demo_id: Optional[str] = None,
                seed: Optional[int] = None) -> dict:
    """
    Run the full pipeline.

    selected_category: what the user picked in the dropdown. Passed straight
        through for anything except "Other". The classifier only runs when the
        user chose "Other" and described the store in their own words.

    resolve_category_fn: services.category_service.resolve_store_category
    rewrite_copy_fn:     callable(archetype_payload, user_prompt) -> list of
                         {ref, name, description, short_description}. Pass None
                         to use the catalog's seed copy unchanged.
    fetch_photos_fn:     callable(query, per_page) -> list of Pexels photo dicts
    demo_id:             skip demo selection if the caller already chose one
    """
    resolved = resolve_category_fn(user_prompt=user_prompt,
                                   selected_category=selected_category)
    category = resolved["category"]

    candidates = demos_for_category(category)
    if demo_id is None:
        demo_id = random.Random(seed).choice(candidates)

    profile = get_profile(demo_id)
    background = profile.get("palette", {}).get("background", "#FFFFFF")
    accepts = profile.get("accepts_bg_compat")

    archetypes = retrieve_archetypes(category, count=PRODUCT_COUNT,
                                     bg_compat_allowed=accepts,
                                     hint=user_prompt, seed=seed)

    # Copy. The LLM rewrites tone only; it never chooses products or prices.
    copy_by_ref = {}
    if rewrite_copy_fn is not None:
        try:
            for item in rewrite_copy_fn(archetypes_to_llm_payload(archetypes),
                                        user_prompt) or []:
                if item.get("ref"):
                    copy_by_ref[item["ref"]] = item
        except Exception as exc:  # noqa: BLE001
            # Seed copy is serviceable. Losing tone is a much smaller failure
            # than losing the store.
            print(f"[store_pipeline] copy rewrite failed, using seed copy: {exc}")

    selector = ImageSelector(fetch_photos_fn, background_hex=background)

    products, image_stats = [], {"duplicate": 0, "negative": 0, "colour": 0, "clip": 0}
    for archetype in archetypes:
        ref = archetype["product_id"]
        copy = copy_by_ref.get(ref, {})
        pricing = archetype["_pricing"]

        picked = selector.select_for_product(archetype)
        for key, value in picked["rejected"].items():
            image_stats[key] = image_stats.get(key, 0) + value

        products.append({
            "_ref": ref,
            "name": copy.get("name") or archetype["product_name"],
            "description": copy.get("description") or archetype["long_desc"],
            "short_description": copy.get("short_description") or archetype["short_desc"],
            "regular_price": pricing["regular_price"],
            "sale_price": pricing["sale_price"],
            "categories": [archetype["subcategory"]],
            "images": picked["images"],
            "_query_used": picked["query_used"],
        })

    qa = qa_gate(products, archetypes, profile)

    return {
        "category": category,
        "category_source": resolved.get("source"),
        "category_confidence": resolved.get("confidence"),
        "demo_id": demo_id,
        "demo_candidates": len(candidates),
        "background": background,
        "products": products,
        "qa": qa,
        "image_rejections": image_stats,
    }


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from category_service import resolve_store_category

    def fake_photos(query, per_page):
        """Stand-in for Pexels. Returns plausible records with varied colours."""
        rng = random.Random(hash(query) % 10000)
        palette = ["#FAFAFA", "#8A6A4A", "#2B3A55", "#3A5A4A", "#C4A484",
                   "#5A4A3A", "#1B2A4A", "#D8D8D8", "#7A5A9A", "#4A6A5A"]
        return [{
            "id": f"{abs(hash(query)) % 9999}_{i}",
            "avg_color": rng.choice(palette),
            "alt": f"{query} product photo",
            "src": {"large": f"https://images.pexels.com/{abs(hash(query))%9999}_{i}.jpg"},
        } for i in range(30)]

    # Two ways in. "--picked X" mimics the dropdown; bare text mimics the
    # Other path where the user typed a description.
    picked = None
    args = sys.argv[1:]
    if args and args[0] == "--picked":
        picked, args = args[1], args[2:]
    prompt = " ".join(args) or "mujhe ladies kurti bechne wali website chahiye"

    result = build_store(prompt, resolve_store_category, None, fake_photos,
                         selected_category=picked, seed=7)

    print(f"prompt      : {prompt}")
    print(f"category    : {result['category']}  "
          f"(source={result['category_source']}, conf={result['category_confidence']:.2f})")
    print(f"demo        : {result['demo_id']}  "
          f"(chosen from {result['demo_candidates']} candidates)")
    print(f"background  : {result['background']}")
    print(f"QA          : score={result['qa']['score']}  passed={result['qa']['passed']}")
    if result["qa"]["problems"]:
        for problem in result["qa"]["problems"][:6]:
            print(f"   - {problem}")
    print(f"rejections  : {result['image_rejections']}")
    print()
    print(f"{'product':<46}{'price':>9}{'sale':>9}{'imgs':>6}  query")
    print("-" * 108)
    for product in result["products"]:
        print(f"{product['name'][:44]:<46}{product['regular_price']:>9}"
              f"{product['sale_price'] or '-':>9}{len(product['images']):>6}  "
              f"{product['_query_used'][:34]}")
