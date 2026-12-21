from __future__ import annotations

import pytest

from ml.split_integrity import SplitIntegrityError, validate_split_integrity


def row(split: str, *, source: str = "source-a", group: str = "group-a", sha: str = "abc"):
    return {"split": split, "source_id": source, "group_id": group, "sha256": sha}


def test_accepts_groups_and_hashes_confined_to_each_split():
    validate_split_integrity([
        row("train", group="plant-1", sha="a1"),
        row("train", group="plant-1", sha="a2"),
        row("val", group="plant-2", sha="b1"),
        row("test", group="plant-3", sha="c1"),
    ])


def test_rejects_source_group_crossing_splits():
    with pytest.raises(SplitIntegrityError, match="source group"):
        validate_split_integrity([
            row("train", group="same-plant", sha="a1"),
            row("val", group="same-plant", sha="a2"),
        ])


def test_rejects_exact_hash_crossing_splits_even_when_group_ids_differ():
    with pytest.raises(SplitIntegrityError, match="exact image hash"):
        validate_split_integrity([
            row("train", group="plant-1", sha="same-hash"),
            row("test", group="plant-2", sha="same-hash"),
        ])


def test_group_ids_are_scoped_to_source():
    validate_split_integrity([
        row("train", source="source-a", group="id-1", sha="a"),
        row("test", source="source-b", group="id-1", sha="b"),
    ])


def test_rejects_empty_split():
    with pytest.raises(SplitIntegrityError, match="split is empty"):
        validate_split_integrity([{"split": "", "source_id": "s", "group_id": "g", "sha256": "a"}])
