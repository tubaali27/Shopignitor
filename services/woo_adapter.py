"""
Adapter: store_pipeline output -> the exact JSON shape WooCommerceService produces.

WHY AN ADAPTER RATHER THAN EDITS SPREAD THROUGH woocommerce_service.py

WooCommerceService.generate() has a clean seam:

    data       = ai_service.generate_woocommerce_data(user_prompt)   # invents products
    final_json = self._finalize_data(data, full_pool, selected_ids)  # random prices, random images

Everything downstream -- the WordPress importer, the orchestrator, processor.py --
consumes _finalize_data's output shape and nothing else. So the whole change can
be one substitution at that seam instead of edits scattered through a 268-line
method. That means:

  - the rest of the backend is untouched
  - the old path stays intact and can be switched back to in one line
  - this file can be tested on its own, without WordPress or WooCommerce

WHAT COMES FROM WHERE

    ai_service      categories, attributes, attribute_terms   (taxonomy scaffolding)
    store_pipeline  products, prices, images, brands          (the parts that were wrong)

The LLM is still useful for attribute structure -- Size/Colour/Material and their
terms are genuinely store-specific. It is only the product identity and pricing
that had to stop being generated.
"""

import random
import re
from typing import Optional

DEFAULT_STOCK_RANGE = (10, 60)
VARIATIONS_PER_PRODUCT = (2, 4)


def slugify(text: str) -> str:
    """Hyphenated slug, matching _finalize_data's format for names and terms."""
    slug = re.sub(r"[^a-z0-9-]", "", (text or "").lower().replace(" ", "-"))
    return slug or "item"


def attribute_slug(name: str) -> str:
    """
    Attribute slugs use UNDERSCORES, unlike every other slug in the file.

    _finalize_data builds them as pa_ + underscores, and WooCommerce matches
    products to attributes on this exact string. Using the hyphenated slugify
    here silently produces products whose attributes never resolve.
    """
    return "pa_" + re.sub(r"[^a-z0-9_]", "_", (name or "").lower().replace(" ", "_"))


def _sized(url: str, size: Optional[str]) -> str:
    """Attach crop parameters, matching ImageService.format_image_url."""
    if not url or not size:
        return url
    try:
        width, height = size.split("x")
    except (ValueError, AttributeError):
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}auto=compress&cs=tinysrgb&h={height}&w={width}&fit=crop"


def deterministic_color_code(name: str) -> str:
    """
    Stable hex for a colour term.

    Deterministic rather than random so that "Navy" is the same swatch in every
    store. A colour that shifts between builds looks like a rendering bug.
    """
    known = {
        "black": "#1D1D1D", "white": "#FFFFFF", "navy": "#1B2A4A",
        "grey": "#808080", "gray": "#808080", "beige": "#F5F5DC",
        "maroon": "#800000", "olive": "#808000", "teal": "#008080",
        "charcoal": "#36454F", "ivory": "#FFFFF0", "mustard": "#FFDB58",
        "blush pink": "#DE5D83", "pink": "#FFC0CB", "red": "#D30202",
        "blue": "#0046BE", "green": "#2E7D32", "brown": "#795548",
    }
    key = (name or "").strip().lower()
    if key in known:
        return known[key]
    digest = abs(hash(key))
    return f"#{digest % 0xFFFFFF:06X}"


