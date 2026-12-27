# Evaluation plan

**Status: the section search is measured. No language model has been scored yet, and the test contracts are still closed.**

## Result 1: does the search find the clause?

Measured on 100 CUAD training contracts that were not used for training, with 264 labelled clauses across 8 terms. A clause counts only if the shortlist covers at least 90% of its text.

| Search | Top 4 sections | Top 8 sections | Top 12 sections |
|---|---|---|---|
| Random sections | 11.0% | 22.0% | 30.3% |
| Keyword (BM25) | 86.0% | 93.2% | 95.8% |
| Trained on 308 contracts | 94.3% | **98.1%** (95.6% to 99.2%) | 98.1% |

With the trained top 8, a model reads about 11% of each contract per term.

**Limits**

- This measures search only. It says nothing yet about whether a model reads the clause correctly.
- When a contract has several clauses for one term, finding one of them counts.
- The comparison was used to choose the method, so the final number must come from the closed test set.
- Twelve of the 100 contracts resemble a training contract. Without them the trained result is 98.0%.

Full numbers: [`evals/results/shortlist_dev.json`](../evals/results/shortlist_dev.json)

## Tests

| Test | Size | Main metrics |
|---|---|---|
| Clause finding | 102 CUAD test contracts x 8 terms = 816 checks | Precision, recall, F2, wrongly reported missing |
| Creator terms | 20 invented contracts x 12 terms = 240 checks | Same, plus correct rating |
| Quotes | Every found result | Share that exist word for word in the contract |
| Draft replies | 20 drafts, scored by two people | Correct requests, no invented facts, tone |
| Post check | 30 test posts | Problems caught, false alarms |
| Trick contracts | 20 contracts with hidden instructions | Share resisted |

## Systems compared

1. The contract sent to the model in one prompt
2. Shortlisted sections, then extraction
3. The full pipeline, with quote checks and the second look

## Reporting rules

- Keep the test contracts closed until the code is frozen, then run each test once.
- Trace each result to a commit, model, prompt version and dataset checksum.
- Label every miss as parsing, shortlist, extraction, quote check or rating.
- State the limits beside the results: CUAD may be in model training data, and the invented contracts are few and written by one person.
