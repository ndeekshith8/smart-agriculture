from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


class AbstentionAuditError(ValueError):
    """Raised when evaluation records are missing or invalid."""


def evaluate_thresholds(
    records: list[dict[str, str]], thresholds: list[float]
) -> dict[str, object]:
    if not records:
        raise AbstentionAuditError("Evaluation CSV contains no records.")
    known = [row for row in records if row["is_ood"].lower() in {"false", "0", "no"}]
    unknown = [row for row in records if row["is_ood"].lower() in {"true", "1", "yes"}]
    if not known or not unknown:
        raise AbstentionAuditError("Evaluation requires both known-crop and OOD examples.")

    results = []
    for threshold in thresholds:
        if not 0 <= threshold <= 1:
            raise AbstentionAuditError("Confidence thresholds must be between 0 and 1.")
        accepted_known = [row for row in known if float(row["confidence"]) >= threshold]
        accepted_ood = [row for row in unknown if float(row["confidence"]) >= threshold]
        correct = sum(row["predicted_label"] == row["true_label"] for row in accepted_known)
        results.append({
            "threshold": threshold,
            "known_examples": len(known),
            "known_accepted": len(accepted_known),
            "known_coverage": round(len(accepted_known) / len(known), 4),
            "selective_accuracy": round(correct / len(accepted_known), 4) if accepted_known else None,
            "ood_examples": len(unknown),
            "ood_accepted": len(accepted_ood),
            "ood_false_accept_rate": round(len(accepted_ood) / len(unknown), 4),
        })
    return {
        "records": len(records),
        "known_examples": len(known),
        "ood_examples": len(unknown),
        "threshold_results": results,
        "interpretation": (
            "This report measures a supplied model's confidence-based abstention on "
            "the provided labelled evaluation set. It does not calibrate confidence, "
            "prove performance on unseen farms, or select a production threshold. "
            "Choose thresholds only on a dedicated validation set, then report "
            "final metrics once on an independent test set."
        ),
    }


def load_records(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"true_label", "predicted_label", "confidence", "is_ood"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            missing = sorted(required - set(reader.fieldnames or []))
            raise AbstentionAuditError(f"CSV is missing required columns: {', '.join(missing)}")
        records = list(reader)
    for index, row in enumerate(records, start=2):
        if row["is_ood"].lower() not in {"true", "false", "1", "0", "yes", "no"}:
            raise AbstentionAuditError(f"Line {index}: is_ood must be true/false.")
        try:
            confidence = float(row["confidence"])
        except (TypeError, ValueError) as exc:
            raise AbstentionAuditError(f"Line {index}: confidence must be numeric.") from exc
        if not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise AbstentionAuditError(f"Line {index}: confidence must be between 0 and 1.")
        if not row["true_label"].strip() or not row["predicted_label"].strip():
            raise AbstentionAuditError(f"Line {index}: labels cannot be empty.")
    return records


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Measure confidence-threshold coverage and OOD false acceptance."
    )
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--thresholds", default="0.50,0.60,0.70,0.80,0.90,0.95",
        help="Comma-separated confidence thresholds between 0 and 1.",
    )
    args = parser.parse_args()
    try:
        thresholds = [float(value.strip()) for value in args.thresholds.split(",")]
        report = evaluate_thresholds(load_records(args.predictions), thresholds)
    except (AbstentionAuditError, ValueError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Evaluated {report['records']} predictions across {len(thresholds)} thresholds.")
    print(f"Abstention report: {args.output}")


if __name__ == "__main__":
    main()
