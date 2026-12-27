"""A trained section ranker, used for the 8 terms that CUAD labels.

It beat keyword search on 100 unseen contracts: see docs/decisions/0002.

One logistic regression per term scores every section from its words and word pairs.
"""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from contracts.split import Section, split


def touches(section: Section, spans: list[tuple[int, int]]) -> bool:
    return any(section.start < end and start < section.end for start, end in spans)


class Ranker:
    def __init__(self, terms: list[str]):
        self.terms = terms
        self.words = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=60_000,
                                     sublinear_tf=True)
        self.models: dict[str, LogisticRegression] = {}

    @classmethod
    def train(cls, contracts, terms: list[str]) -> "Ranker":
        """Learn from contracts that carry .text and .spans, such as the CUAD fit split."""
        pairs = [(c, s) for c in contracts for s in split(c.text)]
        labels = {t: [touches(s, c.spans[t]) for c, s in pairs] for t in terms}
        return cls(terms).fit([s for _, s in pairs], labels)

    def fit(self, sections: list[Section], labels: dict[str, list[bool]]) -> "Ranker":
        x = self.words.fit_transform(s.text for s in sections)
        for term in self.terms:
            model = LogisticRegression(class_weight="balanced", max_iter=1000)
            self.models[term] = model.fit(x, labels[term])
        return self

    def scores(self, sections: list[Section]) -> dict[str, list[float]]:
        x = self.words.transform(s.text for s in sections)
        return {term: model.decision_function(x).tolist() for term, model in self.models.items()}
