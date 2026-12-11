"""
Three-way benchmark: TF-IDF, sentence embeddings, and a hybrid of both.

METHODOLOGY

The hybrid blends the two models' calibrated probabilities:

    p_hybrid = w * p_tfidf + (1 - w) * p_embedding

The blend weight w is tuned on test.csv and then reported on the organic set.
Tuning and reporting on the same data would inflate the result -- picking the
weight that happens to suit 280 hand-written prompts tells you nothing about
production. This is the same discipline applied when the eval-derived
disambiguation terms were reverted.

WHAT TO LOOK FOR

Do not read the headline number alone. Check the per-category table:

  - If embeddings win on English-heavy categories (Electronics, Books) and lose
    on Roman-Urdu-heavy ones, that confirms the transliteration weakness and
    the hybrid is the right answer.
  - If embeddings lose everywhere, the encoder is a poor fit for this data and
    TF-IDF should stay. Try a different encoder before concluding.
  - If the hybrid beats both by less than about one point, it is probably not
    worth the extra 90MB dependency and the slower inference.

Run:
    python src/category/train.py
    python src/category/train_embeddings_v2.py
    python src/category/compare_models.py
"""

import os
import sys

import joblib
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from sklearn.metrics import accuracy_score, f1_score

import ml_config as config
from train_embeddings_v2 import MODEL_PATH as EMB_PATH, get_encoder, embed, ENCODER_CACHE


def align(proba, classes, target_classes):
    """Reorder one model's probability columns to match the other's class order."""
    idx = {c: i for i, c in enumerate(classes)}
    return proba[:, [idx[c] for c in target_classes]]


def topk_accuracy(proba, classes, y_true, k=3):
    top = np.argsort(proba, axis=1)[:, -k:]
    return float(np.mean([y_true.iloc[i] in classes[top[i]] for i in range(len(y_true))]))


def report(name, proba, classes, y):
    pred = classes[proba.argmax(axis=1)]
    return {
        "name": name,
        "top1": accuracy_score(y, pred),
        "top3": topk_accuracy(proba, classes, y),
        "macro_f1": f1_score(y, pred, average="macro", zero_division=0),
        "pred": pred,
    }


def main():
    if not os.path.exists(EMB_PATH):
        sys.exit("Embedding model not found. Run train_embeddings_v2.py first.")

    tfidf = joblib.load(config.MODEL_PATH)
    emb_clf = joblib.load(EMB_PATH)
    with open(ENCODER_CACHE) as f:
        encoder_name = f.read().strip()
    encoder = get_encoder(encoder_name)

    classes = tfidf.classes_
    te = pd.read_csv(config.TEST_PATH)
    og = pd.read_csv(config.ORGANIC_PATH)

    def probas(df):
        X = df["prompt_text"].astype(str)
        p_t = tfidf.predict_proba(X)
        p_e = align(emb_clf.predict_proba(embed(encoder, X)), emb_clf.classes_, classes)
        return p_t, p_e

    print("Encoding test set...")
    pt_te, pe_te = probas(te)
    print("Encoding organic set...")
    pt_og, pe_og = probas(og)

    y_te, y_og = te["category"].astype(str), og["category"].astype(str)

    # ---- tune the blend weight on TEST, never on organic
    print("\nTuning blend weight on test.csv (organic is held out):")
    best_w, best_acc = 1.0, 0.0
    for w in np.arange(0.0, 1.01, 0.05):
        acc = accuracy_score(y_te, classes[(w * pt_te + (1 - w) * pe_te).argmax(axis=1)])
        if acc > best_acc:
            best_w, best_acc = float(w), acc
    print(f"  best w = {best_w:.2f}  (w=1 is pure TF-IDF, w=0 is pure embeddings)")
    print(f"  test accuracy at that weight: {best_acc:.2%}")

    # ---- report all three on ORGANIC
    results = [
        report("TF-IDF", pt_og, classes, y_og),
        report("Embeddings", pe_og, classes, y_og),
        report(f"Hybrid (w={best_w:.2f})", best_w * pt_og + (1 - best_w) * pe_og, classes, y_og),
    ]

    print(f"\n{'='*66}\nORGANIC SET (n={len(og)}) -- the number that matters\n{'='*66}")
    print(f"{'model':<22}{'top-1':>10}{'top-3':>10}{'macro F1':>12}")
    print("-" * 66)
    for r in results:
        print(f"{r['name']:<22}{r['top1']:>9.2%}{r['top3']:>10.2%}{r['macro_f1']:>12.3f}")

    # ---- per-category, so the Roman Urdu question can actually be answered
    print(f"\nPer-category top-1 accuracy (organic):")
    print(f"{'category':<24}{'TF-IDF':>9}{'Embed':>9}{'Hybrid':>9}{'winner':>12}")
    print("-" * 66)
    for c in sorted(y_og.unique()):
        m = (y_og == c).values
        accs = [accuracy_score(y_og[m], r["pred"][m]) for r in results]
        winner = ["TF-IDF", "Embeddings", "Hybrid"][int(np.argmax(accs))]
        print(f"{c:<24}{accs[0]:>8.0%}{accs[1]:>9.0%}{accs[2]:>9.0%}{winner:>12}")

    # ---- cases each model gets uniquely right
    t_ok = results[0]["pred"] == y_og.values
    e_ok = results[1]["pred"] == y_og.values
    print(f"\nEmbeddings correct where TF-IDF fails ({int((~t_ok & e_ok).sum())} cases):")
    for txt in og.loc[~t_ok & e_ok, "prompt_text"].head(8):
        print(f"  + {txt}")
    print(f"\nTF-IDF correct where embeddings fail ({int((t_ok & ~e_ok).sum())} cases):")
    for txt in og.loc[t_ok & ~e_ok, "prompt_text"].head(8):
        print(f"  - {txt}")

    gain = results[2]["top1"] - results[0]["top1"]
    print(f"\nHybrid vs TF-IDF alone: {gain:+.2%}")
    if gain < 0.01:
        print("Below one point. The extra dependency, ~90MB model and slower")
        print("inference are probably not worth it -- keep TF-IDF only.")
    else:
        print("Worth adopting. Wire the hybrid into predict.py.")


if __name__ == "__main__":
    main()
