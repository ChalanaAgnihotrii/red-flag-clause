"""Pick the sections most likely to contain a term, using BM25 keyword search.

Try it:  python -m contracts.shortlist data/creator/dev/01.txt
"""
import math
import re
import sys
from collections import Counter

from contracts.split import Section, split
from contracts.terms import load_terms

K1, B = 1.5, 0.75


def tokens(text: str) -> list[str]:
    # Light stemming, so "licensed", "licenses" and "license" match.
    return [re.sub(r"(ing|ed|es|s|e)$", "", word) if len(word) > 4 else word
            for word in re.findall(r"[a-z]+", text.lower())]


class Index:
    def __init__(self, sections: list[Section]):
        self.sections = sections
        self.counts = [Counter(tokens(s.text)) for s in sections]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.average = sum(self.lengths) / max(len(sections), 1) or 1
        self.seen_in = Counter(word for c in self.counts for word in c)

    def scores(self, query: str) -> list[float]:
        total, n = [0.0] * len(self.sections), len(self.sections)
        for word in set(tokens(query)):
            df = self.seen_in[word]
            if not df:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            for i, counts in enumerate(self.counts):
                tf = counts[word]
                if tf:
                    norm = K1 * (1 - B + B * self.lengths[i] / self.average)
                    total[i] += idf * tf * (K1 + 1) / (tf + norm)
        return total

    def top(self, query: str, k: int = 8) -> list[Section]:
        scores = self.scores(query)
        best = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [self.sections[i] for i in best]


if __name__ == "__main__":
    from contracts.parse import read_contract
    index = Index(split(read_contract(sys.argv[1])))
    for term in load_terms().values():
        found = max(index.scores(term["query"]), default=0) > 0
        text = " ".join(index.top(term["query"], 1)[0].text.split()) if found else "nothing similar"
        print(f"\n{term['label'].upper()}\n  {text[:300]}")
