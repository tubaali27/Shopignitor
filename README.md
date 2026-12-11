# ShopIgnitor — Category Classifier (Baseline)

TF-IDF (char n-grams) + Logistic Regression. Roman Urdu / typos / mixed language
sab handle karta hai kyunki char-level n-grams use ho rahe hain (word-level nahi).

## Folder Structure

```
category-classifier/
├── data/
│   ├── train.csv        # 16,320 rows
│   └── test.csv         # 4,080 rows
├── src/
│   ├── config.py         # paths + threshold constants
│   ├── train.py          # training script
│   ├── evaluate.py        # test-set evaluation + confusion matrix
│   └── predict.py         # inference function (backend yahan se import karega)
├── models/                 # trained model yahan save hoga (git-ignore karein)
├── requirements.txt
└── README.md
```

## VS Code Setup (step by step)

1. Is folder ko VS Code me open karein: `File > Open Folder`
2. Terminal open karein (`` Ctrl+` ``) aur virtual environment banayein:
   ```bash
   python -m venv venv
   ```
3. Activate karein:
   - Windows: `venv\Scripts\activate`
   - Mac/Linux: `source venv/bin/activate`
4. VS Code me bottom-right corner se is `venv` ko Python interpreter select karein
   (`Ctrl+Shift+P` -> "Python: Select Interpreter" -> venv wala choose karein)
5. Dependencies install karein:
   ```bash
   pip install -r requirements.txt
   ```
6. Model train karein:
   ```bash
   python src/train.py
   ```
7. Evaluate karein (accuracy + confusion matrix + misclassified examples dekhein):
   ```bash
   python src/evaluate.py
   ```
8. Quick manual test:
   ```bash
   python src/predict.py
   ```

## Backend Integration (`ai_service.py` me)

```python
from predict import predict_category

result = predict_category(user_prompt)

if result["is_confident"]:
    category = result["category"]
else:
    # LLM fallback — STRICTLY constrained to our 12 categories
    category = call_llm_constrained_classification(
        user_prompt,
        allowed_categories=ALL_12_CATEGORIES,
    )
```

## Notes / Next Improvements

- `config.CONFIDENCE_THRESHOLD` (abhi 0.55) — test-set results dekh kar tune karein.
  Zyada high rakhein to zyada LLM fallback calls honge (behtar accuracy, zyada cost);
  kam rakhein to opposite.
- Confusion matrix me dekhein — Sports/Footwear/Bags kabhi overlap karte hain
  (e.g. "hiking backpack" dono Sports-Camping aur Bags subcategory me hai) —
  ye genuine real-world ambiguity hai, dataset ka bug nahi.
- Agla upgrade: sentence-transformers embeddings try karein agar aur behtar
  generalization chahiye real user prompts pe (jo synthetic data se thoda alag ho sakte hain).
