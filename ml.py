"""TF-IDF text classifier for category prediction.

Uses scikit-learn (TfidfVectorizer + LogisticRegression) when available;
falls back to a pure-Python TF-IDF centroid classifier otherwise, so the
comparison in eval.py still runs on a bare stdlib install.
No LLM, no API key, no external calls.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    HAS_SKLEARN = True
except ImportError:  # pragma: no cover - exercised only without sklearn
    HAS_SKLEARN = False


class SklearnClassifier:
    name = "TF-IDF + LogisticRegression (scikit-learn)"

    def fit(self, texts: list[str], labels: list[str]) -> "SklearnClassifier":
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
        X = self.vectorizer.fit_transform(texts)
        self.model = LogisticRegression(max_iter=1000, C=1.0)
        self.model.fit(X, labels)
        return self

    def predict(self, texts: list[str]) -> list[str]:
        return list(self.model.predict(self.vectorizer.transform(texts)))


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z][a-z\-']+", text.lower())


class CentroidClassifier:
    """Pure-Python TF-IDF centroid (nearest class centroid, cosine)."""
    name = "TF-IDF centroid (pure Python fallback)"

    def fit(self, texts: list[str], labels: list[str]) -> "CentroidClassifier":
        docs = [_tokens(t) for t in texts]
        df: Counter = Counter()
        for doc in docs:
            df.update(set(doc))
        n = len(docs)
        self.idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}
        sums: dict[str, Counter] = defaultdict(Counter)
        counts: Counter = Counter(labels)
        for doc, label in zip(docs, labels):
            for w, c in Counter(doc).items():
                sums[label][w] += c * self.idf.get(w, 0.0)
        self.centroids = {
            label: {w: v / counts[label] for w, v in vec.items()}
            for label, vec in sums.items()}
        return self

    def predict(self, texts: list[str]) -> list[str]:
        out = []
        for text in texts:
            vec = {w: c * self.idf.get(w, 0.0)
                   for w, c in Counter(_tokens(text)).items()}
            best, best_score = None, -1.0
            for label, centroid in self.centroids.items():
                dot = sum(vec.get(w, 0.0) * v for w, v in centroid.items())
                norm = (math.sqrt(sum(v * v for v in vec.values())) *
                        math.sqrt(sum(v * v for v in centroid.values())) + 1e-9)
                if dot / norm > best_score:
                    best, best_score = label, dot / norm
            out.append(best)
        return out


def make_classifier():
    return SklearnClassifier() if HAS_SKLEARN else CentroidClassifier()
