# playbook

| File | Job |
|---|---|
| `rules.yaml` | What a creator should accept, question or refuse. **Edit this** |
| `clauses.yaml` | The safer wording that draft replies suggest |
| `rate.py` | Turns facts into red, amber or green with plain code, so the same facts always get the same rating |
| `guide.yaml` | 37 short notes for questions such as "what if they pay late?" |
| `search.py` | Finds the right notes with vector search in Postgres (pgvector) |
| `ask.py` | Answers from those notes and names the ones it used |

The limits are starting points for creators to edit. They are not legal or industry standards.

## Ask the playbook (RAG)

RAG means the program first looks up the right notes and then lets the model answer from them, instead of from memory.

1. `docker compose up -d db` starts Postgres with pgvector.
2. `ollama pull nomic-embed-text` downloads the small model that turns text into vectors.
3. Set `DATABASE_URL` and `EMBED_URL` (see `.env.example`), then run `python -m playbook.search "They want to pay me late"`.

The first run stores the notes. Later runs store them again only if `guide.yaml` changed. An answer is shown only if it names a note that was really looked up. It may not make claims about your contract, because the model has not seen it here.

**Measured:** on 37 questions, vector search put the right note first for 59% and in the top 4 for 81%. Keyword search reached 32% and 59%. See [decision 0005](../docs/decisions/0005-vector-search-for-the-playbook.md). The questions and notes have the same author. The quality of the written answers has only been tried by hand on a few questions, not measured.

**Status:** working.
