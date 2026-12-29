# ClauseAI

**An AI agent that reads a brand's contract and shows creators the sentences that could cost them.**

> **Status: in development.** The parts of release 1 are built and tested on one computer. The Salesforce part has not been deployed to an org, nothing is hosted, and there is no release yet. Everything marked *planned* is a design, not a finished feature.

## Why "red-flag-clause"

Models and creators often sign brand contracts without a lawyer or a manager. One phrase, "in perpetuity", can let a brand use their images, or AI-made versions of their face, with no end date. That is a red-flag clause.

ClauseAI is designed to give a first review: what you are agreeing to, what looks risky, and what to ask for instead. It flags points for a person to check. **It does not give legal advice and will never say a contract is safe to sign.**

## What makes it more than a chatbot over a PDF

| Idea | How it works | Status |
|---|---|---|
| Every flag is quoted | Code confirms that the quoted sentence exists in the contract | Quote check working |
| It notices what is missing | No payment date or no usage end date is reported as a risk | Working, tested on 20 unread contracts |
| Ratings follow written rules | The model extracts facts, then plain code applies a playbook | Playbook working |
| A person decides | The agent drafts a reply and saves nothing without approval | Working in the terminal, web API and Docker |
| It knows when to hand over | A trained model sends doubtful findings to a person | Planned, release 2 |

## Architecture

```mermaid
flowchart TD
    C[Brand contract PDF] --> P[Parse and split into clauses]
    P --> S[Shortlist sections with a trained search]
    S --> X[Model extracts terms with exact quotes]
    X --> V{Quote found in contract?}
    V -->|Yes| R[Rate against the playbook]
    V -->|No| N[Mark as unclear]
    N --> R
    R --> D[Draft reply to the brand]
    D --> H{Creator reviews}
    H -->|Redraft| D
    H -->|Stop| Z[Nothing is saved]
    H -->|Approve| SF[Save deal and dates in Salesforce]
    SF --> T[Track usage rights and payments]
```

More detail: [docs/architecture.md](docs/architecture.md)

## Technology

Everything here is in use now, except where it says planned.

| Part | Tools |
|---|---|
| Contract reading | Pydantic, scikit-learn, RapidOCR for scans |
| Agent and API | Python, LangGraph, FastAPI, Postgres or SQLite |
| Retrieval (RAG) | Postgres, pgvector, nomic-embed-text |
| Models | Qwen3.5 in Ollama. Any OpenAI-compatible server works |
| Fine-tuning | Unsloth, QLoRA (planned, release 2) |
| Salesforce | Lightning Web Components, Apex, Flow, an Agentforce action. Not deployed to an org yet |
| Evaluation and operations | CUAD, pytest, Jest, Docker, GitHub Actions |

## How it will be measured

Missing a dangerous clause costs more than a false alarm, so recall on risky terms is the headline number. Clause finding is tested on invented creator contracts, and will be tested on 102 contracts from [CUAD](https://huggingface.co/datasets/theatticusproject/cuad), a public dataset labelled by legal experts. See [docs/evaluation.md](docs/evaluation.md).

**First result: finding the right section.** Before a model can judge a clause, the search has to put it in front of the model. On 100 contracts not used for training:

| Search, top 8 sections | Whole clause found |
|---|---|
| Random sections | 22.0% |
| Keyword search | 93.2% |
| Trained search | **98.1%** (95% interval 95.6% to 99.2%) |

This is a search result, not the accuracy of the agent.

**Final test on 20 invented contracts that no model had read.** Qwen3.5-4B, a small model running without a GPU, showed the right sentence for 94% of the clauses (97 of 103, 95% interval 87.9% to 97.3%) and rated 86% of the 240 checks correctly. Compared with sending the whole contract in one prompt, it found no more clauses, but plainly wrong ratings fell from 27 to 12, because doubtful points go to a person. Both versions showed 3 of 30 red clauses as less serious than they are, so a person must still read the contract. The contracts are short and were written by the same author as the code. No model has been scored on CUAD yet. Method, mistakes and limits: [docs/evaluation.md](docs/evaluation.md).

## Try it

To look without installing anything, download the repository and open `demo/index.html` in a browser.

```bash
pip install -e ".[dev]"
pytest
python -m contracts.shortlist data/creator/dev/01.txt   # look at the AI use result

# With a model running (see .env.example), review a contract and draft a reply:
python -m agent.run data/creator/dev/01.txt --brand "Example Glow Skincare" --creator Asha
```

## Roadmap

- [x] Architecture and evaluation plan
- [x] Contract search, quote check, playbook and test runner
- [x] Review agent with drafted replies and approval, in the terminal
- [ ] **Release 1, planned January 2027:** contract review, risk rating, reply drafts, post check, Salesforce approval screen
- [ ] **Release 2, planned February 2027:** fine-tuned clause finder, trained hand-over model, second negotiation round

Full list: [docs/roadmap.md](docs/roadmap.md)

## Repository layout

Folders without code hold a short note about their purpose.

```text
app/          FastAPI routes and settings
contracts/    parsing, section shortlist, extraction and quote check
playbook/     rules, safer clauses and rating code
agent/        LangGraph workflow, nodes and prompts
postcheck/    caption and picture check with dated country rules
models/       one client interface for every model
data/         invented contracts, posts and tricks, with labels
evals/        runner, metrics and results
notebooks/    model scoring on a free Kaggle GPU
finetune/     QLoRA training (release 2)
salesforce/   objects, approval screen, Apex and flows
demo/         static demo page and recorded runs
tests/        automatic tests
docs/         architecture, evaluation, roadmap and decisions
```

## Data and privacy

- [CUAD](https://arxiv.org/pdf/2103.06268) contains 510 contracts and is licensed CC BY 4.0. It has been public since 2021, so models may have seen it in training. That limit will be stated beside the results.
- Creator contracts, brands and posts in this repository are invented. No real brand contract will be added, even with names removed.
- The demo page shows sample contracts only, with no uploads.

## Author

Chalana Agnihotri, developer and model: [LinkedIn](https://www.linkedin.com/in/chalanaagnihotri), [GitHub](https://github.com/ChalanaAgnihotrii)
