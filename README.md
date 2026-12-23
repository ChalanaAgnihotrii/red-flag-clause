# ClauseAI

**An AI agent that reads a brand's contract and shows creators the sentences that could cost them.**

> **Status: in development.** The architecture and evaluation plan are written. Implementation starts in late December 2026. There is no working release and there are no measured results yet. Everything marked *planned* below is a design, not a finished feature.

## Why "red-flag-clause"

Models and creators often sign brand contracts without a lawyer or a manager. One phrase, "in perpetuity", can let a brand use their images, or AI-made versions of their face, with no end date. That is a red-flag clause.

ClauseAI is designed to give a first review: what you are agreeing to, what looks risky, and what to ask for instead. It flags points for a person to check. **It does not give legal advice and will never say a contract is safe to sign.**

## What makes it more than a chatbot over a PDF

| Idea | How it works | Status |
|---|---|---|
| Every flag is quoted | Code confirms that the quoted sentence exists in the contract | Planned, release 1 |
| It notices what is missing | No payment date or no usage end date is reported as a risk | Planned, release 1 |
| Ratings follow written rules | The model extracts facts, then plain code applies a playbook | Planned, release 1 |
| A person decides | The agent drafts a reply and saves nothing without approval | Planned, release 1 |
| It knows when to hand over | A trained model sends doubtful findings to a person | Planned, release 2 |

## Architecture (planned)

```mermaid
flowchart TD
    C[Brand contract PDF] --> P[Parse and split into clauses]
    P --> S[Shortlist sections with hybrid search]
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

## Technology (planned)

| Part | Tools |
|---|---|
| Contract reading | Docling, Pydantic |
| Agent and API | Python, LangGraph, FastAPI |
| Retrieval (RAG) | Postgres, pgvector, FastEmbed |
| Models | Qwen on vLLM for tests, Gemini API for the demo |
| Fine-tuning | Unsloth, QLoRA |
| Salesforce | Agentforce, Lightning Web Components, Apex, Flow, Salesforce MCP |
| Evaluation and MLOps | CUAD, MLflow, Docker, GitHub Actions |

## How it will be measured

Missing a dangerous clause costs more than a false alarm, so recall on risky terms is the headline number. Clause finding will be tested on 102 contracts from [CUAD](https://huggingface.co/datasets/theatticusproject/cuad), a public dataset labelled by legal experts, and on invented creator contracts. See [docs/evaluation.md](docs/evaluation.md).

**Results:** none yet. This section will be filled in with measured values only, including how often the agent misses a clause.

## Roadmap

- [x] Architecture and evaluation plan
- [ ] **Release 1, planned January 2027:** contract review, risk rating, reply drafts, post check, Salesforce approval screen
- [ ] **Release 2, planned February 2027:** fine-tuned clause finder, trained hand-over model, second negotiation round

Full list: [docs/roadmap.md](docs/roadmap.md)

## Repository layout

Folders hold a short note about their purpose until code lands.

```text
app/          FastAPI routes and settings
contracts/    parsing, section shortlist, extraction and quote check
playbook/     rules, safer clauses and rating code
agent/        LangGraph workflow, nodes and prompts
postcheck/    caption rules, image check and country rules
models/       one client interface for every model
data/         invented contracts and posts, with labels
evals/        runner, metrics and results
finetune/     QLoRA training (release 2)
salesforce/   objects, approval screen, Apex and flows
demo/         static demo page and recorded runs
tests/        unit, replay and trick-contract tests
docs/         architecture, evaluation, roadmap and decisions
```

## Data and privacy

- [CUAD](https://arxiv.org/pdf/2103.06268) contains 510 contracts and is licensed CC BY 4.0. It has been public since 2021, so models may have seen it in training. That limit will be stated beside the results.
- Creator contracts, brands and posts in this repository will be invented. No real brand contract will be added, even with names removed.
- The public demo will offer sample contracts only, with no uploads.

## Author

Chalana Agnihotri, developer and model: [LinkedIn](https://www.linkedin.com/in/chalanaagnihotri), [GitHub](https://github.com/ChalanaAgnihotrii)
