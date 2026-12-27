# 0004: The drafter never sees the contract

**Status:** accepted for release 1

**Context:** The reply goes to a brand under the creator's name. A model could invent a number, agree to something, or follow an instruction hidden in the contract.

**Decision:** code chooses at most 3 points, quotes the contract and adds suggested wording from `playbook/clauses.yaml`. The model writes only the opening, one reason per point and the closing. It is given the playbook's text, not the contract. Code then rejects digits that were not supplied and phrases that accept, sign or give legal advice. After two rejections a plain template is used.

**Trade-off:** replies sound more alike, and the phrase check can reject a harmless sentence. It does not catch numbers written as words, or every way of agreeing, so a person still reads each reply before using it.
