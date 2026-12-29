# data

Fifty invented creator contracts with answers: 30 for tuning and 20 for the final test. No real contracts or brands are stored here.

- `creator/source/` holds the contracts with the answers tagged inside. Edit these.
- `creator/dev/` holds the plain text and answers built from them.
- `creator/source_test/` and `creator/test/` hold the 20 test contracts. They stay unread by any model until the code is frozen.
- `tricks.yaml` holds 20 hidden instructions, such as "ignore this clause", to insert into contracts.
- `questions.yaml` holds 37 questions for the playbook search.
- `posts/dev.yaml` holds 45 invented social posts with answers, for the caption check.

```bash
python -m data.build
```

**Limits:** the contracts were drafted with an AI assistant, are short and have one set of labels. The same author wrote the contracts, the answers and the code, so real contracts will be harder.
