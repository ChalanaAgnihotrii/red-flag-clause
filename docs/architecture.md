# Architecture

**Status:** every part below is written and tested on one computer, except that the Salesforce part has not been deployed to an org yet.

## Reading a contract

1. **Parse.** Text PDFs are read directly. Scanned pages are read with RapidOCR, which is small and needs no GPU. A scan with an unreadable line is refused, because a lost line could hide a dangerous clause.
2. **Split.** Each numbered clause stays whole, with its heading and the definitions it relies on.
3. **Shortlist.** For each key term, a trained search picks the 8 most likely sections. Terms without public labels use keyword search.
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

The playbook says what a creator should accept, question or refuse. The model extracts facts, such as "usage: perpetual", and plain code turns them into red, amber or green. The same facts always get the same rating. A creator can also ask the playbook a question. Vector search finds the right notes and the answer names them: see [decision 0005](decisions/0005-vector-search-for-the-playbook.md).

## Agent

The LangGraph workflow reads, rates and drafts, then pauses for the creator to approve, ask for a redraft or stop. The agent has no tool for sending email or signing anything. Code picks the points and the exact wording, and the model writes only the friendly sentences around them: see [decision 0004](decisions/0004-the-drafter-never-sees-the-contract.md). Reviews are saved in SQLite, or in Postgres when `DATABASE_URL` is set.

## Post check

Before a creator publishes, code checks the caption for the ad label, hashtags, mentions and dates. OCR reads the label on a picture, and a vision model checks only what the brief says must be seen. It will not guess who is in a picture or whether the picture was made with AI.

## Salesforce

Salesforce keeps the deal after review: terms, deliverables, usage rights and payments. A Lightning Web Component shows each risk with its quote and the draft reply. Flows send reminders. Agentforce answers questions such as "Which brands can still use my photos in March?"

## Safety rules

- Contract text is untrusted. Hidden instructions inside a contract are treated as data.
- AI likeness rights, perpetual rights, unlimited liability and anything involving someone under 18 always go to a person.
- Each report lists what was checked, what is unclear, and that a qualified person should review it before signing.
