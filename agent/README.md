# agent

A LangGraph workflow that reads a contract, rates it, drafts a reply and then waits for the creator.

```mermaid
flowchart LR
    read --> rate --> draft --> review
    review -->|redraft| draft
    review -->|approve| save
    review -->|stop| stop[Nothing is saved]
```

| File | Job |
|---|---|
| `graph.py` | The steps and the paths between them |
| `nodes.py` | What each step does, including the pause |
| `draft.py` | Writes the reply and checks the model's sentences |
| `store.py` | Saves approved deals in SQLite, until Salesforce replaces it |
| `run.py` | Lets you try it in the terminal |

```bash
python -m agent.run data/creator/dev/01.txt --brand "Example Glow Skincare" --creator Asha
```

It needs a running model: see `.env.example`. The workflow state is saved in `reviews.db`, so you can close the terminal at the question and continue later. That file contains the contract text, so keep it private. Git ignores it.

## Four ideas to know

- **State:** one dictionary (`state.py`) moves through the steps. Each step returns only what it changed.
- **Checkpointer:** LangGraph saves the state after every step. That is how a paused review survives a restart.
- **`interrupt()`:** stops the graph inside `review` and hands the draft to a person. `Command(resume=...)` brings the answer back. The step then runs again from its first line, so nothing before `interrupt()` may save or send anything.
- **Conditional edge:** plain code reads the answer and picks the next step. Anything except approve, redraft or stop asks again.

**Status:** working with SQLite. It has no tool for sending email or signing. Postgres, the API and Salesforce are planned.
