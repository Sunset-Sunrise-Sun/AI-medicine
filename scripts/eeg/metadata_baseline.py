"""Technical-metadata baseline audit for NEMAR nm000114 (eyes-closed).

Purpose
-------
The frozen project documents record that acquisition/export format is confounded
with the archive label in this dataset.  This script quantifies that confound
with the project's own downloaded data, independently of the EEG signal:

1. **Single-feature rule** — predict archive_MDD iff the file has 20 signal
   channels (and the reverse), evaluated on the same held-out subjects as the
   main EEG model.
2. **Metadata-only Logistic Regression** on raw channel count, file size,
   bytes/second and duration, using the identical subject-level split.
3. **Descriptive association tests** per technical field (taken from
   ``audit.json``).

If the metadata-only baseline performs close to the EEG feature model, the EEG
model cannot be interpreted as evidence of a disease-specific biomarker.  This
script exists to make that limitation measurable, not to improve any score.

Requires ``train_eeg.py`` to have run first (it writes ``split.json``).

Output: ``reports/generated/metadata_baseline.json``
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

PROCESSED = REPO_ROOT / "data" / "eeg" / "processed"
REPORT_DIR = REPO_ROOT / "reports" / "generated"
RANDOM_STATE = 42
LABEL_TO_Y = {"archive_HC": 0, "archive_MDD": 1}


def load_rows() -> tuple[list[dict], list[str], np.ndarray]:
    rows: list[dict] = []
    with (PROCESSED / "manifest.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["ok"] != "1" or row["is_duplicate_excluded"] != "0":
                continue
            rows.append(row)
    subject_ids = [r["subject_id"] for r in rows]
    y = np.array([LABEL_TO_Y[r["archive_label"]] for r in rows], dtype=int)
    return rows, subject_ids, y


def metrics(y_true: np.ndarray, y_pred: np.ndarray, y_score: np.ndarray) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "n": int(len(y_true)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "sensitivity_archive_MDD": float(tp / (tp + fn)) if (tp + fn) else None,
        "specificity_archive_HC": float(tn / (tn + fp)) if (tn + fp) else None,
        "auc": float(roc_auc_score(y_true, y_score)) if len(set(y_true)) == 2 else None,
        "confusion_matrix": {
            "labels": ["archive_HC", "archive_MDD"],
            "tn_archive_HC": int(tn), "fp_archive_MDD": int(fp),
            "fn_archive_MDD": int(fn), "tp_archive_MDD": int(tp),
        },
    }


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    rows, subject_ids, y = load_rows()
    split = json.loads((PROCESSED / "split.json").read_text(encoding="utf-8"))
    test_subjects = set(split["test"]["subject_ids_internal"])
    test_idx = np.array([i for i, s in enumerate(subject_ids) if s in test_subjects])
    train_idx = np.array([i for i, s in enumerate(subject_ids) if s not in test_subjects])
    print(f"[1/4] subjects={len(rows)} train={len(train_idx)} test={len(test_idx)}", flush=True)

    ch = np.array([float(r["n_channels_raw"]) for r in rows])
    size = np.array([float(r["file_size_bytes"]) for r in rows])
    bps = np.array([float(r["bytes_per_sec"]) for r in rows])
    dur = np.array([float(r["duration_sec"]) for r in rows])
    art = np.array([float(r["artifact_fraction"] or 0.0) for r in rows])

    # ---------------- 1) single-feature channel-count rule ----------------
    # 20-channel files are overwhelmingly archive_MDD, so the rule is
    # "20 channels -> archive_MDD".
    rule_pred = (ch == 20.0).astype(int)
    rule_score = np.where(ch == 20.0, 0.9, 0.1)
    rule_test = metrics(y[test_idx], rule_pred[test_idx], rule_score[test_idx])
    rule_all = metrics(y, rule_pred, rule_score)
    print(f"[2/4] rule(20ch->MDD) test bacc={rule_test['balanced_accuracy']:.4f} "
          f"acc={rule_test['accuracy']:.4f}", flush=True)

    # ---------------- 2) metadata-only Logistic Regression ----------------
    Xm = np.column_stack([ch, size, bps, dur, art])
    pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(class_weight="balanced", max_iter=5000,
                                   random_state=RANDOM_STATE)),
    ])
    pipe.fit(Xm[train_idx], y[train_idx])
    pred = pipe.predict(Xm[test_idx])
    score = pipe.predict_proba(Xm[test_idx])[:, 1]
    meta_test = metrics(y[test_idx], pred, score)
    print(f"      metadata-LR test bacc={meta_test['balanced_accuracy']:.4f} "
          f"auc={meta_test['auc']:.4f}", flush=True)

    # subject-level CV over all subjects for a more stable descriptive estimate
    n_hc = int((y == 0).sum())
    n_mdd = int((y == 1).sum())
    n_splits = min(5, n_hc, n_mdd)
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_STATE)
    cv_pred = cross_val_predict(pipe, Xm, y, cv=cv, method="predict")
    cv_score = cross_val_predict(pipe, Xm, y, cv=cv, method="predict_proba")[:, 1]
    meta_cv = metrics(y, cv_pred, cv_score)
    meta_cv["method"] = f"{n_splits}-fold subject-level CV over all usable subjects"

    # ---------------- 3) association tests ----------------
    audit = json.loads((PROCESSED / "audit.json").read_text(encoding="utf-8"))
    assoc = audit.get("technical_metadata_by_label", {})

    out = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": (
            "Quantify the acquisition-format / archive-label confound using only "
            "technical metadata. Audit-only; never shown in the product UI."
        ),
        "split_source": "data/eeg/processed/split.json (identical to the EEG model)",
        "rule_20ch_means_archive_MDD": {
            "test": rule_test,
            "all_subjects": rule_all,
        },
        "metadata_only_logreg": {
            "features": ["n_channels_raw", "file_size_bytes", "bytes_per_sec",
                         "duration_sec", "artifact_fraction"],
            "test": meta_test,
            "subject_level_cv": meta_cv,
        },
        "descriptive_association_by_field": assoc,
        "n_subjects": {
            "usable": int(len(y)),
            "archive_MDD": n_mdd,
            "archive_HC": n_hc,
        },
    }
    (REPORT_DIR / "metadata_baseline.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[3/4] metadata-only CV bacc={meta_cv['balanced_accuracy']:.4f} "
          f"auc={meta_cv['auc']:.4f}", flush=True)
    print("[4/4] wrote reports/generated/metadata_baseline.json", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
