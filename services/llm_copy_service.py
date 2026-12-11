"""
LLM copy rewriting and brand generation.

DIVISION OF LABOUR

The LLM never decides WHAT the store sells, WHICH products exist, or WHAT they
cost. Those come from the catalog, deterministically. The LLM does the thing it
is genuinely good at and nothing else: making the words sound like this
particular store rather than a template.

    catalog  ->  product identity, price band, image query   (deterministic)
    LLM      ->  tone, phrasing, brand names                 (generative)

That split is why this stopped producing wrong prices. Earlier the LLM invented
products and prices got bolted on at random afterwards.

REFS ARE THE CONTRACT

Every product carries a "ref" (its product_id). The LLM must echo it back
unchanged so its copy can be matched to the original record. Any item with a
missing or unrecognised ref is dropped, and that product keeps its catalog seed
copy. Dropping is safe; guessing which product the LLM meant is not.
"""

import json
import re
from typing import Callable, Optional

MAX_NAME_CHARS = 70
MAX_SHORT_CHARS = 160
MIN_DESC_CHARS = 40


def _extract_json(raw: str):
    """
    Pull JSON out of a model response.

    Models wrap JSON in markdown fences, add a preamble, or both. Prompting
    against it helps but never fully works, so parse defensively.
    """
    if not raw:
        return None
    fenced = re.search(r"```(?:json)?\s*(.*?)```", raw, re.DOTALL)
    if fenced:
        raw = fenced.group(1)
    match = re.search(r"[\[{].*[\]}]", raw, re.DOTALL)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None

    # Smaller models frequently wrap the array in an object even when told not
    # to: {"products": [...]}, {"items": [...]}, {"result": [...]}. Unwrap the
    # first list-valued key rather than discarding an otherwise usable response.
    if isinstance(parsed, dict):
        for value in parsed.values():
            if isinstance(value, list) and value:
                return value
        # A single product returned bare rather than in a list.
        if "ref" in parsed:
            return [parsed]
    return parsed


def build_copy_prompt(archetypes: list, user_prompt: str, tone_hint: str = "") -> str:
    products = json.dumps(archetypes, indent=1, ensure_ascii=False)
    tone = f"\nDesired tone: {tone_hint}" if tone_hint else ""
    return f"""You are writing product copy for an online store.

The store owner described their business like this:
"{user_prompt}"{tone}

Below are the products this store will sell. They are already decided.

RULES
- Do NOT invent, add, remove or substitute products.
- Do NOT mention or invent prices. Prices are set elsewhere.
- Return the "ref" value EXACTLY as given for every product. It is how your
  copy is matched back to the right record.
- Rewrite "name" so it reads naturally for this store. Keep the product
  recognisable: a kurti must still read as a kurti. Max {MAX_NAME_CHARS} chars.
- Write "short_description": one selling line, max {MAX_SHORT_CHARS} chars.
- Write "description": 2 to 4 sentences. Concrete and specific. No invented
  certifications, no health or safety claims, no fake awards.
- Write in English.

Products:
{products}

Your entire response must be a JSON array and nothing else. Do not wrap it in
an object. Do not add any text before or after it. Do not use markdown fences.
Start your response with [ and end it with ].

Format, one entry per product above:
[
  {{"ref": "...", "name": "...", "short_description": "...", "description": "..."}}
]"""


def build_brands_prompt(category: str, user_prompt: str, count: int = 6) -> str:
    return f"""Invent {count} fictional brand names for an online {category} store.

The owner described their business like this:
"{user_prompt}"

RULES
- Invent NEW names. Do not use any real or existing brand.
- Each name is 1 to 3 words and easy to pronounce.
- Each description is 10 to 20 words, in English.
- Names should suit a {category} store and sound distinct from each other.

Respond with ONLY a JSON array, no prose and no markdown fences:
[{{"name": "...", "description": "..."}}]"""


