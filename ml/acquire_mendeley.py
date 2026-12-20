#!/usr/bin/env python3
"""Acquire public Mendeley Data ZIP archives and produce a safe intake inventory.

This script does not extract archives, alter source files, create labels, or train a model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

SOURCES = [
    {"id": "ymt8k9bjkn", "version": 3, "name": "chilli_krishna_basin", "license": "CC BY 4.0"},
    {"id": "fwcj7stb8r", "version": 2, "name": "rice_leaf_disease_samples", "license": "CC BY 4.0"},
    {"id": "t9hgvk2h9p", "version": 1, "name": "cotton_leaf_disease", "license": "CC BY 4.0"},
    {"id": "jtttfbx342", "version": 2, "name": "turmeric_leaf_disease", "license": "CC BY 4.0"},
]
MAX_TOTAL_BYTES = 2_000_000_000
MAX_MEMBER_BYTES = 100_000_000
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def request_json(url: str) -> dict:
    headers = {"Accept": "application/json", "User-Agent": "SmartAgricultureDatasetIntake/1.0"}
    token = os.environ.get("MENDELEY_ACCESS_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download_archive(source: dict, output: Path) -> dict:
    dataset_id, version = source["id"], source["version"]
    metadata_url = f"https://api.data.mendeley.com/datasets/{dataset_id}/zip?version={version}"
    deadline = time.time() + 15 * 60
    metadata = {}
    while time.time() < deadline:
        try:
            metadata = request_json(metadata_url)
        except urllib.error.HTTPError as error:
            if error.code == 401:
                raise RuntimeError("Mendeley API returned HTTP 401. Add a Mendeley API bearer token as the MENDELEY_ACCESS_TOKEN repository secret, or supply the archives manually; no files were downloaded.") from error
            raise
        status = str(metadata.get("status", "")).upper()
        download_url = metadata.get("url")
        if download_url:
            break
        if status in {"FAILED", "ERROR"}:
            raise RuntimeError(f"{source['name']}: Mendeley archive preparation status={status}")
        time.sleep(15)
    else:
        raise TimeoutError(f"{source['name']}: timed out waiting for Mendeley archive URL")

    parsed = urllib.parse.urlparse(download_url)
    if parsed.scheme != "https":
        raise RuntimeError(f"{source['name']}: refusing non-HTTPS download URL")
    headers = {"User-Agent": "SmartAgricultureDatasetIntake/1.0"}
    token = os.environ.get("MENDELEY_ACCESS_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(download_url, headers=headers)
    target = output / f"{source['name']}_v{version}.zip"
    total = 0
    with urllib.request.urlopen(req, timeout=120) as response, target.open("wb") as sink:
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            total += len(block)
            if total > MAX_TOTAL_BYTES:
                raise RuntimeError(f"{source['name']}: archive exceeds size safety limit")
            sink.write(block)
    if not zipfile.is_zipfile(target):
        target.unlink(missing_ok=True)
        raise RuntimeError(f"{source['name']}: downloaded response is not a ZIP archive")
    return {"archive": target.name, "bytes": total, "sha256": sha256(target), "metadata_status": metadata.get("status")}


def inspect_zip(path: Path) -> dict:
    images = 0
    total_uncompressed = 0
    unsafe_paths = []
    oversized_members = []
    extensions: dict[str, int] = {}
    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            name = item.filename.replace("\\", "/")
            parts = Path(name).parts
            if name.startswith("/") or ".." in parts:
                unsafe_paths.append(name)
            if item.file_size > MAX_MEMBER_BYTES:
                oversized_members.append({"path": name, "bytes": item.file_size})
            total_uncompressed += item.file_size
            suffix = Path(name).suffix.lower()
            if suffix in IMAGE_SUFFIXES:
                images += 1
                extensions[suffix] = extensions.get(suffix, 0) + 1
    return {
        "image_file_count_by_extension": extensions,
        "image_file_count": images,
        "zip_member_count": len(zipfile.ZipFile(path).infolist()),
        "uncompressed_bytes": total_uncompressed,
        "unsafe_paths": unsafe_paths,
        "oversized_members": oversized_members,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "notice": "Acquisition inventory only. Archives are not extracted and no training is performed.",
        "sources": [],
    }
    for source in SOURCES:
        print(f"Acquiring {source['name']} ({source['id']} v{source['version']})", flush=True)
        acquired = download_archive(source, args.output_dir)
        inventory = inspect_zip(args.output_dir / acquired["archive"])
        report["sources"].append({**source, **acquired, **inventory})
        print(json.dumps(report["sources"][-1], indent=2), flush=True)
    report_path = args.output_dir / "acquisition_audit.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {report_path}", flush=True)
    if any(item["unsafe_paths"] or item["oversized_members"] for item in report["sources"]):
        print("Archive safety flags detected; do not extract or train.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