def _build_attributes(scaffold: dict, rng: random.Random) -> tuple:
    """
    Normalise the LLM's attribute scaffolding, and guarantee at least one
    variation attribute exists.

    A variable product with no variation attribute is rejected by WooCommerce,
    so this cannot be left to whatever the model happened to return.
    """
    attributes, attribute_terms = [], {}

    # Cap at 3 and prioritise colour/size/material, exactly as _finalize_data
    # does. More than three attributes makes the variation matrix explode.
    raw = list(scaffold.get("attributes", []) or [])
    priority = {"color": 0, "colour": 0, "size": 1, "material": 2}
    raw = sorted(raw, key=lambda a: (priority.get(
        str(a.get("name", "")).strip().lower(), 3), raw.index(a)))[:3]

    for attribute in raw:
        name = str(attribute.get("name", "")).strip()
        if not name:
            continue
        slug = attribute_slug(name)
        attributes.append({
            "name": name,
            "slug": slug,
            "type": "select",
            "order_by": "menu_order",
            "has_archives": True,
        })

        # The LLM keys terms by display name or by slug depending on the run,
        # so check both rather than silently producing an attribute with no terms.
        term_map = scaffold.get("attribute_terms", {}) or {}
        raw_terms = term_map.get(name) or term_map.get(slug) or []

        terms = []
        for term in raw_terms:
            term_name = str(term.get("name", "")).strip()
            if not term_name:
                continue
            entry = {"name": term_name, "slug": slugify(term_name),
                     "description": str(term.get("description", ""))[:200]}
            if "color" in name.lower() or "colour" in name.lower():
                entry["color_code"] = term.get("color_code") or \
                    deterministic_color_code(term_name)
            terms.append(entry)

        if len(terms) < 2:
            for fallback in ("Standard", "Premium", "Classic"):
                if len(terms) >= 3:
                    break
                terms.append({"name": fallback, "slug": slugify(fallback),
                              "description": f"Auto-generated {name} option."})
        attribute_terms[slug] = terms

    if not attributes:
        # No usable scaffolding. Size is the safest universal variation axis.
        attributes = [{"name": "Size", "slug": "pa_size", "type": "select",
                       "order_by": "menu_order", "has_archives": True}]
        attribute_terms["pa_size"] = [
            {"name": n, "slug": slugify(n), "description": ""}
            for n in ("Small", "Medium", "Large")
        ]

    return attributes, attribute_terms


def _build_variations(product_attrs: list, base_price: float,
                      slug: str, rng: random.Random) -> list:
    """
    Build variations priced relative to the parent.

    The original code drew each variation price independently from
    random.randint(40, 120), so a size S could cost more than a size XL in the
    same product. Scaling from the parent keeps them coherent.
    """
    variation_attrs = [a for a in product_attrs if a["variation"] and a["options"]]
    if not variation_attrs:
        return []

    variations = []
    for _ in range(rng.randint(*VARIATIONS_PER_PRODUCT)):
        chosen = {a["slug"]: rng.choice(a["options"]) for a in variation_attrs}
        price = round(base_price * rng.uniform(0.92, 1.25), 2)
        variations.append({
            "attributes": chosen,
            "regular_price": f"{price:.2f}",
            "sale_price": "",
            "stock_quantity": rng.randint(*DEFAULT_STOCK_RANGE),
            "sku": f"{slug[:3].upper()}-{rng.randint(100, 999)}",
        })
    return variations