def rewrite_copy(archetypes: list, user_prompt: str,
                 generate_fn: Callable, tone_hint: str = "") -> list:
    """
    Rewrite product copy in the store's voice.

    Returns a list of {ref, name, short_description, description}. Items the
    LLM mangled are dropped, so the caller falls back to catalog seed copy for
    those. Returns [] on any failure, which means the whole store falls back --
    less characterful, still correct.
    """
    if not archetypes:
        return []

    valid_refs = {a["ref"] for a in archetypes}

    try:
        raw = generate_fn(build_copy_prompt(archetypes, user_prompt, tone_hint))
    except Exception as exc:  # noqa: BLE001
        print(f"[llm_copy] generation failed, using catalog copy: {exc}")
        return []

    parsed = _extract_json(raw)
    if not isinstance(parsed, list):
        # Print a snippet: without it, diagnosing a model that will not follow
        # the format means guessing at what it actually returned.
        preview = (raw or "")[:180].replace("\n", " ")
        print(f"[llm_copy] could not parse a product list, using catalog copy. "
              f"Model said: {preview!r}")
        return []

    cleaned = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        ref = str(item.get("ref", "")).strip()
        if ref not in valid_refs:
            # Either a hallucinated product or a mangled ref. Either way there
            # is no safe way to tell which catalog row it belongs to.
            continue

        name = str(item.get("name", "")).strip()[:MAX_NAME_CHARS]
        short = str(item.get("short_description", "")).strip()[:MAX_SHORT_CHARS]
        desc = str(item.get("description", "")).strip()

        if not name or len(desc) < MIN_DESC_CHARS:
            continue
        if any(bad in desc.lower() for bad in ("lorem ipsum", "[insert", "todo:")):
            continue

        cleaned.append({"ref": ref, "name": name,
                        "short_description": short, "description": desc})

    dropped = len(valid_refs) - len(cleaned)
    if dropped:
        print(f"[llm_copy] {dropped} of {len(valid_refs)} products kept catalog "
              f"copy (bad or missing ref)")
    return cleaned


def generate_brands(category: str, user_prompt: str,
                    generate_fn: Callable, count: int = 6) -> list:
    """
    Invent brand names for the store.

    Falls back to neutral generated names rather than failing the build: a store
    with plain brand names still works, a store with no brands does not.
    """
    try:
        raw = generate_fn(build_brands_prompt(category, user_prompt, count))
        parsed = _extract_json(raw)
    except Exception as exc:  # noqa: BLE001
        print(f"[llm_copy] brand generation failed: {exc}")
        parsed = None

    brands = []
    if isinstance(parsed, list):
        for item in parsed:
            if isinstance(item, dict) and item.get("name"):
                brands.append({
                    "name": str(item["name"]).strip()[:40],
                    "description": str(item.get("description", "")).strip()[:200],
                })

    if len(brands) < 3:
        word = category.split(" ")[0]
        for i in range(len(brands), count):
            brands.append({
                "name": f"{word} House {i + 1}",
                "description": f"A dependable {category.lower()} label.",
            })

    return brands[:count]


def make_rewrite_fn(generate_fn: Optional[Callable], tone_hint: str = ""):
    """
    Adapt rewrite_copy to the signature store_pipeline expects.

    Returns None when no LLM is configured, which store_pipeline reads as
    "use catalog seed copy".
    """
    if generate_fn is None:
        return None

    def _rewrite(archetype_payload, user_prompt):
        return rewrite_copy(archetype_payload, user_prompt, generate_fn, tone_hint)

    return _rewrite


if __name__ == "__main__":
    # Offline check of the parsing and validation path, no API key needed.
    archetypes = [
        {"ref": "CLO-KUR-2a79", "name": "Embroidered Cotton Kurti",
         "type": "Kurti", "subcategory": "Women's Clothing", "tags": "",
         "seed_short": "A comfortable everyday kurti."},
        {"ref": "CLO-MAX-8fc1", "name": "Linen Pleated Maxi Dress",
         "type": "Maxi Dress", "subcategory": "Women's Clothing", "tags": "",
         "seed_short": "A flowing maxi dress."},
    ]

    def fake_llm(prompt):
        # Deliberately messy: markdown fences, a hallucinated ref, and one
        # description that is too short. All three should be handled.
        return '''```json
[
 {"ref": "CLO-KUR-2a79", "name": "Hand-Embroidered Cotton Kurti",
  "short_description": "Everyday comfort with hand-worked detail.",
  "description": "Cut from breathable cotton and finished with hand embroidery at the neckline. Light enough for warm afternoons and easy to layer when it cools."},
 {"ref": "FAKE-REF-9999", "name": "Invented Product",
  "short_description": "Should be dropped.",
  "description": "This product was never in the catalog and must not survive validation."},
 {"ref": "CLO-MAX-8fc1", "name": "Pleated Linen Maxi Dress",
  "short_description": "Too short.", "description": "Short."}
]
```'''

    result = rewrite_copy(archetypes, "mujhe ladies kurti bechni hai", fake_llm)
    print(f"Sent {len(archetypes)} products, kept {len(result)}\n")
    for item in result:
        print(f"  {item['ref']}  {item['name']}")
        print(f"    {item['description'][:80]}...")
    print("\n  Hallucinated ref dropped; short description dropped.")
    print("  Both keep their catalog seed copy instead.")
