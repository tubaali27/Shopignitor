"""
Evaluation.

Two numbers must be read separately:

  test.csv  Unseen product types combined with unseen templates. This shows
            whether the model memorised phrasing or learned the concept.

  organic   Hand-written, realistic prompts. This is the number that
            approximates production behaviour, and the one to make decisions on.

The script also runs a THRESHOLD SWEEP, reporting coverage and accuracy at each
confidence cutoff. config.CONFIDENCE_THRESHOLD is chosen from that table rather
than guessed.

Run from the project root:
    python src/category/evaluate.py
"""

import os
import sys

import joblib
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

BASE_DIR = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(BASE_DIR, "data")
MODEL_PATH = os.path.join(BASE_DIR, "models", "category_classifier.joblib")


def evaluate(pipe, df, name):
    X = df["prompt_text"].astype(str)
    y = df["category"].astype(str)
    proba = pipe.predict_proba(X)
    classes = pipe.classes_
    pred = classes[proba.argmax(axis=1)]
    conf = proba.max(axis=1)

    top3_idx = np.argsort(proba, axis=1)[:, -3:][:, ::-1]
    top3_hit = np.mean([y.iloc[i] in classes[top3_idx[i]] for i in range(len(y))])

    acc = accuracy_score(y, pred)
    print(f"\n{'='*70}\n{name}  (n={len(df):,})\n{'='*70}")
    print(f"Top-1 accuracy : {acc:.2%}")
    print(f"Top-3 accuracy : {top3_hit:.2%}")
    print(f"Mean confidence: {conf.mean():.3f}")
    return pred, conf, proba, classes


def threshold_sweep(y, pred, conf):
    print("\nThreshold sweep (where to trigger the LLM fallback):")
    print(f"{'thresh':<9}{'coverage':<12}{'acc@covered':<14}{'fallback rate'}")
    print("-" * 52)
    best = None
    for t in [0.30, 0.40, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80]:
        mask = conf >= t
        cov = mask.mean()
        if mask.sum() == 0:
            continue
        acc_cov = accuracy_score(y[mask], pred[mask])
        print(f"{t:<9.2f}{cov:<12.1%}{acc_cov:<14.2%}{1-cov:.1%}")
        # Highest coverage that still meets the accuracy target
        if acc_cov >= 0.95 and (best is None or cov > best[1]):
            best = (t, cov, acc_cov)
    if best:
        print(f"\n-> Recommended CONFIDENCE_THRESHOLD = {best[0]:.2f} "
              f"(covers {best[1]:.0%} of traffic at {best[2]:.1%} accuracy)")
    else:
        print("\n-> No threshold reached the 95% accuracy target. "
              "Improve the data or the model.")
    return best


def main():
    pipe = joblib.load(MODEL_PATH)

    te = pd.read_csv(os.path.join(DATA, "test.csv"))
    og = pd.read_csv(os.path.join(DATA, "organic_eval_set.csv"))

    evaluate(pipe, te, "TEST SET  (unseen product types + unseen templates)")

    pred, conf, proba, classes = evaluate(
        pipe, og, "ORGANIC SET  (hand-written -- the number that matters)")
    y = og["category"].astype(str)

    print("\nPer-category (organic):")
    print(classification_report(y, pred, zero_division=0))

    labels = sorted(y.unique())
    cm = pd.DataFrame(confusion_matrix(y, pred, labels=labels),
                      index=labels, columns=labels)
    print("Confusion matrix (organic, rows=actual):")
    print(cm.to_string())

    threshold_sweep(y, pred, conf)

    og2 = og.copy()
    og2["predicted"] = pred
    og2["confidence"] = conf.round(3)
    wrong = og2[og2.category != og2.predicted]
    print(f"\nMisclassified: {len(wrong)}/{len(og2)}")
    if len(wrong):
        print(wrong[["prompt_text", "category", "predicted", "confidence"]]
              .head(20).to_string(index=False))


if __name__ == "__main__":
    main()
