# Model Evaluation

- Date: 2026-01-26T20:34:46.201465
- Task: classification
- Target: nivel_riesgo
- Model: `models/artifacts/baseline_20260126_203411_a14f8afb.joblib`

## Confusion Matrix

```
[[0, 284237], [0, 15763]]
```

## ROC-AUC

- 0.5052080449412778

## Classification Report

```json
{
  "low": {
    "precision": 0.0,
    "recall": 0.0,
    "f1-score": 0.0,
    "support": 284237.0
  },
  "medium": {
    "precision": 0.05254333333333333,
    "recall": 1.0,
    "f1-score": 0.09984070331229435,
    "support": 15763.0
  },
  "accuracy": 0.05254333333333333,
  "macro avg": {
    "precision": 0.026271666666666665,
    "recall": 0.5,
    "f1-score": 0.04992035165614717,
    "support": 300000.0
  },
  "weighted avg": {
    "precision": 0.0027608018777777778,
    "recall": 0.05254333333333333,
    "f1-score": 0.00524596335437232,
    "support": 300000.0
  }
}
```
