"""Build the auditable EEG dataset manifest for NEMAR nm000114 (eyes-closed).

Run after ``download_nemar_ec.py``::

    python -m scripts.eeg.build_manifest

Two passes:

1. *Technical pass* — read every EDF header, file size, sha1 and duration.
   Detect exact duplicate recordings (identical sha1 across different subject
   IDs) and near-duplicates (identical size + channel count + duration but
   different bytes).  One member of each exact-duplicate group is kept and the
   rest are flagged ``is_duplicate_excluded=1``; they never enter the model.
2. *Signal pass* — preprocess the kept recordings, extract the 76 relative
   band-power features and record per-subject quality metrics.

Outputs under ``data/eeg/processed/``:

* ``manifest.csv``      one row per subject (technical metadata + QC + dedupe flag)
* ``features.npz``      feature matrix for unique, usable subjects only
* ``per_subject.json``  per-subject quality and global band powers
* ``audit.json``        counts, label x channel-config crosstab, duplicates,
                        format-effect comparison, descriptive statistics
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import stats

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from src.eeg.edf import SCALP_10_20, read_header  # noqa: E402
from src.eeg.features import BAND_ORDER, extract_features  # noqa: E402
from src.eeg.preprocess import PREPROCESS_CONFIG, load_archive_label, preprocess_edf  # noqa: E402

RAW_DIR = REPO_ROOT / "data" / "eeg" / "raw" / "nm000114" / "v1.0.0"
OUT_DIR = REPO_ROOT / "data" / "eeg" / "processed"
TASK_TAG = "task-eyesClosed"


def sha1_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha1()
    with path.open("rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def discover_subjects() -> dict[str, Path]:
    found: dict[str, Path] = {}
    for sub_dir in sorted(RAW_DIR.glob("sub-*")):
        edfs = sorted(sub_dir.glob(f"eeg/*{TASK_TAG}*.edf"))
        if not edfs:
            continue
        if len(edfs) > 1:
            raise SystemExit(f"{sub_dir.name}: multiple EC recordings {edfs}")
        found[sub_dir.name] = edfs[0]
    return found


def subject_sort_key(sid: str) -> tuple[int, int]:
    prefix = 0 if sid.startswith("sub-HS") else 1
    digits = "".join(ch for ch in sid if ch.isdigit())
    return (prefix, int(digits) if digits else 0)


def technical_pass(subjects: dict[str, Path]) -> list[dict]:
    rows: list[dict] = []
    for sid, path in sorted(subjects.items(), key=lambda kv: subject_sort_key(kv[0])):
        label = load_archive_label(sid)
        header = read_header(path)
        rows.append(
            {
                "subject_id": sid,
                "archive_label": label,
                "edf_relpath": path.relative_to(RAW_DIR).as_posix(),
                "file_size_bytes": header.file_size,
                "bytes_per_sec": round(header.file_size / header.duration_sec, 2)
                if header.duration_sec
                else "",
                "n_channels_raw": header.n_signal_channels,
                "n_channels_total": header.n_channels,
                "sfreq": header.sfreq,
                "duration_sec": round(header.duration_sec, 3),
                "header_layout": header.header_layout,
                "sha1": sha1_file(path),
            }
        )
    return rows


def mark_duplicates(rows: list[dict]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        groups[row["sha1"]].append(row["subject_id"])
    exact = {sha: sids for sha, sids in groups.items() if len(sids) > 1}

    keep_for_sha: dict[str, str] = {}
    for sha, sids in exact.items():
        ordered = sorted(sids, key=subject_sort_key)
        keep_for_sha[sha] = ordered[0]
        for sid in ordered[1:]:
            for row in rows:
                if row["subject_id"] == sid:
                    row["duplicate_of"] = ordered[0]
                    row["is_duplicate_excluded"] = 1
    for row in rows:
        row.setdefault("duplicate_of", "")
        row.setdefault("is_duplicate_excluded", 0)
    return exact


def near_duplicates(rows: list[dict]) -> list[list[str]]:
    """Same size + channel count + duration but different sha1: re-exports."""
    groups: dict[tuple, list[str]] = defaultdict(list)
    for row in rows:
        key = (row["file_size_bytes"], row["n_channels_raw"], round(row["duration_sec"], 3))
        groups[key].append(row["subject_id"])
    return [sorted(v) for v in groups.values() if len(v) > 1]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    subjects = discover_subjects()
    participants_tsv = RAW_DIR / "participants.tsv"
    all_subjects: list[str] = []
    if participants_tsv.exists():
        lines = participants_tsv.read_text(encoding="utf-8").splitlines()
        all_subjects = [line.split("\t")[0].strip() for line in lines[1:] if line.strip()]

    print(f"[1/5] {len(subjects)} subjects with an eyesClosed EDF "
          f"({len(all_subjects)} in participants.tsv)", flush=True)
    rows = technical_pass(subjects)
    exact = mark_duplicates(rows)
    near = near_duplicates(rows)
    excluded = [r["subject_id"] for r in rows if r["is_duplicate_excluded"] == 1]
    print(f"[2/5] exact duplicate groups: {exact}", flush=True)
    print(f"      excluded as duplicates: {excluded}", flush=True)
    print(f"      near-duplicate (same size/channels/duration): {near or 'none'}",
          flush=True)

    per_subject: dict[str, dict] = {}
    features: list[np.ndarray] = []
    feat_subjects: list[str] = []
    feat_labels: list[str] = []
    feature_names: list[str] | None = None
    failures: list[dict] = []

    for i, row in enumerate(rows, 1):
        sid = row["subject_id"]
        if row["is_duplicate_excluded"]:
            per_subject[sid] = {
                "archive_label": row["archive_label"],
                "usable_for_model": False,
                "reason": f"exact duplicate of {row['duplicate_of']}",
            }
            row.update(n_scalp_available="", n_good_channels="", n_epochs_total="",
                       n_epochs_clean="", artifact_fraction="", ok=0,
                       reason=f"exact duplicate of {row['duplicate_of']}")
            continue
        path = RAW_DIR / row["edf_relpath"]
        try:
            rec = preprocess_edf(path, sid, row["archive_label"])
        except Exception as exc:  # noqa: BLE001 - audited
            failures.append({"subject_id": sid, "reason": f"{type(exc).__name__}: {exc}"})
            row.update(n_scalp_available="", n_good_channels="", n_epochs_total="",
                       n_epochs_clean="", artifact_fraction="", ok=0, reason=str(exc))
            per_subject[sid] = {"archive_label": row["archive_label"],
                                "usable_for_model": False, "reason": str(exc)}
            continue

        row.update(
            n_scalp_available=rec.n_scalp_channels_available,
            n_good_channels=len(rec.good_channels),
            n_epochs_total=rec.n_epochs_total,
            n_epochs_clean=rec.n_epochs_clean,
            artifact_fraction="" if np.isnan(rec.artifact_fraction)
            else round(rec.artifact_fraction, 4),
            ok=int(rec.ok),
            reason=rec.reason,
        )
        entry = {
            "archive_label": row["archive_label"],
            "n_channels_raw": row["n_channels_raw"],
            "duration_sec": row["duration_sec"],
            "file_size_bytes": row["file_size_bytes"],
            "n_good_channels": len(rec.good_channels),
            "bad_channels": rec.bad_channels,
            "n_epochs_clean": rec.n_epochs_clean,
            "artifact_fraction": row["artifact_fraction"],
            "usable_for_model": bool(rec.ok),
            "reason": rec.reason,
        }
        if rec.ok:
            feats = extract_features(rec)
            if feature_names is None:
                feature_names = feats["feature_names"]
            assert feats["feature_names"] == feature_names
            features.append(feats["vector"])
            feat_subjects.append(sid)
            feat_labels.append(row["archive_label"])
            entry.update(
                global_relative_power=feats["global_relative_power"],
                global_absolute_power_uv2=feats["global_absolute_power_uv2"],
                imputed_channels=feats["imputed_channels"],
                n_epochs_used=feats["n_epochs_used"],
            )
        else:
            failures.append({"subject_id": sid, "reason": rec.reason})
        per_subject[sid] = entry
        if i % 10 == 0:
            print(f"      [{i}/{len(rows)}] signal pass", flush=True)

    # ---------------- manifest.csv ----------------
    fieldnames = [
        "subject_id", "archive_label", "edf_relpath", "file_size_bytes", "bytes_per_sec",
        "n_channels_raw", "n_channels_total", "sfreq", "duration_sec", "header_layout",
        "n_scalp_available", "n_good_channels", "n_epochs_total", "n_epochs_clean",
        "artifact_fraction", "ok", "reason", "duplicate_of", "is_duplicate_excluded", "sha1",
    ]
    with (OUT_DIR / "manifest.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # ---------------- features.npz (unique + usable only) ----------------
    X = np.vstack(features) if features else np.empty((0, 0))
    np.savez_compressed(
        OUT_DIR / "features.npz",
        X=X,
        subject_ids=np.array(feat_subjects),
        labels=np.array(feat_labels),
        feature_names=np.array(feature_names or []),
    )
    print(f"[3/5] feature matrix {X.shape} -> features.npz", flush=True)
    (OUT_DIR / "per_subject.json").write_text(
        json.dumps(per_subject, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # ---------------- audit ----------------
    usable = [r for r in rows if r["ok"] == 1]
    crosstab = Counter((r["archive_label"], r["n_channels_raw"]) for r in usable)
    ch_crosstab = {
        f"{label}|{n_ch}ch": count for (label, n_ch), count in sorted(crosstab.items())
    }

    def describe(field: str) -> dict:
        out: dict = {}
        for label in ("archive_MDD", "archive_HC"):
            vals = [r[field] for r in usable
                    if r["archive_label"] == label and r[field] not in ("", None)]
            if not vals:
                continue
            out[label] = {
                "n": len(vals),
                "mean": round(float(np.mean(vals)), 4),
                "sd": round(float(np.std(vals, ddof=1)), 4) if len(vals) > 1 else None,
                "min": round(float(np.min(vals)), 4),
                "max": round(float(np.max(vals)), 4),
            }
        a = [r[field] for r in usable if r["archive_label"] == "archive_MDD"
             and r[field] not in ("", None)]
        b = [r[field] for r in usable if r["archive_label"] == "archive_HC"
             and r[field] not in ("", None)]
        if a and b and (np.std(a) > 0 or np.std(b) > 0):
            u = stats.mannwhitneyu(a, b, alternative="two-sided")
            out["mannwhitney_u_p"] = round(float(u.pvalue), 6)
        return out

    # format effect: compare band powers between 20ch and 22ch files *within* HC
    format_effect: dict[str, dict] = {}
    for band in BAND_ORDER:
        g20 = [per_subject[s]["global_relative_power"][band]
               for s in feat_subjects
               if per_subject[s]["archive_label"] == "archive_HC"
               and per_subject[s]["n_channels_raw"] == 20]
        g22 = [per_subject[s]["global_relative_power"][band]
               for s in feat_subjects
               if per_subject[s]["archive_label"] == "archive_HC"
               and per_subject[s]["n_channels_raw"] == 22]
        if len(g20) >= 2 and len(g22) >= 2:
            u = stats.mannwhitneyu(g20, g22, alternative="two-sided")
            format_effect[band] = {
                "hc_20ch_mean": round(float(np.mean(g20)), 4),
                "hc_22ch_mean": round(float(np.mean(g22)), 4),
                "n_20ch": len(g20),
                "n_22ch": len(g22),
                "mannwhitney_u_p": round(float(u.pvalue), 6),
            }

    audit = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_id": "nm000114",
        "version": "v1.0.0",
        "task": "eyesClosed",
        "raw_dir": str(RAW_DIR.relative_to(REPO_ROOT)),
        "participants_tsv_count": len(all_subjects),
        "subjects_with_ec_edf": len(subjects),
        "subjects_without_ec": sorted(set(all_subjects) - set(subjects), key=subject_sort_key),
        "subjects_labelled": len(rows),
        "subjects_after_dedupe": len(rows) - len(excluded),
        "duplicates_excluded": excluded,
        "exact_duplicate_groups": exact,
        "near_duplicate_groups": near,
        "subjects_usable": len(usable),
        "subjects_unusable": failures,
        "archive_label_counts_usable": dict(Counter(r["archive_label"] for r in usable)),
        "archive_label_counts_all_ec": dict(Counter(r["archive_label"] for r in rows)),
        "raw_channel_count_distribution": dict(Counter(r["n_channels_raw"] for r in rows)),
        "usable_label_x_raw_channels": ch_crosstab,
        "technical_metadata_by_label": {
            "n_channels_raw": describe("n_channels_raw"),
            "file_size_bytes": describe("file_size_bytes"),
            "bytes_per_sec": describe("bytes_per_sec"),
            "duration_sec": describe("duration_sec"),
            "artifact_fraction": describe("artifact_fraction"),
        },
        "format_effect_within_archive_HC": format_effect,
        "preprocess_config": PREPROCESS_CONFIG,
        "scalp_channels_used": list(SCALP_10_20),
        "feature_count": int(X.shape[1]) if X.size else 0,
        "notes": [
            "archive labels come from the participant directory naming "
            "(sub-HS* = archive_HC, sub-MDDS* = archive_MDD); they are dataset "
            "archive labels, not verified clinical diagnoses",
            "EDF files use a field-major channel-header layout and include an "
            "EDF Annotations channel inside the data records; see src/eeg/edf.py",
            "only the 19 standard 10-20 scalp channels enter the model; the "
            "A2-A1 / 23A-23R / 24A-24R derivations are excluded",
        ],
    }
    (OUT_DIR / "audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"[4/5] usable unique subjects: {len(usable)} / {len(rows)}", flush=True)
    print(f"      label counts: {dict(Counter(r['archive_label'] for r in usable))}", flush=True)
    print(f"      label x raw channels: {ch_crosstab}", flush=True)
    print(f"      no EC recording: {audit['subjects_without_ec']}", flush=True)
    print(f"[5/5] wrote manifest.csv, per_subject.json, audit.json, features.npz", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
