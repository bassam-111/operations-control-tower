"""Rules vs TF-IDF category classification on labelled synthetic data.

Held-out stratified split (seed 42). Metrics are measured, not claimed.
Small-sample warning: 80 synthetic messages — treat numbers as a sanity
comparison of approaches, not production accuracy.
Run: python eval.py
"""
from __future__ import annotations

import csv
import os
import random
from collections import Counter, defaultdict

from ml import make_classifier
from triage import predict_category

DATA = os.path.join(os.path.dirname(__file__), "data", "labelled_messages.csv")


def load():
    with open(DATA, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r["text"] for r in rows], [r["category"] for r in rows]


def split(texts, labels, test_ratio=0.3, seed=42):
    rng = random.Random(seed)
    by_label = defaultdict(list)
    for i, label in enumerate(labels):
        by_label[label].append(i)
    train_idx, test_idx = [], []
    for idxs in by_label.values():
        idxs = idxs[:]
        rng.shuffle(idxs)
        n_test = max(1, round(len(idxs) * test_ratio))
        test_idx += idxs[:n_test]
        train_idx += idxs[n_test:]
    pick = lambda idxs, seq: [seq[i] for i in idxs]  # noqa: E731
    return (pick(train_idx, texts), pick(train_idx, labels),
            pick(test_idx, texts), pick(test_idx, labels))


def metrics(y_true, y_pred):
    labels = sorted(set(y_true))
    accuracy = sum(a == b for a, b in zip(y_true, y_pred)) / len(y_true)
    per_class = {}
    f1s = []
    for label in labels:
        tp = sum(a == label and b == label for a, b in zip(y_true, y_pred))
        fp = sum(a != label and b == label for a, b in zip(y_true, y_pred))
        fn = sum(a == label and b != label for a, b in zip(y_true, y_pred))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = (2 * precision * recall / (precision + recall)
              if precision + recall else 0.0)
        per_class[label] = (precision, recall, f1, tp + fn)
        f1s.append(f1)
    return accuracy, sum(f1s) / len(f1s), per_class


def main():
    texts, labels = load()
    X_train, y_train, X_test, y_test = split(texts, labels)
    print(f"Dataset: {len(texts)} synthetic labelled messages, "
          f"{len(set(labels))} categories {dict(Counter(labels))}")
    print(f"Split: train={len(X_train)} test={len(X_test)} "
          "(stratified, seed=42)")

    rule_pred = [predict_category(t) for t in X_test]
    clf = make_classifier().fit(X_train, y_train)
    ml_pred = clf.predict(X_test)

    for name, pred in [("Rules (whole-word + negation)", rule_pred),
                       (clf.name, ml_pred)]:
        acc, macro_f1, per_class = metrics(y_test, pred)
        print(f"\n{name}")
        print(f"  accuracy={acc:.3f}  macro-F1={macro_f1:.3f}")
        for label, (p, r, f1, support) in per_class.items():
            print(f"  {label:<18} P={p:.2f} R={r:.2f} F1={f1:.2f} n={support}")

    print("\nLimitation: 80 hand-written synthetic messages, single split. "
          "This compares approaches; it is not a production accuracy claim. "
          "Real evaluation needs real (sanitised) labelled tickets and "
          "cross-validation.")


if __name__ == "__main__":
    main()
