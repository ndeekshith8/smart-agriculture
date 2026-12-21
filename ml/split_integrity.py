from __future__ import annotations

from collections.abc import Iterable, Mapping


class SplitIntegrityError(ValueError):
    """Raised when related or identical images cross dataset splits."""


def validate_split_integrity(rows: Iterable[Mapping[str, str]]) -> None:
    """Reject source groups or exact image hashes appearing in multiple splits."""
    group_splits: dict[tuple[str, str], str] = {}
    hash_splits: dict[str, str] = {}

    for index, row in enumerate(rows, start=2):
        split = (row.get("split") or "").strip()
        source_id = (row.get("source_id") or "").strip()
        group_id = (row.get("group_id") or "").strip()
        image_hash = (row.get("sha256") or "").strip().lower()

        if not split:
            raise SplitIntegrityError(f"Row {index}: split is empty.")
        if source_id and group_id:
            key = (source_id, group_id)
            previous = group_splits.setdefault(key, split)
            if previous != split:
                raise SplitIntegrityError(
                    f"Row {index}: source group '{source_id}/{group_id}' appears "
                    f"in both '{previous}' and '{split}' splits."
                )
        if image_hash:
            previous = hash_splits.setdefault(image_hash, split)
            if previous != split:
                raise SplitIntegrityError(
                    f"Row {index}: exact image hash appears in both "
                    f"'{previous}' and '{split}' splits."
                )
