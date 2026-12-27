# contracts

Reads a contract and finds the 12 key terms.

| File | Job | Status |
|---|---|---|
| `terms.yaml` | The 12 terms: the question, search words and facts for each | Working |
| `parse.py` | Reads text files and text PDFs | Working; scans need OCR (planned) |
| `split.py` | Cuts the contract into sections | Working |
| `shortlist.py` | Keyword search (BM25) | Working |
| `ranker.py` | Trained search for the 8 terms CUAD labels | Working |
| `extract.py` | Asks the model, then takes a second look for missing terms | Written and tested with a stand-in model; not yet scored |
| `verify.py` | Confirms each quote is really in the contract | Working |

See the search work, with no model needed:

```bash
python -m contracts.shortlist data/creator/dev/01.txt
```
