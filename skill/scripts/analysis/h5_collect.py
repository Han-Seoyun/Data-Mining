"""Download and checksum the fixed GEO inputs used by the H5 validation.

This is the only networked step. ``h5_analyze.py`` reads the downloaded gzip
files and can be rerun fully offline.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "h5"
SOURCES = {
    "hgnc_complete_set.txt": (
        "https://storage.googleapis.com/public-download-files/hgnc/tsv/tsv/"
        "hgnc_complete_set.txt"
    ),
    "GSE53987_series_matrix.txt.gz": (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE53nnn/GSE53987/matrix/"
        "GSE53987_series_matrix.txt.gz"
    ),
    "GPL570.annot.gz": (
        "https://ftp.ncbi.nlm.nih.gov/geo/platforms/GPLnnn/GPL570/annot/"
        "GPL570.annot.gz"
    ),
    "GSE251778_Mokhtari_rna_counts.csv.gz": (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE251nnn/GSE251778/suppl/"
        "GSE251778_Mokhtari_rna_counts.csv.gz"
    ),
    "GSE251778-GPL20301_series_matrix.txt.gz": (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE251nnn/GSE251778/matrix/"
        "GSE251778-GPL20301_series_matrix.txt.gz"
    ),
    "GSE251778-GPL24676_series_matrix.txt.gz": (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE251nnn/GSE251778/matrix/"
        "GSE251778-GPL24676_series_matrix.txt.gz"
    ),
}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def download(url: str, destination: Path, force: bool) -> None:
    if destination.exists() and not force:
        return
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "h5-reproducibility/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as out:
        while block := response.read(1024 * 1024):
            out.write(block)
    temporary.replace(destination)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Replace existing downloads")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    for name, url in SOURCES.items():
        path = OUT / name
        download(url, path, args.force)
        rows.append({
            "file": name,
            "source_url": url,
            "retrieved_utc": retrieved,
            "bytes": path.stat().st_size,
            "sha256": digest(path),
            "role": "raw GEO download; analysis input",
        })
    with (OUT / "h5_sources.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"downloaded_or_verified={len(rows)}; manifest={OUT / 'h5_sources.csv'}")


if __name__ == "__main__":
    main()
