# evals

| File | Job |
|---|---|
| `cuad.py` | Loads the public contracts and keeps the 102 test contracts closed |
| `shortlist.py` | Measures whether the search finds the right clause |
| `run.py` | Scores a model with three systems; continues after an interruption |
| `metrics.py` | Recall, precision, F2 and 95% intervals |

Get CUAD once, outside this repository, then run the search test:

```bash
git clone --depth 1 https://github.com/TheAtticusProject/cuad ../cuad
unzip ../cuad/data.zip -d ../cuad_data
python -m evals.shortlist
```

To score a model on a free GPU, open `notebooks/first_score_kaggle.ipynb` in Kaggle.

**Status:** search measured, see [the results](../docs/evaluation.md). No model has been scored yet.
