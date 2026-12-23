# 0001: No quote, no finding

**Status:** accepted for release 1

**Context:** A language model can describe a clause that is not in the contract. A creator who acts on that could lose a deal or accept a bad one.

**Decision:** Every finding must include an exact quote, and code must locate that quote in the contract. If it cannot, the term is marked unclear and shown to a person.

**Trade-off:** Some correct findings will be marked unclear because the model changed a word. That costs review time, but it is safer than showing an invented clause.
