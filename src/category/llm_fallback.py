"""
Constrained LLM fallback.

This runs only when the local model's confidence falls below the threshold.

TWO STAGES
  Stage 1  Send the model's TOP-3 candidates to the LLM. The question is
           narrower, the answer is better and the token cost is lower. Top-3
           accuracy on the organic set is 98.6%, so the correct answer is almost
           always among those three.
  Stage 2  If the LLM answers "NONE", resend with all 14 categories.

The LLM can never invent a category. It is constrained by the prompt and its
response is validated afterwards. If the response is invalid we fall back to
the model's own best guess rather than trusting the LLM blindly.
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from categories import (
    CATEGORIES, ALLOWED_CATEGORY_NAMES, build_category_block, build_rules_block,
)


def _prompt_shortlist(user_text, candidates):
    names = [c["category"] for c in candidates]
    block = "\n".join(
        f'- "{c["name"]}": {c["description"]}\n    NOT this: {c["excludes"]}'
        for c in CATEGORIES if c["name"] in names
    )
    return f"""You are a strict e-commerce store classifier.

A machine-learning model was unsure and narrowed it down to these categories:
{block}

Disambiguation rules you MUST follow:
{build_rules_block()}

Store description (may be in Roman Urdu, English, or mixed): "{user_text}"

Pick EXACTLY ONE of the categories listed above.
If none of them fit at all, respond with "NONE".
Do not invent categories. Do not explain.

Respond with ONLY this JSON:
{{"category": "<one of the listed names, or NONE>"}}"""


def _prompt_full(user_text):
    return f"""You are a strict e-commerce store classifier.

Categories:
{build_category_block()}

Disambiguation rules you MUST follow:
{build_rules_block()}

Store description (may be in Roman Urdu, English, or mixed): "{user_text}"

Pick EXACTLY ONE category name from the list. Do not invent a new category,
do not combine categories, do not explain.

Respond with ONLY this JSON:
{{"category": "<one of the category names above, exactly as written>"}}"""


def _extract_json(raw):
    """LLMs often wrap JSON in markdown fences or add prose. Extract it safely."""
    if not raw:
        return None
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def _ask(generate_fn, prompt, allowed):
    try:
        raw = generate_fn(prompt)
    except Exception as e:
        return None, f"llm_error: {e}"
    parsed = _extract_json(raw)
    if not parsed:
        return None, "unparsable"
    value = parsed.get("category")
    if value == "NONE":
        return "NONE", None
    if value in allowed:
        return value, None
    return None, f"invalid_category: {value!r}"


def classify_with_llm(user_text: str, generate_fn, candidates=None) -> dict:
    """
    generate_fn: callable(prompt: str) -> str. Pass
                 get_llm_provider().generate from llm_provider.py so this module
                 stays provider-agnostic.

    candidates: the top_k list from predict_category(). If None, skip straight
                to the full category list.
    """
    # ---- Stage 1: shortlist
    if candidates:
        shortlist = [c["category"] for c in candidates]
        answer, err = _ask(generate_fn, _prompt_shortlist(user_text, candidates), shortlist)
        if answer and answer != "NONE":
            return {"category": answer, "source": "llm_shortlist"}
        if err and err.startswith("llm_error"):
            fallback = candidates[0]["category"]
            return {"category": fallback, "source": "llm_error", "error": err}

    # ---- Stage 2: full list
    answer, err = _ask(generate_fn, _prompt_full(user_text), ALLOWED_CATEGORY_NAMES)
    if answer and answer != "NONE":
        return {"category": answer, "source": "llm_full"}

    # The LLM was no help. The model's own guess beats defaulting to "Other".
    if candidates:
        return {"category": candidates[0]["category"],
                "source": "llm_failed_model_fallback", "error": err}
    return {"category": "Other", "source": "llm_failed_default", "error": err}


if __name__ == "__main__":
    def fake_generate(prompt):
        print("--- PROMPT ---"); print(prompt[:600] + "\n...\n")
        return '{"category": "Bags & Accessories"}'

    cands = [{"category": "Bags & Accessories", "probability": 0.41},
             {"category": "Clothing", "probability": 0.33},
             {"category": "Other", "probability": 0.12}]
    print("Result:", classify_with_llm("i curate handmade jewelry pieces",
                                       fake_generate, cands))
