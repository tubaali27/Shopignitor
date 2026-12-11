"""
Category classifier, version 2.

Three differences from the previous version:

1. CHARACTER AND WORD FEATURES TOGETHER.
   Character n-grams absorb Roman Urdu spelling variation
   ("chahiye" / "chahye" / "chaiye"). Word n-grams capture whole terms
   ("dog food" versus "food"). Neither is sufficient on its own.

2. CALIBRATION.
   The old 0.55 threshold was meaningless because LogisticRegression is
   overconfident: it reports 0.9 where 0.6 is correct. After calibration the
   probabilities mean something and the threshold can be tuned deliberately.

3. METADATA IS SAVED ALONGSIDE THE MODEL (version, row count, categories) so
   that production always knows which model is running.

Run from the project root:
    python src/category/train.py
"""

import json
import os
import sys
import time

import joblib
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from categories import ALLOWED_CATEGORY_NAMES

BASE_DIR = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(BASE_DIR, "data")
MODELS = os.path.join(BASE_DIR, "models")
MODEL_PATH = os.path.join(MODELS, "category_classifier.joblib")
META_PATH = os.path.join(MODELS, "category_classifier.meta.json")

MODEL_VERSION = "v2.1"


def build_pipeline():
    features = FeatureUnion([
        ("char", TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5),
            max_features=60000, sublinear_tf=True, min_df=2,
        )),
        ("word", TfidfVectorizer(
            analyzer="word", ngram_range=(1, 2),
            max_features=40000, sublinear_tf=True, min_df=2,
        )),
    ])

    # LogisticRegression, kept after LinearSVC was tried and found equivalent.
    #
    # LinearSVC looked better on a single measurement (94.3% vs 92.5% organic,
    # and marginally better on training CV), but across four dataset seeds the
    # two came out level: LR 94.4% mean, SVC 94.1%. The apparent gap was noise
    # of the same kind that made an earlier 94.3% headline look real.
    #
    # LR is kept because it produces calibrated probabilities natively, which is
    # what the confidence and margin thresholds depend on.
    base = LogisticRegression(max_iter=2000, C=6.0, class_weight="balanced")

    # Sigmoid (Platt) scaling beats isotonic when per-class data is limited;
    # isotonic overfits at 14 classes with roughly 2,200 rows each.
    clf = CalibratedClassifierCV(base, method="sigmoid", cv=3)

    return Pipeline([("features", features), ("clf", clf)])


def main():
    df = pd.read_csv(os.path.join(DATA, "train.csv"))
    X = df["prompt_text"].astype(str)
    y = df["category"].astype(str)

    assert set(y) <= set(ALLOWED_CATEGORY_NAMES), "unknown label in train.csv"
    print(f"Training on {len(df):,} rows, {y.nunique()} categories")

    pipe = build_pipeline()
    t0 = time.time()
    pipe.fit(X, y)
    secs = time.time() - t0
    print(f"Trained in {secs:.1f}s")

    os.makedirs(MODELS, exist_ok=True)
    joblib.dump(pipe, MODEL_PATH)

    meta = {
        "model_version": MODEL_VERSION,
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "train_rows": len(df),
        "categories": sorted(y.unique().tolist()),
        "n_categories": int(y.nunique()),
        "calibration": "sigmoid/cv=3",
        "features": "char_wb(3,5)x60k + word(1,2)x40k",
        "classifier": "LogisticRegression(C=6.0) + sigmoid calibration",
        "train_seconds": round(secs, 1),
    }
    with open(META_PATH, "w") as f:
        json.dump(meta, f, indent=2)

    print(f"Saved -> {MODEL_PATH}")
    print(f"Saved -> {META_PATH}")


if __name__ == "__main__":
    main()
