# Architecture

**Status:** reading, rating and the second look are written and tested in code. The agent workflow is written and tested. The caption check is written and tested. OCR, playbook search, the image check and Salesforce are planned.

## Reading a contract

1. **Parse.** Text PDFs are read directly. Docling, with page numbers and OCR for scans, is planned.
2. **Split.** Each numbered clause stays whole, with its heading and the definitions it relies on.
3. **Shortlist.** For each key term, a trained search picks the 8 most likely sections. Terms without public labels use keyword search. Vector search is planned as a comparison.
4. **Extract.** The model answers found, missing or unclear, with an exact quote.
5. **Verify.** Code looks for the quote in the contract. No match means unclear, never found.
6. **Second look.** A term reported missing is searched for again with different wording.

## Key terms

| Tested on CUAD | Tested on invented creator contracts |
|---|---|
| Exclusivity | Fee and payment date |
| License grant (usage rights) | Paid advertising use |
| Irrevocable or perpetual rights | AI use of face, voice or content |
| IP ownership assignment | Revisions and reshoots |
| Termination for convenience | |
| Expiration date | |
| Non-disparagement | |
| Uncapped liability | |

## Rating

The playbook says what a creator should accept, question or refuse. The model extracts facts, such as "usage: perpetual", and plain code turns them into red, amber or green. The same facts always get the same rating. Retrieval supplies the matching rule, a plain explanation and a safer example clause.

## Agent

The LangGraph workflow reads, rates and drafts, then pauses for the creator to approve, ask for a redraft or stop. The agent has no tool for sending email or signing anything. Code picks the points and the exact wording, and the model writes only the friendly sentences around them: see [decision 0004](decisions/0004-the-drafter-never-sees-the-contract.md). Reviews are saved in SQLite for now. Postgres is planned for deployment.

## Post check

Before a creator publishes, code checks the caption for the ad label, hashtags, mentions and dates. An image model checks only what must be seen. It will not guess who is in a picture or whether the picture was made with AI.

## Salesforce

Salesforce keeps the deal after review: terms, deliverables, usage rights and payments. A Lightning Web Component shows each risk with its quote and the draft reply. Flows send reminders. Agentforce answers questions such as "Which brands can still use my photos in March?"

## Safety rules

- Contract text is untrusted. Hidden instructions inside a contract are treated as data.
- AI likeness rights, perpetual rights, unlimited liability and anything involving someone under 18 always go to a person.
- Each report lists what was checked, what is unclear, and that a qualified person should review it before signing.
