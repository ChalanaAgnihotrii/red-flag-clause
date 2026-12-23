# Evaluation plan

**Status: planned. No evaluation has been run and there are no results.**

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
