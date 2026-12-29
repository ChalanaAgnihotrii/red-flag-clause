# Evaluation plan

**Status: the section search is measured, and a small model has a first score on invented contracts. The test contracts are still closed.**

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

## Result 2: first model score, for development only

Qwen3.5-4B, compressed to 4 bits (Q4_K_M), read the invented creator contracts on an ordinary 4-core computer without a GPU. Each contract has 12 checks.

| | Contracts 1 to 10, before | Contracts 1 to 10, after | Contracts 11 to 15, before | Contracts 11 to 15, after |
|---|---|---|---|---|
| Clauses found and quoted | 84.4% (65 of 77) | 87.0% (67 of 77) | 73.0% (27 of 37) | 78.4% (29 of 37) |
| Found results that were right | 97.0% | 91.8% | 100% | 93.5% |
| Correct rating | 84.2% | 85.8% | 80.0% | 81.7% |
| Red clauses shown as green or amber | 6 of 28 | 1 of 28 | 2 of 13 | 1 of 13 |

"Before" is prompt v1. The mistakes on contracts 1 to 10 led to three changes, together called v2:

1. **Strict facts.** The model wrote "forty-five" for a number, and the playbook rated a late payment green. Numbers in words are now read, and a fact that cannot be read goes to a person.
2. **Warning words.** If the model says a term is missing but words such as "in perpetuity" are in the contract, that sentence goes to a person.
3. **Clearer questions** about usage rights, exclusivity and AI use.

**Limits**

- This is not a test result. The changes were made after seeing the mistakes on contracts 1 to 10. Contracts 11 to 15 were written and labelled before any model read them, but by the same author as the fixes.
- The samples are small. The 95% interval for the last column's clauses found is 62.8% to 88.6%, so the improvement could be chance.
- The changes had a cost: v2 raises more false alarms.
- The planned 9B model has not been scored, and no CUAD contract has been read by a model.
- One later fix, reading a list of both sides as "both", is not in these scores.

**Known mistakes to fix next:** the model often quotes the AI or advertising sentence as the main usage right, and sometimes calls a normal sentence an ownership transfer.

Full rows: `evals/results/creator_dev*`

## Result 3: caption check, for development only

The check was first run on 30 invented posts, then on 15 harder ones written to break it.

| | Posts fully right on the first run | After fixes |
|---|---|---|
| Posts 1 to 30 | 30 of 30 | 30 of 30 |
| Posts 31 to 45 | 9 of 15 | 15 of 15 |

**Limits:** the same author wrote the posts, the answers and the code, so the final column only shows that known mistakes are fixed. The first run on the harder posts is the more honest number. Its count uses the corrected answer to post 40, which was changed after rereading ASCI's rule about labels at the end of a post. The 30 test posts still have to be written, ideally by someone else.

To repeat it: `python -m evals.posts`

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
