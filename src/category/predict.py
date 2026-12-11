"""
Raw model inference. NOT the entry point for store creation.

WHERE THIS SITS

    services/category_service.py     <- the entry point. Decides whether the
                                        model runs at all.
        |
        `-- this file                <- only reached on the "Other" path

The frontend shows a category dropdown. When the user picks one, the model does
not run: a chosen category is a fact, not something to predict. The model is
only consulted when the user picks "Other" and describes their store in their
own words.

So a prediction appearing here does not mean a store will be built from it. It
means the user did not pick a category and this is the model's reading of their
description, which category_service then either accepts or sends to the LLM.

Flow:
    1. Run the local model and take the top-3 predictions with confidence.
    2. If confidence >= threshold, use the model's answer directly.
    3. Otherwise fall through to the constrained LLM fallback, which sees the
       top-3 first and the full category list only if it rejects all three.

The LLM is never given free rein: it always selects from our 14 categories and
its response is validated before use.

Quick smoke test:
    python src/category/predict.py
"""

import json
import os
import sys

import joblib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # src/         -> config, categories
sys.path.insert(0, HERE)                    # src/category -> llm_fallback
# Both entries are needed. Running this file directly adds src/category
# automatically, but importing it as category.predict does not, so the
# llm_fallback import inside resolve_category would fail.

import ml_config as config
from categories import ALLOWED_CATEGORY_NAMES

_pipeline = None
_meta = None


def _load():
    global _pipeline, _meta
    if _pipeline is None:
        _pipeline = joblib.load(config.MODEL_PATH)
        if os.path.exists(config.MODEL_META_PATH):
            with open(config.MODEL_META_PATH) as f:
                _meta = json.load(f)
        # Verify the model and categories.py agree. Without this check a stale
        # model silently emits labels the rest of the system does not know.
        unknown = set(_pipeline.classes_) - set(ALLOWED_CATEGORY_NAMES)
        if unknown:
            raise RuntimeError(f"Model has categories not in categories.py: {unknown}")
    return _pipeline


def predict_category(text: str) -> dict:
    pipe = _load()
    proba = pipe.predict_proba([text])[0]
    classes = pipe.classes_

    order = proba.argsort()[::-1]
    top = [{"category": classes[i], "probability": round(float(proba[i]), 4)}
           for i in order[: config.TOP_K_FOR_LLM]]

    best = top[0]
    margin = top[0]["probability"] - top[1]["probability"] if len(top) > 1 else 1.0

    # Two independent reasons to distrust a prediction: low absolute confidence,
    # or two candidates nearly tied. The second is not visible in the first.
    confident_enough = best["probability"] >= config.CONFIDENCE_THRESHOLD
    clear_winner = margin >= config.MARGIN_THRESHOLD

    return {
        "category": best["category"],
        "confidence": best["probability"],
        "is_confident": confident_enough and clear_winner,
        "confidence_ok": confident_enough,
        "margin_ok": clear_winner,
        "margin": round(margin, 4),   # top-1 vs top-2 gap: an ambiguity signal
        "is_ambiguous": not clear_winner,
        "top_k": top,
        "model_version": (_meta or {}).get("model_version", "unknown"),
    }


def resolve_category(text: str, generate_fn=None) -> dict:
    """
    The full resolution pipeline. This is the function the backend should call.

    generate_fn: a callable(prompt: str) -> str, typically
                 get_llm_provider().generate from llm_provider.py. Pass None to
                 skip the LLM entirely, which is useful in tests.
    """
    from llm_fallback import classify_with_llm

    result = predict_category(text)

    if result["is_confident"] or generate_fn is None:
        return {
            "category": result["category"],
            "confidence": result["confidence"],
            "source": "model",
            "top_k": result["top_k"],
        }

    llm = classify_with_llm(text, generate_fn, candidates=result["top_k"])
    return {
        "category": llm["category"],
        "confidence": result["confidence"],
        "source": llm["source"],
        "top_k": result["top_k"],
    }


if __name__ == "__main__":
    # These prompts stand in for the "Other" path: a seller who did NOT pick a
    # category and typed a description instead. Nothing here exercises the
    # dropdown path, because on that path this file is never called.
    print("Simulating the 'Other' path only -- the user typed a description")
    print("instead of picking a category from the dropdown.\n")
    print(f"CONFIDENCE_THRESHOLD = {config.CONFIDENCE_THRESHOLD}   "
          f"MARGIN_THRESHOLD = {config.MARGIN_THRESHOLD}\n")

    tests = [
        "mujhe ladies kurti bechne wali website chahiye",
        "hum joota banate hain saddar me",
        "bartan aur crockery ka kaam hai",
        "bachon k liye khilonay ka store",
        "wanna sell gaming laptops online",
        "protein powder ka store banao",
        "dog food",
        "I have some random stuff to sell, not sure what category",
        # Deliberately hard: these should fall through to the LLM rather than
        # being answered from a weak prediction.
        "i want to sell lcds",
        "cycling accessories bechna chahta hoon",
    ]
    for t in tests:
        r = predict_category(t)
        if r["is_confident"]:
            verdict = "ACCEPT     model is confident, store is built from this"
        elif not r["confidence_ok"]:
            verdict = "-> ASK LLM  confidence below threshold"
        else:
            verdict = "-> ASK LLM  top two candidates too close to call"

        print(f'"{t}"')
        print(f"   {r['category']:<22} conf={r['confidence']:.2f}  margin={r['margin']:.2f}")
        print(f"   {verdict}")
        print(f"   candidates sent to the LLM if asked: "
              f"{[c['category'] for c in r['top_k']]}\n")

    print("On the -> ASK LLM rows, the LLM receives only those three candidates")
    print("and must choose one of them. It cannot invent a category: the prompt")
    print("constrains it, and its answer is validated against the allowed list")
    print("afterwards. If it rejects all three it sees the full 13, and if that")
    print("also fails the category becomes 'Other' and a general store is built.")
