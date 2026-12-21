import csv
from pathlib import Path

import pytest

from ml.evaluate_abstention import (
    AbstentionAuditError,
    evaluate_thresholds,
    load_records,
)


def test_reports_coverage_selective_accuracy_and_ood_false_acceptance():
    rows = [
        {"true_label": "rice::blast", "predicted_label": "rice::blast", "confidence": "0.95", "is_ood": "false"},
        {"true_label": "rice::blast", "predicted_label": "rice::healthy", "confidence": "0.80", "is_ood": "false"},
        {"true_label": "cotton::healthy", "predicted_label": "cotton::healthy", "confidence": "0.40", "is_ood": "false"},
        {"true_label": "unknown", "predicted_label": "rice::blast", "confidence": "0.90", "is_ood": "true"},
        {"true_label": "unknown", "predicted_label": "rice::healthy", "confidence": "0.30", "is_ood": "true"},
    ]

    report = evaluate_thresholds(rows, [0.5, 0.9])

    low, high = report["threshold_results"]
    assert low["known_coverage"] == 0.6667
    assert low["selective_accuracy"] == 0.5
    assert low["ood_false_accept_rate"] == 0.5
    assert high["known_coverage"] == 0.3333
    assert high["selective_accuracy"] == 1.0
    assert high["ood_false_accept_rate"] == 0.5


def test_requires_known_and_ood_examples():
    rows = [
        {"true_label": "rice::blast", "predicted_label": "rice::blast", "confidence": "0.9", "is_ood": "false"},
    ]
    with pytest.raises(AbstentionAuditError, match="both known-crop and OOD"):
        evaluate_thresholds(rows, [0.5])


def test_load_records_validates_confidence_and_columns(tmp_path):
    path = tmp_path / "predictions.csv"
    path.write_text(
        "true_label,predicted_label,confidence,is_ood\nrice::blast,rice::blast,1.2,false\n",
        encoding="utf-8",
    )
    with pytest.raises(AbstentionAuditError, match="between 0 and 1"):
        load_records(path)


def test_load_records_rejects_missing_columns(tmp_path):
    path = tmp_path / "predictions.csv"
    path.write_text("true_label,predicted_label\nrice,rice\n", encoding="utf-8")
    with pytest.raises(AbstentionAuditError, match="missing required columns"):
        load_records(path)
