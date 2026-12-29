# 0005: Vector search for the playbook, not a mix

**Status:** accepted for release 1

**Context:** Creators ask questions in their own words, such as "they dropped me and paid nothing". The plan was to combine keyword and vector search, because that is common advice.

**Evidence:** 37 questions, each with one right note, on a playbook of 37 notes:

| Search | Right note first | Right note in the top 4 |
|---|---|---|
| Keyword (Postgres full text) | 32% | 59% |
| Vector (nomic-embed-text, pgvector) | **59%** | **81%** |
| Both, joined by rank | 51% | 78% |

**Decision:** use vector search alone. Keyword search added more noise than help, because everyday questions share few words with the notes.

**Trade-off:** the lead over the mix is one question in the top 4, so it could be chance. The questions were written by the author of the notes. About one question in five still misses the right note, so the answer step must be able to say "not covered".

To repeat it: `python -m evals.guide`
