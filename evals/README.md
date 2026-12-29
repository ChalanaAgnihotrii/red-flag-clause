# evals

| File | Job |
|---|---|
| `cuad.py` | Loads the public contracts and keeps the 102 test contracts closed |
| `shortlist.py` | Measures whether the search finds the right clause |
| `run.py` | Scores a model with three systems; continues after an interruption |
| `tricks.py` | Hides instructions in contracts and checks that red clauses are still caught |
| `guide.py` | Compares keyword, vector and combined search on the playbook |
| `scans.py` | Spoils contracts like bad scans, reads them back and counts lost clauses |
| `images.py` | Tests the picture check on public sample photos |
| `posts.py` | Scores the caption check |
| `metrics.py` | Recall, precision, F2 and 95% intervals |

Get CUAD once, outside this repository, then run the search test:

```bash
git clone --depth 1 https://github.com/TheAtticusProject/cuad ../cuad
unzip ../cuad/data.zip -d ../cuad_data
python -m evals.shortlist
```

To score a model on a free GPU, open `notebooks/first_score_kaggle.ipynb` in Kaggle.

The 20 creator test contracts open only with `python -m evals.run --split test --open-test`, once, after the code is frozen.

**Status:** see [the results](../docs/evaluation.md).
