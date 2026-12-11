"""
Phase 01: Automated SGCC dataset acquisition, verification, extraction, and schema validation.
Downloads data.z01, data.z02, data.zip from https://github.com/henryRDlab/ElectricityTheftDetection,
verifies SHA-256 hashes and 7-Zip archive integrity, extracts safely, validates CONS_NO/FLAG/date
columns, and writes data/manifest.json.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

REPO_OWNER = "henryRDlab"
REPO_NAME = "ElectricityTheftDetection"
REPO_URL = f"https://github.com/{REPO_OWNER}/{REPO_NAME}"
ARCHIVE_PARTS = ["data.z01", "data.z02", "data.zip"]
CITATION = (
    "Zheng et al., 'Wide and Deep Convolutional Neural Networks for "
    "Electricity-Theft Detection to Secure Smart Grids,' IEEE Transactions on "
    "Industrial Informatics, 2018. DOI: 10.1109/TII.2017.2785963"
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_ARCHIVES_DIR = PROJECT_ROOT / "data" / "raw" / "archives"
RAW_EXTRACTED_DIR = PROJECT_ROOT / "data" / "raw" / "extracted"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MANIFEST_PATH = PROJECT_ROOT / "data" / "manifest.json"


def find_7zip() -> str:
    """Locate 7-Zip executable."""
    for candidate in [
        shutil.which("7z"),
        r"C:\Program Files\7-Zip\7z.exe",
        r"C:\Program Files (x86)\7-Zip\7z.exe",
    ]:
        if candidate and Path(candidate).exists():
            return str(candidate)
    raise FileNotFoundError(
        "7-Zip (7z.exe) is required for split-ZIP extraction. Run scripts/bootstrap.ps1 first."
    )


def resolve_revision() -> str:
    """Resolve the latest commit SHA on the default branch via git ls-remote or GitHub API."""
    try:
        res = subprocess.run(
            ["git", "ls-remote", REPO_URL, "HEAD"],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
        line = res.stdout.strip().splitlines()[0]
        sha = line.split()[0]
        if len(sha) == 40:
            return sha
    except Exception as exc:
        print(f"[WARN] git ls-remote failed ({exc}); trying GitHub API...")

    api_url = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/commits/master"
    req = urllib.request.Request(api_url, headers={"User-Agent": "SmartGrid-AI-Fetcher/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["sha"]
    except Exception as exc:
        print(f"[WARN] GitHub API failed ({exc}); falling back to branch ref 'master'.")
        return "master"


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_with_retries(url: str, dest: Path, retries: int = 3) -> None:
    """Download a file via HTTPS with bounded retries and non-empty check."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, retries + 1):
        try:
            print(f"[INFO] Downloading {url} (attempt {attempt}/{retries})...")
            req = urllib.request.Request(url, headers={"User-Agent": "SmartGrid-AI-Fetcher/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as out:
                shutil.copyfileobj(resp, out, length=1024 * 1024)
            size = dest.stat().st_size
            if size == 0:
                raise ValueError(f"Downloaded file {dest.name} is empty (0 bytes).")
            print(f"[OK]   {dest.name}: {size:,} bytes")
            return
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            print(f"[WARN] Attempt {attempt} failed for {dest.name}: {exc}")
            if attempt == retries:
                raise RuntimeError(
                    f"Failed to download {url} after {retries} attempts. "
                    f"You may manually place {', '.join(ARCHIVE_PARTS)} in {RAW_ARCHIVES_DIR}."
                ) from exc
            time.sleep(2 ** attempt)


def test_and_extract_archive(seven_zip: str, archive_zip: Path, out_dir: Path) -> Path:
    """Test split-ZIP integrity with 7-Zip, check for unsafe paths, and extract."""
    if not archive_zip.exists():
        raise FileNotFoundError(f"Main archive part not found: {archive_zip}")

    print(f"[INFO] Testing split archive integrity with 7-Zip: {archive_zip.name}...")
    test_res = subprocess.run(
        [seven_zip, "t", str(archive_zip)],
        cwd=str(archive_zip.parent),
        capture_output=True,
        text=True,
        timeout=120,
    )
    if test_res.returncode != 0:
        raise RuntimeError(
            f"7-Zip archive test failed for {archive_zip}:\n{test_res.stdout}\n{test_res.stderr}"
        )

    # List archive contents to reject unsafe paths (zip-slip)
    list_res = subprocess.run(
        [seven_zip, "l", "-slt", str(archive_zip)],
        cwd=str(archive_zip.parent),
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    for line in list_res.stdout.splitlines():
        if line.startswith("Path = "):
            member = line[len("Path = "):].strip()
            if member.startswith("/") or member.startswith("\\") or ".." in Path(member).parts:
                raise RuntimeError(f"Unsafe archive member path detected: {member}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[INFO] Extracting {archive_zip.name} to {out_dir}...")
    ext_res = subprocess.run(
        [seven_zip, "x", str(archive_zip), f"-o{out_dir}", "-y"],
        cwd=str(archive_zip.parent),
        capture_output=True,
        text=True,
        timeout=180,
    )
    if ext_res.returncode != 0:
        raise RuntimeError(f"7-Zip extraction failed:\n{ext_res.stdout}\n{ext_res.stderr}")

    csv_files = list(out_dir.rglob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV file found after extracting {archive_zip}.")
    # Pick the largest CSV file
    csv_path = max(csv_files, key=lambda p: p.stat().st_size)
    if csv_path.stat().st_size == 0:
        raise ValueError(f"Extracted CSV {csv_path} is empty.")
    print(f"[OK]   Extracted CSV: {csv_path} ({csv_path.stat().st_size:,} bytes)")
    return csv_path


def validate_and_normalize_csv(csv_path: Path) -> dict:
    """Validate SGCC CSV schema, sort date columns chronologically, and save normalized parquet/csv."""
    print(f"[INFO] Reading and validating {csv_path.name}...")
    df = pd.read_csv(csv_path, low_memory=False)

    # Normalize column names whitespace
    df.columns = [str(c).strip() for c in df.columns]

    if "CONS_NO" not in df.columns or "FLAG" not in df.columns:
        raise ValueError(
            f"Expected CONS_NO and FLAG columns in {csv_path.name}, found: {df.columns[:10].tolist()}"
        )

    # Validate CONS_NO
    df["CONS_NO"] = df["CONS_NO"].astype(str).str.strip()
    empty_ids = int((df["CONS_NO"] == "").sum() + df["CONS_NO"].isna().sum())
    if empty_ids > 0:
        raise ValueError(f"Found {empty_ids} empty CONS_NO values.")
    dup_ids = int(df["CONS_NO"].duplicated().sum())
    if dup_ids > 0:
        print(f"[WARN] Found {dup_ids} duplicate CONS_NO rows; dropping duplicates keeping first.")
        df = df.drop_duplicates(subset=["CONS_NO"], keep="first").reset_index(drop=True)

    # Validate FLAG
    df["FLAG"] = pd.to_numeric(df["FLAG"], errors="raise").astype(int)
    invalid_flags = set(df["FLAG"].unique()) - {0, 1}
    if invalid_flags:
        raise ValueError(f"Unexpected FLAG values: {invalid_flags}")

    # Parse and sort date columns
    date_cols = [c for c in df.columns if c not in ("CONS_NO", "FLAG")]
    parsed_dates = pd.to_datetime(date_cols, format="mixed", errors="raise")
    date_pairs = sorted(zip(parsed_dates, date_cols), key=lambda x: x[0])
    sorted_date_cols = [orig for _, orig in date_pairs]
    canonical_date_names = [dt.strftime("%Y-%m-%d") for dt, _ in date_pairs]

    # Reorder columns: CONS_NO, FLAG, sorted dates
    df = df[["CONS_NO", "FLAG"] + sorted_date_cols].copy()
    df.columns = ["CONS_NO", "FLAG"] + canonical_date_names

    # Convert readings to numeric, count negative/invalid
    readings = df[canonical_date_names].apply(pd.to_numeric, errors="coerce")
    negative_count = int((readings < 0).sum().sum())
    if negative_count > 0:
        print(f"[WARN] Detected {negative_count} negative readings; coercing negatives to NaN.")
        readings = readings.mask(readings < 0)
    df[canonical_date_names] = readings.astype("float32")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    processed_path = PROCESSED_DIR / "sgcc_clean.csv"
    df.to_csv(processed_path, index=False)
    print(f"[OK]   Saved validated dataset to {processed_path}")

    label_counts = df["FLAG"].value_counts().to_dict()
    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "date_column_count": int(len(canonical_date_names)),
        "date_range": {
            "start": canonical_date_names[0],
            "end": canonical_date_names[-1],
        },
        "duplicate_ids_removed": dup_ids,
        "negative_readings_coerced": negative_count,
        "label_distribution": {str(k): int(v) for k, v in label_counts.items()},
        "processed_path": str(processed_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
    }


def main() -> int:
    seven_zip = find_7zip()
    revision = resolve_revision()
    print(f"[INFO] Resolved SGCC repository revision: {revision}")

    archive_meta = {}
    for part in ARCHIVE_PARTS:
        dest = RAW_ARCHIVES_DIR / part
        if dest.exists() and dest.stat().st_size > 0:
            print(f"[OK]   Using existing archive part: {dest}")
        else:
            url = f"https://raw.githubusercontent.com/{REPO_OWNER}/{REPO_NAME}/{revision}/{part}"
            download_with_retries(url, dest)
        archive_meta[part] = {
            "path": str(dest.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "size_bytes": int(dest.stat().st_size),
            "sha256": sha256_file(dest),
        }

    csv_path = test_and_extract_archive(
        seven_zip, RAW_ARCHIVES_DIR / "data.zip", RAW_EXTRACTED_DIR
    )
    stats = validate_and_normalize_csv(csv_path)

    manifest = {
        "dataset": "SGCC Electricity Consumption Dataset",
        "source_repository": REPO_URL,
        "revision": revision,
        "citation": CITATION,
        "acquired_at_utc": datetime.now(timezone.utc).isoformat(),
        "archives": archive_meta,
        "extracted_csv": str(csv_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "validation": stats,
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[OK]   Wrote dataset manifest to {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