def to_woocommerce_json(pipeline_result: dict,
                        scaffold: Optional[dict] = None,
                        product_size: Optional[str] = None,
                        category_size: Optional[str] = None,
                        seed: Optional[int] = None) -> dict:
    """
    Convert a store_pipeline result into the shape _finalize_data returns.

    pipeline_result: output of store_pipeline.build_store()
    scaffold:        output of ai_service.generate_woocommerce_data(), used only
                     for categories, attributes and attribute_terms. Pass None
                     to derive categories from the products themselves.
    product_size:    demo's products-size, e.g. "450x630"
    category_size:   demo's categories-size, e.g. "300x300"
    """
    rng = random.Random(seed)
    scaffold = scaffold or {}
    products_in = pipeline_result.get("products", [])

    attributes, attribute_terms = _build_attributes(scaffold, rng)

    # Categories: prefer the LLM's, but fall back to the subcategories the
    # retrieved products actually belong to, which are always coherent.
    # Categories and brands need images too. Rather than spending more Pexels
    # calls, reuse the photos already fetched for products -- they are on-topic
    # by construction, and WooCommerce is happy to reuse a URL.
    spare_images = [img.get("url") for product in products_in
                    for img in product.get("images", [])[1:] if img.get("url")]
    rng.shuffle(spare_images)

    def next_image(size):
        url = spare_images.pop() if spare_images else "https://via.placeholder.com/800"
        return _sized(url, size)

    names = []
    for category in scaffold.get("categories", []) or []:
        name = str(category.get("name", "")).strip()
        if name and name not in names:
            names.append(name)
    if not names:
        for product in products_in:
            for name in product.get("categories", []):
                if name not in names:
                    names.append(name)

    categories = []
    for index, name in enumerate(names):
        categories.append({
            "name": name,
            "slug": slugify(name),
            "description": f"{name} products.",
            # First category is top level; the rest hang off it, matching
            # _finalize_data. WooCommerce reads this as a parent reference.
            "parent": 0 if index == 0 else names[0],
            "image": next_image(category_size),
        })

    brands = []
    for brand in pipeline_result.get("brands", []) or []:
        name = str(brand.get("name", "")).strip()
        if name:
            brands.append({"name": name, "slug": slugify(name),
                           "description": str(brand.get("description", ""))[:300],
                           "image": next_image(category_size)})

    products_out = []
    for product in products_in:
        name = product.get("name", "").strip()
        slug = slugify(name)

        image_urls = [_sized(image.get("url", ""), product_size)
                      for image in product.get("images", []) if image.get("url")]

        product_attrs = []
        for attribute in attributes:
            terms = [t["name"] for t in attribute_terms.get(attribute["slug"], [])]
            is_variation = attribute["name"].lower() in ("color", "colour", "size")
            product_attrs.append({
                "name": attribute["name"],
                "slug": attribute["slug"],
                "visible": True,
                "variation": is_variation,
                "options": rng.sample(terms, k=min(3, len(terms))) if terms else [],
            })
        if product_attrs and not any(a["variation"] for a in product_attrs):
            product_attrs[0]["variation"] = True

        regular = float(product.get("regular_price", 0) or 0)

        products_out.append({
            "name": name,
            "slug": slug,
            "type": "variable",
            "description": product.get("description", ""),
            "short_description": product.get("short_description", ""),
            "categories": product.get("categories", []),
            "brands": [rng.choice(brands)["name"]] if brands else [],
            # Prices come from the catalog band, not random.randint(30, 150).
            "regular_price": product.get("regular_price", ""),
            "sale_price": product.get("sale_price", ""),
            "manage_stock": True,
            "stock_quantity": rng.randint(*DEFAULT_STOCK_RANGE),
            "stock_status": "instock",
            "featured": False,
            "images": image_urls,
            "attributes": product_attrs,
            "variations": _build_variations(product_attrs, regular, slug, rng),
            # Traceability: which catalog archetype produced this product, and
            # how the category was decided. Both are worth having in logs when a
            # store looks wrong.
            "_catalog_ref": product.get("_ref"),
            "_image_query": product.get("_query_used"),
        })

    return {
        "categories": categories,
        "attributes": attributes,
        "attribute_terms": attribute_terms,
        "brands": brands,
        "products": products_out,
        "_meta": {
            "category": pipeline_result.get("category"),
            "category_source": pipeline_result.get("category_source"),
            "demo_id": pipeline_result.get("demo_id"),
            "background": pipeline_result.get("background"),
            "qa_score": pipeline_result.get("qa", {}).get("score"),
            "qa_passed": pipeline_result.get("qa", {}).get("passed"),
            "image_rejections": pipeline_result.get("image_rejections"),
        },
    }


if __name__ == "__main__":
    import json
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from category_service import resolve_store_category
    from store_pipeline import build_store

    def fake_photos(query, per_page=40):
        rng = random.Random(hash(query) % 9999)
        palette = ["#8A6A4A", "#2B3A55", "#3A5A4A", "#C4A484", "#1B2A4A"]
        return [{"id": f"{abs(hash(query))%9999}_{i}",
                 "avg_color": rng.choice(palette),
                 "alt": f"{query} product photo",
                 "src": {"large": f"https://images.pexels.com/{i}.jpg"}}
                for i in range(20)]

    result = build_store("", resolve_store_category, None, fake_photos,
                         selected_category="Clothing", seed=3)
    result["brands"] = [{"name": "Aurelia", "description": "Everyday womenswear."},
                        {"name": "Nileen", "description": "Modern ethnic pieces."}]

    woo = to_woocommerce_json(result, scaffold=None, product_size="450x630", seed=3)

    print(f"categories       : {len(woo['categories'])}")
    print(f"attributes       : {[a['name'] for a in woo['attributes']]}")
    print(f"brands           : {[b['name'] for b in woo['brands']]}")
    print(f"products         : {len(woo['products'])}")
    print(f"meta             : {woo['_meta']}")

    first = woo["products"][0]
    print(f"\nfirst product:")
    for key in ("name", "slug", "type", "regular_price", "sale_price",
                "stock_quantity", "_catalog_ref", "_image_query"):
        print(f"  {key:<16}{first[key]}")
    print(f"  images          {len(first['images'])} (sized) -> {first['images'][0][:78]}")
    print(f"  variations      {len(first['variations'])}")
    if first["variations"]:
        print(f"    example       {json.dumps(first['variations'][0])}")

    required = {"categories", "attributes", "attribute_terms", "brands", "products"}
    print(f"\nshape matches _finalize_data: {required.issubset(woo.keys())}")
