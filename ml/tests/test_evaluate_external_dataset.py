import pytest

from ml.evaluate_external_dataset import summarize_external_predictions


def test_external_report_separates_label_coverage_from_accuracy():
    rows = [
        {"crop": "Chilli", "condition": "Thrips"},
        {"crop": "Rice", "condition": "Blast"},
        {"crop": "Mango", "condition": "Anthracnose"},
    ]
    predictions = ["Chilli::Thrips", "Chilli::Thrips", "Chilli::Thrips"]
    classes = ["Chilli::Thrips", "Rice::Blast"]

    report = summarize_external_predictions(rows, predictions, classes)

    assert report["images"] == 3
    assert report["supported_label_images"] == 2
    assert report["unsupported_label_images"] == 1
    assert report["supported_label_coverage"] == pytest.approx(2 / 3)
    assert report["accuracy_on_supported_labels"] == pytest.approx(0.5)
    assert report["overall_accuracy"] == pytest.approx(1 / 3)
    assert report["unsupported_true_labels"] == {"Mango::Anthracnose": 1}


def test_unsupported_examples_count_as_false_positives_for_predicted_class():
    rows = [
        {"crop": "Chilli", "condition": "Thrips"},
        {"crop": "Mango", "condition": "Anthracnose"},
    ]
    predictions = ["Chilli::Thrips", "Chilli::Thrips"]

    report = summarize_external_predictions(
        rows, predictions, ["Chilli::Thrips", "Rice::Blast"]
    )

    assert report["per_class"]["Chilli::Thrips"]["support"] == 1
    assert report["per_class"]["Chilli::Thrips"]["predicted"] == 2
    assert report["per_class"]["Chilli::Thrips"]["precision"] == pytest.approx(0.5)


def test_external_report_handles_no_supported_labels_without_fake_accuracy():
    rows = [{"crop": "Mango", "condition": "Anthracnose"}]
    report = summarize_external_predictions(
        rows, ["Rice::Blast"], ["Rice::Blast"]
    )

    assert report["supported_label_coverage"] == 0
    assert report["accuracy_on_supported_labels"] is None
    assert report["macro_f1_on_supported_classes"] is None
    assert report["overall_accuracy"] == 0


def test_rejects_prediction_count_mismatch():
    with pytest.raises(ValueError, match="Prediction count"):
        summarize_external_predictions(
            [{"crop": "Rice", "condition": "Blast"}],
            [],
            ["Rice::Blast"],
        )


def test_rejects_predictions_outside_checkpoint_label_space():
    with pytest.raises(ValueError, match="match a class"):
        summarize_external_predictions(
            [{"crop": "Rice", "condition": "Blast"}],
            ["Unknown::Disease"],
            ["Rice::Blast"],
        )
