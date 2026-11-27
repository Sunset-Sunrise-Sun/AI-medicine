"""Download the NEMAR nm000114 eyes-closed (EC) subset.

Only files for task ``eyesClosed`` are fetched (EDF signal + BIDS sidecars),
plus the dataset-level metadata files. Resumable: files whose local size
already matches the manifest are skipped.

Usage
-----
    python scripts/eeg/download_nemar_ec.py [--out DIR] [--workers N]

Output layout (mirrors the NEMAR/BIDS tree)::

    <out>/nm000114/v1.0.0/sub-XX/eeg/sub-XX_task-eyesClosed_eeg.edf
    <out>/nm000114/v1.0.0/sub-XX/eeg/sub-XX_task-eyesClosed_channels.tsv
    <out>/nm000114/v1.0.0/sub-XX/eeg/sub-XX_task-eyesClosed_eeg.json
    <out>/nm000114/v1.0.0/sub-XX/eeg/sub-XX_task-eyesClosed_events.tsv
    <out>/nm000114/v1.0.0/participants.tsv
    <out>/nm000114/v1.0.0/manifest.json
    ...
    <out>/download_provenance.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

DATASET_ID = "nm000114"
VERSION = "v1.0.0"
BASE_URL = f"https://data.nemar.org/{DATASET_ID}/{VERSION}"
DOI = "10.82901/nemar.nm000114"
LICENSE = "CC-BY-4.0"
TASK = "eyesClosed"
TOP_LEVEL_FILES = (
    "dataset_description.json",
    "participants.tsv",
    "README.md",
    "CHANGES",
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "data" / "eeg" / "raw"


def _get(url: str, timeout: int = 180) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "AI-medicine-research/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _download_one(entry: dict, dest_root: Path, retries: int = 4) -> dict:
    rel = entry["path"]
    dest = dest_root / rel
    expect = int(entry["size"])
    if dest.exists() and dest.stat().st_size == expect:
        return {"path": rel, "size": expect, "status": "skipped", "sha1": None}
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"{BASE_URL}/{rel}"
    last_err = ""
    for attempt in range(1, retries + 1):
        try:
            data = _get(url)
            if len(data) != expect:
                raise IOError(f"size mismatch: got {len(data)} expected {expect}")
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
            sha1 = hashlib.sha1(data).hexdigest()
            if entry.get("checksum_algorithm") == "git" and entry.get("checksum"):
                if sha1 != entry["checksum"]:
                    # git blob hash includes a header; compare using git blob sha1
                    hdr = f"blob {len(data)}\0".encode()
                    git_sha1 = hashlib.sha1(hdr + data).hexdigest()
                    if git_sha1 != entry["checksum"]:
                        raise IOError(
                            f"checksum mismatch: {git_sha1} != {entry['checksum']}"
                        )
            return {"path": rel, "size": expect, "status": "downloaded", "sha1": sha1}
        except Exception as exc:  # noqa: BLE001 - retried below
            last_err = f"{type(exc).__name__}: {exc}"
            time.sleep(2.0 * attempt)
    return {"path": rel, "size": expect, "status": "failed", "error": last_err}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args(argv)

    out_root = Path(args.out)
    ver_root = out_root / f"{DATASET_ID}" / VERSION
    ver_root.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] fetching manifest for {DATASET_ID} {VERSION} ...", flush=True)
    manifest_bytes = _get(f"{BASE_URL}/manifest.json")
    (ver_root / "manifest.json").write_bytes(manifest_bytes)
    manifest = json.loads(manifest_bytes)

    selected = []
    for entry in manifest:
        rel = entry["path"]
        if rel in TOP_LEVEL_FILES:
            selected.append(entry)
        elif f"task-{TASK}" in rel:
            selected.append(entry)
    n_edf = sum(1 for e in selected if e["path"].endswith(".edf"))
    total_mb = sum(e["size"] for e in selected) / 1e6
    print(f"[2/4] selected {len(selected)} files ({n_edf} EDF, {total_mb:.1f} MB)", flush=True)

    results: list[dict] = []
    started = datetime.now(timezone.utc).isoformat()
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(_download_one, e, ver_root): e for e in selected}
        done = 0
        for fut in as_completed(futures):
            done += 1
            res = fut.result()
            results.append(res)
            if res["status"] == "failed":
                print(f"  [{done}/{len(selected)}] FAILED {res['path']}: {res.get('error')}",
                      flush=True)
            elif done % 10 == 0 or res["status"] == "downloaded" and done <= 3:
                print(f"  [{done}/{len(selected)}] {res['status']} {res['path']}", flush=True)

    failed = [r for r in results if r["status"] == "failed"]
    provenance = {
        "dataset_id": DATASET_ID,
        "version": VERSION,
        "doi": DOI,
        "license": LICENSE,
        "cited_as": (
            "Mumtaz, W., Xia, L., Ali, S. S. A., Yasin, M. A. M., Hussain, M., & "
            "Malik, A. S. (2026). MDD Patients and Healthy Controls EEG Data "
            "(Version v1.0.0) [Data set]. NEMAR. https://doi.org/10.82901/nemar.nm000114"
        ),
        "source_url": BASE_URL + "/",
        "task_filter": TASK,
        "download_started_utc": started,
        "download_finished_utc": datetime.now(timezone.utc).isoformat(),
        "file_count": len(results),
        "edf_count": n_edf,
        "total_bytes": sum(r["size"] for r in results if r["status"] != "failed"),
        "failed": failed,
        "files": sorted(results, key=lambda r: r["path"]),
    }
    (out_root / "download_provenance.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[3/4] wrote {out_root / 'download_provenance.json'}", flush=True)
    if failed:
        print(f"[4/4] FAILED {len(failed)} file(s); rerun to retry", flush=True)
        return 1
    print("[4/4] all files present and verified", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
