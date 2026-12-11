"""Central configuration: paths and thresholds. Every script imports from here."""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(BASE_DIR, "data")
TRAIN_PATH = os.path.join(DATA_DIR, "train.csv")
TEST_PATH = os.path.join(DATA_DIR, "test.csv")
ORGANIC_PATH = os.path.join(DATA_DIR, "organic_eval_set.csv")
CATALOG_PATH = os.path.join(DATA_DIR, "product_catalog.csv")

MODELS_DIR = os.path.join(BASE_DIR, "models")
MODEL_PATH = os.path.join(MODELS_DIR, "category_classifier.joblib")
MODEL_META_PATH = os.path.join(MODELS_DIR, "category_classifier.meta.json")

# ---------------------------------------------------------------------------
# CONFIDENCE_THRESHOLD comes from the threshold sweep in evaluate.py, not from
# guesswork. At 0.55 the organic eval set gave:
#     coverage 91%  |  accuracy@covered 95.7%  |  LLM fallback 9%
#
# Re-tune this value every time the model is retrained -- a threshold calibrated
# against an older model is meaningless for a new one.
# ---------------------------------------------------------------------------
CONFIDENCE_THRESHOLD = 0.55

# The fallback first sends only the top-3 candidates to the LLM: cheaper and
# more accurate. Only if the LLM rejects all three do we send the full list.
# ---------------------------------------------------------------------------
# MARGIN_THRESHOLD is a second fallback trigger, independent of confidence.
#
# Confidence alone misses a whole class of error: two candidates nearly tied,
# where the winner clears the threshold but the model is effectively guessing.
#
#     "cycling accessories bechna chahta hoon"
#         Bags & Accessories 0.513  |  Sports 0.469  |  margin 0.044
#
# Confidence 0.51 clears 0.50, so no fallback fires and a wrong answer is
# returned silently. Measured on the organic set, adding this trigger at 0.20:
#     fallback 4.6% -> 11.8%,  errors caught 4/16 -> 8/16,
#     accuracy on auto-answered queries 95.5% -> 96.8%
#
# Raising it past 0.20 costs more fallback volume without catching more errors.
# Set to 0.0 to disable and rely on confidence alone.
# ---------------------------------------------------------------------------
MARGIN_THRESHOLD = 0.20

TOP_K_FOR_LLM = 3

TEXT_COLUMN = "prompt_text"
LABEL_COLUMN = "category"
