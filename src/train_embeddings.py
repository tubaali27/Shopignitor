"""
Sentence-Transformer embeddings + Logistic Regression classifier.
Generalizes better than TF-IDF on unseen phrasing, since it captures
semantic meaning instead of just surface-level spelling patterns.

Model: paraphrase-multilingual-MiniLM-L12-v2
  - Multilingual (50+ languages) — has wider vocabulary coverage than
    English-only models, which helps somewhat with Roman Urdu, though it
    won't be perfect on pure transliterated text. Actual gains are
    measured via the organic eval set (see compare_models.py).
  - Size: ~470MB (downloaded once, then cached locally)
  - Reasonably fast on CPU (~50-100 sentences/sec)

Install first:
    pip install sentence-transformers

Run:
    python src/train_embeddings.py
"""

import pandas as pd
import joblib
import os

from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression

import config

EMBED_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
EMBED_MODEL_PATH = os.path.join(config.MODELS_DIR, "embedding_classifier.joblib")


def main():
    print(f"Loading sentence-transformer model: {EMBED_MODEL_NAME} ...")
    print("(first run downloads the model from Hugging Face, this may take a moment)")
    embedder = SentenceTransformer(EMBED_MODEL_NAME)

    print(f"Loading training data from {config.TRAIN_PATH} ...")
    df = pd.read_csv(config.TRAIN_PATH)
    X_text = df[config.TEXT_COLUMN].astype(str).tolist()
    y = df[config.LABEL_COLUMN].astype(str)

    print(f"Encoding {len(X_text)} prompts into embeddings...")
    X_embeddings = embedder.encode(X_text, show_progress_bar=True, batch_size=64)

    print("Training classifier on embeddings...")
    clf = LogisticRegression(max_iter=1000, class_weight="balanced", C=5.0)
    clf.fit(X_embeddings, y)

    os.makedirs(config.MODELS_DIR, exist_ok=True)
    joblib.dump(clf, EMBED_MODEL_PATH)
    print(f"Classifier saved to {EMBED_MODEL_PATH}")
    print("(the embedder itself doesn't need saving here — it reloads from Hugging Face's "
          "local cache; use SentenceTransformer.save() if you want an offline copy)")


if __name__ == "__main__":
    main()