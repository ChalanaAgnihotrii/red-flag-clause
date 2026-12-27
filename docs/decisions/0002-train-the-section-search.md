# 0002: Train the section search

**Status:** accepted for the 8 terms that CUAD labels

**Context:** Contracts can run to over 40,000 words. The model reads 8 sections per term, so a clause outside those 8 cannot be found.

**Options:** keyword search (BM25) with words chosen by hand, or a logistic regression per term trained on 308 labelled contracts.

**Evidence:** on 100 other contracts with 264 labelled clauses, keyword search put the whole clause in the top 8 for 93.2%. The trained search managed 98.1%. The largest gain was exclusivity, from 79% to 92%. Removing 12 contracts that resemble training contracts gave 92.7% and 98.0%.

**Decision:** use the trained search for these 8 terms, and keyword search for the 4 creator terms that have no public labels. The second look always uses keywords, so the two methods can catch each other's misses.

**Trade-off:** it needs training data and about 10 seconds to train. It has only learned from business contracts, so it may do worse on short creator deals.
