from eval import load, metrics, split
from ml import CentroidClassifier, make_classifier
from triage import predict_category


def test_dataset_shape():
    texts, labels = load()
    assert len(texts) == 80
    assert len(set(labels)) == 5


def test_ml_and_rules_evaluate_on_held_out():
    texts, labels = load()
    x_train, y_train, x_test, y_test = split(texts, labels)
    assert len(x_test) == 25  # 5 per class, stratified
    clf = make_classifier().fit(x_train, y_train)
    for pred in ([predict_category(t) for t in x_test], clf.predict(x_test)):
        acc, macro_f1, _ = metrics(y_test, pred)
        assert 0.0 <= acc <= 1.0 and 0.0 <= macro_f1 <= 1.0


def test_centroid_fallback_works_without_sklearn():
    clf = CentroidClassifier().fit(
        ["send the invoice", "login error page", "schedule a meeting"],
        ["Billing", "Technical Support", "Scheduling"])
    assert clf.predict(["invoice payment due"]) == ["Billing"]
