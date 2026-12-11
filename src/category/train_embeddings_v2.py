"""
Sentence-transformer classifier.

WHY THIS EXISTS

The TF-IDF model matches on surface forms. It handles Roman Urdu spelling
variation well ("chahiye" / "chahye" / "chaiye") because character n-grams
absorb it, but it has no concept of meaning. An unseen word carries no signal
at all:

    "i want to build lcds store"   -> 22% confidence, no idea

The catalog contains "Monitor" and "Screen Protector", and a human immediately
sees that "lcd" belongs near them. Character n-grams cannot: "lcd" shares no
substring with "monitor". Sentence embeddings place them close together, so an
unseen synonym can still land in the right region.

WHAT THIS WILL NOT FIX

Embeddings cannot invent catalog coverage. "door store" stays unresolved
because no door exists anywhere in the taxonomy. That is a scope gap, not a
model gap.

KNOWN RISK

Multilingual sentence transformers are trained on Urdu in Arabic script, not on
Latin-script Roman Urdu. Words like "joota", "bartan" and "khilonay" may embed
poorly, which is precisely where TF-IDF is strongest. Do not assume this model
wins -- run compare_models.py and read the per-category numbers.

Run:
    pip install sentence-transformers
    python src/category/train_embeddings_v2.py
"""

import json
import os
import sys
import time

import joblib
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression

import ml_config as config

# Options, in rough order of Roman Urdu suitability:
#   paraphrase-multilingual-MiniLM-L12-v2   118M, fast, 50+ languages
#   intfloat/multilingual-e5-base           278M, stronger, needs "query: " prefix
#   sentence-transformers/LaBSE             471M, best cross-lingual, slow
ENCODER_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

MODEL_PATH = os.path.join(config.MODELS_DIR, "embedding_classifier.joblib")
META_PATH = os.path.join(config.MODELS_DIR, "embedding_classifier.meta.json")
ENCODER_CACHE = os.path.join(config.MODELS_DIR, "encoder_name.txt")


def get_encoder(name=ENCODER_NAME):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)


def embed(encoder, texts, batch_size=256):
    return encoder.encode(
        list(texts),
        batch_size=batch_size,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )


def main():
    df = pd.read_csv(config.TRAIN_PATH)
    X, y = df["prompt_text"].astype(str), df["category"].astype(str)
    print(f"Training on {len(df):,} rows, {y.nunique()} categories")
    print(f"Encoder: {ENCODER_NAME}")

    t0 = time.time()
    encoder = get_encoder()
    emb = embed(encoder, X)
    encode_secs = time.time() - t0
    print(f"Encoded in {encode_secs:.1f}s  ->  {emb.shape}")

    # Same calibration as the TF-IDF model. Without it the two models produce
    # probabilities on different scales and cannot be blended in the hybrid.
    base = LogisticRegression(max_iter=3000, C=10.0, class_weight="balanced")
    clf = CalibratedClassifierCV(base, method="sigmoid", cv=3)

    t1 = time.time()
    clf.fit(emb, y)
    fit_secs = time.time() - t1
    print(f"Fitted classifier in {fit_secs:.1f}s")

    os.makedirs(config.MODELS_DIR, exist_ok=True)
    joblib.dump(clf, MODEL_PATH)
    with open(ENCODER_CACHE, "w") as f:
        f.write(ENCODER_NAME)

    with open(META_PATH, "w") as f:
        json.dump({
            "model_version": "emb-v1",
            "encoder": ENCODER_NAME,
            "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "train_rows": len(df),
            "categories": sorted(y.unique().tolist()),
            "embed_dim": int(emb.shape[1]),
            "encode_seconds": round(encode_secs, 1),
            "fit_seconds": round(fit_secs, 1),
        }, f, indent=2)

    print(f"Saved -> {MODEL_PATH}")


if __name__ == "__main__":
    main()
