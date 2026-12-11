"""
Interactive tester. Type a store description, see how the system would resolve it.

    python try_prompt.py                    interactive, keeps asking
    python try_prompt.py "mujhe abaya bechni hai"     one-off

WHAT THIS SIMULATES

The "Other" path only. On the frontend, a user who picks a category from the
dropdown never reaches the model at all -- a chosen category is a fact, not
something to predict. The model runs only when someone picks "Other" and
describes their store in their own words, which is what you are typing here.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))

from category.predict import predict_category  # noqa: E402
import ml_config as config                     # noqa: E402


def show(text: str):
    result = predict_category(text)

    confident = result["is_confident"]
    if confident:
        verdict = "ACCEPTED -- the store is built from this"
    elif not result["confidence_ok"]:
        verdict = (f"SENT TO LLM -- confidence {result['confidence']:.2f} is below "
                   f"{config.CONFIDENCE_THRESHOLD}")
    else:
        verdict = (f"SENT TO LLM -- margin {result['margin']:.2f} is below "
                   f"{config.MARGIN_THRESHOLD}, the top two are too close")

    print(f"\n  category    {result['category']}")
    print(f"  confidence  {result['confidence']:.2f}")
    print(f"  margin      {result['margin']:.2f}   (gap to the runner-up)")
    print(f"  {verdict}")

    print("\n  top 3:")
    for i, c in enumerate(result["top_k"], 1):
        bar = "#" * int(c["probability"] * 40)
        print(f"    {i}. {c['category']:<22} {c['probability']:.3f}  {bar}")

    if not confident:
        names = [c["category"] for c in result["top_k"]]
        print(f"\n  The LLM would receive only these three: {names}")
        print("  It must pick one of them, or answer NONE. It cannot invent a")
        print("  category -- the prompt constrains it and the answer is validated.")
    print()


def main():
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]))
        return

    print("Type a store description the way a seller would.")
    print("English, Roman Urdu or a mix all work. Blank line or Ctrl+C to quit.\n")
    print("Examples:")
    print("  hum joota banate hain saddar me")
    print("  i import mobile accessories from china and resell")
    print("  bachon ke khilonay ka store banana hai")

    while True:
        try:
            text = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            break
        show(text)


if __name__ == "__main__":
    main()
