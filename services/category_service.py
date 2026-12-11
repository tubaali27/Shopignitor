"""
Drop-in category service for the ShopIgnitor backend.

This is the only file the backend needs to import. It wraps the trained model
and exposes one function, so nothing else in the backend has to know how the
classifier works internally.

INSTALL
    1. Copy the ml/ folder (src/, models/, data/) into the backend repo.
    2. Copy this file to services/category_service.py.
    3. Set ML_ROOT below to wherever ml/ ended up.
    4. pip install scikit-learn joblib pandas numpy

HOW THE FRONTEND USES THIS

The user picks a category from a dropdown. The model is NOT involved in that
case -- a chosen category is a fact, not something to predict, and running the
classifier over it could only ever make things worse.

The model runs on ONE path: the user selected "Other" and typed free text.
Then the order is:

    1. our classifier          confident  -> use it
    2. ChatGPT, constrained    to our categories only, never free-form
    3. still nothing           -> "Other", build a general store

USAGE
    from services.category_service import resolve_store_category

    # Path A: user picked a category from the dropdown
    result = resolve_store_category(selected_category="Clothing")

    # Path B: user picked "Other" and described their store
    result = resolve_store_category(user_prompt="i want to sell lcds")

    result["category"]    -> one of 13, always valid
    result["source"]      -> "user_selected" | "model" | "llm_shortlist" |
                             "llm_full" | "unresolved_other"
    result["confidence"]  -> 0..1 (1.0 when the user chose it)

RUN THIS FILE DIRECTLY TO VERIFY THE INSTALL
    python services/category_service.py
"""

import os
import sys

# ---------------------------------------------------------------------------
# Point this at the ml/ folder. Adjust if the layout differs.
# ---------------------------------------------------------------------------
# Works in both layouts: this ML project (src/ at the root) and the backend
# (ml/src/). Whichever exists is used, so the same file runs in both places.
_HERE = os.path.dirname(os.path.abspath(__file__))
_CANDIDATES = [
    os.path.join(_HERE, "..", "src"),        # this project
    os.path.join(_HERE, "..", "ml", "src"),  # backend
]
ML_SRC = next((p for p in _CANDIDATES if os.path.isdir(p)), _CANDIDATES[0])

if ML_SRC not in sys.path:
    sys.path.insert(0, ML_SRC)

from category.predict import resolve_category  # noqa: E402
from categories import ALLOWED_CATEGORY_NAMES  # noqa: E402

# The 13 categories the frontend dropdown must offer, plus "Other".
ALLOWED_CATEGORIES = set(ALLOWED_CATEGORY_NAMES)

# Below this, a prediction made without the LLM is not worth acting on.
# Matches config.CONFIDENCE_THRESHOLD, kept separate so the no-LLM degraded
# path can be tuned independently if needed.
LOW_CONFIDENCE_FLOOR = 0.50


def _get_generate_fn():
    """
    Return the backend's LLM callable, or None if unavailable.

    The classifier is provider-agnostic: it only needs something with the
    signature generate(prompt: str) -> str. That matches the existing
    llm_provider interface exactly, so no adapter is required.

    Returning None is safe. The classifier then answers from the model alone
    and skips the fallback, which is the correct behaviour if the LLM is down --
    an 88%-confident answer beats a 500 error.
    """
    try:
        from services.llm_provider import get_llm_provider
        return get_llm_provider().generate
    except Exception:
        return None


def resolve_store_category(user_prompt: str = "",
                           selected_category: str = None) -> dict:
    """
    Resolve the store category.

    selected_category: what the user picked in the dropdown. Pass it through
        verbatim for any value except "Other" -- the user has told us the
        answer, so there is nothing to predict.

    user_prompt: free text, used only when the dropdown selection was "Other"
        or absent. English, Roman Urdu and mixed input are all handled.

    The returned category is ALWAYS one of the 13 (or "Other"). The LLM cannot
    invent a new one: it is constrained by the prompt AND its response is
    validated afterwards.
    """
    # ---- Path A: the user made an explicit choice. Trust it.
    if selected_category and selected_category != "Other":
        if selected_category not in ALLOWED_CATEGORIES:
            # A category the backend does not know about. Fail loudly rather
            # than silently building the wrong store.
            raise ValueError(
                f"Unknown category {selected_category!r}. "
                f"Allowed: {sorted(ALLOWED_CATEGORIES)}"
            )
        return {
            "category": selected_category,
            "confidence": 1.0,
            "source": "user_selected",
            "top_k": [{"category": selected_category, "probability": 1.0}],
        }

    # ---- Path B: "Other" was selected. Try to work out what they mean.
    if not user_prompt or not user_prompt.strip():
        # "Other" with no description is a legitimate answer, not an error.
        # The user genuinely wants a general store.
        return {
            "category": "Other",
            "confidence": 1.0,
            "source": "user_selected",
            "top_k": [],
        }

    generate_fn = _get_generate_fn()
    result = resolve_category(user_prompt.strip(), generate_fn=generate_fn)

    # If neither the model nor the LLM could place it, "Other" is the honest
    # answer. A general store is better than a confidently wrong niche one.
    if result.get("source", "").startswith("llm_failed"):
        result["category"] = "Other"
        result["source"] = "unresolved_other"

    # The LLM was unavailable and the model was not confident. Without this the
    # pipeline would build, say, a Books store from a 26%-confidence guess --
    # which is exactly the silent failure the fallback exists to prevent.
    # "Other" builds a general store instead: less specific, but not wrong.
    elif generate_fn is None and result.get("confidence", 0) < LOW_CONFIDENCE_FLOOR:
        result["category"] = "Other"
        result["source"] = "unresolved_no_llm"

    return result


if __name__ == "__main__":
    # Install check. Every line should print a category with source="model".
    print("Path A -- user picked a category from the dropdown:")
    for picked in ["Clothing", "Toys & Games", "Other"]:
        r = resolve_store_category(selected_category=picked)
        print(f"  selected={picked:<16} -> {r['category']:<16} source={r['source']}")

    print("\nPath B -- user picked 'Other' and described the store:")
    checks = [
        ("mujhe ladies kurti bechne wali website chahiye", "Clothing"),
        ("hum joota banate hain saddar me",                "Footwear"),
        ("bartan aur crockery ka kaam hai",                "Furniture & Interior"),
        ("bachon k liye khilonay ka store",                "Toys & Games"),
        ("wanna sell gaming laptops online",               "Electronics"),
        ("i just want a general store",                    "Other"),
    ]

    print(f"{'prompt':<48}{'got':<24}{'expected':<24}{'ok':<5}source")
    print("-" * 110)
    passed = 0
    for prompt, expected in checks:
        r = resolve_store_category(prompt)
        ok = r["category"] == expected
        passed += ok
        print(f"{prompt[:46]:<48}{r['category']:<24}{expected:<24}"
              f"{'YES' if ok else 'NO':<5}{r['source']}")

    print("-" * 110)
    print(f"{passed}/{len(checks)} passed")
    if passed != len(checks):
        print("\nIf every row failed, the model file is probably missing.")
        print("Run:  python ml/src/category/train.py")
